
import asyncio
from contextlib import asynccontextmanager

from tracking_api.logging_config import configure_logging
from tracking_api.middleware import RequestContextMiddleware

import httpx
import requests

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Request,
    Response,
)
from fastapi.responses import JSONResponse

from tracking_api.config import get_settings
from tracking_api.courier_service import (
    get_tracking_from_all_couriers,
)
from tracking_api.deps import (
    get_repository,
    require_api_key,
)
from tracking_api.error_handlers import (
    register_exception_handlers,
)
from tracking_api.middleware import RequestContextMiddleware
from tracking_api.models import (
    OrderCreate,
    OrderResponse,
    WebhookEvent,
)
from tracking_api.repository import OrderRepository
from tracking_api.webhook_service import (
    process_courier_webhook,
    verify_webhook_signature,
)


# --------------------------------------------------
# Application settings
# --------------------------------------------------

settings = get_settings()


# --------------------------------------------------
# Application lifespan
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http_client = httpx.AsyncClient()

    app.state.courier_semaphore = asyncio.Semaphore(
        settings.max_concurrent_courier_requests
    )

    yield

    await app.state.http_client.aclose()


# --------------------------------------------------
# FastAPI application
# --------------------------------------------------

app = FastAPI(
    title="Unified Order Tracking API",
    description=(
        "An API that integrates multiple courier services "
        "to provide unified order tracking."
    ),
    version="0.8.0",
    lifespan=lifespan,
)

app.state.repository = OrderRepository()

app.add_middleware(RequestContextMiddleware)

register_exception_handlers(app)

configure_logging()

app.add_middleware(RequestContextMiddleware)


# --------------------------------------------------
# Public health endpoint
# --------------------------------------------------

@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "version": "0.8.0",
    }

@app.get("/ready", tags=["Health"])
async def readiness_check():
    return {
        "status": "ready",
        "service": "Unified Order Tracking API",
    }


# --------------------------------------------------
# Protected order API
# --------------------------------------------------

router = APIRouter(
    prefix="/v1",
    dependencies=[Depends(require_api_key)],
)


# --------------------------------------------------
# Create order
# --------------------------------------------------

@router.post("/orders", status_code=201)
def create_order(
    order_data: OrderCreate,
    repository: OrderRepository = Depends(get_repository),
):
    order = repository.create_order(order_data)

    response_data = OrderResponse(
        order_id=order.order_id,
        status=order.status,
        total=order.total,
        awb=order.awb,
    )

    return JSONResponse(
        status_code=201,
        content=response_data.model_dump(mode="json"),
        headers={
            "Location": f"/v1/orders/{order.order_id}",
        },
    )


# --------------------------------------------------
# Get individual order
# --------------------------------------------------

@router.get("/orders/{order_id}")
def get_order(
    order_id: str,
    repository: OrderRepository = Depends(get_repository),
):
    order = repository.get_order(order_id)

    return {
        "order_id": order.order_id,
        "status": order.status,
        "total": str(order.total),
        "awb": order.awb,
        "last_update": (
            order.last_update.isoformat()
            if order.last_update
            else None
        ),
    }


# --------------------------------------------------
# List orders
# --------------------------------------------------

