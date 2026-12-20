
from fastapi import HTTPException
from fastapi.testclient import TestClient

from tracking_api.main import app
from tracking_api.exceptions import (
    OrderNotFound,
    InvalidOrderState,
)


client = TestClient(
    app,
    raise_server_exceptions=False,
)

HEADERS = {
    "X-API-Key": "key-123",
}


def check(name, condition):
    if condition:
        print(f"PASS: {name}")
    else:
        print(f"FAIL: {name}")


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


def check_error_format(response, expected_code):
    data = response.json()

    return (
        "error" in data
        and data["error"]["code"] == expected_code
        and "message" in data["error"]
        and "request_id" in data["error"]
        and response.headers.get("X-Request-ID")
        == data["error"]["request_id"]
    )


def reset_repository():
    app.state.repository.orders.clear()
    app.state.repository.next_order_number = 1001


def test_validation_error():

    data = valid_order()
    data["phone"] = "12345"

    response = client.post(
        "/v1/orders",
        json=data,
        headers=HEADERS,
    )

    check(
        "Validation error returns HTTP 422",
        response.status_code == 422,
    )

    check(
        "Validation error uses common format",
        check_error_format(response, "VALIDATION_ERROR"),
    )

    check(
        "Validation error includes details",
        len(response.json()["error"]["details"]) > 0,
    )


def test_order_not_found():

    response = client.get(
        "/v1/orders/ORD-9999",
        headers=HEADERS,
    )

    check(
        "Missing order returns HTTP 404",
        response.status_code == 404,
    )

    check(
        "Missing order uses ORDER_NOT_FOUND",
        check_error_format(response, "ORDER_NOT_FOUND"),
    )


def test_invalid_order_state():

    reset_repository()

    created = client.post(
        "/v1/orders",
        json=valid_order(),
        headers=HEADERS,
    )

    order_id = created.json()["order_id"]

    order = app.state.repository.get_order(order_id)
    order.shipment_in_transit = True

    response = client.delete(
        f"/v1/orders/{order_id}",
        headers=HEADERS,
    )

    check(
        "Invalid order state returns HTTP 409",
        response.status_code == 409,
    )

    check(
        "Invalid order state uses common format",
        check_error_format(response, "INVALID_ORDER_STATE"),
    )


def test_missing_api_key():

    response = client.get("/v1/orders")

    check(
        "Missing API key returns HTTP 401",
        response.status_code == 401,
    )

    check(
        "Authentication error uses common format",
        check_error_format(response, "UNAUTHORIZED"),
    )


def test_request_id_header():

    response = client.get("/health")

    check(
        "Successful response includes request ID",
        bool(response.headers.get("X-Request-ID")),
    )


def test_unexpected_exception():

    @app.get("/manual-m5-error")
    def generate_unexpected_error():
        raise RuntimeError("Internal secret implementation detail")

    response = client.get("/manual-m5-error")

    data = response.json()

    check(
        "Unexpected error returns HTTP 500",
        response.status_code == 500,
    )

    check(
        "Unexpected error uses INTERNAL code",
        check_error_format(response, "INTERNAL"),
    )

    check(
        "Internal exception details are not exposed",
        "Internal secret implementation detail"
        not in response.text,
    )


if __name__ == "__main__":

    print("\nM5 - CENTRALIZED ERROR VERIFICATION\n")

    test_validation_error()
    test_order_not_found()
    test_invalid_order_state()
    test_missing_api_key()
    test_request_id_header()
    test_unexpected_exception()

    print("\nM5 verification completed!")
