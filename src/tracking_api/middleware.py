
import uuid

from fastapi import Request


async def request_id_middleware(request: Request, call_next):
    """
    Generate a unique request ID for every request.
    """

    request_id = f"req-{uuid.uuid4().hex[:6]}"

    request.state.request_id = request_id

    response = await call_next(request)

    response.headers["X-Request-ID"] = request_id

    return response
