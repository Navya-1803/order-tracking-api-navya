
from decimal import Decimal

from pydantic import ValidationError

from tracking_api.models import (
    Address,
    OrderItem,
    OrderCreate,
)


def print_result(name, passed, message=""):
    if passed:
        print(f"PASS: {name}")
    else:
        print(f"FAIL: {name} - {message}")


def valid_order_data():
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


def check_valid_cod_order():
    order = OrderCreate(**valid_order_data())

    print_result(
        "Valid COD order accepted",
        order.customer_name == "Asha",
    )

    print_result(
        "COD amount accepted",
        order.cod_amount == Decimal("499.00"),
    )


def check_valid_prepaid_order():
    data = valid_order_data()
    data["payment_mode"] = "PREPAID"
    data["cod_amount"] = None

    order = OrderCreate(**data)

    print_result(
        "Valid PREPAID order accepted",
        order.payment_mode == "PREPAID",
    )


def check_invalid_order(name, data):
    try:
        OrderCreate(**data)

    except ValidationError:
        print_result(name, True)

    else:
        print_result(
            name,
            False,
            "Expected validation to fail",
        )


def check_invalid_phone():
    data = valid_order_data()
    data["phone"] = "12345"

    check_invalid_order(
        "Invalid phone rejected",
        data,
    )


def check_invalid_pincode():
    data = valid_order_data()
    data["address"]["pincode"] = "012345"

    check_invalid_order(
        "Pincode starting with zero rejected",
        data,
    )


def check_empty_items():
    data = valid_order_data()
    data["items"] = []

    check_invalid_order(
        "Empty item list rejected",
        data,
    )


def check_invalid_quantity():
    data = valid_order_data()
    data["items"][0]["qty"] = 0

    check_invalid_order(
        "Zero quantity rejected",
        data,
    )


def check_missing_cod_amount():
    data = valid_order_data()
    data["cod_amount"] = None

    check_invalid_order(
        "COD without amount rejected",
        data,
    )


def check_wrong_cod_amount():
    data = valid_order_data()
    data["cod_amount"] = "400.00"

    check_invalid_order(
        "Incorrect COD amount rejected",
        data,
    )


def check_prepaid_with_cod_amount():
    data = valid_order_data()
    data["payment_mode"] = "PREPAID"

    check_invalid_order(
        "PREPAID with COD amount rejected",
        data,
    )


def check_invalid_payment_mode():
    data = valid_order_data()
    data["payment_mode"] = "CARD"

    check_invalid_order(
        "Invalid payment mode rejected",
        data,
    )


if __name__ == "__main__":

    print("\nM2 - PYDANTIC VALIDATION VERIFICATION\n")

    check_valid_cod_order()
    check_valid_prepaid_order()

    check_invalid_phone()
    check_invalid_pincode()
    check_empty_items()
    check_invalid_quantity()
    check_missing_cod_amount()
    check_wrong_cod_amount()
    check_prepaid_with_cod_amount()
    check_invalid_payment_mode()

    print("\nM2 verification completed!")
