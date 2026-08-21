"""题包 schema model: parsed from the platform's ``scheme`` JSON."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

COMPONENT_VIDEO_SEGMENT = "DtVideoSegment"
COMPONENT_RADIO = "DtRadio"
COMPONENT_CHECKBOX = "DtCheckbox"
COMPONENT_INPUT = "DtInput"
COMPONENT_TEXT = "DtText"

_CONDITION_RE = re.compile(r"#\('([^']+)'\)\.value\s*===\s*'([^']*)'")


@dataclass(frozen=True)
class Option:
    label: str
    value: str


@dataclass(frozen=True)
class ContentField:
    field_id: str
    label: str
    field_name: str
    component_name: str


@dataclass(frozen=True)
class AnswerField:
    field_id: str
    label: str
    component_name: str
    options: tuple[Option, ...] = ()
    required: bool = False
    condition: str | None = None


@dataclass(frozen=True)
class TaskScheme:
    content_fields: tuple[ContentField, ...]
    answer_fields: tuple[AnswerField, ...]


def _parse_options(raw: list | None) -> tuple[Option, ...]:
    if not raw:
        return ()
    return tuple(
        Option(label=item.get("label", ""), value=item.get("value", ""))
        for item in raw
    )


def parse_scheme(raw: dict) -> TaskScheme:
    content_fields = tuple(
        ContentField(
            field_id=item.get("fieldId", ""),
            label=item.get("label", ""),
            field_name=item.get("fieldName", ""),
            component_name=item.get("componentName", ""),
        )
        for item in raw.get("contentList", [])
    )
    answer_fields = tuple(
        AnswerField(
            field_id=item.get("fieldId", ""),
            label=item.get("label", ""),
            component_name=item.get("componentName", ""),
            options=_parse_options(item.get("options")),
            required=bool(item.get("required")),
            condition=item.get("condition"),
        )
        for item in raw.get("answerList", [])
    )
    return TaskScheme(content_fields=content_fields, answer_fields=answer_fields)


def parse_condition(condition: str | None) -> tuple[str, str] | None:
    """Parse a conditional-visibility expression into (controller_field_id, target_value)."""
    if not condition:
        return None
    match = _CONDITION_RE.search(condition)
    if not match:
        return None
    return match.group(1), match.group(2)


def _first_string(value: object) -> str:
    if isinstance(value, list):
        return str(value[0]) if value else ""
    return str(value) if value is not None else ""


def _is_empty(value: object) -> bool:
    return value is None or value == "" or value == []


def _field_visible(
    field: AnswerField,
    answers: dict[str, Any],
    by_id: dict[str, AnswerField],
) -> bool:
    dependency = parse_condition(field.condition)
    if dependency is None:
        return True
    controller_id, target_value = dependency
    controller = by_id.get(controller_id)
    if controller is None:
        return True
    return _first_string(answers.get(controller.label)) == target_value


def serialize_mark_result(
    scheme: TaskScheme, answers: dict[str, Any]
) -> list[dict[str, Any]]:
    """Build the write-form ``markResult`` list from ``{field label: value}`` answers.

    Only answered, visible fields are kept, ordered by ``answerList``; condition-hidden
    fields are omitted entirely (no ``null`` placeholder), matching the save payload.
    """
    by_id = {field.field_id: field for field in scheme.answer_fields}
    result: list[dict[str, Any]] = []
    for field in scheme.answer_fields:
        if not _field_visible(field, answers, by_id):
            continue
        value = answers.get(field.label)
        if _is_empty(value):
            continue
        result.append({"title": field.label, "value": value})
    return result
