import asyncio
import json
import shutil
from typing import List

from fastapi import APIRouter, Depends, UploadFile, File, BackgroundTasks, HTTPException
from app.auth.jwt_handler import verify_token
from app.documents.models import UploadResponse, DocumentMetadata, DocumentDetail
from app.database import get_db
from app.config import settings
from app.logger import get_logger

from app.documents.service import process_new_document
from app.queue.manager import queue_manager

logger = get_logger(__name__)
router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=UploadResponse)
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    username: str = Depends(verify_token)
):
    """
    Upload one or more documents.
    Requires JWT authentication ('admin' token).
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files provided")

    logger.info(f"User '{username}' is uploading {len(files)} files")
    
    document_ids = []
    
    for file in files:
        doc_id = await process_new_document(file)
        document_ids.append(doc_id)
        
        # Push to memory queue (background worker will pick it up)
        # The persistent queue is already updated in process_new_document
        background_tasks.add_task(queue_manager.enqueue, doc_id)

    # Fetch the newly created document metadata from the DB to return
    db = await get_db()
    uploaded_docs = []
    for doc_id in document_ids:
        cursor = await db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
        row = await cursor.fetchone()
        if row:
            uploaded_docs.append(DocumentMetadata(**dict(row)))
    await db.close()

    return {"message": f"{len(files)} files uploaded successfully", "documents": uploaded_docs}


@router.get("", response_model=List[DocumentMetadata])
async def list_documents(username: str = Depends(verify_token)):
    """List all documents (metadata only)."""
    db = await get_db()
    cursor = await db.execute("SELECT * FROM documents ORDER BY created_at DESC")
    rows = await cursor.fetchall()
    await db.close()

    return [DocumentMetadata(**dict(row)) for row in rows]


@router.get("/stream")
async def stream_status(
    token: str
):
    """
    Server-Sent Events (SSE) endpoint for real-time document status updates.
    """
    # Verify token
    try:
        from app.config import settings
        from jose import jwt
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM]
        )
        if payload.get("sub") != settings.ADMIN_USERNAME:
            raise ValueError("Invalid admin user")
    except Exception as e:
        logger.warning(f"SSE Streaming Auth Failed: {str(e)}")
        raise HTTPException(status_code=401, detail="Invalid streaming token")

    from app.streaming.sse import broadcaster
    from sse_starlette.sse import EventSourceResponse
    
    # Prepare connection and event generator
    async def event_generator():
        q = await broadcaster.connect()
        try:
            while True:
                # Wait for next event message
                message = await q.get()
                yield {"data": message}
        except asyncio.CancelledError:
            broadcaster.disconnect(q)
            logger.info("SSE streaming connection closed by client")
            
    return EventSourceResponse(event_generator())


@router.get("/{doc_id}/status")
async def get_document_status(doc_id: str, username: str = Depends(verify_token)):
    """Get the current processing status of a document."""
    db = await get_db()
    cursor = await db.execute("SELECT status FROM documents WHERE id = ?", (doc_id,))
    row = await cursor.fetchone()
    await db.close()

    if not row:
        logger.warning(f"Document {doc_id} not found")
        raise HTTPException(status_code=404, detail="Document not found")

    return {"document_id": doc_id, "status": row["status"]}


@router.get("/{doc_id}", response_model=DocumentDetail)
async def get_document(doc_id: str, username: str = Depends(verify_token)):
    """Get full document details with analysis results and extracted text."""
    db = await get_db()
    cursor = await db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
    row = await cursor.fetchone()
    await db.close()

    if not row:
        logger.warning(f"Document {doc_id} not found")
        raise HTTPException(status_code=404, detail="Document not found")

    doc_dict = dict(row)
    
    # Parse the analysis results if they exist (stored as JSON string)
    if doc_dict.get('analysis_result'):
        doc_dict['analysis_result'] = json.loads(doc_dict['analysis_result'])

    return DocumentDetail(**doc_dict)


@router.delete("/{doc_id}")
async def delete_document(doc_id: str, username: str = Depends(verify_token)):
    """Delete a document and its associated files from disk."""
    db = await get_db()
    cursor = await db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
    doc = await cursor.fetchone()

    if not doc:
        await db.close()
        raise HTTPException(status_code=404, detail="Document not found")

    logger.info(f"User '{username}' is deleting document {doc_id}")

    # Delete files from disk
    doc_dir = settings.UPLOAD_DIR / doc_id
    if doc_dir.exists():
        shutil.rmtree(doc_dir, ignore_errors=True)

    # Delete from DB
    await db.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    await db.commit()
    await db.close()

    return {"message": f"Document {doc_id} deleted successfully"}

