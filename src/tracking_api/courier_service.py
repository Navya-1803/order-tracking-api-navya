import asyncio

import httpx


async def fetch_courier_tracking(
    courier_name: str,
    courier_url: str,
    order_id: str,
    http_client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    timeout_seconds: float,
) -> dict:

    async with semaphore:

        response = await http_client.get(
            courier_url,
            params={"order_id": order_id},
            timeout=timeout_seconds,
        )

        response.raise_for_status()

        data = response.json()

        return {
            "courier": courier_name,
            "status": data["status"],
            "last_update": data["last_update"],
        }


async def get_tracking_from_all_couriers(
    order_id: str,
    http_client: httpx.AsyncClient,
    courier_urls: dict[str, str],
    semaphore: asyncio.Semaphore,
    timeout_seconds: float,
) -> dict:

    tasks = [
        fetch_courier_tracking(
            courier_name=courier_name,
            courier_url=courier_url,
            order_id=order_id,
            http_client=http_client,
            semaphore=semaphore,
            timeout_seconds=timeout_seconds,
        )
        for courier_name, courier_url in courier_urls.items()
    ]

    # Run all courier requests concurrently.
    responses = await asyncio.gather(
        *tasks,
        return_exceptions=True,
    )

    results = []
    errors = []

    for courier_name, response in zip(
        courier_urls.keys(),
        responses,
    ):

        if isinstance(response, Exception):

            if isinstance(response, httpx.TimeoutException):
                reason = f"timeout after {timeout_seconds}s"

            elif isinstance(response, httpx.HTTPStatusError):
                reason = (
                    f"courier returned HTTP "
                    f"{response.response.status_code}"
                )

            elif isinstance(response, httpx.RequestError):
                reason = "courier service unavailable"

            else:
                reason = "courier request failed"

            errors.append({
                "courier": courier_name,
                "reason": reason,
            })

        else:
            results.append(response)

    return {
        "order_id": order_id,
        "results": results,
        "errors": errors,
        "partial": len(errors) > 0,
    }