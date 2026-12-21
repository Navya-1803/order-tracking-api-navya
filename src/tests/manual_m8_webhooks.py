import sys
from pathlib import Path

PROJECT_SRC = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(PROJECT_SRC))

import hashlib
import hmac
import json

from fastapi.testclient import TestClient

from tracking_api.config import get_settings
from tracking_api.main import app


settings = get_settings()

WEBHOOK_SECRET = settings.webhook_secret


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


def create_signature(payload: bytes) -> str:

    digest = hmac.new(
        WEBHOOK_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()

    return f"sha256={digest}"


def create_webhook_payload(
    event_id="evt-501",
    awb="FS000001001",
    status="DELIVERED",
):
    return {
        "event_id": event_id,
        "awb": awb,
        "status": status,
        "occurred_at": "2026-11-23T14:20:00Z",
    }


def send_webhook(
    client,
    payload,
    signature=None,
):
    raw_body = json.dumps(
        payload,
        separators=(",", ":"),
    ).encode("utf-8")

    headers = {
        "Content-Type": "application/json",
    }

    if signature is not None:
        headers["X-Signature"] = signature

    response = client.post(
        "/v1/webhooks/courier",
        content=raw_body,
        headers=headers,
    )

    print("\n========== WEBHOOK DEBUG ==========")
    print("Status:", response.status_code)
    print("Response:", response.text)
    print("===================================\n")

    return response


def reset_repository():
    repository = app.state.repository

    repository.orders.clear()
    repository.next_order_number = 1001

    repository.processed_event_ids.clear()
    repository.pending_event_ids.clear()


def test_webhook_functionality():

    reset_repository()

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as client:

        # --------------------------------------------------
        # Create an order
        # --------------------------------------------------

        order_response = client.post(
            "/v1/orders",
            json=valid_order(),
            headers={
                "X-API-Key": "key-123",
            },
        )

        check(
            "Order creation returns HTTP 201",
            order_response.status_code == 201,
        )

        order_data = order_response.json()

        order_id = order_data["order_id"]
        awb = order_data["awb"]

        check(
            "Order contains AWB",
            bool(awb),
        )

        # --------------------------------------------------
        # Valid webhook
        # --------------------------------------------------

        payload = create_webhook_payload(
            event_id="evt-501",
            awb=awb,
            status="DELIVERED",
        )

        raw_body = json.dumps(
            payload,
            separators=(",", ":"),
        ).encode("utf-8")

        signature = create_signature(raw_body)

        response = send_webhook(
            client,
            payload,
            signature,
        )

        check(
            "Valid webhook returns HTTP 202",
            response.status_code == 202,
        )

        check(
            "Valid webhook is accepted",
            response.json() == {
                "accepted": True,
            },
        )

        # TestClient executes background tasks before
        # returning the response.
        updated_order = app.state.repository.get_order(
            order_id
        )

        check(
            "Background task updates order status",
            updated_order.status == "DELIVERED",
        )

        check(
            "Background task records event ID",
            "evt-501"
            in app.state.repository.processed_event_ids,
        )

        # --------------------------------------------------
        # Duplicate webhook
        # --------------------------------------------------

        duplicate_response = send_webhook(
            client,
            payload,
            signature,
        )

        check(
            "Duplicate webhook returns HTTP 202",
            duplicate_response.status_code == 202,
        )

        check(
            "Duplicate webhook is identified",
            duplicate_response.json() == {
                "accepted": True,
                "duplicate": True,
            },
        )

        # --------------------------------------------------
        # Invalid signature
        # --------------------------------------------------

        invalid_payload = create_webhook_payload(
            event_id="evt-502",
            awb=awb,
            status="IN_TRANSIT",
        )

        invalid_signature_response = send_webhook(
            client,
            invalid_payload,
            "sha256=invalid-signature",
        )

        check(
            "Invalid signature returns HTTP 401",
            invalid_signature_response.status_code == 401,
        )

        check(
            "Invalid signature uses common error format",
            (
                invalid_signature_response.json()["error"]["code"]
                == "UNAUTHORIZED"
            ),
        )

        # --------------------------------------------------
        # Missing signature
        # --------------------------------------------------

        missing_signature_response = send_webhook(
            client,
            invalid_payload,
        )

        check(
            "Missing signature returns HTTP 401",
            missing_signature_response.status_code == 401,
        )

        # --------------------------------------------------
        # Invalid webhook status
        # --------------------------------------------------

        invalid_status_payload = create_webhook_payload(
            event_id="evt-503",
            awb=awb,
            status="UNKNOWN_STATUS",
        )

        invalid_status_response = send_webhook(
            client,
            invalid_status_payload,
            "sha256=some-signature",
        )

        check(
            "Unknown status returns HTTP 422",
            invalid_status_response.status_code == 422,
        )

        check(
            "Invalid payload uses common error format",
            (
                invalid_status_response.json()["error"]["code"]
                == "VALIDATION_ERROR"
            ),
        )

        # --------------------------------------------------
        # Verify the order remains updated
        # --------------------------------------------------

        final_order = app.state.repository.get_order(
            order_id
        )

        check(
            "Invalid webhook did not change order status",
            final_order.status == "DELIVERED",
        )


if __name__ == "__main__":

    print("\nM8 - SIGNED WEBHOOK VERIFICATION\n")

    test_webhook_functionality()

    print("\nM8 verification completed!")