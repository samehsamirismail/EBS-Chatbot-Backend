import os
from typing import Optional

import httpx
import ollama

OLLAMA_MODEL_NAME = os.getenv("OLLAMA_MODEL", "gemma:2b")
OLLAMA_HOST = os.getenv("OLLAMA_HOST")  # None means the ollama default, http://localhost:11434

EBS_API_BASE_URL = os.getenv("EBS_API_BASE_URL", "http://localhost:8001/ebs-api")
EBS_API_AUTH_TOKEN = os.getenv("EBS_API_AUTH_TOKEN", "")

async def get_chatbot_response(message: str, username: Optional[str] = None) -> str:
    user_prefix = f"{username}, " if username else ""

    if "vacation balance" in message.lower() or "available leave days" in message.lower():
        return await _get_vacation_balance(user_prefix, username)
    elif "taken leave" in message.lower() or "used leave days" in message.lower():
        return await _get_taken_leave(user_prefix, username)
    else:
        return await _get_ai_response(message)


async def _get_vacation_balance(user_prefix: str, username: Optional[str]) -> str:
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{EBS_API_BASE_URL}/leave/balance",
                params={"username": username},
                headers={"Authorization": f"Bearer {EBS_API_AUTH_TOKEN}"},
                timeout=10.0
            )
            response.raise_for_status()
            data = response.json()
            return f"{user_prefix}you have {data.get('balance', 'N/A')} days of leave remaining."
    except httpx.RequestError:
        return "I couldn't retrieve your vacation balance right now. Please try again later."
    except Exception:
        return "An unexpected error occurred. Please try again later."


async def _get_taken_leave(user_prefix: str, username: Optional[str]) -> str:
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{EBS_API_BASE_URL}/leave/taken",
                params={"username": username},
                headers={"Authorization": f"Bearer {EBS_API_AUTH_TOKEN}"},
                timeout=10.0
            )
            response.raise_for_status()
            data = response.json()
            return f"{user_prefix}you have taken {data.get('taken_days', 'N/A')} days of leave this year."
    except httpx.RequestError:
        return "I couldn't retrieve your taken leave days right now. Please try again later."
    except Exception:
        return "An unexpected error occurred. Please try again later."


async def _get_ai_response(message: str) -> str:
    try:
        # AsyncClient keeps the slow model call from blocking the event loop.
        response = await ollama.AsyncClient(host=OLLAMA_HOST).chat(
            model=OLLAMA_MODEL_NAME,
            messages=[{"role": "user", "content": message}]
        )
        return response['message']['content']
    except Exception:
        return "I couldn't connect to the AI model. Please try again later."

