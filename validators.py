"""
Server-side input validation and externally managed reference code definitions
for HarborWing Air.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
AIRPORT_CODE_RE = re.compile(r"^[A-Z]{3}$")

REFERENCE_CODES = {
    "airline_code": ["HW"],
    "aircraft_type_code": ["ATR72", "DH8D", "C208", "B190", "SF34"],
    "reservation_status_code": ["CONFIRMED", "PENDING", "CANCELLED", "CHECKED_IN", "COMPLETED"],
    "ticket_type_code": ["ONE_WAY", "ROUND_TRIP", "MULTI_LEG", "FLEX", "SAVER"],
    "travel_class_code": ["ECONOMY", "PREMIUM_ECO", "BUSINESS"],
    "payment_status_code": ["PAID", "PENDING", "PARTIAL", "REFUNDED"],
}


def require_text(value: str | None, field_label: str, max_len: int | None = None) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValueError(f"{field_label} is required.")
    if max_len and len(cleaned) > max_len:
        raise ValueError(f"{field_label} must be at most {max_len} characters.")
    return cleaned


def optional_text(value: str | None, max_len: int | None = None, field_label: str = "Field") -> str | None:
    cleaned = (value or "").strip()
    if not cleaned:
        return None
    if max_len and len(cleaned) > max_len:
        raise ValueError(f"{field_label} must be at most {max_len} characters.")
    return cleaned


def parse_positive_int(value: str | None, field_label: str) -> int:
    raw = (value or "").strip()
    if not raw:
        raise ValueError(f"{field_label} is required.")
    try:
        num = int(raw)
    except ValueError as exc:
        raise ValueError(f"{field_label} must be a whole number.") from exc
    if num <= 0:
        raise ValueError(f"{field_label} must be greater than zero.")
    return num


def parse_optional_int(value: str | None, field_label: str) -> int | None:
    raw = (value or "").strip()
    if not raw:
        return None
    try:
        num = int(raw)
    except ValueError as exc:
        raise ValueError(f"{field_label} must be a valid ID.") from exc
    if num <= 0:
        raise ValueError(f"{field_label} must be positive.")
    return num


def parse_decimal(value: str | None, field_label: str, allow_zero: bool = False) -> Decimal:
    raw = (value or "").strip()
    if not raw:
        raise ValueError(f"{field_label} is required.")
    try:
        amt = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"{field_label} must be a valid decimal amount.") from exc
    if allow_zero:
        if amt < Decimal("0.00"):
            raise ValueError(f"{field_label} cannot be negative.")
    else:
        if amt <= Decimal("0.00"):
            raise ValueError(f"{field_label} must be greater than 0.")
    return amt.quantize(Decimal("0.01"))


def parse_datetime_utc(value: str | None, field_label: str, required: bool = True) -> datetime | None:
    raw = (value or "").strip()
    if not raw:
        if required:
            raise ValueError(f"{field_label} is required.")
        return None
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    raise ValueError(f"{field_label} must be a valid date/time (YYYY-MM-DD HH:MM).")


def parse_date(value: str | None, field_label: str) -> date:
    raw = (value or "").strip()
    if not raw:
        raise ValueError(f"{field_label} is required.")
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(f"{field_label} must be a valid date (YYYY-MM-DD).") from exc


def validate_email(value: str | None) -> str:
    email = require_text(value, "Email address", 150)
    if not EMAIL_RE.match(email):
        raise ValueError("Please enter a valid email address.")
    return email


def validate_airport_code(value: str | None, field_label: str = "Airport code") -> str:
    code = require_text(value, field_label, 3).upper()
    if not AIRPORT_CODE_RE.match(code):
        raise ValueError(f"{field_label} must be exactly 3 uppercase letters (e.g., HWA).")
    return code
