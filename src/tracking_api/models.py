
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class Address(BaseModel):
    """Represents the customer's delivery address."""

    line1: str = Field(
        min_length=3,
        max_length=120,
    )

    city: str = Field(
        min_length=2,
    )

    pincode: str = Field(
        pattern=r"^[1-9][0-9]{5}$",
    )


class OrderItem(BaseModel):
    """Represents one item included in an order."""

    sku: str

    qty: int = Field(
        gt=0,
        le=20,
    )

    unit_price: Decimal = Field(
        gt=0,
        decimal_places=2,
    )


class OrderCreate(BaseModel):
    """Represents the request body for creating an order."""

    customer_name: str = Field(
        min_length=2,
        max_length=60,
    )

    phone: str = Field(
        pattern=r"^[6-9][0-9]{9}$",
    )

    address: Address

    items: list[OrderItem] = Field(
        min_length=1,
    )

    payment_mode: Literal["PREPAID", "COD"]

    cod_amount: Decimal | None = None

    @model_validator(mode="after")
    def validate_payment_details(self):
        """
        Validate COD and PREPAID payment rules.
        """

        order_total = sum(
            (
                item.qty * item.unit_price
                for item in self.items
            ),
            Decimal("0.00"),
        )

        if self.payment_mode == "COD":

            if self.cod_amount is None:
                raise ValueError(
                    "cod_amount is required for COD orders"
                )

            if self.cod_amount != order_total:
                raise ValueError(
                    "cod_amount must equal the order total"
                )

        elif self.payment_mode == "PREPAID":

            if self.cod_amount is not None:
                raise ValueError(
                    "cod_amount must be absent for PREPAID orders"
                )

        return self
