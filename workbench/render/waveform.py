"""波形图进度条: waveform background + playhead + click/drag seek."""

from __future__ import annotations

import math
import random
import zlib

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from workbench import theme

DEFAULT_PEAK_COUNT = 400


def generate_peaks(source: str, count: int = DEFAULT_PEAK_COUNT) -> list[float]:
    """Deterministic per-video waveform envelope (0..1 amplitude).

    The platform exposes no waveform samples, so peaks are synthesised from a
    stable seed derived from the source URL — each video gets a distinct, stable
    waveform that looks like an audio amplitude envelope.
    """
    if not source:
        return []
    rng = random.Random(zlib.crc32(source.encode("utf-8")))
    control_count = max(2, count // 16)
    control = [rng.random() for _ in range(control_count)]

    peaks: list[float] = []
    for i in range(count):
        t = (i / max(1, count - 1)) * (control_count - 1)
        i0 = int(t)
        frac = t - i0
        i1 = min(i0 + 1, control_count - 1)
        value = control[i0] * (1.0 - frac) + control[i1] * frac
        # lift the floor so the strip always reads as "audio", never flat/empty
        peaks.append(0.18 + 0.82 * value)
    return peaks


class WaveformBar(QWidget):
    """A tall progress strip whose background is a waveform.

    A vertical line marks the current playback position; clicking or dragging
    anywhere on the strip emits ``seek_requested`` with a 0..1 fraction.
    """

    seek_requested = Signal(float)  # 0..1 playback fraction

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._peaks: list[float] = []
        self._position = 0.0
        self._dragging = False
        self.setFixedHeight(64)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    # -- data -------------------------------------------------------------

    def set_peaks(self, peaks: list[float]) -> None:
        self._peaks = list(peaks)
        self.update()

    def set_position(self, fraction: float) -> None:
        if self._dragging:
            return
        self._position = max(0.0, min(1.0, float(fraction)))
        self.update()

    def reset(self) -> None:
        self._peaks = []
        self._position = 0.0
        self.update()

    # -- interaction ------------------------------------------------------

    def _fraction_at(self, x: float) -> float:
        width = self.width()
        if width <= 0:
            return 0.0
        return max(0.0, min(1.0, x / width))

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._seek_to(event.position().x())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if self._dragging:
            self._seek_to(event.position().x())

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if self._dragging:
            self._dragging = False
            self._seek_to(event.position().x())

    def _seek_to(self, x: float) -> None:
        self._position = self._fraction_at(x)
        self.seek_requested.emit(self._position)
        self.update()

    # -- painting ---------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt override)
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(theme.SURFACE))
        self._paint_waveform(painter)
        self._paint_played_tint(painter)
        self._paint_playhead(painter)

    def _paint_waveform(self, painter: QPainter) -> None:
        width = self.width()
        height = self.height()
        if width <= 0 or not self._peaks:
            return

        mid = height / 2.0
        count = len(self._peaks)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.BORDER_SUBTLE))

        for i, peak in enumerate(self._peaks):
            x0 = round(i * width / count)
            x1 = round((i + 1) * width / count)
            bar_width = max(1, x1 - x0)
            amplitude = max(2.0, peak * mid * 0.9)
            painter.drawRect(x0, round(mid - amplitude), bar_width, round(amplitude * 2))

    def _paint_played_tint(self, painter: QPainter) -> None:
        width = self.width()
        if width <= 0:
            return
        played_x = int(self._position * width)
        if played_x <= 0:
            return
        tint = QColor(theme.ACCENT)
        tint.setAlpha(36)
        painter.fillRect(0, 0, played_x, self.height(), tint)

    def _paint_playhead(self, painter: QPainter) -> None:
        x = int(self._position * self.width())
        painter.setPen(QPen(QColor(theme.ACCENT), 2))
        painter.drawLine(x, 0, x, self.height())
