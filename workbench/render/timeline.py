"""时间轴与片段栏: 与波形进度条共用同一时间刻度的底部组件。

- :class:`TimeAxis` 绘制刻度与时间标签。
- :class:`SegmentBar` 以说话人分行显示片段，支持选中、拖动两侧改起止、
  整体上下移动改说话人，以及右键菜单（新增/修改/删除）。

时间统一使用整数毫秒表示，避免浮点精度问题；仅在读写平台数据（秒）与
弹窗显示（秒）时做换算。
"""

from __future__ import annotations

import math
import zlib

from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QMenu,
    QRadioButton,
    QWidget,
)

from workbench import theme
from workbench.core.segments import VideoSegment, new_segment_id, speaker_sort_key

ROW_HEIGHT = 28
PADDING = 4
HANDLE_WIDTH = 14
MIN_SEGMENT_WIDTH = 6
MIN_DURATION_MS = 100  # 0.1 s
EDGE_HIT = 6

_NICE_MS = (
    1000, 2000, 5000, 10000, 15000, 30000, 60000,
    120000, 300000, 600000, 1200000, 1800000, 3600000,
)


def _speaker_color(speaker: str) -> QColor:
    """Deterministic, distinct color per speaker name."""
    hue = zlib.crc32(speaker.encode("utf-8")) % 360
    return QColor.fromHsl(hue, 170, 165)


def _format_time(milliseconds: int) -> str:
    total = round(milliseconds / 1000.0)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


