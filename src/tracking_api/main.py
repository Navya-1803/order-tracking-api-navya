
from fastapi import FastAPI


app = FastAPI(
    title="Unified Order Tracking API",
    description=(
        "A central API for managing e-commerce orders "
        "and tracking shipments across multiple courier partners."
    ),
    version="0.1.0",
)


@app.get("/health")
def health_check():
    """
    Check whether the API service is running.
    """

    return {
        "status": "ok",
        "version": "0.1.0",
    }
