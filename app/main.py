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

# Initialise logging
setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("Starting up DocIntel...")
    
    # Ensure upload directories exist
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    Path("data").mkdir(parents=True, exist_ok=True)
    
    await init_db()
    logger.info("Database initialized successfully.")
    
    yield
    
    logger.info("Shutting down DocIntel...")


app = FastAPI(
    title=settings.APP_NAME,
    description="Document Intelligence Pipeline backend.",
    version="0.1.0",
    lifespan=lifespan
)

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


@app.get("/health")
async def health_check():
    """Sanity check endpoint."""
    return {"status": "ok", "service": settings.APP_NAME}
