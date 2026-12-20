import asyncio
from contextlib import asynccontextmanager

import httpx
import requests

from fastapi import APIRouter, Depends, FastAPI, Request, Response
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
from tracking_api.middleware import request_id_middleware
from tracking_api.models import OrderCreate, OrderResponse
from tracking_api.repository import OrderRepository


settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):

    # One shared asynchronous HTTP client.
    app.state.http_client = httpx.AsyncClient()

    # Limit concurrent courier requests.
    app.state.courier_semaphore = asyncio.Semaphore(
        settings.max_concurrent_courier_requests
    )

    yield

    await app.state.http_client.aclose()


app = FastAPI(
    title="Unified Order Tracking API",
    description=(
        "An API that integrates multiple courier services "
        "to provide unified order tracking."
    ),
    version="0.7.0",
    lifespan=lifespan,
)


app.state.repository = OrderRepository()

app.middleware("http")(request_id_middleware)

register_exception_handlers(app)


# Public health endpoint.
@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "version": "0.7.0",
    }


router = APIRouter(
    prefix="/v1",
    dependencies=[Depends(require_api_key)],
)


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
    )

    return JSONResponse(
        status_code=201,
        content=response_data.model_dump(mode="json"),
        headers={
            "Location": f"/v1/orders/{order.order_id}",
        },
    )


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
    }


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
            }
            for order in orders
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.delete("/orders/{order_id}", status_code=204)
def cancel_order(
    order_id: str,
    repository: OrderRepository = Depends(get_repository),
):
    repository.cancel_order(order_id)

    return Response(status_code=204)


# M6: Native asynchronous tracking endpoint.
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
    """
    Synchronous HTTP request.

    This uses requests, which blocks the thread
    until the courier responds.
    """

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
    """
    Calls all three couriers sequentially.

    Each requests.get() blocks until it completes.
    """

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
    """
    Calls all three couriers concurrently
    using native asynchronous HTTP requests.
    """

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
    """
    Demonstrates the blocking trap.

    This is intentionally a synchronous requests call
    inside an async endpoint.
    """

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
    """
    Runs the synchronous requests calls in a worker thread.

    The event loop remains free to handle other requests.
    """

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
    """
    Uses native asynchronous HTTP requests.

    All courier requests run concurrently.
    """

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


app.include_router(router)