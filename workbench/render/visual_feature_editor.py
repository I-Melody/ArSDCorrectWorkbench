"""视觉特征编辑器: 文本编辑框 + 「添加说话人」按钮 + 弹窗。"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from workbench.core.visual_features import (
    AGES,
    APPEARANCE_PRESETS,
    GENDERS,
    KINDS,
    VisualFeatureEntry,
    format_entries,
    next_index,
    normalize_text,
    parse_entries,
    sort_entries,
)


class VisualFeatureDialog(QDialog):
    """新增一条说话人/唱歌人记录：类型、外貌特征、年龄、性别。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("添加说话人 / 唱歌人")
        self.setModal(True)

        self._kind_combo = QComboBox(self)
        self._kind_combo.addItems(KINDS)

        self._appearance_combo = QComboBox(self)
        self._appearance_combo.setEditable(True)
        for preset in APPEARANCE_PRESETS:
            self._appearance_combo.addItem(preset)
        self._appearance_combo.setCurrentText("")

        self._age_combo = QComboBox(self)
        self._age_combo.addItems(AGES)

        self._gender_combo = QComboBox(self)
        self._gender_combo.addItems(GENDERS)

        form = QFormLayout(self)
        form.addRow("类型", self._kind_combo)
        form.addRow("外貌特征", self._appearance_combo)
        form.addRow("年龄", self._age_combo)
        form.addRow("性别", self._gender_combo)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def result(self) -> tuple[str, str, str, str]:
        return (
            self._kind_combo.currentText(),
            self._appearance_combo.currentText().strip(),
            self._age_combo.currentText(),
            self._gender_combo.currentText(),
        )


class VisualFeatureEditor(QWidget):
    """视觉特征输入：文本框 + 「添加说话人」按钮，自动编号并按规则排序。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._edit = QTextEdit(self)
        self._edit.setMinimumHeight(64)
        self._edit.setMaximumHeight(200)

        self._add_button = QPushButton("添加说话人", self)
        self._add_button.clicked.connect(self._add_entry)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(self._edit)
        layout.addWidget(self._add_button)

    def set_text(self, text: str) -> None:
        self._edit.setPlainText(text)

    def text(self) -> str:
        return normalize_text(self._edit.toPlainText())

    def _add_entry(self) -> None:
        entries = parse_entries(self._edit.toPlainText())
        dialog = VisualFeatureDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        kind, appearance, age, gender = dialog.result()
        index = next_index(entries, kind)
        entries.append(
            VisualFeatureEntry(
                kind=kind, index=index, appearance=appearance, age=age, gender=gender
            )
        )
        self._edit.setPlainText(format_entries(sort_entries(entries)))
