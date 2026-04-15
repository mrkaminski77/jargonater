import pytest
from decimal import Decimal
from jargonater.scalars import (
    generate_byte,
    generate_short,
    generate_integer,
    generate_long,
    generate_float,
    generate_double,
    generate_decimal,
    generate_string,
    generate_boolean,
    generate_date,
    generate_timestamp,
    generate_binary,
    generate_scalar,
)


# ---------------------------------------------------------------------------
# Numeric
# ---------------------------------------------------------------------------

class TestByte:
    def test_default_range(self):
        for _ in range(50):
            v = generate_byte(None)
            assert -128 <= v <= 127

    def test_custom_range(self):
        for _ in range(50):
            v = generate_byte({"min": 0, "max": 10})
            assert 0 <= v <= 10

    def test_values(self):
        for _ in range(20):
            assert generate_byte({"values": [1, 2, 3]}) in {1, 2, 3}


class TestShort:
    def test_default_range(self):
        for _ in range(50):
            v = generate_short(None)
            assert -32768 <= v <= 32767

    def test_custom_range(self):
        for _ in range(50):
            v = generate_short({"min": 100, "max": 200})
            assert 100 <= v <= 200


class TestInteger:
    def test_custom_range(self):
        for _ in range(50):
            v = generate_integer({"min": 1, "max": 5})
            assert 1 <= v <= 5

    def test_values(self):
        for _ in range(20):
            assert generate_integer({"values": [10, 20]}) in {10, 20}


class TestLong:
    def test_large_range(self):
        for _ in range(50):
            v = generate_long({"min": 10**15, "max": 10**18})
            assert 10**15 <= v <= 10**18


class TestFloat:
    def test_custom_range(self):
        for _ in range(50):
            v = generate_float({"min": 0.0, "max": 1.0})
            assert 0.0 <= v <= 1.0


class TestDouble:
    def test_custom_range(self):
        for _ in range(50):
            v = generate_double({"min": -1.0, "max": 1.0})
            assert -1.0 <= v <= 1.0

    def test_values(self):
        for _ in range(20):
            assert generate_double({"values": [3.14, 2.71]}) in {3.14, 2.71}


# ---------------------------------------------------------------------------
# Decimal
# ---------------------------------------------------------------------------

class TestDecimal:
    def test_scale_respected(self):
        for _ in range(20):
            v = generate_decimal("decimal(10,2)", {"min": "0.00", "max": "100.00"})
            d = Decimal(v)
            assert d >= 0
            assert d <= 100
            # at most 2 decimal places
            assert d == d.quantize(Decimal("0.01"))

    def test_values(self):
        hint = {"values": ["1.50", "2.75"]}
        for _ in range(20):
            assert generate_decimal("decimal(10,2)", hint) in {"1.50", "2.75"}

    def test_no_hint(self):
        v = generate_decimal("decimal(5,2)", None)
        assert isinstance(v, str)
        Decimal(v)  # must be parseable


# ---------------------------------------------------------------------------
# String
# ---------------------------------------------------------------------------

class TestString:
    def test_values(self):
        hint = {"values": ["a", "b", "c"]}
        for _ in range(20):
            assert generate_string(hint) in {"a", "b", "c"}

    def test_length_range(self):
        for _ in range(50):
            v = generate_string({"minLength": 5, "maxLength": 10})
            assert 5 <= len(v) <= 10

    def test_no_hint(self):
        v = generate_string(None)
        assert isinstance(v, str)
        assert len(v) > 0


# ---------------------------------------------------------------------------
# Boolean
# ---------------------------------------------------------------------------

class TestBoolean:
    def test_is_bool(self):
        for _ in range(20):
            v = generate_boolean(None)
            assert isinstance(v, bool)

    def test_values(self):
        for _ in range(20):
            v = generate_boolean({"values": [True]})
            assert v is True


# ---------------------------------------------------------------------------
# Date
# ---------------------------------------------------------------------------

class TestDate:
    def test_iso_format(self):
        v = generate_date(None)
        # must be YYYY-MM-DD
        from datetime import date
        date.fromisoformat(v)

    def test_in_range(self):
        from datetime import date
        for _ in range(50):
            v = generate_date({"min": "2020-01-01", "max": "2020-12-31"})
            d = date.fromisoformat(v)
            assert date(2020, 1, 1) <= d <= date(2020, 12, 31)

    def test_values(self):
        hint = {"values": ["2021-06-15", "2022-03-01"]}
        for _ in range(20):
            assert generate_date(hint) in {"2021-06-15", "2022-03-01"}


# ---------------------------------------------------------------------------
# Timestamp
# ---------------------------------------------------------------------------

class TestTimestamp:
    def test_iso_format(self):
        v = generate_timestamp(None)
        from datetime import datetime
        datetime.fromisoformat(v)

    def test_in_range(self):
        from datetime import datetime
        for _ in range(30):
            v = generate_timestamp({"min": "2023-01-01T00:00:00", "max": "2023-01-02T00:00:00"})
            dt = datetime.fromisoformat(v)
            assert datetime(2023, 1, 1) <= dt <= datetime(2023, 1, 2)


# ---------------------------------------------------------------------------
# Binary
# ---------------------------------------------------------------------------

class TestBinary:
    def test_is_base64(self):
        import base64
        for _ in range(20):
            v = generate_binary({"length": 8})
            decoded = base64.b64decode(v)
            assert len(decoded) == 8

    def test_length_range(self):
        import base64
        for _ in range(20):
            v = generate_binary({"minLength": 4, "maxLength": 8})
            decoded = base64.b64decode(v)
            assert 4 <= len(decoded) <= 8


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

class TestGenerateScalar:
    def test_unknown_type_raises(self):
        with pytest.raises(ValueError, match="Unsupported scalar type"):
            generate_scalar("unknowntype", None)

    def test_decimal_dispatch(self):
        v = generate_scalar("decimal(5,2)", {"min": "1.00", "max": "5.00"})
        d = Decimal(v)
        assert Decimal("1.00") <= d <= Decimal("5.00")
