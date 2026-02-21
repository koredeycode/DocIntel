import asyncio
from typing import List
from app.logger import get_logger

logger = get_logger(__name__)


class QueueManager:
    """Manages the in-memory asyncio queue for document processing."""
    
    def __init__(self):
        self._queue = asyncio.Queue()

    async def enqueue(self, document_id: str):
        """Add a document ID to the in-memory queue."""
        await self._queue.put(document_id)
        logger.debug(f"Document {document_id} added to in-memory queue. Queue size: {self._queue.qsize()}")

    async def dequeue(self) -> str:
        """Get the next document ID from the queue (blocks until one is available)."""
        document_id = await self._queue.get()
        return document_id

    def task_done(self):
        """Mark a previously dequeued task as fully complete."""
        self._queue.task_done()

    async def restore_from_db(self, db_func) -> int:
        """Restore pending documents from DB on application startup.
        db_func is a callable that returns a list of dictionaries 
        containing a 'document_id' key.
        """
        documents = await db_func()
        for doc in documents:
            await self.enqueue(doc["document_id"])
            
        restored_count = len(documents)
        if restored_count > 0:
            logger.info(f"Restored {restored_count} pending documents from database into queue")
            
        return restored_count

# Singleton instance
queue_manager = QueueManager()