class TimeAxis(QWidget):
    """Horizontal time ruler aligned to the same 0..duration scale."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._duration_ms = 0
        self.setFixedHeight(22)

    def set_duration(self, milliseconds: int) -> None:
        self._duration_ms = max(0, int(milliseconds))
        self.update()

    def _nice_interval(self) -> int:
        if self._duration_ms <= 0:
            return 1000
        target = self._duration_ms / 8.0
        for step in _NICE_MS:
            if step >= target:
                return step
        return _NICE_MS[-1]

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt override)
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(theme.SURFACE))
        width = self.width()
        if self._duration_ms <= 0 or width <= 0:
            return

        painter.setPen(QColor(theme.TEXT_MUTED))
        interval = self._nice_interval()
        t = 0
        while t <= self._duration_ms:
            x = int(t / self._duration_ms * width)
            painter.drawLine(x, self.height() - 6, x, self.height())
            if x + 44 <= width:
                painter.drawText(x + 3, 12, _format_time(t))
            t += interval


class SpeakerQuickFill(QWidget):
    """说话人名称快捷填充：SPEAKER/SINGER 二选一 + 01~06 单选，单下划线拼接。

    左右任一侧选中后即把 ``目标下拉框`` 的文本填充为 ``<类型>_<编号>``（如
    ``SPEAKER_01``）；仅当两侧均已选中时才生效。
    """

    KINDS = ("SPEAKER", "SINGER")
    NUMBERS = ("01", "02", "03", "04", "05", "06")

    def __init__(self, combo: QComboBox, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._combo = combo

        self._kind_group = QButtonGroup(self)
        kind_layout = QHBoxLayout()
        kind_layout.setContentsMargins(0, 0, 0, 0)
        kind_layout.setSpacing(12)
        for kind in self.KINDS:
            radio = QRadioButton(kind, self)
            self._kind_group.addButton(radio)
            kind_layout.addWidget(radio)

        self._number_group = QButtonGroup(self)
        number_layout = QHBoxLayout()
        number_layout.setContentsMargins(0, 0, 0, 0)
        number_layout.setSpacing(8)
        for number in self.NUMBERS:
            radio = QRadioButton(number, self)
            self._number_group.addButton(radio)
            number_layout.addWidget(radio)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addLayout(kind_layout)
        layout.addSpacing(8)
        layout.addLayout(number_layout)
        layout.addStretch(1)

        self._kind_group.buttonClicked.connect(self._apply)
        self._number_group.buttonClicked.connect(self._apply)

    def _apply(self, *_args) -> None:
        kind = self._kind_group.checkedButton()
        number = self._number_group.checkedButton()
        if kind is not None and number is not None:
            self._combo.setCurrentText(f"{kind.text()}_{number.text()}")


class SegmentDialog(QDialog):
    """输入/确认片段信息：说话人（可输入或从已有选择）、起止时间。

    内部以毫秒为准；弹窗以秒显示（3 位小数），确认时换算回整数毫秒。
    """

    def __init__(
        self,
        speakers: list[str],
        start_ms: int,
        end_ms: int,
        speaker: str = "",
        duration_ms: int = 0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("片段信息")
        self.setModal(True)

        max_seconds = (duration_ms / 1000.0) if duration_ms > 0 else 1e9

        self._speaker_combo = QComboBox(self)
        self._speaker_combo.setEditable(True)
        completer = self._speaker_combo.completer()
        if completer is not None:
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseSensitive)
        for name in speakers:
            self._speaker_combo.addItem(name)
        if speaker:
            self._speaker_combo.setCurrentText(speaker)

        self._start_spin = QDoubleSpinBox(self)
        self._start_spin.setDecimals(3)
        self._start_spin.setRange(0.0, max_seconds)
        self._start_spin.setSingleStep(0.1)
        self._start_spin.setValue(start_ms / 1000.0)

        self._end_spin = QDoubleSpinBox(self)
        self._end_spin.setDecimals(3)
        self._end_spin.setRange(0.0, max_seconds)
        self._end_spin.setSingleStep(0.1)
        self._end_spin.setValue(end_ms / 1000.0)

        form = QFormLayout(self)
        form.addRow("说话人", self._speaker_combo)
        form.addRow("", SpeakerQuickFill(self._speaker_combo))
        form.addRow("起始位置 (s)", self._start_spin)
        form.addRow("结束位置 (s)", self._end_spin)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values_ms(self) -> tuple[str, int, int]:
        return (
            self._speaker_combo.currentText().strip(),
            round(self._start_spin.value() * 1000),
            round(self._end_spin.value() * 1000),
        )


class RowRenameDialog(QDialog):
    """修改整行说话人名称：可输入新名称或从已有说话人中选择。"""

    def __init__(
        self,
        current: str,
        speakers: list[str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("修改说话人名称")
        self.setModal(True)

        self._combo = QComboBox(self)
        self._combo.setEditable(True)
        completer = self._combo.completer()
        if completer is not None:
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseSensitive)
        for name in speakers:
            self._combo.addItem(name)
        self._combo.setCurrentText(current)

        form = QFormLayout(self)
        form.addRow("说话人", self._combo)
        form.addRow("", SpeakerQuickFill(self._combo))

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def name(self) -> str:
        return self._combo.currentText().strip()


class SegmentBar(QWidget):
    """Editable segment strip: one row per speaker, colored per speaker.

    A segment is selected on click; only a selected segment can be resized by
    dragging its edges, or moved vertically into another speaker row. Right-click
    opens a context menu (segment: 删除/修改; empty area: 新增).
    """

    changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._segments: list[VideoSegment] = []
        self._duration_ms = 0
        self._speakers: list[str] = []
        self._speaker_rows: dict[str, int] = {}
        self._selected: int | None = None
        self._drag_mode: str | None = None
        self._drag_index: int | None = None
        self._row_drag: int | None = None
        self._row_hover: int | None = None
        self.setMouseTracking(True)
        self._update_height()

    # -- data -------------------------------------------------------------

    def set_segments(self, segments: list[VideoSegment]) -> None:
        self._segments = list(segments)
        self._selected = None
        self._recompute_speakers()

    def set_duration(self, milliseconds: int) -> None:
        self._duration_ms = max(0, int(milliseconds))
        self.update()

    def segments(self) -> list[VideoSegment]:
        """Current (edited) segment list — the single source of truth."""
        return self._segments

    def _recompute_speakers(self) -> None:
        unique: list[str] = []
        seen: set[str] = set()
        for segment in self._segments:
            if segment.speaker not in seen:
                seen.add(segment.speaker)
                unique.append(segment.speaker)
        self._speakers = sorted(unique, key=speaker_sort_key)
        self._speaker_rows = {name: i for i, name in enumerate(self._speakers)}
        self._update_height()
        self.update()

    def refresh_speakers(self) -> None:
        """Rebuild rows after speaker names were mutated externally (e.g. organize)."""
        self._selected = None
        self._recompute_speakers()

    def _update_height(self) -> None:
        rows = max(1, len(self._speakers))
        self.setFixedHeight(PADDING * 2 + rows * ROW_HEIGHT)

    # -- geometry ---------------------------------------------------------

    def _x_to_ms(self, x: float) -> int:
        if self._duration_ms <= 0 or self.width() <= 0:
            return 0
        return max(0, min(self._duration_ms, int(x / self.width() * self._duration_ms)))

    def _speaker_row(self, speaker: str) -> int:
        return self._speaker_rows.get(speaker, 0)

    def _row_at(self, y: float) -> int:
        row = int((y - PADDING) // ROW_HEIGHT)
        if not self._speakers:
            return 0
        return max(0, min(len(self._speakers) - 1, row))

    def _handle_rect(self, row: int) -> QRect:
        return QRect(0, PADDING + row * ROW_HEIGHT, HANDLE_WIDTH, ROW_HEIGHT)

    def _row_at_handle(self, x: float, y: float) -> int | None:
        if x >= HANDLE_WIDTH or not self._speakers:
            return None
        row = int((y - PADDING) // ROW_HEIGHT)
        if 0 <= row < len(self._speakers):
            return row
        return None

    def _rect_for(self, index: int) -> QRect:
        segment = self._segments[index]
        width = self.width()
        x0 = int(segment.start_ms / self._duration_ms * width) if self._duration_ms > 0 else 0
        x1 = int(segment.end_ms / self._duration_ms * width) if self._duration_ms > 0 else 0
        x1 = max(x1, x0 + MIN_SEGMENT_WIDTH)
        row = self._speaker_row(segment.speaker)
        y = PADDING + row * ROW_HEIGHT + 3
        return QRect(x0, y, x1 - x0, ROW_HEIGHT - 6)

    def _segment_at(self, x: float, y: float) -> int | None:
        for index in range(len(self._segments)):
            rect = self._rect_for(index).adjusted(-2, -2, 2, 2)
            if rect.contains(int(x), int(y)):
                return index
        return None

    def _edge_at(self, x: float, index: int) -> str | None:
        rect = self._rect_for(index)
        if abs(x - rect.left()) <= EDGE_HIT:
            return "left"
        if abs(x - rect.right()) <= EDGE_HIT:
            return "right"
        return None

    # -- interaction ------------------------------------------------------

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.button() != Qt.MouseButton.LeftButton:
            return
        x = event.position().x()
        y = event.position().y()

        handle_row = self._row_at_handle(x, y)
        if handle_row is not None:
            self._row_drag = handle_row
            self._row_hover = handle_row
            self._selected = None
            self._drag_mode = None
            self._drag_index = None
            self.update()
            event.accept()
            return

        index = self._segment_at(x, y)

        if index is None:
            self._selected = None
            self._drag_mode = None
            self.update()
            return

        if self._selected == index:
            edge = self._edge_at(x, index)
            self._drag_mode = edge if edge is not None else "move"
            self._drag_index = index
        else:
            self._selected = index
            self._drag_mode = None
        self.update()
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (Qt override)
        x = event.position().x()
        y = event.position().y()
        if self._row_drag is not None:
            self._row_hover = self._row_at(y)
            self.update()
            return
        if self._drag_mode is None:
            self._update_cursor(x, y)
            return

        segment = self._segments[self._drag_index]
        if self._drag_mode == "left":
            t = self._x_to_ms(x)
            segment.start_ms = max(0, min(t, segment.end_ms - MIN_DURATION_MS))
        elif self._drag_mode == "right":
            t = self._x_to_ms(x)
            segment.end_ms = max(segment.start_ms + MIN_DURATION_MS, t)
            if self._duration_ms > 0:
                segment.end_ms = min(self._duration_ms, segment.end_ms)
        elif self._drag_mode == "move":
            speaker = self._speakers[self._row_at(y)]
            if speaker != segment.speaker:
                segment.speaker = speaker
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if self._row_drag is not None:
            source = self._row_drag
            target = self._row_hover
            self._row_drag = None
            self._row_hover = None
            if target is not None and target != source:
                self._swap_rows(source, target)
            self.update()
            return
        if self._drag_mode is not None:
            self._drag_mode = None
            self._drag_index = None
            self._recompute_speakers()
            self.changed.emit()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.button() != Qt.MouseButton.LeftButton:
            return
        x = event.position().x()
        y = event.position().y()

        handle_row = self._row_at_handle(x, y)
        if handle_row is not None:
            self._rename_row(handle_row)
            return

        index = self._segment_at(x, y)
        if index is not None:
            self._modify_segment(index)
            return

        self._add_segment(x, y)

    def _update_cursor(self, x: float, y: float) -> None:
        if self._row_at_handle(x, y) is not None:
            self.setCursor(Qt.CursorShape.SizeVerCursor)
            return
        index = self._segment_at(x, y)
        if index is not None and index == self._selected:
            if self._edge_at(x, index) is not None:
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            else:
                self.setCursor(Qt.CursorShape.SizeVerCursor)
        elif index is not None:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    # -- context menu -----------------------------------------------------

    def contextMenuEvent(self, event) -> None:  # noqa: N802 (Qt override)
        x = event.pos().x()
        y = event.pos().y()

        handle_row = self._row_at_handle(x, y)
        if handle_row is not None:
            self._rename_row(handle_row)
            return

        index = self._segment_at(x, y)
        menu = QMenu(self)

        if index is not None:
            self._selected = index
            self.update()
            delete_action = menu.addAction("删除")
            modify_action = menu.addAction("修改")
            chosen = menu.exec(event.globalPos())
            if chosen == delete_action:
                self._delete_segment(index)
            elif chosen == modify_action:
                self._modify_segment(index)
        else:
            add_action = menu.addAction("新增")
            chosen = menu.exec(event.globalPos())
            if chosen == add_action:
                self._add_segment(x, y)

    def _delete_segment(self, index: int) -> None:
        del self._segments[index]
        self._selected = None
        self._recompute_speakers()
        self.changed.emit()

    def _add_segment(self, x: float, y: float) -> None:
        start_ms = self._x_to_ms(x)
        if self._duration_ms > 0:
            end_ms = min(start_ms + 1000, self._duration_ms)
        else:
            end_ms = start_ms + 1000
        default_speaker = self._speakers[self._row_at(y)] if self._speakers else ""
        dialog = SegmentDialog(
            self._speakers, start_ms, end_ms, speaker=default_speaker,
            duration_ms=self._duration_ms, parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        speaker, start_ms, end_ms = dialog.values_ms()
        if end_ms < start_ms + MIN_DURATION_MS:
            end_ms = start_ms + MIN_DURATION_MS
        self._segments.append(
            VideoSegment(
                id=new_segment_id(self._segments),
                start_ms=start_ms,
                end_ms=end_ms,
                speaker=speaker,
            )
        )
        self._selected = len(self._segments) - 1
        self._recompute_speakers()
        self.changed.emit()

    def _modify_segment(self, index: int) -> None:
        segment = self._segments[index]
        dialog = SegmentDialog(
            self._speakers, segment.start_ms, segment.end_ms, segment.speaker,
            self._duration_ms, parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        speaker, start_ms, end_ms = dialog.values_ms()
        if end_ms < start_ms + MIN_DURATION_MS:
            end_ms = start_ms + MIN_DURATION_MS
        segment.speaker = speaker
        segment.start_ms = start_ms
        segment.end_ms = end_ms
        self._recompute_speakers()
        self.changed.emit()

    def _rename_row(self, row: int) -> None:
        """Rename the speaker of every segment on a row via a dialog."""
        if not (0 <= row < len(self._speakers)):
            return
        old = self._speakers[row]
        dialog = RowRenameDialog(old, self._speakers, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        new = dialog.name()
        if not new or new == old:
            return
        for segment in self._segments:
            if segment.speaker == old:
                segment.speaker = new
        self._recompute_speakers()
        self.changed.emit()

    def _swap_rows(self, source: int, target: int) -> None:
        """Swap the speaker names of two rows (every segment in each row)."""
        if source == target:
            return
        if not (0 <= source < len(self._speakers)) or not (0 <= target < len(self._speakers)):
            return
        a = self._speakers[source]
        b = self._speakers[target]
        for segment in self._segments:
            if segment.speaker == a:
                segment.speaker = b
            elif segment.speaker == b:
                segment.speaker = a
        self._recompute_speakers()
        self.changed.emit()

    # -- painting ---------------------------------------------------------

    def _paint_row_label(self, painter: QPainter, row: int, speaker: str) -> None:
        """Draw the row's label name as a bold, light-gray background watermark.

        The text is sized to 80% of the row height and repeated (separated by a
        space) to fill the whole row width, clipped to the row band.
        """
        if not speaker:
            return
        font = QFont(painter.font())
        font.setBold(True)
        font.setPixelSize(max(1, int(ROW_HEIGHT * 0.8)))
        metrics = QFontMetrics(font)
        unit = speaker + " "
        unit_width = metrics.horizontalAdvance(unit)
        if unit_width <= 0:
            return

        y_top = PADDING + row * ROW_HEIGHT
        baseline = y_top + int((ROW_HEIGHT + metrics.ascent() - metrics.descent()) / 2)
        repeats = int(self.width() / unit_width) + 2
        text = unit * repeats

        painter.save()
        painter.setFont(font)
        painter.setPen(QColor("#565b63"))
        painter.setClipRect(0, y_top, self.width(), ROW_HEIGHT)
        painter.drawText(0, baseline, text)
        painter.restore()

    def _paint_row_handle(self, painter: QPainter, row: int) -> None:
        """Draw the small vertical drag/rename handle at the left of a row."""
        y = PADDING + row * ROW_HEIGHT
        bar_height = int(ROW_HEIGHT * 0.6)
        bar_y = y + (ROW_HEIGHT - bar_height) // 2
        color = (
            QColor(theme.ACCENT) if row == self._row_hover else QColor(theme.TEXT_MUTED)
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(3, bar_y, 4, bar_height, 2, 2)

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt override)
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(theme.SURFACE))

        for row, speaker in enumerate(self._speakers):
            tint = QColor(_speaker_color(speaker))
            tint.setAlpha(28)
            painter.fillRect(0, PADDING + row * ROW_HEIGHT, self.width(), ROW_HEIGHT, tint)
            self._paint_row_label(painter, row, speaker)
            if self._row_drag is not None and row == self._row_hover and row != self._row_drag:
                painter.setPen(QPen(QColor(theme.ACCENT), 1))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(0, PADDING + row * ROW_HEIGHT, self.width() - 1, ROW_HEIGHT - 1)

        if self._duration_ms > 0 and self._segments:
            for index, segment in enumerate(self._segments):
                rect = self._rect_for(index)
                fill = QColor(_speaker_color(segment.speaker))
                fill.setAlpha(round(255 * 0.7))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(fill)
                painter.drawRoundedRect(rect, 4, 4)

                if index == self._selected:
                    painter.setPen(QPen(QColor("#ffffff"), 2))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRoundedRect(rect, 4, 4)

        for row in range(len(self._speakers)):
            self._paint_row_handle(painter, row)
