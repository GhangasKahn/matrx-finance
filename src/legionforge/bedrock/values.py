"""Canonical values shared by the accounting and research paths."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any


class ValidationError(ValueError):
    """Input is ambiguous, incomplete, or inconsistent."""


def fields(value: Any, expected: set[str]) -> None:
    if not isinstance(value, dict) or set(value) != expected:
        raise ValidationError(f"Expected exactly these fields: {', '.join(sorted(expected))}")


def amount(value: Any, *, positive: bool = False) -> Decimal:
    # Reject JSON numbers: accepting a float would silently lose source precision.
    if not isinstance(value, str) or not re.fullmatch(r"-?\d+(?:\.\d+)?", value):
        raise ValidationError("Amounts must be plain decimal strings, not JSON numbers")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValidationError("Invalid decimal") from exc
    if len(result.as_tuple().digits) > 28 or result.as_tuple().exponent < -18:
        raise ValidationError("Amount exceeds supported precision (28 digits, 18 places)")
    if positive and result <= 0:
        raise ValidationError("Amount must be positive")
    return result


def timestamp(value: str) -> str:
    if not isinstance(value, str):
        raise ValidationError("Timestamp must be an ISO 8601 UTC string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError("Invalid timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset().total_seconds() != 0:
        raise ValidationError("Timestamp must have UTC timezone (Z or +00:00)")
    return parsed.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def age_seconds(at: str, earlier: str) -> float:
    return (datetime.fromisoformat(at) - datetime.fromisoformat(earlier)).total_seconds()


def identifier(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9:_.-]{0,127}", value):
        raise ValidationError("Invalid stable identifier")
    return value


def decimal_text(value: Decimal) -> str:
    return format(value, "f")


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(raw: bytes) -> Any:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValidationError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    try:
        return json.loads(raw, object_pairs_hook=unique)
    except (ValueError, UnicodeError) as exc:
        raise ValidationError(f"Invalid JSON: {exc}") from exc
