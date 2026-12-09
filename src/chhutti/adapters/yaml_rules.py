"""Read and validate bounded rule-pack YAML files."""

from decimal import Decimal
from pathlib import Path
from typing import BinaryIO

import yaml
from pydantic import ValidationError

from chhutti.engine.models import RulePack

MAX_RULE_PACK_BYTES = 64 * 1024


def _convert_floats(value: object, seen: set[int]) -> object:
    """Normalize floats in place and visit shared YAML containers only once."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, (dict, list)) and id(value) not in seen:
        seen.add(id(value))
        keys = value.keys() if isinstance(value, dict) else range(len(value))
        for key in keys:
            value[key] = _convert_floats(value[key], seen)
    return value


def load_rule_pack(source: str | Path | BinaryIO) -> RulePack:
    """Load a preset path or binary upload, raising ValueError on invalid input."""
    try:
        if isinstance(source, (str, Path)):
            with Path(source).open("rb") as file:
                contents = file.read(MAX_RULE_PACK_BYTES + 1)
        else:
            contents = source.read(MAX_RULE_PACK_BYTES + 1)
    except (OSError, ValueError) as error:
        raise ValueError(f"Could not read rule pack: {error}") from error

    if len(contents) > MAX_RULE_PACK_BYTES:
        raise ValueError("Rule pack exceeds the 64 KB size limit")

    try:
        values = _convert_floats(yaml.safe_load(contents), set())
    except (yaml.YAMLError, ValueError, RecursionError) as error:
        raise ValueError(f"Invalid rule pack YAML: {error}") from error

    try:
        return RulePack.model_validate(values)
    except ValidationError as error:
        messages = []
        for issue in error.errors(include_input=False, include_url=False):
            field = ".".join(map(str, issue["loc"])) or "rule pack"
            messages.append(f"{field}: {issue['msg']}")
        raise ValueError("\n".join(messages)) from error
