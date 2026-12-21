from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)
from typing_extensions import Annotated


class Address(BaseModel):
    line1: str = Field(min_length=3, max_length=120)
    city: str = Field(min_length=2)
    pincode: str = Field(pattern=r"^[1-9][0-9]{5}$")


class OrderItem(BaseModel):
    sku: str
    qty: int = Field(gt=0, le=20)
    unit_price: Decimal = Field(gt=0, decimal_places=2)


class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=60)
    phone: str = Field(pattern=r"^[6-9][0-9]{9}$")
    address: Address
    items: list[OrderItem] = Field(min_length=1)
    payment_mode: Literal["PREPAID", "COD"]
    cod_amount: Decimal | None = None

    @model_validator(mode="after")
    def validate_payment(self):

        total = sum(
            item.qty * item.unit_price
            for item in self.items
        )

        if self.payment_mode == "COD":

            if self.cod_amount is None:
                raise ValueError(
                    "COD amount is required"
                )

            if self.cod_amount != total:
                raise ValueError(
                    "COD amount must equal order total"
                )

        elif self.cod_amount is not None:
            raise ValueError(
                "COD amount must not be provided for PREPAID orders"
            )

        return self


class OrderResponse(BaseModel):
    order_id: str
    status: str
    total: Decimal
    awb: str | None = None


class OrderRecord(BaseModel):
    order_id: str
    customer_name: str
    phone: str
    address: Address
    items: list[OrderItem]
    payment_mode: str
    cod_amount: Decimal | None
    total: Decimal
    status: str = "CREATED"
    shipment_in_transit: bool = False
    awb: str | None = None
    last_update: datetime | None = None


# Courier webhook model.
class WebhookEvent(BaseModel):

    event_id: str = Field(
        min_length=1,
        max_length=100,
    )

    awb: str = Field(
        min_length=3,
        max_length=50,
    )

    status: Literal[
        "PICKED_UP",
        "IN_TRANSIT",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
        "CANCELLED",
    ]

    occurred_at: datetime