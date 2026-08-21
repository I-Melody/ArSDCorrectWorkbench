"""Convert platform task payloads into workbench models (UI-free)."""

from __future__ import annotations

from urllib.parse import parse_qs, quote, urlparse

from workbench.core.schema import TaskScheme, parse_scheme
from workbench.core.taskpack import TaskPack

_FILTER = '{"questions":[],"dataStatus":"ALL","questionsQueryConditions":"AND"}'

TASKS_URL = "https://www.skyvendorise.com/skyvendor/dashboard/annotation/tasks"


def extract_subtask_id(url: str) -> str | None:
    query = parse_qs(urlparse(url).query)
    values = query.get("subTaskId")
    return values[0] if values else None


def extract_origin(url: str) -> str:
    """Return the ``scheme://host`` origin (used to resolve API paths absolutely)."""
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else ""


def build_data_url(subtask_id: str) -> str:
    return (
        f"/api/v1/label/center/subTask/{subtask_id}/data"
        f"?page=1&pageSize=10&filterPassedVote=false&filter={quote(_FILTER, safe='')}"
    )


def parse_subtask_data(data: dict) -> tuple[TaskScheme, list[TaskPack]]:
    """Build (scheme, packs) from a ``subTask data`` response's ``data`` payload."""
    scheme_raw = (data.get("template") or {}).get("scheme") or {}
    scheme = parse_scheme(scheme_raw)
    payload_subtask_id = str(data.get("id") or "")

    data_list = data.get("dataList") or []
    packs = [
        TaskPack(
            data_id=item.get("dataId", ""),
            content={
                field.field_name: (item.get("data") or {}).get(field.field_name, "")
                for field in scheme.content_fields
            },
            video_url=(item.get("data") or {}).get("oss_path", ""),
            answers=_parse_mark_result((item.get("result") or {}).get("markResult")),
            subtask_id=str(item.get("subTaskId") or payload_subtask_id),
            raw=item,
        )
        for item in data_list
    ]
    return scheme, packs


def _parse_mark_result(mark_result: object) -> dict[str, object]:
    """Map a markResult list to ``{title: value}``, skipping null entries."""
    out: dict[str, object] = {}
    if not isinstance(mark_result, list):
        return out
    for entry in mark_result:
        if not isinstance(entry, dict):
            continue
        title = entry.get("title")
        if title is not None:
            out[title] = entry.get("value")
    return out
