import asyncio
import statistics
import time

import httpx


API_BASE_URL = "http://127.0.0.1:8000"

API_HEADERS = {
    "X-API-Key": "key-123",
}

REQUEST_COUNT = 20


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


def percentile_95(values):
    if not values:
        return 0.0

    sorted_values = sorted(values)

    index = max(
        0,
        int(0.95 * len(sorted_values)) - 1,
    )

    return sorted_values[index]


async def create_order(client):

    response = await client.post(
        f"{API_BASE_URL}/v1/orders",
        json=valid_order(),
        headers=API_HEADERS,
    )

    response.raise_for_status()

    return response.json()["order_id"]


async def tracking_request(
    client,
    order_id,
    mode,
):
    url = (
        f"{API_BASE_URL}/v1/orders/"
        f"{order_id}/tracking/benchmark/{mode}"
    )

    response = await client.get(
        url,
        headers=API_HEADERS,
    )

    response.raise_for_status()

    return response.json()


async def health_probe(
    client,
    latencies,
    stop_event,
):
    while not stop_event.is_set():

        start = time.perf_counter()

        try:
            response = await client.get(
                f"{API_BASE_URL}/health"
            )

            response.raise_for_status()

            elapsed = (
                time.perf_counter() - start
            ) * 1000

            latencies.append(elapsed)

        except httpx.HTTPError:
            pass

        await asyncio.sleep(0.05)


async def run_benchmark(
    order_id,
    mode,
):
    print(f"\nRunning {mode.upper()} benchmark...")

    latencies = []
    stop_event = asyncio.Event()

    limits = httpx.Limits(
        max_connections=100,
        max_keepalive_connections=50,
    )

    async with httpx.AsyncClient(
        limits=limits,
        timeout=60.0,
    ) as load_client:

        async with httpx.AsyncClient(
            timeout=10.0,
        ) as health_client:

            probe_task = asyncio.create_task(
                health_probe(
                    health_client,
                    latencies,
                    stop_event,
                )
            )

            start = time.perf_counter()

            load_tasks = [
                tracking_request(
                    load_client,
                    order_id,
                    mode,
                )
                for _ in range(REQUEST_COUNT)
            ]

            try:
                await asyncio.gather(*load_tasks)
            finally:
                stop_event.set()
                await probe_task

            total_time = time.perf_counter() - start

    p95 = percentile_95(latencies)

    print(f"Tracking requests: {REQUEST_COUNT}")
    print(f"Total load duration: {total_time:.2f} seconds")
    print(f"Health samples: {len(latencies)}")
    print(f"Health p95 latency: {p95:.2f} ms")

    return p95


async def main():

    print("\nM7 - BLOCKING TRAP BENCHMARK")
    print("=" * 45)

    async with httpx.AsyncClient(
        timeout=15.0,
    ) as client:

        order_id = await create_order(client)

    print(f"\nCreated test order: {order_id}")

    results = {}

    for mode in ["sync", "thread", "async"]:

        results[mode] = await run_benchmark(
            order_id,
            mode,
        )

    print("\nM7 BENCHMARK SUMMARY")
    print("=" * 45)

    print(
        f"Synchronous requests inside async def : "
        f"{results['sync']:.2f} ms"
    )

    print(
        f"asyncio.to_thread()                   : "
        f"{results['thread']:.2f} ms"
    )

    print(
        f"httpx.AsyncClient                     : "
        f"{results['async']:.2f} ms"
    )

    print("\nBenchmark completed!")


if __name__ == "__main__":
    asyncio.run(main())