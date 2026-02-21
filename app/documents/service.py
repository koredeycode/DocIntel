import os
import shutil
import uuid
import aiofiles
from pathlib import Path

from fastapi import UploadFile, HTTPException
from app.config import settings
from app.logger import get_logger
from app.database import get_db, add_to_queue

logger = get_logger(__name__)


async def save_upload_file(upload_file: UploadFile) -> str:
    """Save an uploaded file to disk and return the document ID."""
    doc_id = str(uuid.uuid4())
    doc_dir = settings.UPLOAD_DIR / doc_id
    doc_dir.mkdir(parents=True, exist_ok=True)
    
    file_path = doc_dir / upload_file.filename
    
    try:
        async with aiofiles.open(file_path, 'wb') as out_file:
            while content := await upload_file.read(1024 * 1024):  # 1MB chunks
                await out_file.write(content)
        logger.info(f"Saved file {upload_file.filename} for document {doc_id}")
    except Exception as e:
        logger.error(f"Failed to save file for document {doc_id}: {str(e)}")
        shutil.rmtree(doc_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail="Could not write file to disk")

    return doc_id


async def process_new_document(upload_file: UploadFile) -> str:
    """Handle the entire upload pipeline: validation, saving, and DB insertion."""
    
    # 1. Validate file extension and map to allowed 'pdf' or 'txt'
    filename = upload_file.filename
    ext = filename.split(".")[-1].lower() if "." in filename else ""
    
    if ext not in settings.ALLOWED_EXTENSIONS:
        logger.warning(f"Rejected upload: unsupported extension '{ext}'")
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported file type. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}"
        )

    file_type = ext

    # 2. Validate file size (if the starlette upload hasn't already spool'd it completely)
    file_size = upload_file.size if upload_file.size is not None else 0
    if file_size > settings.MAX_FILE_SIZE:
        logger.warning(f"Rejected upload: file too large ({file_size} bytes)")
        raise HTTPException(
            status_code=413, 
            detail=f"File exceeds maximum size of {settings.MAX_FILE_SIZE / 1024 / 1024}MB"
        )

    # 3. Save to disk
    doc_id = await save_upload_file(upload_file)
    file_path = str(settings.UPLOAD_DIR / doc_id / upload_file.filename)

    # 4. Insert into database
    try:
        db = await get_db()
        await db.execute(
            """
            INSERT INTO documents (id, filename, file_type, file_size, file_path, status)
            VALUES (?, ?, ?, ?, ?, 'pending')
            """,
            (doc_id, filename, file_type, file_size, file_path)
        )
        await db.commit()
        await db.close()
        
        # Add to processing queue
        await add_to_queue(doc_id)
        
        logger.info(f"Document {doc_id} ('{filename}') inserted and queued successfully")
        return doc_id
        
    except Exception as e:
        logger.error(f"Database insertion failed for document {doc_id}: {str(e)}")
        # Rollback: Clean up saved files if DB fails
        shutil.rmtree(settings.UPLOAD_DIR / doc_id, ignore_errors=True)
        raise HTTPException(status_code=500, detail="Database insertion failed")