@router.get("/orders")
def list_orders(
    response: Response,
    status: str | None = None,
    limit: int = 10,
    offset: int = 0,
    repository: OrderRepository = Depends(get_repository),
):
    orders, total = repository.list_orders(
        status=status,
        limit=limit,
        offset=offset,
    )

    response.headers["X-Total-Count"] = str(total)

    return {
        "orders": [
            {
                "order_id": order.order_id,
                "status": order.status,
                "total": str(order.total),
                "awb": order.awb,
            }
            for order in orders
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


# --------------------------------------------------
# Cancel order
# --------------------------------------------------

@router.delete("/orders/{order_id}", status_code=204)
def cancel_order(
    order_id: str,
    repository: OrderRepository = Depends(get_repository),
):
    repository.cancel_order(order_id)

    return Response(status_code=204)


# --------------------------------------------------
# M6: Native asynchronous tracking
# --------------------------------------------------

@router.get("/orders/{order_id}/tracking")
async def track_order(
    order_id: str,
    request: Request,
    repository: OrderRepository = Depends(get_repository),
):
    repository.get_order(order_id)

    tracking_data = await get_tracking_from_all_couriers(
        order_id=order_id,
        http_client=request.app.state.http_client,
        courier_urls=settings.courier_urls,
        semaphore=request.app.state.courier_semaphore,
        timeout_seconds=settings.courier_timeout_seconds,
    )

    return JSONResponse(
        status_code=200,
        content=tracking_data,
        headers={
            "X-Partial-Result": str(
                tracking_data["partial"]
            ).lower(),
        },
    )


# --------------------------------------------------
# M7: Blocking trap demonstration
# --------------------------------------------------

def synchronous_courier_call(
    courier_name: str,
    courier_url: str,
    order_id: str,
):
    response = requests.get(
        courier_url,
        params={"order_id": order_id},
        timeout=settings.courier_timeout_seconds,
    )

    response.raise_for_status()

    data = response.json()

    return {
        "courier": courier_name,
        "status": data["status"],
        "last_update": data["last_update"],
    }


def synchronous_tracking_all(order_id: str):
    results = []

    for courier_name, courier_url in settings.courier_urls.items():
        result = synchronous_courier_call(
            courier_name,
            courier_url,
            order_id,
        )

        results.append(result)

    return results


async def asynchronous_tracking_all(
    order_id: str,
    http_client: httpx.AsyncClient,
):
    async def fetch(courier_name, courier_url):
        response = await http_client.get(
            courier_url,
            params={"order_id": order_id},
            timeout=settings.courier_timeout_seconds,
        )

        response.raise_for_status()

        data = response.json()

        return {
            "courier": courier_name,
            "status": data["status"],
            "last_update": data["last_update"],
        }

    tasks = [
        fetch(courier_name, courier_url)
        for courier_name, courier_url in settings.courier_urls.items()
    ]

    return await asyncio.gather(*tasks)


@router.get("/orders/{order_id}/tracking/benchmark/sync")
async def benchmark_sync(
    order_id: str,
    repository: OrderRepository = Depends(get_repository),
):
    repository.get_order(order_id)

    results = synchronous_tracking_all(order_id)

    return {
        "mode": "sync",
        "description": "Synchronous requests inside async def",
        "order_id": order_id,
        "results": results,
    }


@router.get("/orders/{order_id}/tracking/benchmark/thread")
async def benchmark_thread(
    order_id: str,
    repository: OrderRepository = Depends(get_repository),
):
    repository.get_order(order_id)

    results = await asyncio.to_thread(
        synchronous_tracking_all,
        order_id,
    )

    return {
        "mode": "thread",
        "description": "Synchronous requests using asyncio.to_thread",
        "order_id": order_id,
        "results": results,
    }


@router.get("/orders/{order_id}/tracking/benchmark/async")
async def benchmark_async(
    order_id: str,
    request: Request,
    repository: OrderRepository = Depends(get_repository),
):
    repository.get_order(order_id)

    results = await asynchronous_tracking_all(
        order_id,
        request.app.state.http_client,
    )

    return {
        "mode": "async",
        "description": "Native httpx.AsyncClient",
        "order_id": order_id,
        "results": results,
    }


# --------------------------------------------------
# M8: Signed courier webhook
# --------------------------------------------------

@app.post(
    "/v1/webhooks/courier",
    status_code=202,
)
async def receive_courier_webhook(
    event: WebhookEvent,
    background_tasks: BackgroundTasks,
    request: Request,
    x_signature: str | None = Header(
        default=None,
        alias="X-Signature",
    ),
):
    """
    Receive and process a signed courier webhook.

    1. Read the original request body.
    2. Verify its HMAC-SHA256 signature.
    3. Check whether the event is a duplicate.
    4. Reserve the event ID.
    5. Schedule background processing.
    6. Return HTTP 202 Accepted.
    """

    # Step 1: Read the exact raw request body.
    raw_body = await request.body()

    # Step 2: Verify the signature.
    valid_signature = verify_webhook_signature(
        raw_body=raw_body,
        signature=x_signature,
        webhook_secret=settings.webhook_secret,
    )

    if not valid_signature:
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing webhook signature",
        )

    repository = request.app.state.repository

    # Step 3: Check whether this event was already processed.
    if event.event_id in repository.processed_event_ids:
        return JSONResponse(
            status_code=202,
            content={
                "accepted": True,
                "duplicate": True,
            },
        )

    # Step 4: Reserve the event ID.
    # This prevents the same event from being scheduled twice.
    reserved = repository.reserve_event_id(event.event_id)

    if not reserved:
        return JSONResponse(
            status_code=202,
            content={
                "accepted": True,
                "duplicate": True,
            },
        )

    # Step 5: Schedule background processing.
    background_tasks.add_task(
        process_courier_webhook,
        event,
        repository,
    )

    # Step 6: Return HTTP 202 and attach background tasks.
    # Attaching background_tasks is essential when returning
    # a manually constructed JSONResponse.
    return JSONResponse(
        status_code=202,
        content={
            "accepted": True,
        },
        background=background_tasks,
    )


# --------------------------------------------------
# Register protected API routes
# --------------------------------------------------

app.include_router(router)
