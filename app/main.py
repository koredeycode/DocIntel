import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.logger import setup_logging, get_logger
from app.database import init_db
from app.auth.router import router as auth_router
from app.documents.router import router as documents_router

# Initialise logging
setup_logging()
logger = get_logger(__name__)


from app.queue.manager import queue_manager
from app.queue.worker import worker_loop
from app.database import init_db, get_queued_documents

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("Starting up DocIntel...")
    
    # Ensure upload directories exist
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    Path("data").mkdir(parents=True, exist_ok=True)
    
    await init_db()
    
    # Pre-fill queue with pending documents remaining in DB from last run
    await queue_manager.restore_from_db(get_queued_documents)

    # Start background worker loop
    worker_task = asyncio.create_task(worker_loop())
    logger.info("Database initialized successfully.")
    
    yield
    
    logger.info("Shutting down DocIntel...")
    
    # Graceful shutdown of worker
    worker_task.cancel()
    try:
        await worker_task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title=settings.APP_NAME,
    description="Document Intelligence Pipeline backend.",
    version="0.1.0",
    lifespan=lifespan
)

# Mount static files to serve the frontend UI
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", include_in_schema=False)
async def serve_frontend():
    from fastapi.responses import FileResponse
    return FileResponse("static/index.html")




@app.middleware("http")
async def log_requests(request, call_next):
    """Log incoming requests and their responses."""
    import time
    start_time = time.time()
    
    # Log the incoming request
    logger.info(f"Incoming Request: {request.method} {request.url.path}")
    
    # Process the request
    response = await call_next(request)
    
    # Calculate duration
    process_time = time.time() - start_time
    
    # Log the response status and duration
    logger.info(f"Response: {response.status_code} | duration: {process_time:.4f}s")
    
    return response

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(documents_router)


@app.get("/health")
async def health_check():
    """Sanity check endpoint."""
    return {"status": "ok", "service": settings.APP_NAME}
