"""内容区: read-only fields stacked vertically on the left of each 题目."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QPushButton, QTextEdit, QVBoxLayout, QWidget

from workbench.core.schema import ContentField

ORGANIZE_FIELD_LABEL = "SD复核原因"


class ContentView(QWidget):
    organize_requested = Signal()

    def __init__(
        self,
        fields: tuple[ContentField, ...],
        values: dict[str, str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        for field in fields:
            layout.addWidget(self._build_block(field, values.get(field.field_name, "")), 1)

    def _build_block(self, field: ContentField, text: str) -> QWidget:
        block = QWidget(self)
        block_layout = QVBoxLayout(block)
        block_layout.setContentsMargins(0, 0, 0, 0)
        block_layout.setSpacing(4)

        title = QLabel(field.label, block)
        title.setObjectName("contentTitle")

        body = QTextEdit(block)
        body.setObjectName("contentText")
        body.setReadOnly(True)
        body.setPlainText(text)

        block_layout.addWidget(title)
        block_layout.addWidget(body, 1)

        if field.label == ORGANIZE_FIELD_LABEL:
            button = QPushButton("整理标签", block)
            button.setObjectName("organizeButton")
            button.clicked.connect(self.organize_requested.emit)
            block_layout.addWidget(button)

        return block
