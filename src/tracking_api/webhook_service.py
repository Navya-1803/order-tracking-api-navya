import logging

from tracking_api.models import WebhookEvent
from tracking_api.repository import OrderRepository

logger = logging.getLogger(__name__)


def verify_webhook_signature(
    raw_body: bytes,
    signature: str | None,
    webhook_secret: str,
) -> bool:
    """Verify the HMAC-SHA256 signature of the raw webhook body."""

    import hashlib
    import hmac

    if not signature or not signature.startswith("sha256="):
        return False

    received_signature = signature.removeprefix("sha256=")

    expected_signature = hmac.new(
        webhook_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(
        expected_signature,
        received_signature,
    )


def process_courier_webhook(
    event: WebhookEvent,
    repository: OrderRepository,
) -> None:
    """Process a verified courier webhook in the background."""

    try:
        # Ignore events that have already been processed.
        if event.event_id in repository.processed_event_ids:
            logger.info(
                "Duplicate webhook event ignored: %s",
                event.event_id,
            )
            repository.release_event_id(event.event_id)
            return

        updated = repository.apply_webhook_event(event)

        if updated:
            logger.info(
                "Webhook processed successfully: event_id=%s, awb=%s, status=%s",
                event.event_id,
                event.awb,
                event.status,
            )
        else:
            logger.warning(
                "Webhook could not be applied: event_id=%s, awb=%s",
                event.event_id,
                event.awb,
            )

    except Exception:
        repository.release_event_id(event.event_id)

        logger.exception(
            "Failed to process courier webhook: event_id=%s",
            event.event_id,
        )