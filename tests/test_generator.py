import json
import io
import sys
from pathlib import Path
from decimal import Decimal
from datetime import date, datetime

import pytest
from pathlib import Path
from jargonater import DataGenerator

FIXTURES = Path(__file__).parent / "fixtures"


def load_schema(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


# ---------------------------------------------------------------------------
# DataGenerator construction
# ---------------------------------------------------------------------------

class TestConstructor:
    def test_rejects_non_dict(self):
        with pytest.raises(TypeError):
            DataGenerator([])

    def test_rejects_wrong_type(self):
        with pytest.raises(ValueError):
            DataGenerator({"type": "array", "elementType": "string"})

    def test_rejects_missing_fields(self):
        with pytest.raises(ValueError):
            DataGenerator({"type": "struct"})

    def test_accepts_valid_schema(self):
        schema = {"type": "struct", "fields": [
            {"name": "x", "type": "integer", "nullable": False, "metadata": {}}
        ]}
        gen = DataGenerator(schema)
        assert gen is not None


# ---------------------------------------------------------------------------
# Record count
# ---------------------------------------------------------------------------

class TestGenerate:
    def test_count(self):
        schema = {"type": "struct", "fields": [
            {"name": "n", "type": "integer", "nullable": False, "metadata": {}}
        ]}
        records = DataGenerator(schema).generate(10)
        assert len(records) == 10

    def test_returns_list_of_dicts(self):
        schema = {"type": "struct", "fields": [
            {"name": "n", "type": "integer", "nullable": False, "metadata": {}}
        ]}
        records = DataGenerator(schema).generate(5)
        assert all(isinstance(r, dict) for r in records)


# ---------------------------------------------------------------------------
# Per-type field checks
# ---------------------------------------------------------------------------

class TestFieldTypes:
    @pytest.fixture(scope="class")
    def records(self):
        return DataGenerator(load_schema("sample_schema.json")).generate(200)

    def test_id_in_range(self, records):
        for r in records:
            assert 1 <= r["id"] <= 999999

    def test_status_enum_or_null(self, records):
        allowed = {"active", "inactive", "pending", None}
        for r in records:
            assert r["status"] in allowed

    def test_label_length(self, records):
        for r in records:
            assert 4 <= len(r["label"]) <= 12

    def test_score_range(self, records):
        for r in records:
            assert 0.0 <= r["score"] <= 1.0

    def test_amount_decimal_scale(self, records):
        for r in records:
            d = Decimal(r["amount"])
            assert d == d.quantize(Decimal("0.01"))
            assert Decimal("0.00") <= d <= Decimal("9999.99")

    def test_is_active_bool(self, records):
        for r in records:
            assert isinstance(r["is_active"], bool)

    def test_created_date_range(self, records):
        for r in records:
            d = date.fromisoformat(r["created_date"])
            assert date(2020, 1, 1) <= d <= date(2026, 12, 31)

    def test_updated_at_is_ts_or_null(self, records):
        for r in records:
            if r["updated_at"] is not None:
                datetime.fromisoformat(r["updated_at"])  # must parse

    def test_tags_is_list(self, records):
        allowed_tags = {"alpha", "beta", "gamma", "delta", "epsilon"}
        for r in records:
            assert isinstance(r["tags"], list)
            assert 1 <= len(r["tags"]) <= 4
            assert all(t in allowed_tags for t in r["tags"])

    def test_scores_range(self, records):
        for r in records:
            assert isinstance(r["scores"], list)
            assert 2 <= len(r["scores"]) <= 5
            assert all(0.0 <= s <= 100.0 for s in r["scores"])

    def test_properties_is_dict(self, records):
        for r in records:
            assert isinstance(r["properties"], dict)
            assert 1 <= len(r["properties"]) <= 3

    def test_address_struct(self, records):
        for r in records:
            addr = r["address"]
            assert isinstance(addr, dict)
            assert "street" in addr
            assert "city" in addr
            assert addr["city"] in {"New York", "London", "Tokyo", "Sydney", "Berlin"}
            assert len(addr["zip"]) == 5

    def test_address_geo_nested_or_null(self, records):
        for r in records:
            geo = r["address"].get("geo")
            if geo is not None:
                assert -90.0 <= geo["lat"] <= 90.0
                assert -180.0 <= geo["lon"] <= 180.0

    def test_events_array_of_structs(self, records):
        for r in records:
            assert isinstance(r["events"], list)
            assert len(r["events"]) <= 3
            for ev in r["events"]:
                assert ev["event_type"] in {"click", "view", "purchase", "refund"}
                datetime.fromisoformat(ev["ts"])
                if ev["value"] is not None:
                    d = Decimal(ev["value"])
                    assert Decimal("0.00") <= d <= Decimal("999.99")


# ---------------------------------------------------------------------------
# Nullability
# ---------------------------------------------------------------------------

class TestNullability:
    def test_non_nullable_never_null(self):
        schema = {"type": "struct", "fields": [
            {"name": "x", "type": "integer", "nullable": False, "metadata": {}}
        ]}
        records = DataGenerator(schema).generate(100)
        assert all(r["x"] is not None for r in records)

    def test_nullable_produces_some_nulls(self):
        # nullChance=1.0 guarantees nulls
        schema = {"type": "struct", "fields": [
            {"name": "x", "type": "integer", "nullable": True,
             "metadata": {"gen": {"nullChance": 1.0}}}
        ]}
        records = DataGenerator(schema).generate(20)
        assert all(r["x"] is None for r in records)


# ---------------------------------------------------------------------------
# generate_to_stream / generate_to_file / generate_to_stdout
# ---------------------------------------------------------------------------

class TestGenerateToStream:
    @pytest.fixture
    def schema(self):
        return {"type": "struct", "fields": [
            {"name": "n", "type": "integer", "nullable": False, "metadata": {}}
        ]}

    def test_ndjson_to_stream(self, schema):
        buf = io.StringIO()
        DataGenerator(schema).generate_to_stream(buf, count=5)
        lines = buf.getvalue().strip().split("\n")
        assert len(lines) == 5
        for line in lines:
            assert "n" in json.loads(line)

    def test_stdout_convenience(self, schema):
        captured = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = captured
        try:
            DataGenerator(schema).generate_to_stdout(5)
        finally:
            sys.stdout = old_stdout
        lines = captured.getvalue().strip().split("\n")
        assert len(lines) == 5

    def test_file_output(self, schema, tmp_path):
        dest = tmp_path / "out.ndjson"
        DataGenerator(schema).generate_to_file(dest, count=7)
        lines = dest.read_text(encoding="utf-8").strip().split("\n")
        assert len(lines) == 7
        for line in lines:
            assert "n" in json.loads(line)

    def test_file_pretty_output(self, schema, tmp_path):
        dest = tmp_path / "out.json"
        DataGenerator(schema).generate_to_file(dest, count=3, indent=2)
        content = dest.read_text(encoding="utf-8")
        assert "  " in content
        decoder = json.JSONDecoder()
        objects, idx = [], 0
        while idx < len(content):
            while idx < len(content) and content[idx] in " \t\n\r":
                idx += 1
            if idx >= len(content):
                break
            obj, idx = decoder.raw_decode(content, idx)
            objects.append(obj)
        assert len(objects) == 3


# ---------------------------------------------------------------------------
# generate_to_files
# ---------------------------------------------------------------------------

class TestGenerateToFiles:
    @pytest.fixture
    def schema(self):
        return {"type": "struct", "fields": [
            {"name": "n", "type": "integer", "nullable": False, "metadata": {}}
        ]}

    def test_creates_numbered_files(self, schema, tmp_path):
        template = str(tmp_path / "output{n}.json")
        paths = DataGenerator(schema).generate_to_files(template, files=3, count=5)
        assert paths == [
            str(tmp_path / "output1.json"),
            str(tmp_path / "output2.json"),
            str(tmp_path / "output3.json"),
        ]
        for p in paths:
            lines = open(p).read().strip().split("\n")
            assert len(lines) == 5
            for line in lines:
                assert "n" in json.loads(line)

    def test_inserts_n_when_absent(self, schema, tmp_path):
        template = str(tmp_path / "output.json")
        paths = DataGenerator(schema).generate_to_files(template, files=2, count=1)
        assert paths == [
            str(tmp_path / "output1.json"),
            str(tmp_path / "output2.json"),
        ]
        for p in paths:
            assert Path(p).exists()

    def test_indent_applied(self, schema, tmp_path):
        template = str(tmp_path / "out{n}.json")
        paths = DataGenerator(schema).generate_to_files(template, files=1, count=2, indent=2)
        assert "  " in Path(paths[0]).read_text()

    def test_files_less_than_one_raises(self, schema, tmp_path):
        with pytest.raises(ValueError, match="files must be >= 1"):
            DataGenerator(schema).generate_to_files(str(tmp_path / "o{n}.json"), files=0)


# ---------------------------------------------------------------------------
# Unsupported type
# ---------------------------------------------------------------------------

class TestUnsupportedType:
    def test_unknown_scalar_raises(self):
        schema = {"type": "struct", "fields": [
            {"name": "x", "type": "unknowntype", "nullable": False, "metadata": {}}
        ]}
        with pytest.raises(ValueError, match="Unsupported scalar type"):
            DataGenerator(schema).generate(1)

    def test_unknown_complex_raises(self):
        schema = {"type": "struct", "fields": [
            {"name": "x", "type": {"type": "union"}, "nullable": False, "metadata": {}}
        ]}
        with pytest.raises(ValueError, match="Unsupported complex type"):
            DataGenerator(schema).generate(1)
