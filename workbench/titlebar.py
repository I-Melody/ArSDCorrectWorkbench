"""Custom title bar for the frameless window."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget


class TitleBar(QWidget):
    minimized = Signal()
    maximized = Signal()
    closed = Signal()

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("titleBar")
        self.setFixedHeight(40)
        self._drag_pos: QPoint | None = None

        self._title_label = QLabel(title, self)
        self._title_label.setObjectName("titleLabel")
        self._title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self._min_btn = QPushButton("─", self)
        self._min_btn.setObjectName("windowButton")
        self._min_btn.setFixedSize(46, 40)
        self._min_btn.setToolTip("最小化")

        self._max_btn = QPushButton("□", self)
        self._max_btn.setObjectName("windowButton")
        self._max_btn.setFixedSize(46, 40)
        self._max_btn.setToolTip("最大化")

        self._close_btn = QPushButton("✕", self)
        self._close_btn.setObjectName("closeButton")
        self._close_btn.setFixedSize(46, 40)
        self._close_btn.setToolTip("关闭")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._title_label, 1)
        layout.addWidget(self._min_btn)
        layout.addWidget(self._max_btn)
        layout.addWidget(self._close_btn)

        self._min_btn.clicked.connect(self.minimized)
        self._max_btn.clicked.connect(self.maximized)
        self._close_btn.clicked.connect(self.closed)

    def set_title(self, title: str) -> None:
        self._title_label.setText(title)

    def set_maximized_state(self, maximized: bool) -> None:
        self._max_btn.setText("❐" if maximized else "□")

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is None or not (event.buttons() & Qt.MouseButton.LeftButton):
            return
        window = self.window()
        if window.isMaximized():
            return
        delta = event.globalPosition().toPoint() - self._drag_pos
        window.move(window.pos() + delta)
        self._drag_pos = event.globalPosition().toPoint()
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_pos = None
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.maximized.emit()
            event.accept()
