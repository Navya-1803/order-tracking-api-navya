
class OrderNotFound(Exception):
    """Raised when an order does not exist."""

    def __init__(self, order_id: str):
        self.order_id = order_id
        super().__init__(f"Order {order_id} not found")


class InvalidOrderState(Exception):
    """Raised when an operation is not allowed for an order."""

    def __init__(self, message: str):
        super().__init__(message)
