import logging
import time
import uuid
from contextvars import ContextVar

from starlette.types import ASGIApp, Message, Receive, Scope, Send


request_id_context: ContextVar[str] = ContextVar(
    "request_id",
    default="-",
)


class RequestContextFilter(logging.Filter):
    """Add the current request ID to every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_context.get()
        return True


class RequestContextMiddleware:
    """Add request ID and processing time to every HTTP response."""

    def __init__(self, app: ASGIApp):
        self.app = app
        self.logger = logging.getLogger("tracking_api.request")

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))

        incoming_request_id = headers.get(b"x-request-id", b"").decode(
            "utf-8",
            errors="ignore",
        ).strip()

        request_id = incoming_request_id or f"req-{uuid.uuid4().hex[:12]}"

        token = request_id_context.set(request_id)

        scope.setdefault("state", {})["request_id"] = request_id

        start_time = time.perf_counter()
        status_code = 500

        async def send_with_headers(message: Message) -> None:
            nonlocal status_code

            if message["type"] == "http.response.start":
                status_code = message["status"]

                elapsed_ms = (time.perf_counter() - start_time) * 1000

                response_headers = list(message.get("headers", []))

                response_headers.append(
                    (b"x-request-id", request_id.encode("utf-8"))
                )
                response_headers.append(
                    (
                        b"x-process-time-ms",
                        f"{elapsed_ms:.2f}".encode("utf-8"),
                    )
                )

                message["headers"] = response_headers

            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)

        finally:
            elapsed_ms = (time.perf_counter() - start_time) * 1000

            self.logger.info(
                "%s %s %s %.2fms",
                scope.get("method", ""),
                scope.get("path", ""),
                status_code,
                elapsed_ms,
            )

            request_id_context.reset(token)