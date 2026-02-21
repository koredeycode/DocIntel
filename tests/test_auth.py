import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app

# Create a test client
transport = ASGITransport(app=app)


@pytest.mark.asyncio
async def test_successful_login():
    """Test login with correct hardcoded credentials."""
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.post(
            "/auth/login",
            json={"username": "admin", "password": "secret"}
        )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_failed_login_wrong_password():
    """Test login with incorrect password."""
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.post(
            "/auth/login",
            json={"username": "admin", "password": "wrongpassword"}
        )
    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect username or password"}


@pytest.mark.asyncio
async def test_failed_login_wrong_username():
    """Test login with incorrect username."""
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.post(
            "/auth/login",
            json={"username": "wronguser", "password": "secret"}
        )
    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect username or password"}
