
import pytest
from pydantic import ValidationError

from app.schemas.order import CheckoutRequest


def test_checkout_request_accepts_valid_payload():
    payload = CheckoutRequest(
        delivery_address="123 Main Road, Pune",
        delivery_lat=18.5204,
        delivery_lng=73.8567,
        idempotency_key="checkout-request-123",
    )

    assert payload.delivery_address == "123 Main Road, Pune"
    assert payload.idempotency_key == "checkout-request-123"


def test_checkout_request_allows_saved_profile_address():
    payload = CheckoutRequest(
        idempotency_key="checkout-request-123",
    )

    assert payload.delivery_address is None


def test_checkout_request_rejects_empty_key():
    with pytest.raises(ValidationError):
        CheckoutRequest(idempotency_key="        ")


def test_checkout_request_rejects_invalid_latitude():
    with pytest.raises(ValidationError):
        CheckoutRequest(
            delivery_lat=100,
            idempotency_key="checkout-request-123",
        )


def test_checkout_request_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        CheckoutRequest(
            idempotency_key="checkout-request-123",
            payment_method="online",
        )
