"""A stand-in for the EBS API, for local development and tests.

It serves the three calls the chatbot makes, on port 8001 under /ebs-api.
In a real deployment these calls go to a service in front of Oracle EBS:
FND_WEB_SEC.VALIDATE_LOGIN for sign-in and the HR leave services for the rest.

Run: uvicorn mock_ebs_api:app --port 8001
"""
import os

import bcrypt
from fastapi import APIRouter, FastAPI, Header, HTTPException, status
from pydantic import BaseModel

EBS_API_AUTH_TOKEN = os.getenv("EBS_API_AUTH_TOKEN", "")

# Demo users only. Passwords are stored as bcrypt hashes, as a real user store would.
USERS = {
    "user123": {"password": bcrypt.hashpw(b"pass123", bcrypt.gensalt()), "balance": 21.5, "taken_days": 9},
    "ahmed": {"password": bcrypt.hashpw(b"1234", bcrypt.gensalt()), "balance": 12, "taken_days": 18},
}

app = FastAPI(title="Mock EBS API")
api = APIRouter(prefix="/ebs-api")


class Credentials(BaseModel):
    username: str
    password: str


def _check_token(authorization: str | None) -> None:
    if EBS_API_AUTH_TOKEN and authorization != f"Bearer {EBS_API_AUTH_TOKEN}":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API token")


def _user(username: str) -> dict:
    if username not in USERS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown user")
    return USERS[username]


@api.post("/auth/validate")
def validate(credentials: Credentials, authorization: str | None = Header(None)):
    _check_token(authorization)
    user = USERS.get(credentials.username)
    valid = user is not None and bcrypt.checkpw(credentials.password.encode(), user["password"])
    return {"valid": valid}


@api.get("/leave/balance")
def leave_balance(username: str, authorization: str | None = Header(None)):
    _check_token(authorization)
    return {"balance": _user(username)["balance"]}


@api.get("/leave/taken")
def leave_taken(username: str, authorization: str | None = Header(None)):
    _check_token(authorization)
    return {"taken_days": _user(username)["taken_days"]}


app.include_router(api)
