"""工作台 tab: bottom-tabbed view of 题目 (data items)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from workbench.core.schema import TaskScheme
from workbench.core.taskpack import TaskPack
from workbench.render.task_item_view import TaskItemView
from workbench.render.video_area import pause_active_video


class WorkbenchPage(QWidget):
    save_all_requested = Signal()
    submit_all_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scheme: TaskScheme | None = None
        self._views: list[TaskItemView] = []
        self._tabs = QTabWidget(self)
        self._tabs.setObjectName("workbenchTabs")
        self._tabs.setTabPosition(QTabWidget.TabPosition.South)
        self._tabs.setDocumentMode(True)
        self._tabs.currentChanged.connect(self._on_tab_changed)

        self._empty = QLabel("尚未加载题包，请先在「浏览器」页登录并点击「解析」", self)
        self._empty.setObjectName("workbenchEmpty")
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._action_message = QLabel("", self)
        self._action_message.setObjectName("actionMessage")
        self._action_message.setWordWrap(True)

        self._save_button = QPushButton("保存", self)
        self._save_button.setObjectName("saveButton")
        self._save_button.setToolTip("保存全部题目的标注结果")
        self._save_button.clicked.connect(self.save_all_requested)

        self._submit_button = QPushButton("提交", self)
        self._submit_button.setObjectName("submitButton")
        self._submit_button.setToolTip("保存全部题目并提交任务")
        self._submit_button.clicked.connect(self.submit_all_requested)

        button_bar = QHBoxLayout()
        button_bar.setContentsMargins(8, 4, 8, 4)
        button_bar.setSpacing(8)
        button_bar.addWidget(self._action_message, 1)
        button_bar.addStretch(1)
        button_bar.addWidget(self._save_button)
        button_bar.addWidget(self._submit_button)

        self._status = QLabel("", self)
        self._status.setObjectName("workbenchStatus")
        self._status.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._tabs, 1)
        layout.addWidget(self._empty)
        layout.addLayout(button_bar)
        layout.addWidget(self._status)

        self._tabs.hide()

    @property
    def scheme(self) -> TaskScheme | None:
        return self._scheme

    def set_items(self, scheme: TaskScheme, packs: list[TaskPack]) -> None:
        self._scheme = scheme
        self._views = []
        while self._tabs.count():
            self._tabs.removeTab(0)
        for index, pack in enumerate(packs, 1):
            view = TaskItemView(scheme, pack)
            self._views.append(view)
            self._tabs.addTab(view, f"题目 {index}")

        has_items = bool(packs)
        self._tabs.setVisible(has_items)
        self._empty.setVisible(not has_items)
        self._on_tab_changed(self._tabs.currentIndex())

    def show_status(self, message: str) -> None:
        self._status.setText(message)

    def set_saving(self, busy: bool, error: bool = False) -> None:
        self._set_action_state(self._save_button, "保存", busy, error)

    def set_submitting(self, busy: bool, error: bool = False) -> None:
        self._set_action_state(self._submit_button, "提交", busy, error)

    def show_action_message(self, message: str, error: bool = False) -> None:
        self._action_message.setText(message)
        self._action_message.setProperty("error", error)
        self._repolish(self._action_message)

    def _set_action_state(
        self, button: QPushButton, label: str, busy: bool, error: bool
    ) -> None:
        if busy:
            button.setText(f"{label}中…")
            button.setProperty("error", False)
            self._save_button.setEnabled(False)
            self._submit_button.setEnabled(False)
        else:
            button.setText(f"{label}失败" if error else label)
            button.setProperty("error", error)
            self._save_button.setEnabled(True)
            self._submit_button.setEnabled(True)
        self._repolish(button)
        button.repaint()

    @staticmethod
    def _repolish(widget: QWidget) -> None:
        style = widget.style()
        style.unpolish(widget)
        style.polish(widget)

    def packs(self) -> list[TaskPack]:
        return [view.pack for view in self._views]

    def all_items(self) -> list[tuple[TaskPack, dict]]:
        """All 题目 with their current (edited) answers, for bulk save/submit."""
        return [(view.pack, view.current_answers()) for view in self._views]

    def _on_tab_changed(self, index: int) -> None:
        pause_active_video()
        if 0 <= index < self._tabs.count():
            widget = self._tabs.widget(index)
            if hasattr(widget, "ensure_video_loaded"):
                widget.ensure_video_loaded()
