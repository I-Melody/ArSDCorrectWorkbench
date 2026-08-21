"""题包回写：把标注结果映射回平台 REST API（保存答案 / 提交任务）。"""

from __future__ import annotations

import time
from typing import Any

from PySide6.QtWebEngineWidgets import QWebEngineView

from workbench import bridge
from workbench.core.schema import TaskScheme, serialize_mark_result
from workbench.core.taskpack import TaskPack
from workbench.session import get_session_manager

_SAVE_URL = "/api/v1/label/center/subTask/{subtask_id}/data"
_COMMIT_URL = "/api/v1/label/center/subTask/{subtask_id}/commit"


def save_answer(
    view: QWebEngineView,
    base_url: str,
    scheme: TaskScheme,
    pack: TaskPack,
    answers: dict[str, Any],
) -> list[dict[str, Any]]:
    """Save the current answers and return the written ``markResult`` list.

    ``answers`` holds the freshly edited fields (write-form values); they are merged
    over ``pack.answers`` so unedited fields (e.g. the video segment) are preserved.
    """
    merged = dict(pack.answers)
    merged.update(answers)
    mark_result = serialize_mark_result(scheme, merged)

    subtask_id = _subtask_id(pack)
    get_session_manager().ensure(subtask_id)  # 保存前确保会话有效，避免 403

    item = dict(pack.raw)
    if not item.get("subTaskId"):
        item["subTaskId"] = _as_int(subtask_id)
    result = dict(item.get("result") or {})
    result["markResult"] = mark_result
    item["result"] = result

    bridge.post_json(
        view,
        _abs(base_url, _SAVE_URL.format(subtask_id=subtask_id)),
        {"dataList": [item], "timestamp": int(time.time() * 1000)},
    )
    return mark_result


def commit_task(view: QWebEngineView, base_url: str, pack: TaskPack) -> None:
    """Finalize the task: reuse the session, then commit with its ``Labelsessionid``."""
    subtask_id = _subtask_id(pack)
    session_id = get_session_manager().ensure(subtask_id)
    bridge.post_json(
        view,
        _abs(base_url, _COMMIT_URL.format(subtask_id=subtask_id)),
        {"subTaskId": subtask_id},
        headers={"Labelsessionid": session_id},
    )
    get_session_manager().clear(subtask_id)


def _abs(base_url: str, path: str) -> str:
    return base_url.rstrip("/") + path


def _subtask_id(pack: TaskPack) -> str:
    subtask_id = pack.subtask_id or str((pack.raw or {}).get("subTaskId") or "")
    if not subtask_id:
        raise RuntimeError("题包缺少 subTaskId")
    return subtask_id


def _as_int(value: str):
    try:
        return int(value)
    except (TypeError, ValueError):
        return value
