
from fastapi.testclient import TestClient

from tracking_api.main import app, repository


client = TestClient(app)


def reset_repository():
    repository.orders.clear()
    repository.next_order_number = 1001


def valid_order():
    return {
        "customer_name": "Asha",
        "phone": "9876543210",
        "address": {
            "line1": "12 Anna Salai",
            "city": "Chennai",
            "pincode": "600002",
        },
        "items": [
            {
                "sku": "SKU-1",
                "qty": 2,
                "unit_price": "249.50",
            }
        ],
        "payment_mode": "COD",
        "cod_amount": "499.00",
    }


def check(name, condition):
    if condition:
        print(f"PASS: {name}")
    else:
        print(f"FAIL: {name}")


def test_create_order():

    reset_repository()

    response = client.post(
        "/v1/orders",
        json=valid_order(),
    )

    check(
        "Create order returns HTTP 201",
        response.status_code == 201,
    )

    data = response.json()

    check(
        "Order ID generated correctly",
        data["order_id"] == "ORD-1001",
    )

    check(
        "Order status is CREATED",
        data["status"] == "CREATED",
    )

    check(
        "Order total is correct",
        data["total"] == "499.00",
    )

    check(
        "Location header returned",
        response.headers.get("location")
        == "/v1/orders/ORD-1001",
    )

    check(
        "Internal customer data is not exposed",
        "customer_name" not in data
        and "phone" not in data,
    )


def test_get_order():

    reset_repository()

    client.post(
        "/v1/orders",
        json=valid_order(),
    )

    response = client.get(
        "/v1/orders/ORD-1001",
    )

    check(
        "Get existing order returns HTTP 200",
        response.status_code == 200,
    )

    check(
        "Get order returns correct ID",
        response.json()["order_id"] == "ORD-1001",
    )


def test_order_not_found():

    reset_repository()

    response = client.get(
        "/v1/orders/ORD-9999",
    )

    check(
        "Unknown order returns HTTP 404",
        response.status_code == 404,
    )


def test_list_orders():

    reset_repository()

    client.post(
        "/v1/orders",
        json=valid_order(),
    )

    second_order = valid_order()
    second_order["customer_name"] = "Rahul"

    client.post(
        "/v1/orders",
        json=second_order,
    )

    response = client.get(
        "/v1/orders?status=CREATED&limit=10&offset=0",
    )

    check(
        "List orders returns HTTP 200",
        response.status_code == 200,
    )

    check(
        "List returns two orders",
        len(response.json()) == 2,
    )

    check(
        "X-Total-Count header is correct",
        response.headers.get("X-Total-Count") == "2",
    )


def test_cancel_order():

    reset_repository()

    client.post(
        "/v1/orders",
        json=valid_order(),
    )

    response = client.delete(
        "/v1/orders/ORD-1001",
    )

    check(
        "Cancel order returns HTTP 204",
        response.status_code == 204,
    )

    check(
        "Delete response has no body",
        response.content == b"",
    )

    order = repository.get_order("ORD-1001")

    check(
        "Order status changed to CANCELLED",
        order.status == "CANCELLED",
    )


def test_cancel_order_not_found():

    reset_repository()

    response = client.delete(
        "/v1/orders/ORD-9999",
    )

    check(
        "Cancel unknown order returns HTTP 404",
        response.status_code == 404,
    )


def test_cancel_shipped_order():

    reset_repository()

    client.post(
        "/v1/orders",
        json=valid_order(),
    )

    # Simulate an order whose shipment is in transit.
    order = repository.get_order("ORD-1001")
    order.shipment_in_transit = True

    response = client.delete(
        "/v1/orders/ORD-1001",
    )

    check(
        "Cancel shipped order returns HTTP 409",
        response.status_code == 409,
    )


def test_invalid_order():

    reset_repository()

    data = valid_order()
    data["phone"] = "12345"

    response = client.post(
        "/v1/orders",
        json=data,
    )

    check(
        "Invalid order returns HTTP 422",
        response.status_code == 422,
    )


if __name__ == "__main__":

    print("\nM3 - ORDER ENDPOINT VERIFICATION\n")

    test_create_order()
    test_get_order()
    test_order_not_found()
    test_list_orders()
    test_cancel_order()
    test_cancel_order_not_found()
    test_cancel_shipped_order()
    test_invalid_order()

    print("\nM3 verification completed!")
