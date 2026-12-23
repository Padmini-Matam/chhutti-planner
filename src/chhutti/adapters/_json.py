"""Shared validation for versioned JSON uploads."""

import json
from typing import Never

from pydantic import BaseModel, ValidationError

SCHEMA_VERSION = 1
MAX_JSON_BYTES = 256 * 1024


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields: dict[str, object] = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("duplicate object field")
        fields[key] = value
    return fields


def _reject_constant(token: str) -> Never:
    raise ValueError(f"{token} is not a JSON value")


def validation_message(error: ValidationError) -> str:
    """Describe invalid fields without echoing the supplied values."""
    return "; ".join(
        f"{'.'.join(map(str, issue['loc'])) or 'document'}: {issue['msg']}"
        for issue in error.errors(include_input=False, include_url=False)
    )


def _check_size(data: bytes, kind: str) -> None:
    if len(data) > MAX_JSON_BYTES:
        raise ValueError(f"{kind} file exceeds the {MAX_JSON_BYTES // 1024} KB size limit")


def write_json(document: BaseModel, *, kind: str, exclude_none: bool = False) -> bytes:
    """Serialize a document that fits the shared limit and passes input validation."""
    data = document.model_dump_json(exclude_none=exclude_none).encode("utf-8")
    _check_size(data, kind)
    try:
        # Revalidate the wire document, including nested fields changed by model_copy or assignment.
        type(document).model_validate_json(data)
    except ValidationError as error:
        raise ValueError(f"Invalid {kind}: {validation_message(error)}") from None
    return data


def read_json[Document: BaseModel](data: bytes, *, kind: str, model: type[Document]) -> Document:
    """Validate an upload's envelope and its typed contents."""
    _check_size(data, kind)

    try:
        contents = data.decode("utf-8")
        header = json.loads(
            contents,
            object_pairs_hook=_unique_fields,
            parse_constant=_reject_constant,
            parse_float=str,
        )
    except (ValueError, RecursionError) as error:
        raise ValueError(f"Invalid JSON: {error}") from None

    if not isinstance(header, dict):
        raise ValueError("Invalid JSON document: expected an object")
    if header.get("kind") != kind:
        raise ValueError(f"Invalid kind: expected {kind!r}")
    version = header.get("schema_version")
    if type(version) is not int or version != SCHEMA_VERSION:
        raise ValueError(f"Unsupported schema_version: expected {SCHEMA_VERSION}")

    try:
        # Strict JSON validation accepts ISO dates and times while preserving the
        # engine models' strictness for JSON numbers and booleans.
        return model.model_validate_json(contents)
    except ValidationError as error:
        raise ValueError(f"Invalid {kind}: {validation_message(error)}") from None
    except TypeError as error:
        raise ValueError(f"Invalid {kind}: {error}") from None
