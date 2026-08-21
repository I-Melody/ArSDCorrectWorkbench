"""Application logging: per-run log files under `<root>/log/` with rotation.

Each log line is formatted ``<时间戳>[<重要性>]<内容>``. Errors (错误) and
exceptions (异常) are always recorded; important events (信息) are only recorded
while ``error_log_mode`` is disabled. :meth:`AppLogger.save_error_log` exports the
current session's 错误/异常 lines to a separate file in the root directory.
"""

from __future__ import annotations

import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path

from app_paths import export_dir

LOG_DIR_NAME = "log"
MAX_LOG_FILES = 5

_REPO_ROOT = export_dir()


class LogLevel:
    """重要性 labels embedded in each log line."""

    INFO = "信息"
    ERROR = "错误"
    EXCEPTION = "异常"


class AppLogger:
    """Writes timestamped log lines to a per-run file and rotates old files."""

    def __init__(
        self,
        root_dir: Path | str = _REPO_ROOT,
        error_log_mode: bool = False,
    ) -> None:
        self._root = Path(root_dir)
        self._log_dir = self._root / LOG_DIR_NAME
        self._error_log_mode = bool(error_log_mode)
        self._lock = threading.Lock()
        self._session: list[tuple[str, str]] = []

        self._log_dir.mkdir(parents=True, exist_ok=True)
        self._file_path = self._log_dir / f"{datetime.now():%Y%m%d_%H%M%S}.log"
        try:
            self._file_path.touch(exist_ok=True)
        except OSError as exc:
            print(f"[日志] 无法创建日志文件: {exc}", file=sys.stderr)
        self._prune_old_logs()

    # -- configuration ----------------------------------------------------

    @property
    def root_dir(self) -> Path:
        return self._root

    @property
    def log_dir(self) -> Path:
        return self._log_dir

    @property
    def error_log_mode(self) -> bool:
        return self._error_log_mode

    def set_error_log_mode(self, enabled: bool) -> None:
        self._error_log_mode = bool(enabled)

    # -- logging ----------------------------------------------------------

    def info(self, message: str) -> None:
        if self._error_log_mode:
            return
        self._write(LogLevel.INFO, message)

    def error(self, message: str) -> None:
        self._write(LogLevel.ERROR, message)

    def exception(self, message: str, exc_info=None) -> None:
        text = message
        if exc_info is not None:
            text += "\n" + "".join(traceback.format_exception(*exc_info)).rstrip("\n")
        self._write(LogLevel.EXCEPTION, text)

    # -- persistence ------------------------------------------------------

    @property
    def error_count(self) -> int:
        """Number of 错误/异常 lines recorded in this session."""
        with self._lock:
            return sum(
                1
                for level, _ in self._session
                if level in (LogLevel.ERROR, LogLevel.EXCEPTION)
            )

    def save_error_log(self) -> Path:
        """Export this session's 错误/异常 lines to `<root>/错误日志<时间>.txt`.

        Writes a placeholder line instead of an empty file when no errors were
        recorded this session.
        """
        lines = [
            line
            for level, line in self._session
            if level in (LogLevel.ERROR, LogLevel.EXCEPTION)
        ]
        content = (
            "\n".join(lines) + "\n" if lines else "本次运行无错误/异常\n"
        )
        destination = self._unique_path(
            self._root / f"错误日志{datetime.now():%Y%m%d_%H%M%S}.txt"
        )
        destination.write_text(content, encoding="utf-8")
        return destination

    # -- internals --------------------------------------------------------

    def _write(self, level: str, message: str) -> None:
        line = f"{datetime.now():%Y-%m-%d %H:%M:%S}[{level}]{message}"
        with self._lock:
            self._session.append((level, line))
            try:
                with self._file_path.open("a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
            except OSError as exc:
                print(f"[日志] 写入日志文件失败: {exc}", file=sys.stderr)

    def _prune_old_logs(self) -> None:
        files = sorted(self._log_dir.glob("*.log"), key=lambda p: p.name)
        for old in files[: max(0, len(files) - MAX_LOG_FILES)]:
            try:
                old.unlink()
            except OSError as exc:
                print(f"[日志] 清理旧日志失败: {exc}", file=sys.stderr)

    @staticmethod
    def _unique_path(path: Path) -> Path:
        if not path.exists():
            return path
        stem, suffix = path.stem, path.suffix
        index = 1
        while True:
            candidate = path.with_name(f"{stem}_{index}{suffix}")
            if not candidate.exists():
                return candidate
            index += 1


_logger: AppLogger | None = None
_logger_lock = threading.Lock()


def get_logger() -> AppLogger:
    """Return the process-wide :class:`AppLogger`, creating it on first use."""
    global _logger
    if _logger is None:
        with _logger_lock:
            if _logger is None:
                _logger = AppLogger()
    return _logger
