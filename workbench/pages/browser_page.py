"""浏览器 tab: embedded browser for login/navigation; triggers task parsing."""

from __future__ import annotations

from PySide6.QtCore import QTimer, QUrl, Signal
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from workbench import bridge
from workbench.core.loader import TASKS_URL
from workbench.webprofile import get_profile


class ContextMenuWebView(QWebEngineView):
    """Embedded browser with an extra right-click "ID解析" action on selections."""

    parse_selection = Signal(str)  # selected text (a candidate subTaskId)

    def contextMenuEvent(self, event) -> None:  # noqa: N802 (Qt override)
        menu = QMenu(self)
        page = self.page()

        for web_action in (
            QWebEnginePage.WebAction.Back,
            QWebEnginePage.WebAction.Forward,
            QWebEnginePage.WebAction.Reload,
        ):
            action = page.action(web_action)
            if action is not None:
                menu.addAction(action)

        menu.addSeparator()
        copy_action = page.action(QWebEnginePage.WebAction.Copy)
        if copy_action is not None:
            menu.addAction(copy_action)

        selected = self.selectedText().strip()
        menu.addSeparator()
        parse_action = menu.addAction("ID解析")
        parse_action.setEnabled(bool(selected) and selected.isdigit())

        chosen: list[str] = []
        if parse_action.isEnabled():
            parse_action.triggered.connect(
                lambda _checked=False: chosen.append(selected)
            )

        menu.exec(event.globalPos())

        # Emit only after the menu closes AND after this event handler returns:
        # a blocking JS fetch must not run inside the context-menu event (the
        # renderer can't deliver the runJavaScript callback until it returns).
        if chosen:
            text = chosen[0]
            QTimer.singleShot(0, lambda t=text: self.parse_selection.emit(t))


class ParseByIdDialog(QDialog):
    """输入任务 ID / 子任务 ID，直接调用 API 解析（免打开任务页）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("按 ID 解析任务")
        self.setModal(True)

        self._task_edit = QLineEdit(self)
        self._task_edit.setPlaceholderText("可选")
        self._subtask_edit = QLineEdit(self)
        self._subtask_edit.setPlaceholderText("必填")

        form = QFormLayout(self)
        form.addRow("任务 ID", self._task_edit)
        form.addRow("子任务 ID", self._subtask_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def task_id(self) -> str:
        return self._task_edit.text().strip()

    def subtask_id(self) -> str:
        return self._subtask_edit.text().strip()


class BrowserPage(QWidget):
    """Login/navigation surface. UI only — parsing is delegated via signals."""

    parse_requested = Signal(str)
    parse_by_id_requested = Signal(str, str)  # taskId, subTaskId
    load_snapshot_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.view = ContextMenuWebView(self)
        self.view.setPage(bridge.LoggingWebPage(get_profile(), self.view))
        self.view.parse_selection.connect(self._parse_selection)

        self._url_bar = QLineEdit(self)
        self._url_bar.setPlaceholderText("输入网址后回车…")
        self._url_bar.returnPressed.connect(self._navigate)

        back_button = QPushButton("←", self)
        back_button.setToolTip("后退")
        back_button.clicked.connect(self.view.back)

        forward_button = QPushButton("→", self)
        forward_button.setToolTip("前进")
        forward_button.clicked.connect(self.view.forward)

        reload_button = QPushButton("↻", self)
        reload_button.setToolTip("刷新")
        reload_button.clicked.connect(self.view.reload)

        parse_button = QPushButton("解析", self)
        parse_button.setToolTip("解析当前任务页并转入工作台")
        parse_button.clicked.connect(self._emit_parse)

        parse_id_button = QPushButton("ID解析", self)
        parse_id_button.setToolTip("输入任务 ID / 子任务 ID 直接解析（免打开任务页）")
        parse_id_button.clicked.connect(self._emit_parse_by_id)

        self._snapshot_button = QPushButton("从快照加载", self)
        self._snapshot_button.setToolTip("从本地抓取快照离线加载（无需登录）")
        self._snapshot_button.clicked.connect(self.load_snapshot_requested)

        toolbar = QWidget(self)
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(6, 6, 6, 6)
        toolbar_layout.setSpacing(4)
        toolbar_layout.addWidget(back_button)
        toolbar_layout.addWidget(forward_button)
        toolbar_layout.addWidget(reload_button)
        toolbar_layout.addWidget(self._url_bar, 1)
        toolbar_layout.addWidget(parse_button)
        toolbar_layout.addWidget(parse_id_button)
        toolbar_layout.addWidget(self._snapshot_button)

        self._status = QLabel("", self)
        self._status.setObjectName("browserStatus")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(toolbar)
        layout.addWidget(self.view, 1)
        layout.addWidget(self._status)

        self.view.urlChanged.connect(self._on_url_changed)
        self.view.setUrl(QUrl(TASKS_URL))

    def current_url(self) -> str:
        return self.view.url().toString()

    def set_offline_button_visible(self, visible: bool) -> None:
        self._snapshot_button.setVisible(visible)

    def show_status(self, message: str) -> None:
        self._status.setText(message)

    def navigate(self, url: str) -> None:
        self.view.setUrl(QUrl(url))

    def _navigate(self) -> None:
        text = self._url_bar.text().strip()
        if not text:
            return
        if "://" not in text:
            text = "https://" + text
        self.view.setUrl(QUrl(text))

    def _on_url_changed(self, url: QUrl) -> None:
        self._url_bar.setText(url.toString())

    def _emit_parse(self) -> None:
        self.parse_requested.emit(self.current_url())

    def _emit_parse_by_id(self) -> None:
        dialog = ParseByIdDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        subtask_id = dialog.subtask_id()
        if not subtask_id:
            self.show_status("请输入子任务 ID")
            return
        self.parse_by_id_requested.emit(dialog.task_id(), subtask_id)

    def _parse_selection(self, text: str) -> None:
        self.parse_by_id_requested.emit("", text)
