"""波形图进度条: waveform background + playhead + click/drag seek.

视频 / 波形尚未就绪时，不显示占位波形，改为从右向左滚动的加载提示文字。
"""

from __future__ import annotations

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QWidget

from workbench import theme

LOADING_TEXT = "波形图加载中 视频加载中 "
LOADING_EN_TEXT = "LOADING "
ERROR_EN_TEXT = "ERROR "
_LOADING_TICK_MS = 30
_LOADING_SCROLL_PX = 2
_MAIN_FONT_RATIO = 0.6
_EN_FONT_RATIO = 0.15
_EN_BAND_CENTER = 0.075  # 上下 LOADING 条带中心（15% 高度的一半）

FAILURE_TITLE = "视频缓存失败"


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
        self._loading = False
        self._failure: str | None = None
        self._status_text = LOADING_TEXT
        self._scroll_offset = 0.0
        self.setFixedHeight(64)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._loading_timer = QTimer(self)
        self._loading_timer.setInterval(_LOADING_TICK_MS)
        self._loading_timer.timeout.connect(self._on_loading_tick)

    # -- data -------------------------------------------------------------

    def set_peaks(self, peaks: list[float]) -> None:
        self.set_loading(False)
        self._failure = None
        self._peaks = list(peaks)
        self.update()

    def set_position(self, fraction: float) -> None:
        if self._dragging:
            return
        self._position = max(0.0, min(1.0, float(fraction)))
        self.update()

    def reset(self) -> None:
        self.set_loading(False)
        self._failure = None
        self._peaks = []
        self._position = 0.0
        self.update()

    def set_loading(self, loading: bool) -> None:
        """Show (or hide) the right-to-left scrolling loading text."""
        if loading == self._loading:
            return
        self._loading = loading
        if loading:
            self._failure = None
            self._status_text = LOADING_TEXT
            self._scroll_offset = 0.0
            self._loading_timer.start()
        else:
            self._loading_timer.stop()
        self.update()

    def set_failure(self, message: str | None) -> None:
        """Show (or clear) the scrolling failure text in place of the loading text."""
        self._failure = message
        if message is not None:
            self._loading = False
            self._status_text = f"{FAILURE_TITLE} {message.upper()} "
            self._scroll_offset = 0.0
            self._loading_timer.start()
        else:
            self._loading_timer.stop()
        self.update()

    def _on_loading_tick(self) -> None:
        self._scroll_offset += _LOADING_SCROLL_PX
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
        if self._loading or self._failure is not None:
            self._paint_status(painter)
            return
        self._paint_waveform(painter)
        self._paint_played_tint(painter)
        self._paint_playhead(painter)

    def _paint_status(self, painter: QPainter) -> None:
        height = self.height()
        failure = self._failure is not None

        en_font = QFont("SimHei")
        en_font.setBold(True)
        en_font.setPixelSize(max(1, int(height * _EN_FONT_RATIO)))

        main_font = QFont("SimHei")
        main_font.setBold(True)
        main_font.setPixelSize(max(1, int(height * _MAIN_FONT_RATIO)))

        en_text = ERROR_EN_TEXT if failure else LOADING_EN_TEXT
        color = QColor(theme.DANGER) if failure else QColor(theme.TEXT_MUTED)

        painter.setPen(color)
        self._paint_scroll_text(painter, en_font, en_text, height * _EN_BAND_CENTER, reverse=True)
        self._paint_scroll_text(painter, en_font, en_text, height * (1.0 - _EN_BAND_CENTER), reverse=True)
        self._paint_scroll_text(painter, main_font, self._status_text, height * 0.5, reverse=False)

    def _paint_scroll_text(
        self,
        painter: QPainter,
        font: QFont,
        text: str,
        center_y: float,
        reverse: bool,
    ) -> None:
        painter.setFont(font)
        metrics = QFontMetrics(font)
        text_width = metrics.horizontalAdvance(text)
        if text_width <= 0:
            return
        baseline = int(center_y + (metrics.ascent() - metrics.descent()) / 2)
        offset = self._scroll_offset % text_width
        start = -text_width + offset if reverse else -offset
        x = int(start)
        while x < self.width():
            painter.drawText(x, baseline, text)
            x += text_width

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
