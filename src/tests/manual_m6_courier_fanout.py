import asyncio

import httpx
from fastapi.testclient import TestClient

from tracking_api.main import app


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


def mock_courier_response(request):

    courier = request.url.path.split("/")[-2]

    if courier == "bluepost":
        raise httpx.ReadTimeout(
            "BluePost timed out",
            request=request,
        )

    responses = {
        "swiftkart": {
            "status": "IN_TRANSIT",
            "last_update": "2026-11-22T09:30:00Z",
        },
        "dashline": {
            "status": "OUT_FOR_DELIVERY",
            "last_update": "2026-11-22T11:05:00Z",
        },
    }

    return httpx.Response(
        status_code=200,
        json=responses[courier],
    )


def test_tracking_endpoint():

    app.state.repository.orders.clear()
    app.state.repository.next_order_number = 1001

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as client:

        # Create an order first.
        order_response = client.post(
            "/v1/orders",
            json=valid_order(),
            headers=HEADERS,
        )

        check(
            "Order creation returns HTTP 201",
            order_response.status_code == 201,
        )

        order_id = order_response.json()["order_id"]

        # Replace the real HTTP client with a mock client.
        app.state.http_client._transport = httpx.MockTransport(
    mock_courier_response
)

        response = client.get(
            f"/v1/orders/{order_id}/tracking",
            headers=HEADERS,
        )

        data = response.json()

        check(
            "Tracking endpoint returns HTTP 200",
            response.status_code == 200,
        )

        check(
            "Two successful courier results are returned",
            len(data["results"]) == 2,
        )

        check(
            "SwiftKart tracking result is returned",
            any(
                item["courier"] == "swiftkart"
                for item in data["results"]
            ),
        )

        check(
            "DashLine tracking result is returned",
            any(
                item["courier"] == "dashline"
                for item in data["results"]
            ),
        )

        check(
            "BluePost failure is included",
            any(
                item["courier"] == "bluepost"
                for item in data["errors"]
            ),
        )

        check(
            "Partial result is true",
            data["partial"] is True,
        )

        check(
            "X-Partial-Result header is true",
            response.headers.get("X-Partial-Result") == "true",
        )


if __name__ == "__main__":

    print("\nM6 - ASYNC COURIER FAN-OUT VERIFICATION\n")

    test_tracking_endpoint()

    print("\nM6 verification completed!")