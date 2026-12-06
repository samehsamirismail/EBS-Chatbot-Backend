import os
from datetime import datetime, timedelta, timezone

import httpx
import jwt
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from chatbot_model import EBS_API_AUTH_TOKEN, EBS_API_BASE_URL, get_chatbot_response

JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    raise RuntimeError("Set JWT_SECRET (see .env.example) before starting the app.")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

app = FastAPI(title="EBS Chatbot Backend")
bearer = HTTPBearer(auto_error=False)


# region Pydantic Models
class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    reply: str


class ErrorResponse(BaseModel):
    detail: str
# endregion


# region Auth
async def _validate_with_ebs(username: str, password: str) -> bool:
    """Checks the credentials against the EBS API (FND_WEB_SEC.VALIDATE_LOGIN behind it)."""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{EBS_API_BASE_URL}/auth/validate",
                json={"username": username, "password": password},
                headers={"Authorization": f"Bearer {EBS_API_AUTH_TOKEN}"},
                timeout=10.0,
            )
    except httpx.RequestError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The EBS API is not reachable.")
    return response.status_code == 200 and response.json().get("valid") is True


def create_token(username: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES)
    return jwt.encode({"sub": username, "exp": expires}, JWT_SECRET, algorithm="HS256")


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token.")
    try:
        return jwt.decode(credentials.credentials, JWT_SECRET, algorithms=["HS256"])["sub"]
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token.")
# endregion


# region Routes
@app.post("/login", response_model=LoginResponse, responses={401: {"model": ErrorResponse}})
async def login(request: LoginRequest):
    """Validates the user against EBS and returns a bearer token for /chat."""
    if not await _validate_with_ebs(request.username, request.password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    return {"access_token": create_token(request.username)}


@app.post("/chat", response_model=ChatResponse, responses={401: {"model": ErrorResponse}})
async def chat(request: ChatRequest, username: str = Depends(current_user)):
    """Answers leave questions from EBS and everything else from the local LLM."""
    return {"reply": await get_chatbot_response(request.message, username=username)}


@app.get("/health")
async def health():
    return {"status": "ok"}
# endregion
