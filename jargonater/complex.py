"""
Generators for Spark complex types: struct, array, map.

All generators receive a `generate_value` callable — the engine's central
dispatch function — so complex types can contain other complex types.
"""

from __future__ import annotations

import random
from typing import Any, Callable

# Signature: generate_value(type_node, hint, nullable, contains_null) -> Any
GenerateValueFn = Callable[[Any, dict | None, bool, bool], Any]


def generate_struct(
    fields: list[dict],
    generate_value: GenerateValueFn,
) -> dict:
    """
    Build a dict from a list of StructField dicts.

    Each field dict has at minimum:
      { "name": str, "type": str|dict, "nullable": bool, "metadata": dict }
    """
    result = {}
    for field in fields:
        name: str = field["name"]
        type_node = field["type"]
        nullable: bool = field.get("nullable", True)
        gen_hint: dict | None = (field.get("metadata") or {}).get("gen")
        result[name] = generate_value(type_node, gen_hint, nullable, False)
    return result


def generate_array(
    element_type: Any,
    contains_null: bool,
    gen_hint: dict | None,
    generate_value: GenerateValueFn,
) -> list:
    """
    Build a list of generated elements.

    gen_hint keys consumed here:
      minItems   (int, default 1)
      maxItems   (int, default 3)
      elementGen (dict | None) — hint forwarded to each element
    """
    h = gen_hint or {}
    min_items = int(h.get("minItems", 1))
    max_items = int(h.get("maxItems", 3))
    count = random.randint(min_items, max(min_items, max_items))
    element_hint: dict | None = h.get("elementGen")

    return [
        generate_value(element_type, element_hint, contains_null, False)
        for _ in range(count)
    ]


def generate_map(
    key_type: str,
    value_type: Any,
    value_contains_null: bool,
    gen_hint: dict | None,
    generate_value: GenerateValueFn,
) -> dict:
    """
    Build a dict with generated keys and values.

    gen_hint keys consumed here:
      minItems  (int, default 1)
      maxItems  (int, default 3)
      keyGen    (dict | None) — hint for key generation (key_type must be scalar)
      valueGen  (dict | None) — hint for value generation
    """
    h = gen_hint or {}
    min_items = int(h.get("minItems", 1))
    max_items = int(h.get("maxItems", 3))
    count = random.randint(min_items, max(min_items, max_items))
    key_hint: dict | None = h.get("keyGen")
    value_hint: dict | None = h.get("valueGen")

    result = {}
    attempts = 0
    while len(result) < count and attempts < count * 10:
        attempts += 1
        # Map keys are always scalars in Spark; nullable=False for keys
        key = generate_value(key_type, key_hint, False, False)
        # Keys must be strings in JSON; coerce
        str_key = str(key)
        if str_key in result:
            continue
        result[str_key] = generate_value(value_type, value_hint, value_contains_null, False)
    return result
