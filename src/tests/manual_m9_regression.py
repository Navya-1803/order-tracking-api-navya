
import hashlib
import hmac
import json
import unittest

from fastapi.testclient import TestClient
import httpx

from tracking_api.config import get_settings
from tracking_api.deps import get_repository, require_api_key
from tracking_api.main import app
from tracking_api.repository import OrderRepository


# --------------------------------------------------
# Configuration
# --------------------------------------------------

settings = get_settings()

API_KEY = "key-123"
WEBHOOK_SECRET = settings.webhook_secret

BASE_URL = "/v1"


# --------------------------------------------------
# Test data
# --------------------------------------------------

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


def create_signature(raw_body):
    digest = hmac.new(
        WEBHOOK_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    return f"sha256={digest}"


# --------------------------------------------------
# Main regression test class
# --------------------------------------------------

class TestOrderTrackingAPI(unittest.TestCase):

    def setUp(self):
        """
        Create a fresh repository for every test.

        Override repository and API-key dependencies so
        tests do not depend on shared application data.
        """

        self.repository = OrderRepository()

        app.state.repository = self.repository

        app.dependency_overrides[get_repository] = (
            lambda: self.repository
        )

        app.dependency_overrides[require_api_key] = (
            lambda: API_KEY
        )

        self.client_context = TestClient(
            app,
            raise_server_exceptions=False,
        )

        self.client = self.client_context.__enter__()

    def tearDown(self):
        """Clean up dependency overrides after each test."""

        self.client_context.__exit__(None, None, None)

        app.dependency_overrides.clear()

    # --------------------------------------------------
    # Helper methods
    # --------------------------------------------------

    def auth_headers(self):
        return {
            "X-API-Key": API_KEY,
        }

    def create_order(self, payload=None):
        response = self.client.post(
            f"{BASE_URL}/orders",
            json=payload or valid_order(),
            headers=self.auth_headers(),
        )

        return response

    def create_order_and_get_data(self):
        response = self.create_order()

        self.assertEqual(response.status_code, 201)

        return response.json()

    def send_webhook(
        self,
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

        return self.client.post(
            "/v1/webhooks/courier",
            content=raw_body,
            headers=headers,
        )

    def mock_courier_transport(self, timeout_bluepost=False):

        def handler(request):

            path = request.url.path.lower()

            if timeout_bluepost and "bluepost" in path:
                raise httpx.ReadTimeout(
                    "BluePost timed out",
                    request=request,
                )

            return httpx.Response(
                status_code=200,
                json={
                    "status": "IN_TRANSIT",
                    "last_update": "2026-11-23T14:20:00Z",
                },
            )

        app.state.http_client._transport = httpx.MockTransport(
            handler
        )

    # --------------------------------------------------
    # M1: Health endpoint
    # --------------------------------------------------

    def test_01_health_returns_200(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)

    def test_02_health_returns_ok_status(self):
        response = self.client.get("/health")

        self.assertEqual(
            response.json()["status"],
            "ok",
        )

    # --------------------------------------------------
    # M2: Pydantic validation
    # --------------------------------------------------

    def test_03_valid_order_passes_validation(self):
        response = self.create_order()

        self.assertEqual(response.status_code, 201)

    def test_04_invalid_customer_name(self):
        payload = valid_order()
        payload["customer_name"] = "A"

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    def test_05_invalid_phone_number(self):
        payload = valid_order()
        payload["phone"] = "12345"

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    def test_06_invalid_address_pincode(self):
        payload = valid_order()
        payload["address"]["pincode"] = "123"

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    def test_07_invalid_address_line(self):
        payload = valid_order()
        payload["address"]["line1"] = "A"

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    def test_08_invalid_address_city(self):
        payload = valid_order()
        payload["address"]["city"] = "A"

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    def test_09_quantity_cannot_be_zero(self):
        payload = valid_order()
        payload["items"][0]["qty"] = 0

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    def test_10_quantity_cannot_exceed_limit(self):
        payload = valid_order()
        payload["items"][0]["qty"] = 21

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    def test_11_unit_price_must_be_positive(self):
        payload = valid_order()
        payload["items"][0]["unit_price"] = "0"

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    def test_12_empty_order_items_are_rejected(self):
        payload = valid_order()
        payload["items"] = []

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    def test_13_invalid_payment_mode(self):
        payload = valid_order()
        payload["payment_mode"] = "CREDIT"

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    def test_14_cod_amount_must_match_total(self):
        payload = valid_order()
        payload["cod_amount"] = "100.00"

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    def test_15_cod_amount_is_required_for_cod(self):
        payload = valid_order()
        payload.pop("cod_amount")

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    def test_16_prepaid_order_rejects_cod_amount(self):
        payload = valid_order()
        payload["payment_mode"] = "PREPAID"
        payload["cod_amount"] = "499.00"

        response = self.create_order(payload)

        self.assertEqual(response.status_code, 422)

    # --------------------------------------------------
    # M3: Order endpoints
    # --------------------------------------------------

    def test_17_create_order_returns_201(self):
        response = self.create_order()

        self.assertEqual(response.status_code, 201)

    def test_18_create_order_generates_order_id(self):
        response = self.create_order()

        self.assertTrue(
            response.json()["order_id"].startswith("ORD-")
        )

    def test_19_create_order_generates_awb(self):
        response = self.create_order()

        self.assertTrue(
            response.json()["awb"].startswith("FS")
        )

    def test_20_create_order_returns_location_header(self):
        response = self.create_order()

        self.assertIn(
            "Location",
            response.headers,
        )

    def test_21_get_existing_order(self):
        order = self.create_order_and_get_data()

        response = self.client.get(
            f"{BASE_URL}/orders/{order['order_id']}",
            headers=self.auth_headers(),
        )

        self.assertEqual(response.status_code, 200)

    def test_22_get_missing_order_returns_404(self):
        response = self.client.get(
            f"{BASE_URL}/orders/ORD-9999",
            headers=self.auth_headers(),
        )

        self.assertEqual(response.status_code, 404)

    def test_23_list_orders(self):
        self.create_order()

        response = self.client.get(
            f"{BASE_URL}/orders",
            headers=self.auth_headers(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 1)

    def test_24_list_orders_supports_pagination(self):
        self.create_order()
        self.create_order()

        response = self.client.get(
            f"{BASE_URL}/orders?limit=1&offset=0",
            headers=self.auth_headers(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["orders"]), 1)

    def test_25_list_orders_supports_status_filter(self):
        self.create_order()

        response = self.client.get(
            f"{BASE_URL}/orders?status=CREATED",
            headers=self.auth_headers(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 1)

    def test_26_cancel_existing_order(self):
        order = self.create_order_and_get_data()

        response = self.client.delete(
            f"{BASE_URL}/orders/{order['order_id']}",
            headers=self.auth_headers(),
        )

        self.assertEqual(response.status_code, 204)

    def test_27_cancel_missing_order_returns_404(self):
        response = self.client.delete(
            f"{BASE_URL}/orders/ORD-9999",
            headers=self.auth_headers(),
        )

        self.assertEqual(response.status_code, 404)

    def test_28_cannot_cancel_shipped_order(self):
        order = self.create_order_and_get_data()

        record = self.repository.get_order(
            order["order_id"]
        )

        record.shipment_in_transit = True

        response = self.client.delete(
            f"{BASE_URL}/orders/{order['order_id']}",
            headers=self.auth_headers(),
        )

        self.assertEqual(response.status_code, 409)

    # --------------------------------------------------
    # M4: API key security
    # --------------------------------------------------

    def test_29_missing_api_key_returns_401(self):
        app.dependency_overrides.pop(
            require_api_key,
            None,
        )

        response = self.client.get(
            f"{BASE_URL}/orders"
        )

        self.assertEqual(response.status_code, 401)

    def test_30_invalid_api_key_returns_401(self):
        app.dependency_overrides.pop(
            require_api_key,
            None,
        )

        response = self.client.get(
            f"{BASE_URL}/orders",
            headers={
                "X-API-Key": "wrong-key",
            },
        )

        self.assertEqual(response.status_code, 401)

    # --------------------------------------------------
    # M5: Common error format
    # --------------------------------------------------

    def test_31_not_found_uses_common_error_format(self):
        response = self.client.get(
            f"{BASE_URL}/orders/ORD-9999",
            headers=self.auth_headers(),
        )

        body = response.json()

        self.assertIn("error", body)
        self.assertEqual(
            body["error"]["code"],
            "ORDER_NOT_FOUND",
        )

    def test_32_validation_uses_common_error_format(self):
        payload = valid_order()
        payload["phone"] = "invalid"

        response = self.create_order(payload)

        body = response.json()

        self.assertEqual(
            body["error"]["code"],
            "VALIDATION_ERROR",
        )

        self.assertIn(
            "request_id",
            body["error"],
        )

    def test_33_unauthorized_uses_common_error_format(self):
        app.dependency_overrides.pop(
            require_api_key,
            None,
        )

        response = self.client.get(
            f"{BASE_URL}/orders"
        )

        body = response.json()

        self.assertEqual(
            body["error"]["code"],
            "UNAUTHORIZED",
        )

    # --------------------------------------------------
    # M6: Asynchronous courier tracking
    # --------------------------------------------------

    def test_34_tracking_returns_200(self):
        order = self.create_order_and_get_data()

        self.mock_courier_transport()

        response = self.client.get(
            f"{BASE_URL}/orders/{order['order_id']}/tracking",
            headers=self.auth_headers(),
        )

        self.assertEqual(response.status_code, 200)

    def test_35_tracking_missing_order_returns_404(self):
        response = self.client.get(
            f"{BASE_URL}/orders/ORD-9999/tracking",
            headers=self.auth_headers(),
        )

        self.assertEqual(response.status_code, 404)

    def test_36_tracking_returns_courier_results(self):
        order = self.create_order_and_get_data()

        self.mock_courier_transport()

        response = self.client.get(
            f"{BASE_URL}/orders/{order['order_id']}/tracking",
            headers=self.auth_headers(),
        )

        body = response.json()

        self.assertGreater(
            len(body["results"]),
            0,
        )

    def test_37_tracking_handles_courier_timeout(self):
        order = self.create_order_and_get_data()

        self.mock_courier_transport(
            timeout_bluepost=True,
        )

        response = self.client.get(
            f"{BASE_URL}/orders/{order['order_id']}/tracking",
            headers=self.auth_headers(),
        )

        self.assertEqual(response.status_code, 200)

        body = response.json()

        self.assertTrue(body["partial"])

    def test_38_partial_tracking_has_response_header(self):
        order = self.create_order_and_get_data()

        self.mock_courier_transport(
            timeout_bluepost=True,
        )

        response = self.client.get(
            f"{BASE_URL}/orders/{order['order_id']}/tracking",
            headers=self.auth_headers(),
        )

        self.assertEqual(
            response.headers["X-Partial-Result"],
            "true",
        )

    # --------------------------------------------------
    # M7: Benchmark endpoints
    # --------------------------------------------------

    
    def test_39_sync_benchmark_endpoint(self):
        order = self.create_order_and_get_data()

        import requests
        from unittest.mock import patch

        def fake_get(*args, **kwargs):
            response = requests.Response()

            response.status_code = 200
            response._content = json.dumps({
                "status": "IN_TRANSIT",
                "last_update": "2026-11-23T14:20:00Z",
            }).encode("utf-8")

            response.headers["Content-Type"] = "application/json"

            return response

        with patch(
            "tracking_api.main.requests.get",
            side_effect=fake_get,
        ):
            response = self.client.get(
                f"{BASE_URL}/orders/{order['order_id']}/tracking/benchmark/sync",
                headers=self.auth_headers(),
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["mode"], "sync")
        self.assertEqual(
            len(response.json()["results"]),
            len(settings.courier_urls),
        )


    def test_40_async_benchmark_endpoint(self):
        order = self.create_order_and_get_data()

        self.mock_courier_transport()

        response = self.client.get(
            f"{BASE_URL}/orders/{order['order_id']}/tracking/benchmark/async",
            headers=self.auth_headers(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["mode"], "async")

    # --------------------------------------------------
    # M8: Signed courier webhooks
    # --------------------------------------------------

    def test_41_valid_webhook_returns_202(self):
        order = self.create_order_and_get_data()

        payload = create_webhook_payload(
            awb=order["awb"],
        )

        raw_body = json.dumps(
            payload,
            separators=(",", ":"),
        ).encode("utf-8")

        response = self.send_webhook(
            payload,
            create_signature(raw_body),
        )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(
            response.json(),
            {"accepted": True},
        )

    def test_42_valid_webhook_updates_order(self):
        order = self.create_order_and_get_data()

        payload = create_webhook_payload(
            awb=order["awb"],
            status="DELIVERED",
        )

        raw_body = json.dumps(
            payload,
            separators=(",", ":"),
        ).encode("utf-8")

        response = self.send_webhook(
            payload,
            create_signature(raw_body),
        )

        self.assertEqual(response.status_code, 202)

        updated_order = self.repository.get_order(
            order["order_id"]
        )

        self.assertEqual(
            updated_order.status,
            "DELIVERED",
        )

    def test_43_webhook_records_event_id(self):
        order = self.create_order_and_get_data()

        payload = create_webhook_payload(
            awb=order["awb"],
            event_id="evt-503",
        )

        raw_body = json.dumps(
            payload,
            separators=(",", ":"),
        ).encode("utf-8")

        self.send_webhook(
            payload,
            create_signature(raw_body),
        )

        self.assertIn(
            "evt-503",
            self.repository.processed_event_ids,
        )

    def test_44_duplicate_webhook_is_ignored(self):
        order = self.create_order_and_get_data()

        payload = create_webhook_payload(
            awb=order["awb"],
        )

        raw_body = json.dumps(
            payload,
            separators=(",", ":"),
        ).encode("utf-8")

        signature = create_signature(raw_body)

        self.send_webhook(payload, signature)

        response = self.send_webhook(
            payload,
            signature,
        )

        self.assertEqual(response.status_code, 202)

        self.assertEqual(
            response.json(),
            {
                "accepted": True,
                "duplicate": True,
            },
        )

    def test_45_invalid_webhook_signature_returns_401(self):
        payload = create_webhook_payload()

        response = self.send_webhook(
            payload,
            "sha256=invalid-signature",
        )

        self.assertEqual(response.status_code, 401)

    def test_46_missing_webhook_signature_returns_401(self):
        payload = create_webhook_payload()

        response = self.send_webhook(payload)

        self.assertEqual(response.status_code, 401)

    def test_47_invalid_webhook_status_returns_422(self):
        payload = create_webhook_payload(
            status="UNKNOWN_STATUS",
        )

        response = self.send_webhook(
            payload,
            "sha256=invalid-signature",
        )

        self.assertEqual(response.status_code, 422)

    def test_48_invalid_webhook_uses_common_error_format(self):
        payload = create_webhook_payload()

        response = self.send_webhook(
            payload,
            "sha256=invalid-signature",
        )

        self.assertEqual(
            response.json()["error"]["code"],
            "UNAUTHORIZED",
        )


# --------------------------------------------------
# Run tests
# --------------------------------------------------

if __name__ == "__main__":

    print("\nM9 - API REGRESSION TESTING\n")

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(
        TestOrderTrackingAPI
    )

    result = unittest.TextTestRunner(
        verbosity=2,
    ).run(suite)

    print("\n----------------------------------")
    print("M9 REGRESSION TEST SUMMARY")
    print("----------------------------------")
    print("Tests run:", result.testsRun)
    print("Failures:", len(result.failures))
    print("Errors:", len(result.errors))

    if result.wasSuccessful():
        print("\nALL M9 TESTS PASSED")
    else:
        print("\nSOME M9 TESTS FAILED")
