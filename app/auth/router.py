from fastapi import APIRouter, HTTPException, status
from datetime import timedelta

from app.auth.jwt_handler import create_access_token
from app.config import settings
from app.logger import get_logger

from app.auth.models import LoginRequest, TokenResponse

logger = get_logger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])



@router.post("/login", response_model=TokenResponse)
async def login(credentials: LoginRequest):
    """Authenticate with admin credentials and return a JWT."""
    if credentials.username != settings.ADMIN_USERNAME or credentials.password != settings.ADMIN_PASSWORD:
        logger.warning(f"Failed login attempt for user: {credentials.username}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token_expires = timedelta(minutes=settings.JWT_EXPIRATION_MINUTES)
    access_token = create_access_token(
        data={"sub": credentials.username},
        expires_delta=access_token_expires
    )

    logger.info(f"Successful login for user: {credentials.username}")
    return {"access_token": access_token, "token_type": "bearer"}
