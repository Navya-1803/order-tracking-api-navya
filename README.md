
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
- [x] M2 - Pydantic Models and Validation
- [ ] M3 - Order Endpoints
- [ ] M4 - Settings and API Key Security
- [ ] M5 - Centralized Error Handling
- [ ] M6 - Async Courier Tracking
- [ ] M7 - Fake Courier Server
- [ ] M8 - Signed Webhooks
- [ ] M9 - API Verification
- [ ] M10 - Request IDs, Logging and Docker



## M2 – Pydantic Models and Validation

Implemented Pydantic models for validating incoming order data.

### Models

- Address
- OrderItem
- OrderCreate

### Validation Rules

- Customer name must contain 2–60 characters.
- Phone must be a valid 10-digit Indian mobile number.
- Address line must contain 3–120 characters.
- City must contain at least 2 characters.
- Pincode must be a valid six-digit Indian pincode.
- Each item quantity must be between 1 and 20.
- Unit price must be greater than zero with up to 2 decimal places.
- At least one item is required.
- Payment mode must be PREPAID or COD.

### Payment Validation

**COD**
- COD amount is mandatory.
- COD amount must equal the calculated order total.

**PREPAID**
- COD amount must be absent.

### Manual Verification

Executed manual Python verification for valid and invalid order data using Pydantic ValidationError.

No pytest was used.
