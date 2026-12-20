
# Unified Order Tracking API

A centralized order tracking service built using FastAPI.

The service will integrate multiple courier partners:
- SwiftKart
- BluePost
- DashLine

## Technology Stack

- Python
- FastAPI
- Uvicorn
- Pydantic
- HTTPX
- Git and GitHub

## Project Structure

```text
order-tracking-api-navya/
├── src/
│   └── tracking_api/
│       ├── __init__.py
│       └── main.py
├── fake_couriers/
├── tests/
├── .env.example
├── .gitignore
├── README.md
└── requirements-dev.txt
```

## Setup

Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements-dev.txt
```

## Run Application

```powershell
uvicorn tracking_api.main:app --reload --app-dir src
```

## API Documentation

- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI Schema: http://127.0.0.1:8000/openapi.json

## Available Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Check API health |

## Milestone Progress

- [x] M1 - Minimal FastAPI Service
- [ ] M2 - Pydantic Models and Validation
- [ ] M3 - Order Endpoints
- [ ] M4 - Settings and API Key Security
- [ ] M5 - Centralized Error Handling
- [ ] M6 - Async Courier Tracking
- [ ] M7 - Fake Courier Server
- [ ] M8 - Signed Webhooks
- [ ] M9 - API Verification
- [ ] M10 - Request IDs, Logging and Docker
