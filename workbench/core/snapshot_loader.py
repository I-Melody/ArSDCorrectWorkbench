"""Load the latest scrape snapshot's data into workbench models."""

from __future__ import annotations

import json
from pathlib import Path

from app_paths import snapshots_dir
from workbench.core.loader import extract_origin, parse_subtask_data
from workbench.core.logger import get_logger
from workbench.core.schema import TaskScheme
from workbench.core.taskpack import TaskPack

SNAPSHOTS_DIR = snapshots_dir()


class SnapshotNotFoundError(FileNotFoundError):
    """Raised when no usable snapshot data can be located."""


def _latest_snapshot_dir() -> Path | None:
    if not SNAPSHOTS_DIR.exists():
        return None
    dirs = [p for p in SNAPSHOTS_DIR.iterdir() if p.is_dir()]
    if not dirs:
        return None
    return max(dirs, key=lambda p: p.name)


def _entries(snapshot_dir: Path) -> list[dict]:
    network_file = snapshot_dir / "network.json"
    if not network_file.exists():
        return []
    try:
        raw = json.loads(network_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        get_logger().info(f"快照 network.json 解析失败: {exc}")
        return []
    return raw if isinstance(raw, list) else []


def _find_data(entries: list[dict], url_fragment: str, method: str) -> dict | None:
    for entry in entries:
        if entry.get("method") != method:
            continue
        if url_fragment not in entry.get("url", ""):
            continue
        body = entry.get("responseBody", "")
        if not body:
            continue
        try:
            payload = json.loads(body)
        except json.JSONDecodeError as exc:
            get_logger().info(f"快照网络记录 body 解析失败: {exc}")
            continue
        data = payload.get("data")
        if isinstance(data, dict):
            return data
    return None


def load_latest() -> tuple[TaskScheme, list[TaskPack]]:
    snapshot_dir = _latest_snapshot_dir()
    if snapshot_dir is None:
        raise SnapshotNotFoundError("未找到快照目录")
    entries = _entries(snapshot_dir)
    if not entries:
        raise SnapshotNotFoundError(f"快照缺少 network.json: {snapshot_dir}")

    sub_data = _find_data(entries, "/data?", "GET")
    if sub_data is None:
        raise SnapshotNotFoundError("快照中未找到题目数据（subTask data 响应）")

    scheme, packs = parse_subtask_data(sub_data)
    if not packs:
        raise SnapshotNotFoundError("快照中题目列表为空")
    return scheme, packs


def latest_origin() -> str:
    """Origin of the page a snapshot was taken from (empty if unavailable)."""
    snapshot_dir = _latest_snapshot_dir()
    if snapshot_dir is None:
        return ""
    meta_file = snapshot_dir / "meta.json"
    if not meta_file.exists():
        return ""
    try:
        raw = json.loads(meta_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        get_logger().info(f"快照 meta.json 解析失败: {exc}")
        return ""
    return extract_origin(raw.get("url", ""))
