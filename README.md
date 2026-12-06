# EBS-Chatbot-Backend

A FastAPI backend for an HR chatbot on Oracle E-Business Suite (EBS). Employees sign in with their EBS user, then ask questions in a chat. Questions about leave are answered from EBS. Everything else goes to a local LLM served by [Ollama](https://ollama.com).

## How it works

```mermaid
flowchart LR
    C[Chat client] -->|POST /login| B[FastAPI backend]
    C -->|POST /chat + bearer token| B
    B -->|/auth/validate, /leave/balance, /leave/taken| E[EBS API]
    B -->|other questions| O[Ollama, gemma:2b]
    E --> D[(Oracle EBS HRMS)]
```

1. `POST /login` sends the user name and password to the EBS API. If EBS accepts them, the backend returns a signed token (JWT) that expires after `JWT_EXPIRE_MINUTES`.
2. `POST /chat` needs that token. The backend reads the user name from it, so each employee sees only their own data.
3. A message that mentions "vacation balance" or "available leave days" gets the balance from EBS. "Taken leave" or "used leave days" gets the days taken this year. Any other message goes to the LLM.

If EBS or Ollama is down, the chat replies with a short apology instead of an error.

## Project layout

```
EBS-Chatbot-Backend/
├── main.py             # API: /login, /chat, /health, token handling
├── chatbot_model.py    # Routes each message to EBS or the LLM
├── mock_ebs_api.py     # A stand-in EBS API for local development and tests
├── tests/test_app.py   # End-to-end tests with the mock EBS API and a stubbed LLM
├── requirements.txt
└── .env.example        # Settings to copy into .env
```

## API

| Method and path | Body | Returns |
|---|---|---|
| `POST /login` | `{"username": "...", "password": "..."}` | `{"access_token": "...", "token_type": "bearer"}`, or 401 |
| `POST /chat` | `{"message": "..."}` with `Authorization: Bearer <token>` | `{"reply": "..."}`, or 401 without a valid token |
| `GET /health` | | `{"status": "ok"}` |

FastAPI also serves interactive docs at `/docs` while the app runs.

## EBS API contract

The backend expects these calls under `EBS_API_BASE_URL`, each with `Authorization: Bearer <EBS_API_AUTH_TOKEN>`:

| Call | Response | In EBS |
|---|---|---|
| `POST /auth/validate` with `{"username", "password"}` | `{"valid": true}` or `{"valid": false}` | `FND_WEB_SEC.VALIDATE_LOGIN` |
| `GET /leave/balance?username=...` | `{"balance": 12}` | Net vacation accrual of the employee |
| `GET /leave/taken?username=...` | `{"taken_days": 18}` | Absence days taken this year |

`mock_ebs_api.py` implements this contract with two demo users, `ahmed` / `1234` and `user123` / `pass123`. For a real instance, put a small service in front of the EBS web services that maps these calls to them.

## Run it locally

You need Python 3.10 or later and, for general questions, Ollama.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # then set JWT_SECRET and EBS_API_AUTH_TOKEN
set -a && . ./.env && set +a      # load the settings into the shell

ollama pull gemma:2b              # once
uvicorn mock_ebs_api:app --port 8001 &
uvicorn main:app --port 8000
```

Try it:

```bash
TOKEN=$(curl -s -X POST localhost:8000/login -H 'Content-Type: application/json' \
  -d '{"username":"ahmed","password":"1234"}' | python -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl -s -X POST localhost:8000/chat -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"message":"What is my vacation balance?"}'
# {"reply":"ahmed, you have 12 days of leave remaining."}
```

## Tests

```bash
python -m pytest -q
```

The tests run the backend against the mock EBS API in process and replace Ollama with a stub, so neither server needs to be running.

## Settings

| Variable | Default | Purpose |
|---|---|---|
| `JWT_SECRET` | none, required | Signs login tokens. The app won't start without it. |
| `JWT_EXPIRE_MINUTES` | `60` | Token lifetime |
| `EBS_API_BASE_URL` | `http://localhost:8001/ebs-api` | Where the EBS API runs |
| `EBS_API_AUTH_TOKEN` | empty | Token the backend sends to the EBS API |
| `OLLAMA_MODEL` | `gemma:2b` | Model for general questions |
| `OLLAMA_HOST` | Ollama's default | Ollama server address |

## Tech stack

Python, FastAPI, Pydantic, PyJWT, bcrypt, httpx, Ollama with Gemma 2B, pytest.
