"""运行时路径辅助 — 兼容 PyInstaller 冻结打包。

只读的捆绑数据（如 JS 文件）在打包后位于 ``sys._MEIPASS``；可写数据
（日志 / 快照 / 错误日志导出）在开发时位于仓库根目录，打包后迁移到
每用户目录 ``~/.sd_workbench``。
"""

from __future__ import annotations

import sys
from pathlib import Path

_APP_DATA = Path.home() / ".sd_workbench"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _repo_root() -> Path:
    return Path(__file__).resolve().parent


def data_dir() -> Path:
    """每用户应用数据目录（设置/缓存/浏览器登录态，始终在用户主目录下）。"""
    return _APP_DATA


def js_dir() -> Path:
    """捆绑的 JS 注入脚本目录（只读）。"""
    if is_frozen():
        return Path(sys._MEIPASS) / "web_analyse_util" / "js"
    return _repo_root() / "web_analyse_util" / "js"


def snapshots_dir() -> Path:
    """页面快照目录（可写）。"""
    if is_frozen():
        return _APP_DATA / "snapshots"
    return _repo_root() / "web_analyse_util" / "snapshots"


def log_dir() -> Path:
    """运行日志目录（可写）。"""
    if is_frozen():
        return _APP_DATA / "log"
    return _repo_root() / "log"


def export_dir() -> Path:
    """错误日志导出目录（可写）。"""
    if is_frozen():
        return _APP_DATA
    return _repo_root()
