"""标注会话管理：建立/复用会话并定时心跳，避免保存/提交因会话过期返回 403。"""

from __future__ import annotations

from PySide6.QtCore import QObject, QTimer

from workbench import bridge
from workbench.core.logger import get_logger

_SESSION_URL = "/api/v1/label/center/{subtask_id}/session"
_TIMER_URL = "/api/v1/label/center/timer"
_HEARTBEAT_MS = 30_000


class LabelSessionManager(QObject):
    """Maintains a session per subTask and keeps it alive via periodic heartbeats."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._view = None
        self._base_url = ""
        self._sessions: dict[str, str] = {}

        self._timer = QTimer(self)
        self._timer.setInterval(_HEARTBEAT_MS)
        self._timer.timeout.connect(self._heartbeat)
        self._timer.start()

    def configure(self, view, base_url: str) -> None:
        """(Re)bind the session manager to the current browser and origin."""
        self._view = view
        self._base_url = base_url
        self._sessions.clear()

    def ensure(self, subtask_id: str) -> str:
        """Return the session id for ``subtask_id``, creating it if needed."""
        session_id = self._sessions.get(subtask_id)
        if session_id:
            return session_id
        if self._view is None or not self._base_url:
            raise RuntimeError("标注会话未初始化")
        response = bridge.post_form(
            self._view,
            self._abs(_SESSION_URL.format(subtask_id=subtask_id)),
            {"subTaskId": subtask_id},
        )
        session_id = response.get("data") if isinstance(response, dict) else None
        if not isinstance(session_id, str) or not session_id:
            raise RuntimeError("创建会话失败")
        self._sessions[subtask_id] = session_id
        return session_id

    def clear(self, subtask_id: str) -> None:
        self._sessions.pop(subtask_id, None)

    def _heartbeat(self) -> None:
        if self._view is None or not self._base_url or not self._sessions:
            return
        if bridge.is_busy():
            return  # 避免与正在进行的请求（保存/提交等）竞争同一结果槽
        for session_id in list(self._sessions.values()):
            try:
                bridge.post_form(
                    self._view,
                    self._abs(_TIMER_URL),
                    {"sessionId": session_id},
                )
            except Exception as exc:
                # 心跳失败不致命，降级记录
                get_logger().info(f"会话心跳失败: {exc}")

    def _abs(self, path: str) -> str:
        return self._base_url.rstrip("/") + path


_manager: LabelSessionManager | None = None


def get_session_manager() -> LabelSessionManager:
    global _manager
    if _manager is None:
        _manager = LabelSessionManager()
    return _manager
