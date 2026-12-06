from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from typing import Optional
from .chatbot_model import get_chatbot_response  # I created this file to handle chatbot responses

app = FastAPI()

# region Mock Data and Config
# I set up mock users for testing. In real life, this should connect to EBS or another auth system.
MOCK_USERS = {"user123": "pass123", "ahmed": "1234"}
# endregion

# region Pydantic Models
class LoginRequest(BaseModel):
    username: str
    password: str

# I simplified the login response to just return a message
class LoginResponse(BaseModel):
    message: str

class ChatRequest(BaseModel):
    # I removed token since I'm not using authentication for now
    message: str

class ChatResponse(BaseModel):
    reply: str

class ErrorResponse(BaseModel):
    error: str
# endregion

# region Routes
@app.post("/login", response_model=LoginResponse, responses={401: {"model": ErrorResponse}})
async def login(request: LoginRequest):
    """
    I implemented simple login with mock users for testing.
    In production, this should check credentials against the real EBS API.
    """
    username = request.username
    password = request.password

    if MOCK_USERS.get(username) == password:
        return {"message": "Login successful"}
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

@app.post("/chat", response_model=ChatResponse, responses={401: {"model": ErrorResponse}})
async def chat(request: ChatRequest):
    """
    I connected the chat endpoint to my chatbot logic.
    Currently, it uses a placeholder username since auth is not implemented.
    """
    message = request.message
    reply = await get_chatbot_response(message, username="Guest")  # I pass "Guest" as default for now
    return {"reply": reply}
# endregion
