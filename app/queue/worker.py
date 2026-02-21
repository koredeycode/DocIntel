import asyncio
import time
from app.logger import get_logger
from app.queue.manager import queue_manager
from app.database import get_db, update_document_status, remove_from_queue
from app.documents.extraction import extract_text
from app.documents.analysis import analyze_document
from app.streaming.sse import broadcaster

logger = get_logger(__name__)


async def process_document(doc_id: str):
    """
    Process a single document: extract text and then analyze with AI.
    Update status in DB and notify via SSE at each step.
    """
    start_time = time.time()
    logger.info(f"Started processing document with ID: {doc_id}")
    
    try:
        # Fetch document info from DB
        db = await get_db()
        cursor = await db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
        doc = await cursor.fetchone()
        await db.close()

        if not doc:
            logger.error(f"Document with ID: {doc_id} not found in DB but was in queue")
            return

        # Update status -> processing
        await update_document_status(doc_id, "processing")
        logger.debug(f"Document with ID: {doc_id} transition to: processing")
        await broadcaster.broadcast(doc_id, "processing")

        # Extract text
        text = extract_text(doc["file_path"], doc["file_type"])
        await update_document_status(doc_id, "analyzing", extracted_text=text)
        logger.debug(f"Document with ID: {doc_id} transition to: analyzing (Extracted {len(text)} chars)")
        await broadcaster.broadcast(doc_id, "analyzing")

        # AI Analysis
        analysis_result = await analyze_document(text)
        await update_document_status(
            doc_id, "completed",
            analysis_result=analysis_result
        )
        logger.info(f"Document with ID: {doc_id} finished processing successfully in {time.time() - start_time:.2f}s")
        await broadcaster.broadcast(doc_id, "completed", metadata=analysis_result)

    except Exception as e:
        error_msg = str(e)
        logger.error(f"Processing failed for document with ID: {doc_id} after {time.time() - start_time:.2f}s: {error_msg}")
        await update_document_status(doc_id, "failed", error_message=error_msg)
        await broadcaster.broadcast(doc_id, "failed", metadata={"error": error_msg})

    finally:
        # Remove from the persistent recovery queue when done (success or fail)
        await remove_from_queue(doc_id)
        queue_manager.task_done()


async def worker_loop():
    """Background loop that continuously polls the queue for new documents to process."""
    logger.info("Background queue worker started")
    
    while True:
        try:
            # Blocks until a document_id is available in the queue
            doc_id = await queue_manager.dequeue()
            
            # Process the document
            # Todo: Implement parallel processing with asyncio.create_task()
            await process_document(doc_id)
            
        except asyncio.CancelledError:
            logger.info("Background queue worker stopped")
            break
        except Exception as e:
            logger.exception(f"Unexpected error in background worker loop: {e}")
            # Prevent rapid failure spinning
            await asyncio.sleep(1)
