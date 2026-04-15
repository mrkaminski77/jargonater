# jargonater

A Python library that generates random JSON records from an annotated [Spark schema](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/data_types.html).

The schema is standard PySpark JSON format (`StructType.jsonValue()`), extended with an optional `"gen"` key inside each field's `"metadata"` dict. This keeps the template valid as a real Spark schema while providing all the hints needed to generate realistic data.

Output is either a Python `list[dict]` or newline-delimited JSON (NDJSON) written to `stdout`.

---

## Installation

```bash
pip install -e .
```

Requires Python 3.9+. No external runtime dependencies.

---

## Quick start

```python
import json
from jargonater import DataGenerator

schema = json.load(open("my_schema.json"))
gen = DataGenerator(schema)

# Return as a list of dicts
records = gen.generate(count=100)

# Write compact NDJSON to stdout
gen.generate_to_stdout(count=100)

# Write pretty-printed JSON to stdout
gen.generate_to_stdout(count=100, indent=2)

# Write to a file
gen.generate_to_file("output.ndjson", count=100)
gen.generate_to_file("output.json", count=100, indent=2)

# Write to multiple numbered files (100 records each)
paths = gen.generate_to_files("output{n}.json", files=5, count=100)
# → output1.json, output2.json, ..., output5.json

# {n} is inserted automatically if omitted
gen.generate_to_files("output.json", files=5, count=100)
# → output1.json, output2.json, ..., output5.json

# Write to any writable stream
import io
buf = io.StringIO()
gen.generate_to_stream(buf, count=100)
```

---

## Schema format

A jargonater template is a standard Spark struct schema in JSON with `"gen"` hints added to each field's `"metadata"`:

```json
{
  "type": "struct",
  "fields": [
    {
      "name": "id",
      "type": "integer",
      "nullable": false,
      "metadata": {
        "gen": { "min": 1, "max": 999999 }
      }
    },
    {
      "name": "status",
      "type": "string",
      "nullable": true,
      "metadata": {
        "gen": { "values": ["active", "inactive", "pending"], "nullChance": 0.1 }
      }
    }
  ]
}
```

Fields without a `"gen"` key (or with an empty `"metadata"`) are generated using safe defaults for their type.

### Supported Spark types

| Spark type | Python output |
|---|---|
| `byte` | `int` |
| `short` | `int` |
| `integer` | `int` |
| `long` | `int` |
| `float` | `float` |
| `double` | `float` |
| `decimal(P,S)` | `str` (preserves scale, e.g. `"12.50"`) |
| `string` | `str` |
| `boolean` | `bool` |
| `date` | `str` (ISO 8601, e.g. `"2024-03-15"`) |
| `timestamp` | `str` (ISO 8601, e.g. `"2024-03-15T10:30:00"`) |
| `binary` | `str` (base64-encoded) |
| `array` | `list` |
| `map` | `dict` |
| `struct` | `dict` |

---

## Gen hint reference

### Numeric types (`byte`, `short`, `integer`, `long`, `float`, `double`)

```json
{ "min": 0, "max": 100 }
```
```json
{ "values": [1, 2, 4, 8, 16] }
```

### `decimal(P,S)`

```json
{ "min": "0.00", "max": "9999.99" }
```
```json
{ "values": ["1.50", "2.75", "10.00"] }
```

Use strings for bounds to avoid floating-point precision loss.

### `string`

Random alphanumeric string:
```json
{ "minLength": 5, "maxLength": 20 }
```

Enumerated values:
```json
{ "values": ["red", "green", "blue"] }
```

### `boolean`

50/50 by default. To force a distribution:
```json
{ "values": [true, true, false] }
```

### `date`

```json
{ "min": "2020-01-01", "max": "2026-12-31" }
```
```json
{ "values": ["2024-01-01", "2025-06-15"] }
```

### `timestamp`

```json
{ "min": "2020-01-01T00:00:00", "max": "2026-12-31T23:59:59" }
```

### `binary`

Fixed length:
```json
{ "length": 16 }
```

Variable length:
```json
{ "minLength": 8, "maxLength": 32 }
```

### Nullable fields

Any field with `"nullable": true` has a 10% chance of producing `null` by default. Override with `nullChance`:

```json
{ "min": 0, "max": 100, "nullChance": 0.25 }
```

Set `"nullChance": 0.0` to suppress nulls even on a nullable field.

---

## Complex type hints

### `array`

Array cardinality and element generation are controlled together on the array field's `"metadata.gen"`:

```json
{
  "name": "tags",
  "type": { "type": "array", "elementType": "string", "containsNull": false },
  "nullable": false,
  "metadata": {
    "gen": {
      "minItems": 1,
      "maxItems": 5,
      "elementGen": { "values": ["alpha", "beta", "gamma"] }
    }
  }
}
```

| Key | Default | Description |
|---|---|---|
| `minItems` | `1` | Minimum number of elements |
| `maxItems` | `3` | Maximum number of elements |
| `elementGen` | `null` | Gen hint applied to every element (same format as scalar hints) |

### `map`

```json
{
  "name": "properties",
  "type": {
    "type": "map",
    "keyType": "string",
    "valueType": "double",
    "valueContainsNull": false
  },
  "nullable": false,
  "metadata": {
    "gen": {
      "minItems": 1,
      "maxItems": 4,
      "keyGen":   { "values": ["width", "height", "depth"] },
      "valueGen": { "min": 0.0, "max": 100.0 }
    }
  }
}
```

| Key | Default | Description |
|---|---|---|
| `minItems` | `1` | Minimum number of entries |
| `maxItems` | `3` | Maximum number of entries |
| `keyGen` | `null` | Gen hint for map keys (must be a scalar type) |
| `valueGen` | `null` | Gen hint for map values |

Map keys are always coerced to strings in JSON output.

### `struct`

Nested structs need no cardinality hint — just annotate each nested field as normal:

```json
{
  "name": "address",
  "type": {
    "type": "struct",
    "fields": [
      { "name": "city", "type": "string", "nullable": false,
        "metadata": { "gen": { "values": ["New York", "London", "Tokyo"] } } },
      { "name": "zip",  "type": "string", "nullable": false,
        "metadata": { "gen": { "minLength": 5, "maxLength": 5 } } }
    ]
  },
  "nullable": false,
  "metadata": {}
}
```

Arrays of structs work by combining the array cardinality hint with a struct `elementType`:

```json
{
  "name": "events",
  "type": {
    "type": "array",
    "elementType": {
      "type": "struct",
      "fields": [
        { "name": "type",  "type": "string",    "nullable": false,
          "metadata": { "gen": { "values": ["click", "view", "purchase"] } } },
        { "name": "value", "type": "decimal(8,2)", "nullable": true,
          "metadata": { "gen": { "min": "0.00", "max": "999.99", "nullChance": 0.2 } } }
      ]
    },
    "containsNull": false
  },
  "nullable": false,
  "metadata": { "gen": { "minItems": 0, "maxItems": 3 } }
}
```

---

## Generating a schema template from PySpark

If you already have a PySpark `DataFrame` or `StructType`, you can export the base schema and then add `"gen"` hints manually:

```python
import json
from pyspark.sql.types import StructType

schema: StructType = df.schema  # or StructType.fromDDL("...")
print(json.dumps(schema.jsonValue(), indent=2))
```

Paste the output into a file, then add `"gen"` keys to the fields you want to control.

---

## Running tests

```bash
pip install -e ".[dev]"
python -m pytest tests/ -v
```
