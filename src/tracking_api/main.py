from decimal import Decimal
from fastapi.responses import JSONResponse

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Response,
    status,
)

from tracking_api.config import get_settings
from tracking_api.deps import (
    get_repository,
    require_api_key,
)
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

# Create one shared repository for the application.
app.state.repository = OrderRepository()

# Every endpoint registered on this router requires an API key.
router = APIRouter(
    prefix="/v1",
    dependencies=[Depends(require_api_key)],
)


@app.get("/health")
def health_check():
    """Check whether the API service is running."""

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

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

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

    order = repository.get_order(order_id)

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    if order.shipment_in_transit:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot cancel an order with a shipment in transit",
        )

    repository.cancel_order(order_id)

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


# Register all protected order endpoints.
app.include_router(router)


# Small helper for returning the create-order Location header.
from decimal import Decimal
from fastapi.responses import JSONResponse


def ResponseWithLocation(
    order_id: str,
    status_value: str,
    total: Decimal,
):
    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content=OrderResponse(
            order_id=order_id,
            status=status_value,
            total=total,
        ).model_dump(mode="json"),
        headers={
            "Location": f"/v1/orders/{order_id}",
        },
    )
