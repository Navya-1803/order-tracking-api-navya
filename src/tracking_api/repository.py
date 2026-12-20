
from decimal import Decimal

from tracking_api.models import (
    OrderCreate,
    OrderRecord,
)

from tracking_api.exceptions import (
    OrderNotFound,
    InvalidOrderState,
)


class OrderRepository:
    """In-memory repository for storing orders."""

    def __init__(self):
        self.orders: dict[str, OrderRecord] = {}
        self.next_order_number = 1001

    def create_order(
        self,
        order_data: OrderCreate,
    ) -> OrderRecord:
        """Create and store a new order."""

        order_id = f"ORD-{self.next_order_number}"
        self.next_order_number += 1

        total = sum(
            (
                item.qty * item.unit_price
                for item in order_data.items
            ),
            Decimal("0.00"),
        )

        order = OrderRecord(
            order_id=order_id,
            customer_name=order_data.customer_name,
            phone=order_data.phone,
            address=order_data.address,
            items=order_data.items,
            payment_mode=order_data.payment_mode,
            cod_amount=order_data.cod_amount,
            total=total,
            status="CREATED",
            shipment_in_transit=False,
        )

        self.orders[order_id] = order

        return order

    def get_order(self, order_id: str) -> OrderRecord:
        """Retrieve an order or raise OrderNotFound."""

        order = self.orders.get(order_id)

        if order is None:
            raise OrderNotFound(order_id)

        return order

    def list_orders(
        self,
        status: str | None = None,
        limit: int = 10,
        offset: int = 0,
    ) -> tuple[list[OrderRecord], int]:
        """Return filtered and paginated orders."""

        all_orders = list(self.orders.values())

        if status is not None:
            all_orders = [
                order
                for order in all_orders
                if order.status == status
            ]

        total_count = len(all_orders)

        paginated_orders = all_orders[
            offset:offset + limit
        ]

        return paginated_orders, total_count

    def cancel_order(self, order_id: str) -> None:
        """Cancel an order or raise a domain exception."""

        order = self.get_order(order_id)

        if order.shipment_in_transit:
            raise InvalidOrderState(
                "Cannot cancel an order with a shipment in transit"
            )

        order.status = "CANCELLED"
