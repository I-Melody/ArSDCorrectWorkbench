"""内容区: read-only fields stacked vertically on the left of each 题目."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QTextEdit, QVBoxLayout, QWidget

from workbench.core.schema import ContentField


class ContentView(QWidget):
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
        return block
