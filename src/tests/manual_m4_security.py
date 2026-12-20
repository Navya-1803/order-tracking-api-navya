
from fastapi.testclient import TestClient

from tracking_api.main import app

repository = app.state.repository


client = TestClient(app)

VALID_API_KEY = "key-123"

HEADERS = {
    "X-API-Key": VALID_API_KEY,
}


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


def test_missing_api_key():

    response = client.get("/v1/orders")

    check(
        "Missing API key returns HTTP 401",
        response.status_code == 401,
    )


def test_invalid_api_key():

    response = client.get(
        "/v1/orders",
        headers={"X-API-Key": "wrong"},
    )

    check(
        "Invalid API key returns HTTP 401",
        response.status_code == 401,
    )


def test_valid_api_key():

    reset_repository()

    response = client.get(
        "/v1/orders",
        headers=HEADERS,
    )

    check(
        "Valid API key returns HTTP 200",
        response.status_code == 200,
    )


def test_create_order_with_api_key():

    reset_repository()

    response = client.post(
        "/v1/orders",
        json=valid_order(),
        headers=HEADERS,
    )

    check(
        "Create order with API key returns HTTP 201",
        response.status_code == 201,
    )

    check(
        "Location header is returned",
        response.headers.get("Location")
        == "/v1/orders/ORD-1001",
    )


def test_get_order_with_api_key():

    reset_repository()

    client.post(
        "/v1/orders",
        json=valid_order(),
        headers=HEADERS,
    )

    response = client.get(
        "/v1/orders/ORD-1001",
        headers=HEADERS,
    )

    check(
        "Get order with API key returns HTTP 200",
        response.status_code == 200,
    )


def test_list_orders_with_api_key():

    reset_repository()

    client.post(
        "/v1/orders",
        json=valid_order(),
        headers=HEADERS,
    )

    response = client.get(
        "/v1/orders?status=CREATED&limit=10&offset=0",
        headers=HEADERS,
    )

    check(
        "List orders with API key returns HTTP 200",
        response.status_code == 200,
    )

    check(
        "List response includes X-Total-Count",
        response.headers.get("X-Total-Count") == "1",
    )


def test_cancel_order_with_api_key():

    reset_repository()

    client.post(
        "/v1/orders",
        json=valid_order(),
        headers=HEADERS,
    )

    response = client.delete(
        "/v1/orders/ORD-1001",
        headers=HEADERS,
    )

    check(
        "Cancel order with API key returns HTTP 204",
        response.status_code == 204,
    )


def test_health_does_not_require_api_key():

    response = client.get("/health")

    check(
        "Health endpoint remains public",
        response.status_code == 200,
    )


if __name__ == "__main__":

    print("\nM4 - SETTINGS AND API SECURITY VERIFICATION\n")

    test_missing_api_key()
    test_invalid_api_key()
    test_valid_api_key()

    test_create_order_with_api_key()
    test_get_order_with_api_key()
    test_list_orders_with_api_key()
    test_cancel_order_with_api_key()

    test_health_does_not_require_api_key()

    print("\nM4 verification completed!")
