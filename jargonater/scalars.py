"""
Scalar value generators for each Spark primitive type.

Each public function accepts a `hint` dict (the value of metadata["gen"])
and returns a single generated Python value.  `hint` may be None or empty.
"""

from __future__ import annotations

import base64
import os
import random
import re
import string
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_ALPHANUM = string.ascii_letters + string.digits


def _choose_or_range_int(hint: dict, default_min: int, default_max: int) -> int:
    if hint.get("values"):
        return random.choice(hint["values"])
    lo = hint.get("min", default_min)
    hi = hint.get("max", default_max)
    return random.randint(int(lo), int(hi))


def _choose_or_range_float(hint: dict, default_min: float, default_max: float) -> float:
    if hint.get("values"):
        return random.choice(hint["values"])
    lo = hint.get("min", default_min)
    hi = hint.get("max", default_max)
    return random.uniform(float(lo), float(hi))


# ---------------------------------------------------------------------------
# Numeric
# ---------------------------------------------------------------------------

def generate_byte(hint: dict | None) -> int:
    h = hint or {}
    return _choose_or_range_int(h, -128, 127)


def generate_short(hint: dict | None) -> int:
    h = hint or {}
    return _choose_or_range_int(h, -32768, 32767)


def generate_integer(hint: dict | None) -> int:
    h = hint or {}
    return _choose_or_range_int(h, -(2**31), 2**31 - 1)


def generate_long(hint: dict | None) -> int:
    h = hint or {}
    return _choose_or_range_int(h, -(2**63), 2**63 - 1)


def generate_float(hint: dict | None) -> float:
    h = hint or {}
    return _choose_or_range_float(h, -3.4e38, 3.4e38)


def generate_double(hint: dict | None) -> float:
    h = hint or {}
    return _choose_or_range_float(h, -1.7e308, 1.7e308)


# ---------------------------------------------------------------------------
# Decimal
# ---------------------------------------------------------------------------

def generate_decimal(type_str: str, hint: dict | None) -> str:
    """
    Returns a string representation to preserve precision.
    type_str examples: "decimal(10,2)", "decimal(38,10)"
    """
    h = hint or {}
    match = re.fullmatch(r"decimal\((\d+),\s*(\d+)\)", type_str.strip(), re.IGNORECASE)
    if match:
        precision, scale = int(match.group(1)), int(match.group(2))
    else:
        precision, scale = 10, 2

    quantizer = Decimal(10) ** -scale
    max_integral = 10 ** (precision - scale) - 1

    if h.get("values"):
        val = Decimal(str(random.choice(h["values"])))
    else:
        lo = Decimal(str(h.get("min", -max_integral)))
        hi = Decimal(str(h.get("max", max_integral)))
        # Pick a random value between lo and hi with `scale` decimal places
        lo_int = int(lo * (10**scale))
        hi_int = int(hi * (10**scale))
        rand_int = random.randint(lo_int, hi_int)
        val = Decimal(rand_int) / Decimal(10**scale)

    return str(val.quantize(quantizer, rounding=ROUND_HALF_UP))


# ---------------------------------------------------------------------------
# String
# ---------------------------------------------------------------------------

def generate_string(hint: dict | None) -> str:
    h = hint or {}
    if h.get("values"):
        return random.choice(h["values"])
    min_len = int(h.get("minLength", 5))
    max_len = int(h.get("maxLength", 20))
    length = random.randint(min_len, max_len)
    return "".join(random.choices(_ALPHANUM, k=length))


# ---------------------------------------------------------------------------
# Boolean
# ---------------------------------------------------------------------------

def generate_boolean(hint: dict | None) -> bool:
    h = hint or {}
    if h.get("values") is not None:
        return bool(random.choice(h["values"]))
    return random.random() < 0.5


# ---------------------------------------------------------------------------
# Date
# ---------------------------------------------------------------------------

_DATE_MIN = date(1970, 1, 1)
_DATE_MAX = date(2099, 12, 31)


def generate_date(hint: dict | None) -> str:
    """Returns ISO-8601 date string YYYY-MM-DD."""
    h = hint or {}
    if h.get("values"):
        return random.choice(h["values"])
    lo = date.fromisoformat(h["min"]) if "min" in h else _DATE_MIN
    hi = date.fromisoformat(h["max"]) if "max" in h else _DATE_MAX
    delta_days = (hi - lo).days
    chosen = lo.toordinal() + random.randint(0, max(delta_days, 0))
    return date.fromordinal(chosen).isoformat()


# ---------------------------------------------------------------------------
# Timestamp
# ---------------------------------------------------------------------------

_TS_MIN = datetime(1970, 1, 1, tzinfo=timezone.utc)
_TS_MAX = datetime(2099, 12, 31, 23, 59, 59, tzinfo=timezone.utc)


def generate_timestamp(hint: dict | None) -> str:
    """Returns ISO-8601 timestamp string."""
    h = hint or {}
    if h.get("values"):
        return random.choice(h["values"])
    lo = datetime.fromisoformat(h["min"]).replace(tzinfo=timezone.utc) if "min" in h else _TS_MIN
    hi = datetime.fromisoformat(h["max"]).replace(tzinfo=timezone.utc) if "max" in h else _TS_MAX
    lo_ts = int(lo.timestamp())
    hi_ts = int(hi.timestamp())
    chosen_ts = random.randint(lo_ts, max(lo_ts, hi_ts))
    return datetime.fromtimestamp(chosen_ts, tz=timezone.utc).replace(tzinfo=None).isoformat()


# ---------------------------------------------------------------------------
# Binary
# ---------------------------------------------------------------------------

def generate_binary(hint: dict | None) -> str:
    """Returns a base64-encoded string of random bytes."""
    h = hint or {}
    if "length" in h:
        n = int(h["length"])
    else:
        min_len = int(h.get("minLength", 4))
        max_len = int(h.get("maxLength", 16))
        n = random.randint(min_len, max_len)
    return base64.b64encode(os.urandom(n)).decode("ascii")


# ---------------------------------------------------------------------------
# Dispatch table
# ---------------------------------------------------------------------------

#: Maps lowercase Spark type name (or prefix for parameterised types) to generator.
SCALAR_GENERATORS: dict[str, Any] = {
    "byte":      generate_byte,
    "short":     generate_short,
    "integer":   generate_integer,
    "long":      generate_long,
    "float":     generate_float,
    "double":    generate_double,
    "string":    generate_string,
    "boolean":   generate_boolean,
    "date":      generate_date,
    "timestamp": generate_timestamp,
    "binary":    generate_binary,
    # decimal is handled separately via generate_decimal(type_str, hint)
}


def generate_scalar(type_str: str, hint: dict | None) -> Any:
    """Dispatch to the correct scalar generator based on type_str."""
    t = type_str.strip().lower()
    if t.startswith("decimal"):
        return generate_decimal(type_str, hint)
    generator = SCALAR_GENERATORS.get(t)
    if generator is None:
        raise ValueError(f"Unsupported scalar type: {type_str!r}")
    return generator(hint)
