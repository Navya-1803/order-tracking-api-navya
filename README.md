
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
- [x] M3 - Order Endpoints
- [x] M4 - Settings and API Key Security
- [x] M5 - Centralized Error Handling
- [x] M6 - Async Courier Tracking
- [x] M7 - Fake Courier Server
- [x] M8 - Signed Webhooks
- [x] M9 - API Verification
- [x] M10 - Request IDs, Logging and Docker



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



## M3 – Order Endpoints

Implemented the core order management endpoints using FastAPI.

### Endpoints

| Method | Endpoint | Purpose | Status |
|---|---|---|---|
| POST | /v1/orders | Create order | 201 |
| GET | /v1/orders/{order_id} | Get order | 200 |
| GET | /v1/orders | List orders | 200 |
| DELETE | /v1/orders/{order_id} | Cancel order | 204 |

### Features

- Implemented an in-memory order repository.
- Generated unique sequential order IDs.
- Calculated order totals using Decimal.
- Implemented order retrieval.
- Added status filtering.
- Added limit and offset pagination.
- Added X-Total-Count response header.
- Added Location header during order creation.
- Used response_model to control public response fields.
- Returned HTTP 404 for unknown orders.
- Returned HTTP 409 when cancelling an order with a shipment in transit.
- Returned HTTP 204 with an empty response body for successful cancellation.

### Manual Verification

Verified all four order endpoints using FastAPI TestClient.

Also verified HTTP 201, 200, 204, 404, 409 and 422 responses.


## M4 – Settings, Dependency Injection and API Key Security

Implemented centralized application configuration and API key authentication.

### Configuration

Uses pydantic-settings to load:

- API_KEYS
- COURIER_TIMEOUT_SECONDS
- WEBHOOK_SECRET

Configuration is loaded from environment variables or a local .env file.

### Dependency Injection

Implemented reusable FastAPI dependencies:

- get_settings()
- get_repository()
- require_api_key()

### API Security

- All /v1 routes require the X-API-Key header.
- Missing API keys return HTTP 401.
- Invalid API keys return HTTP 401.
- Valid API keys allow access.
- The /health endpoint remains publicly accessible.

### Manual Verification

Verified missing, invalid and valid API keys using FastAPI TestClient.
Also verified that existing order endpoints work with valid authentication.


## M5 – Centralized Error Handling

Implemented a consistent JSON error response format across the API.

### Domain Exceptions

- OrderNotFound – HTTP 404
- InvalidOrderState – HTTP 409

### Exception Handlers

- Custom domain exception handlers.
- Pydantic validation error handler.
- HTTP exception handler.
- Unexpected exception handler.

### Request ID Middleware

- Generates a unique request ID for every request.
- Adds the ID to the X-Request-ID response header.
- Includes the same ID in error responses.

### Standard Error Response

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [
      {
        "field": "body.phone",
        "issue": "String should match pattern"
      }
    ],
    "request_id": "req-7f3a91"
  }
}
```

### Security

- Internal stack traces are logged on the server.
- Internal exception details are never exposed to API consumers.

### Manual Verification

Verified HTTP 401, 404, 409, 422 and 500 error responses.
Verified request IDs in response headers and error bodies.

## M6 - Async Fan-out to Couriers

### Objective

Implemented asynchronous integration with three courier services:
- SwiftKart
- DashLine
- BluePost

### Features

- Added GET /v1/orders/{order_id}/tracking.
- Integrated httpx.AsyncClient for asynchronous HTTP communication.
- Created one shared HTTP client using FastAPI lifespan.
- Used asyncio.gather() to execute courier requests concurrently.
- Used return_exceptions=True to prevent one courier failure from stopping other requests.
- Configured a 2-second timeout for each courier.
- Used asyncio.Semaphore to limit concurrent requests.
- Implemented partial results when one or more courier services fail.
- Added X-Partial-Result response header.

### Timing Evidence

Expected courier response times:

| Courier | Response time |
|---|---:|
| SwiftKart | 0.6 seconds |
| DashLine | 0.7 seconds |
| BluePost | 0.5 seconds |

| Execution method | Expected total time |
|---|---:|
| Sequential requests | Approximately 1.8 seconds |
| Concurrent requests | Approximately 0.7 seconds |

Concurrent execution takes approximately as long as the slowest courier,
rather than the sum of all three response times.

These are theoretical timing estimates based on the workbook's
courier response times, not measured benchmark results.

### Manual Verification

Run:

python src/tests/manual_m6_courier_fanout.py

Verified:
- Order creation.
- Tracking endpoint.
- Successful courier responses.
- Partial results.
- Courier timeout handling.
- X-Partial-Result header.

## Request Tracking and Logging

The API supports request-level tracing through the X-Request-ID header.

- Accepts an incoming X-Request-ID.
- Generates a request ID when one is not provided.
- Includes request IDs in response headers and error responses.
- Logs request method, path, status code and processing time.
- Returns request processing time through X-Process-Time-ms.

## Health and Readiness

- GET /health: Checks whether the API is running.
- GET /ready: Checks whether the API is ready to receive requests.

## Docker

Build the image:

docker build -t order-tracking-api:v1.0.0 .

Run the container:

docker run --rm -p 8000:8000 order-tracking-api:v1.0.0

Check the API:

curl http://localhost:8000/health
curl http://localhost:8000/ready