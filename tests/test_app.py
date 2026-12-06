"""End-to-end tests: the backend talks to the mock EBS API through httpx, and the LLM is stubbed."""
import os
import sys

os.environ["JWT_SECRET"] = "test-secret-at-least-32-bytes-long!!"
os.environ["EBS_API_AUTH_TOKEN"] = "test-token"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx
import pytest
from fastapi.testclient import TestClient

import chatbot_model
import main
import mock_ebs_api

mock_ebs_api.EBS_API_AUTH_TOKEN = "test-token"
_RealAsyncClient = httpx.AsyncClient


@pytest.fixture(autouse=True)
def route_ebs_calls_to_mock(monkeypatch):
    """Send the backend's httpx calls to the mock EBS API in process, so no server is needed."""
    transport = httpx.ASGITransport(app=mock_ebs_api.app)
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: _RealAsyncClient(transport=transport, base_url="http://localhost:8001"))


client = TestClient(main.app)


def login(username="ahmed", password="1234"):
    return client.post("/login", json={"username": username, "password": password})


def chat(message, token):
    return client.post("/chat", json={"message": message}, headers={"Authorization": f"Bearer {token}"})


def test_login_returns_token():
    response = login()
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"


def test_login_rejects_wrong_password():
    assert login(password="wrong").status_code == 401


def test_chat_needs_a_token():
    assert client.post("/chat", json={"message": "hi"}).status_code == 401
    assert chat("hi", "not-a-token").status_code == 401


def test_vacation_balance_is_per_user():
    token = login().json()["access_token"]
    assert chat("What is my vacation balance?", token).json()["reply"] == "ahmed, you have 12 days of leave remaining."
    token = login("user123", "pass123").json()["access_token"]
    assert chat("vacation balance", token).json()["reply"] == "user123, you have 21.5 days of leave remaining."


def test_taken_leave():
    token = login().json()["access_token"]
    assert chat("How many used leave days?", token).json()["reply"] == "ahmed, you have taken 18 days of leave this year."


def test_other_questions_go_to_the_llm(monkeypatch):
    class FakeOllama:
        def __init__(self, host=None):
            pass

        async def chat(self, model, messages):
            return {"message": {"content": f"echo: {messages[0]['content']}"}}

    monkeypatch.setattr(chatbot_model.ollama, "AsyncClient", FakeOllama)
    token = login().json()["access_token"]
    assert chat("Hello", token).json()["reply"] == "echo: Hello"


def test_llm_down_gives_friendly_message(monkeypatch):
    class DownOllama:
        def __init__(self, host=None):
            pass

        async def chat(self, model, messages):
            raise ConnectionError("ollama not running")

    monkeypatch.setattr(chatbot_model.ollama, "AsyncClient", DownOllama)
    token = login().json()["access_token"]
    assert chat("Hello", token).json()["reply"] == "I couldn't connect to the AI model. Please try again later."


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
