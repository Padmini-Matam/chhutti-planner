"""Read and validate bounded rule-pack YAML files."""

from collections.abc import Hashable
from decimal import Decimal, DecimalException, localcontext
from pathlib import Path
from typing import BinaryIO

import yaml
from pydantic import ValidationError
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode, ScalarNode

from chhutti.engine.models import RulePack

MAX_RULE_PACK_BYTES = 64 * 1024
_MERGE_KEY = object()


class _StrictRulePackLoader(yaml.SafeLoader):
    def __init__(self, stream: bytes) -> None:
        super().__init__(stream)
        self._checked_mappings: set[MappingNode] = set()

    def flatten_mapping(self, node: MappingNode) -> None:
        """Check explicit keys before expanding merges and their allowed overrides."""
        if node not in self._checked_mappings:
            keys: set[Hashable] = set()
            for key_node, _ in node.value:
                if key_node.tag == "tag:yaml.org,2002:merge":
                    key = _MERGE_KEY
                elif key_node.tag == "tag:yaml.org,2002:value":
                    key = self.construct_scalar(key_node)
                else:
                    key = self.construct_object(key_node)
                if not isinstance(key, Hashable):
                    raise ConstructorError(
                        "while constructing a mapping",
                        node.start_mark,
                        "found unhashable key",
                        key_node.start_mark,
                    )
                if key in keys:
                    label = "<<" if key is _MERGE_KEY else key
                    raise ConstructorError(
                        "while constructing a mapping",
                        node.start_mark,
                        f"found duplicate key {label!r}",
                        key_node.start_mark,
                    )
                keys.add(key)
            self._checked_mappings.add(node)
        super().flatten_mapping(node)

    def construct_decimal(self, node: ScalarNode) -> Decimal:
        """Read a YAML float without creating a binary float."""
        scalar = self.construct_scalar(node)
        value = scalar.replace("_", "")
        if value.lower().lstrip("+-") in (".inf", ".nan"):
            raise ConstructorError(
                None, None, f"expected a finite decimal, got {scalar!r}", node.start_mark
            )
        try:
            if ":" in value:
                # YAML 1.1 also allows base-60 float literals.
                with localcontext() as context:
                    context.prec = len(value) + 1
                    number = Decimal(0)
                    for part in value.lstrip("+-").split(":"):
                        number = number * 60 + Decimal(part)
                if value.startswith("-"):
                    number = number.copy_negate()
            else:
                number = Decimal(value)
        except DecimalException as error:
            raise ConstructorError(
                None, None, f"invalid decimal {scalar!r}", node.start_mark
            ) from error
        if not number.is_finite():
            raise ConstructorError(
                None, None, f"expected a finite decimal, got {scalar!r}", node.start_mark
            )
        return number


_StrictRulePackLoader.add_constructor(
    "tag:yaml.org,2002:float", _StrictRulePackLoader.construct_decimal
)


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
        values = yaml.load(contents, Loader=_StrictRulePackLoader)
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
