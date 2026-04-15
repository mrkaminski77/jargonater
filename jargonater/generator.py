"""
DataGenerator — walks an annotated Spark schema and produces random records.

Schema format: the JSON produced by PySpark's StructType.jsonValue() / schema.json(),
with an optional "gen" key inside each field's "metadata" dict.
"""

from __future__ import annotations

import json
import os
import random
import sys
from typing import IO, Any

from .scalars import generate_scalar
from .complex import generate_struct, generate_array, generate_map

_DEFAULT_NULL_CHANCE = 0.1


class DataGenerator:
    """
    Generate random JSON-compatible dicts from an annotated Spark schema.

    Parameters
    ----------
    schema : dict
        A Spark schema dict with ``{"type": "struct", "fields": [...]}``.
        Each field may carry generation hints in ``metadata["gen"]``.
    """

    def __init__(self, schema: dict) -> None:
        if not isinstance(schema, dict):
            raise TypeError("schema must be a dict")
        if schema.get("type") != "struct" or "fields" not in schema:
            raise ValueError('schema must have {"type": "struct", "fields": [...]}')
        self._schema = schema

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(self, count: int = 1) -> list[dict]:
        """Return *count* randomly generated records as a list of dicts."""
        return [self._generate_record() for _ in range(count)]

    def generate_to_stream(
        self,
        stream: IO[str],
        count: int = 1,
        indent: int | None = None,
    ) -> None:
        """Write *count* records to any writable text stream.

        Parameters
        ----------
        stream:
            Any writable text stream (e.g. ``sys.stdout``, an open file handle,
            or an ``io.StringIO``).
        count:
            Number of records to generate.
        indent:
            ``None`` (default) for compact NDJSON — one JSON object per line.
            Pass an integer (e.g. ``indent=2``) for pretty-printed output.
        """
        for record in self.generate(count):
            stream.write(json.dumps(record, indent=indent) + "\n")

    def generate_to_file(
        self,
        path: str | os.PathLike,
        count: int = 1,
        indent: int | None = None,
        encoding: str = "utf-8",
    ) -> None:
        """Write *count* records to a file at *path* (creates or overwrites).

        Parameters
        ----------
        path:
            Destination file path.
        count:
            Number of records to generate.
        indent:
            ``None`` (default) for compact NDJSON.  Pass an integer for
            pretty-printed output.
        encoding:
            File encoding, default ``"utf-8"``.
        """
        with open(path, "w", encoding=encoding) as fh:
            self.generate_to_stream(fh, count=count, indent=indent)

    def generate_to_files(
        self,
        path_template: str,
        files: int,
        count: int = 1,
        indent: int | None = None,
        encoding: str = "utf-8",
    ) -> list[str]:
        """Write *count* records to each of *files* numbered output files.

        Parameters
        ----------
        path_template:
            A path string containing ``{n}`` which is replaced with the
            1-based file number, e.g. ``"output{n}.json"`` produces
            ``output1.json``, ``output2.json``, …
            If ``{n}`` is absent it is inserted before the file extension
            (or appended if there is no extension).
        files:
            Number of files to create.
        count:
            Records written to each file.
        indent:
            ``None`` (default) for compact NDJSON.  Pass an integer for
            pretty-printed output.
        encoding:
            File encoding, default ``"utf-8"``.

        Returns
        -------
        list[str]
            The paths of the files that were written, in order.
        """
        if files < 1:
            raise ValueError("files must be >= 1")

        if "{n}" not in path_template:
            # Insert {n} before the extension, e.g. "output.json" -> "output{n}.json"
            root, ext = os.path.splitext(path_template)
            path_template = f"{root}{{n}}{ext}"

        written: list[str] = []
        for n in range(1, files + 1):
            path = path_template.format(n=n)
            self.generate_to_file(path, count=count, indent=indent, encoding=encoding)
            written.append(path)
        return written

    def generate_to_stdout(self, count: int = 1, indent: int | None = None) -> None:
        """Write *count* records to ``sys.stdout``.

        Convenience wrapper around :meth:`generate_to_stream`.
        """
        self.generate_to_stream(sys.stdout, count=count, indent=indent)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _generate_record(self) -> dict:
        return generate_struct(self._schema["fields"], self._generate_value)

    def _generate_value(
        self,
        type_node: Any,
        hint: dict | None,
        nullable: bool,
        _contains_null: bool,  # used by callers; nullable governs null chance here
    ) -> Any:
        """
        Recursively generate a value for *type_node*.

        type_node is either:
          - a string  → scalar type name (e.g. "integer", "string", "decimal(10,2)")
          - a dict    → complex type with a "type" key ("struct", "array", "map")
        """
        # Apply null chance before generating
        if nullable:
            null_chance = (hint or {}).get("nullChance", _DEFAULT_NULL_CHANCE)
            if random.random() < null_chance:
                return None

        if isinstance(type_node, str):
            return generate_scalar(type_node, hint)

        if isinstance(type_node, dict):
            kind = type_node.get("type", "").lower()

            if kind == "struct":
                return generate_struct(type_node["fields"], self._generate_value)

            if kind == "array":
                element_type = type_node["elementType"]
                contains_null = type_node.get("containsNull", True)
                return generate_array(element_type, contains_null, hint, self._generate_value)

            if kind == "map":
                key_type = type_node["keyType"]
                value_type = type_node["valueType"]
                value_contains_null = type_node.get("valueContainsNull", True)
                return generate_map(
                    key_type, value_type, value_contains_null, hint, self._generate_value
                )

            raise ValueError(f"Unsupported complex type: {kind!r}")

        raise ValueError(f"Unexpected type node: {type_node!r}")
