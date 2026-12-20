
from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    Query,
    Response,
    status,
)
from fastapi.responses import JSONResponse

from tracking_api.config import get_settings
from tracking_api.deps import (
    get_repository,
    require_api_key,
)
from tracking_api.error_handlers import (
    register_exception_handlers,
)
from tracking_api.middleware import request_id_middleware
from tracking_api.models import (
    OrderCreate,
    OrderResponse,
)
from tracking_api.repository import OrderRepository


app = FastAPI(
    title="Unified Order Tracking API",
    description=(
        "A central API for managing e-commerce orders "
        "and tracking shipments across multiple courier partners."
    ),
    version="0.1.0",
)


# Application-wide repository.
app.state.repository = OrderRepository()


# Register request ID middleware.
app.middleware("http")(request_id_middleware)


# Register centralized exception handlers.
register_exception_handlers(app)


# Protect all versioned endpoints with API key authentication.
router = APIRouter(
    prefix="/v1",
    dependencies=[Depends(require_api_key)],
)


@app.get("/health")
def health_check():

    settings = get_settings()

    return {
        "status": "ok",
        "version": "0.1.0",
        "courier_timeout_seconds": settings.courier_timeout_seconds,
    }


@router.post(
    "/orders",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_order(
    order_data: OrderCreate,
    repository: OrderRepository = Depends(get_repository),
):

    order = repository.create_order(order_data)

    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content=OrderResponse(
            order_id=order.order_id,
            status=order.status,
            total=order.total,
        ).model_dump(mode="json"),
        headers={
            "Location": f"/v1/orders/{order.order_id}",
        },
    )


@router.get(
    "/orders/{order_id}",
    response_model=OrderResponse,
)
def get_order(
    order_id: str,
    repository: OrderRepository = Depends(get_repository),
):

    order = repository.get_order(order_id)

    return OrderResponse(
        order_id=order.order_id,
        status=order.status,
        total=order.total,
    )


@router.get(
    "/orders",
    response_model=list[OrderResponse],
)
def list_orders(
    response: Response,
    status_filter: str | None = Query(
        default=None,
        alias="status",
    ),
    limit: int = Query(
        default=10,
        ge=1,
        le=100,
    ),
    offset: int = Query(
        default=0,
        ge=0,
    ),
    repository: OrderRepository = Depends(get_repository),
):

    orders, total_count = repository.list_orders(
        status=status_filter,
        limit=limit,
        offset=offset,
    )

    response.headers["X-Total-Count"] = str(total_count)

    return [
        OrderResponse(
            order_id=order.order_id,
            status=order.status,
            total=order.total,
        )
        for order in orders
    ]


@router.delete(
    "/orders/{order_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def cancel_order(
    order_id: str,
    repository: OrderRepository = Depends(get_repository),
):

    repository.cancel_order(order_id)

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


app.include_router(router)
