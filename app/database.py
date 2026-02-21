import aiosqlite
import json
from datetime import datetime
from app.config import settings

DB_PATH = settings.DATABASE_URL


async def get_db():
    """Get async database connection."""
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    return db


async def init_db():
    """Create tables if they don't exist."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                file_type TEXT NOT NULL CHECK(file_type IN ('pdf', 'txt')),
                file_size INTEGER NOT NULL,
                file_path TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
                CHECK(status IN ('pending', 'processing', 'analyzing', 'completed', 'failed')),
                extracted_text TEXT,
                analysis_result TEXT,
                error_message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id TEXT NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
            );
        """)
        await db.commit()


async def update_document_status(doc_id: str, status: str, **kwargs):
    """Update document status in the documents table."""
    async with aiosqlite.connect(DB_PATH) as db:
        set_clauses = ["status = ?", "updated_at = ?"]
        values = [status, datetime.utcnow().isoformat()]

        for key, value in kwargs.items():
            set_clauses.append(f"{key} = ?")
            values.append(json.dumps(value) if isinstance(value, dict) else value)

        values.append(doc_id)
        query = f"UPDATE documents SET {', '.join(set_clauses)} WHERE id = ?"
        await db.execute(query, values)
        await db.commit()


async def add_to_queue(doc_id: str):
    """Add a document to the persistent queue."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO queue (document_id) VALUES (?)",
            (doc_id,)
        )
        await db.commit()


async def remove_from_queue(doc_id: str):
    """Remove a document from the persistent queue after processing."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM queue WHERE document_id = ?", (doc_id,))
        await db.commit()


async def get_queued_documents():
    """Fetch all documents still in the queue (for restart recovery)."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT document_id FROM queue ORDER BY created_at ASC"
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]
