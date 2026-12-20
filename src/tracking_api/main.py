import asyncio
from contextlib import asynccontextmanager

import httpx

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

    app.state.http_client = httpx.AsyncClient()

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
    version="0.6.0",
    lifespan=lifespan,
)

app.state.repository = OrderRepository()

app.middleware("http")(request_id_middleware)

register_exception_handlers(app)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "version": "0.6.0",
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


@router.get("/orders/{order_id}/tracking")
async def track_order(
    order_id: str,
    request: Request,
    repository: OrderRepository = Depends(get_repository),
):
    # Raise OrderNotFound if this order does not exist.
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


app.include_router(router)