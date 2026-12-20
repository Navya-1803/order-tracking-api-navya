import os
import random
import asyncio

from fastapi import FastAPI, HTTPException, Query


app = FastAPI(
    title="Fake Courier Services",
    description="Simulated SwiftKart, DashLine and BluePost courier APIs.",
    version="1.0.0",
)


# Read configurable settings from environment variables.
DEFAULT_DELAY = float(
    os.getenv("COURIER_DELAY_SECONDS", "0.6")
)

FAILURE_RATE = float(
    os.getenv("COURIER_FAILURE_RATE", "0.0")
)

SWIFTKART_DELAY = float(
    os.getenv("SWIFTKART_DELAY_SECONDS", str(DEFAULT_DELAY))
)

DASHLINE_DELAY = float(
    os.getenv("DASHLINE_DELAY_SECONDS", str(DEFAULT_DELAY))
)

BLUEPOST_DELAY = float(
    os.getenv("BLUEPOST_DELAY_SECONDS", str(DEFAULT_DELAY))
)


COURIER_DELAYS = {
    "swiftkart": SWIFTKART_DELAY,
    "dashline": DASHLINE_DELAY,
    "bluepost": BLUEPOST_DELAY,
}


COURIER_RESPONSES = {
    "swiftkart": {
        "status": "IN_TRANSIT",
        "last_update": "2026-11-22T09:30:00Z",
    },
    "dashline": {
        "status": "OUT_FOR_DELIVERY",
        "last_update": "2026-11-22T11:05:00Z",
    },
    "bluepost": {
        "status": "IN_TRANSIT",
        "last_update": "2026-11-22T10:15:00Z",
    },
}


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "service": "fake-couriers",
    }


@app.get("/couriers/{courier_name}/tracking")
async def get_courier_tracking(
    courier_name: str,
    order_id: str = Query(...),
):
    courier_name = courier_name.lower()

    if courier_name not in COURIER_RESPONSES:
        raise HTTPException(
            status_code=404,
            detail="Courier not found",
        )

    # Simulate courier processing delay.
    delay = COURIER_DELAYS[courier_name]

    await asyncio.sleep(delay)

    # Simulate occasional courier failures.
    if random.random() < FAILURE_RATE:
        raise HTTPException(
            status_code=503,
            detail=f"{courier_name} service temporarily unavailable",
        )

    return {
        "courier": courier_name,
        "order_id": order_id,
        **COURIER_RESPONSES[courier_name],
    }