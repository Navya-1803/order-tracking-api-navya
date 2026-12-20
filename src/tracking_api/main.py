
from fastapi import (
    FastAPI,
    HTTPException,
    Query,
    Response,
    status,
)
from fastapi.responses import JSONResponse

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

# Temporary in-memory repository.
repository = OrderRepository()


@app.get("/health")
def health_check():
    """Check whether the API service is running."""

    return {
        "status": "ok",
        "version": "0.1.0",
    }


@app.post(
    "/v1/orders",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_order(order_data: OrderCreate):

    order = repository.create_order(order_data)

    location = f"/v1/orders/{order.order_id}"

    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content=OrderResponse(
            order_id=order.order_id,
            status=order.status,
            total=order.total,
        ).model_dump(mode="json"),
        headers={"Location": location},
    )


@app.get(
    "/v1/orders/{order_id}",
    response_model=OrderResponse,
)
def get_order(order_id: str):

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


@app.get(
    "/v1/orders",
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


@app.delete(
    "/v1/orders/{order_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def cancel_order(order_id: str):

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
