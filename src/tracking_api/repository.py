from decimal import Decimal

from tracking_api.exceptions import (
    InvalidOrderState,
    OrderNotFound,
)
from tracking_api.models import (
    OrderCreate,
    OrderRecord,
    WebhookEvent,
)


class OrderRepository:

    def __init__(self):
        self.orders: dict[str, OrderRecord] = {}
        self.next_order_number = 1001

        self.processed_event_ids: set[str] = set()
        self.pending_event_ids: set[str] = set()

    def create_order(
        self,
        order_data: OrderCreate,
    ) -> OrderRecord:

        order_id = f"ORD-{self.next_order_number}"
        awb = f"FS{self.next_order_number:09d}"

        total = sum(
            item.qty * item.unit_price
            for item in order_data.items
        )

        order = OrderRecord(
            order_id=order_id,
            customer_name=order_data.customer_name,
            phone=order_data.phone,
            address=order_data.address,
            items=order_data.items,
            payment_mode=order_data.payment_mode,
            cod_amount=order_data.cod_amount,
            total=Decimal(str(total)),
            status="CREATED",
            shipment_in_transit=False,
            awb=awb,
        )

        self.orders[order_id] = order
        self.next_order_number += 1

        return order

    def get_order(
        self,
        order_id: str,
    ) -> OrderRecord:

        order = self.orders.get(order_id)

        if order is None:
            raise OrderNotFound(order_id)

        return order

    def list_orders(
        self,
        status: str | None = None,
        limit: int = 10,
        offset: int = 0,
    ):

        orders = list(self.orders.values())

        if status:
            orders = [
                order
                for order in orders
                if order.status == status
            ]

        total = len(orders)

        return orders[offset:offset + limit], total

    def cancel_order(
        self,
        order_id: str,
    ) -> OrderRecord:

        order = self.get_order(order_id)

        if order.shipment_in_transit:
            raise InvalidOrderState(
                "Cannot cancel an order after shipment is in transit"
            )

        if order.status in {"DELIVERED", "CANCELLED"}:
            raise InvalidOrderState(
                f"Cannot cancel an order with status {order.status}"
            )

        order.status = "CANCELLED"

        return order

    def get_order_by_awb(
        self,
        awb: str,
    ) -> OrderRecord | None:

        for order in self.orders.values():

            if order.awb == awb:
                return order

        return None

    def has_processed_event(
        self,
        event_id: str,
    ) -> bool:

        return event_id in self.processed_event_ids

    def reserve_event_id(
        self,
        event_id: str,
    ) -> bool:
        """
        Reserve an event ID before background processing.

        Returns False if the event has already been processed
        or is currently pending.
        """

        if (
            event_id in self.processed_event_ids
            or event_id in self.pending_event_ids
        ):
            return False

        self.pending_event_ids.add(event_id)

        return True

    def mark_event_processed(
        self,
        event_id: str,
    ) -> None:

        self.pending_event_ids.discard(event_id)
        self.processed_event_ids.add(event_id)

    def release_event_id(
        self,
        event_id: str,
    ) -> None:

        self.pending_event_ids.discard(event_id)

    def apply_webhook_event(
        self,
        event: WebhookEvent,
    ) -> bool:

        if self.has_processed_event(event.event_id):
            return False

        order = self.get_order_by_awb(event.awb)

        if order is None:
            self.release_event_id(event.event_id)
            return False

        order.status = event.status
        order.last_update = event.occurred_at

        if event.status in {
            "PICKED_UP",
            "IN_TRANSIT",
            "OUT_FOR_DELIVERY",
            "DELIVERED",
        }:
            order.shipment_in_transit = True

        elif event.status == "CANCELLED":
            order.shipment_in_transit = False

        self.mark_event_processed(event.event_id)

        return True

    def reserve_event_id(self, event_id: str) -> bool:
        if (
            event_id in self.processed_event_ids
            or event_id in self.pending_event_ids
        ):
            return False

        self.pending_event_ids.add(event_id)
        return True
