import json
import asyncio
from typing import Any, Dict, Optional
from datetime import datetime
from sse_starlette.sse import EventSourceResponse
from app.logger import get_logger

logger = get_logger(__name__)


class SSEBroadcaster:
    """
    Manages Server-Sent Events (SSE) connections for broadcasting
    real-time document status updates to connected clients.
    """
    def __init__(self):
        # We hold a set of active asyncio.Queue instances, one per connected client
        self._listeners: set[asyncio.Queue] = set()

    async def connect(self) -> asyncio.Queue:
        """Create a new queue and register it as an active listener."""
        q = asyncio.Queue()
        self._listeners.add(q)
        logger.debug(f"New SSE client connected. Total clients: {len(self._listeners)}")
        return q

    def disconnect(self, q: asyncio.Queue):
        """Unregister a listener queue."""
        self._listeners.discard(q)
        logger.debug(f"SSE client disconnected. Total clients: {len(self._listeners)}")

    async def broadcast(self, document_id: str, status: str, metadata: Optional[Dict[str, Any]] = None):
        """
        Push an update event to all currently connected listeners.
        """
        if not self._listeners:
            return  # No-op if nobody is listening

        event_data = {
            "document_id": document_id,
            "status": status,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
        
        if metadata:
            event_data["metadata"] = metadata

        event_msg = json.dumps(event_data)
        
        # Push to all client queues
        for q in self._listeners:
            await q.put(event_msg)
            
        logger.debug(f"Broadcasted '{status}' update for document {document_id}")


# Singleton instance
broadcaster = SSEBroadcaster()
