"""回答区: answer field widgets (radio / checkbox / input) + conditional visibility."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from workbench.core.schema import (
    COMPONENT_CHECKBOX,
    COMPONENT_INPUT,
    COMPONENT_RADIO,
    COMPONENT_VIDEO_SEGMENT,
    AnswerField,
    Option,
    parse_condition,
)
from workbench.core.visual_features import VISUAL_FEATURE_LABEL
from workbench.render.visual_feature_editor import VisualFeatureEditor


def _first_string(value: object) -> str:
    if isinstance(value, list):
        return str(value[0]) if value else ""
    return str(value) if value is not None else ""


def _string_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    if isinstance(value, str):
        return [value]
    return []


class RadioGroup(QWidget):
    value_changed = Signal(str)

    def __init__(
        self, options: tuple[Option, ...], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self._group = QButtonGroup(self)
        for option in options:
            button = QRadioButton(option.label, self)
            button.setProperty("value", option.value)
            self._group.addButton(button)
            layout.addWidget(button)

        layout.addStretch(1)
        self._group.buttonToggled.connect(self._on_toggled)

    def value(self) -> str:
        button = self._group.checkedButton()
        return button.property("value") if button else ""

    def set_value(self, value: str) -> None:
        for button in self._group.buttons():
            if button.property("value") == value:
                button.setChecked(True)
                return

    def _on_toggled(self, button: QRadioButton, checked: bool) -> None:
        if checked:
            self.value_changed.emit(button.property("value"))


class CheckboxGroup(QWidget):
    def __init__(
        self, options: tuple[Option, ...], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self._boxes: list[QCheckBox] = []
        for option in options:
            box = QCheckBox(option.label, self)
            box.setProperty("value", option.value)
            self._boxes.append(box)
            layout.addWidget(box)

    def set_values(self, values: list[str]) -> None:
        wanted = set(values)
        for box in self._boxes:
            box.setChecked(box.property("value") in wanted)

    def values(self) -> list[str]:
        return [box.property("value") for box in self._boxes if box.isChecked()]


class FieldWidget(QWidget):
    def __init__(
        self,
        title: str,
        required: bool,
        control: QWidget,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        label = QLabel(f"{title} *" if required else title, self)
        label.setObjectName("answerFieldTitle")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(label)
        layout.addWidget(control)


class AnswerPanel(QWidget):
    """Right-side answer fields; the DtVideoSegment field is rendered centrally."""

    save_requested = Signal()
    submit_requested = Signal()

    def __init__(
        self,
        fields: tuple[AnswerField, ...],
        values: dict[str, object] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._fields = fields

        self._field_widgets: dict[str, FieldWidget] = {}
        self._radio_groups: dict[str, RadioGroup] = {}
        self._checkbox_groups: dict[str, CheckboxGroup] = {}
        self._input_edits: dict[str, QTextEdit] = {}
        self._visual_editors: dict[str, VisualFeatureEditor] = {}

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        container = QWidget(scroll)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(12)

        for field in fields:
            if field.component_name == COMPONENT_VIDEO_SEGMENT:
                continue
            control = self._build_control(field)
            widget = FieldWidget(field.label, field.required, control)
            self._field_widgets[field.field_id] = widget
            layout.addWidget(widget)

        layout.addStretch(1)
        scroll.setWidget(container)

        self._save_button = QPushButton("保存", self)
        self._save_button.setObjectName("saveButton")
        self._save_button.setToolTip("保存全部题目的标注结果")
        self._save_button.clicked.connect(self._on_save_clicked)
        self._submit_button = QPushButton("提交", self)
        self._submit_button.setObjectName("submitButton")
        self._submit_button.setToolTip("保存全部题目并提交任务")
        self._submit_button.clicked.connect(self._on_submit_clicked)

        button_bar = QHBoxLayout()
        button_bar.setContentsMargins(8, 0, 8, 8)
        button_bar.setSpacing(8)
        button_bar.addStretch(1)
        button_bar.addWidget(self._save_button)
        button_bar.addWidget(self._submit_button)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(scroll, 1)
        outer.addLayout(button_bar)

        self._apply_conditions(fields)
        self._apply_initial_values(fields, values or {})

    def values(self) -> dict[str, object]:
        """Collect current answers in write-form, keyed by field label."""
        out: dict[str, object] = {}
        for field in self._fields:
            if field.component_name == COMPONENT_VIDEO_SEGMENT:
                continue
            field_id = field.field_id
            if field.component_name == COMPONENT_RADIO:
                group = self._radio_groups.get(field_id)
                if group is not None and group.value():
                    out[field.label] = [group.value()]
            elif field.component_name == COMPONENT_CHECKBOX:
                group = self._checkbox_groups.get(field_id)
                if group is not None:
                    out[field.label] = group.values()
            else:
                editor = self._visual_editors.get(field_id)
                if editor is not None:
                    text = editor.text()
                    if text:
                        out[field.label] = text
                else:
                    edit = self._input_edits.get(field_id)
                    if edit is not None and edit.toPlainText():
                        out[field.label] = edit.toPlainText()
        return out

    def _on_save_clicked(self) -> None:
        self._run_busy(self._save_button, "保存中…", self.save_requested)

    def _on_submit_clicked(self) -> None:
        self._run_busy(self._submit_button, "提交中…", self.submit_requested)

    def _run_busy(
        self, button: QPushButton, busy_text: str, signal: Signal
    ) -> None:
        """Disable both action buttons and show busy text while the signal runs.

        The signal chain (save/submit) executes synchronously on the GUI thread,
        so the busy state covers the entire operation and is reverted afterwards.
        """
        original_text = button.text()
        self._save_button.setEnabled(False)
        self._submit_button.setEnabled(False)
        button.setText(busy_text)
        button.repaint()
        try:
            signal.emit()
        finally:
            button.setText(original_text)
            self._save_button.setEnabled(True)
            self._submit_button.setEnabled(True)

    def _build_control(self, field: AnswerField) -> QWidget:
        if field.component_name == COMPONENT_RADIO:
            group = RadioGroup(field.options)
            self._radio_groups[field.field_id] = group
            return group
        if field.component_name == COMPONENT_CHECKBOX:
            group = CheckboxGroup(field.options)
            self._checkbox_groups[field.field_id] = group
            return group
        if field.label == VISUAL_FEATURE_LABEL:
            editor = VisualFeatureEditor()
            self._visual_editors[field.field_id] = editor
            return editor
        edit = QTextEdit()
        edit.setMinimumHeight(64)
        edit.setMaximumHeight(160)
        self._input_edits[field.field_id] = edit
        return edit

    def _apply_initial_values(
        self, fields: tuple[AnswerField, ...], values: dict[str, object]
    ) -> None:
        for field in fields:
            value = values.get(field.label)
            if value is None:
                continue
            if field.component_name == COMPONENT_RADIO:
                group = self._radio_groups.get(field.field_id)
                if group is not None:
                    group.set_value(_first_string(value))
            elif field.component_name == COMPONENT_CHECKBOX:
                group = self._checkbox_groups.get(field.field_id)
                if group is not None:
                    group.set_values(_string_list(value))
            else:
                editor = self._visual_editors.get(field.field_id)
                if editor is not None:
                    if isinstance(value, str):
                        editor.set_text(value)
                else:
                    edit = self._input_edits.get(field.field_id)
                    if edit is not None and isinstance(value, str):
                        edit.setPlainText(value)

    def _apply_conditions(self, fields: tuple[AnswerField, ...]) -> None:
        for field in fields:
            dependency = parse_condition(field.condition)
            if dependency is None:
                continue
            controller_id, target_value = dependency
            widget = self._field_widgets.get(field.field_id)
            controller = self._radio_groups.get(controller_id)
            if widget is None:
                continue
            widget.setVisible(False)
            if controller is not None:
                controller.value_changed.connect(
                    lambda value, w=widget, target=target_value: w.setVisible(
                        value == target
                    )
                )
