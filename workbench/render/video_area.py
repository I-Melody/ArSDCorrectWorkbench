"""视频区域: video player + waveform progress strip (playhead / seek)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, QUrl, Signal
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from workbench.core.logger import get_logger
from workbench.core.segments import VideoSegment, organize_speakers as _organize_speakers
from workbench.media_cache import get_video_cache
from workbench.render.timeline import SegmentBar, TimeAxis
from workbench.render.waveform import WaveformBar
from workbench.render.waveform_decoder import WaveformDecoder, load_peaks

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
    from PySide6.QtMultimediaWidgets import QVideoWidget

    _HAS_MULTIMEDIA = True
except ImportError:
    _HAS_MULTIMEDIA = False


if _HAS_MULTIMEDIA:

    class _ClickableVideo(QVideoWidget):
        clicked = Signal()

        def __init__(self, parent: QWidget | None = None) -> None:
            super().__init__(parent)
            # 避免 QVideoWidget 创建原生窗口把子控件/叠加控件盖在下面
            self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, False)
            self.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors, True)

            self._hint = QLabel("点击播放 / 暂停", self)
            self._hint.setObjectName("videoHint")
            self._hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        def set_hint_text(self, text: str) -> None:
            self._hint.setText(text)

        def set_hint_visible(self, visible: bool) -> None:
            self._hint.setVisible(visible)

        def resizeEvent(self, event) -> None:  # noqa: N802 (Qt override)
            super().resizeEvent(event)
            self._hint.setGeometry(self.rect())

        def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt override)
            if event.button() == Qt.MouseButton.LeftButton:
                self.clicked.emit()
            super().mousePressEvent(event)


_active_area: "VideoArea | None" = None


def pause_active_video() -> None:
    """Pause the currently-playing video, if any."""
    if _active_area is not None:
        _active_area.pause()


def _activate(area: "VideoArea") -> None:
    """Make ``area`` the active player, pausing any previously playing video."""
    global _active_area
    if _active_area is not None and _active_area is not area:
        _active_area.pause()
    _active_area = area


class VideoArea(QWidget):
    segments_changed = Signal(object)  # list[VideoSegment]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._source = ""
        self._duration_ms = 0

        if not _HAS_MULTIMEDIA:
            placeholder = QLabel("视频组件不可用（缺少系统库 libpulse0）", self)
            placeholder.setObjectName("videoSurface")
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout = QVBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(placeholder)
            return

        self._player = QMediaPlayer(self)
        self._audio = QAudioOutput(self)
        self._player.setAudioOutput(self._audio)

        self._video = _ClickableVideo(self)
        self._player.setVideoOutput(self._video)
        self._video.clicked.connect(self._toggle_play)

        self._reload_button = QPushButton("↻", self)
        self._reload_button.setObjectName("videoReloadButton")
        self._reload_button.setFixedSize(64, 64)
        self._reload_button.setToolTip("重新加载视频")
        self._reload_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._reload_button.setStyleSheet(
            "QPushButton {"
            " background: #2f3440;"
            " color: #e4e7ec;"
            " border: 2px solid #4d9de0;"
            " border-radius: 32px;"
            " font-size: 28px;"
            "}"
            "QPushButton:hover {"
            " background: #4d9de0;"
            " color: #ffffff;"
            "}"
        )
        self._reload_button.clicked.connect(self._reload)
        self._reload_button.hide()

        self._timeline = WaveformBar(self)
        self._timeline.seek_requested.connect(self._seek)

        self._time_axis = TimeAxis(self)
        self._segment_bar = SegmentBar(self)
        self._segment_bar.changed.connect(self._on_segments_changed)

        self._cache = get_video_cache()
        self._cache.ready.connect(self._on_cache_ready)
        self._cache.failed.connect(self._on_cache_failed)
        self._decoder = WaveformDecoder(self)
        self._decoder.peaks_ready.connect(self._timeline.set_peaks)
        self._decoder.failed.connect(self._on_waveform_failed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._video, 1)
        layout.addWidget(self._timeline)
        layout.addWidget(self._time_axis)
        layout.addWidget(self._segment_bar)

        self._player.playbackStateChanged.connect(self._on_playback_state)
        self._player.errorOccurred.connect(self._on_error)
        self._player.positionChanged.connect(self._on_position_changed)
        self._player.durationChanged.connect(self._on_duration_changed)

    def set_segments(self, segments: list[VideoSegment]) -> None:
        self._segment_bar.set_segments(segments)
        self._update_effective_duration()

    def organize_speakers(self) -> None:
        """Normalize/renumber speaker names and persist via ``segments_changed``."""
        _organize_speakers(self._segment_bar.segments())
        self._segment_bar.refresh_speakers()
        self._on_segments_changed()

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt override)
        super().resizeEvent(event)
        video = getattr(self, "_video", None)
        button = getattr(self, "_reload_button", None)
        if video is None or button is None:
            return
        center = video.mapTo(self, QPoint(video.width() // 2, video.height() // 2))
        button.move(center.x() - button.width() // 2, center.y() - button.height() // 2)
        button.raise_()

    def _on_segments_changed(self) -> None:
        self.segments_changed.emit(self._segment_bar.segments())
        self._update_effective_duration()

    def _update_effective_duration(self) -> None:
        duration_ms = self._duration_ms
        segments = self._segment_bar.segments()
        if segments:
            max_end = max((s.end_ms for s in segments), default=0)
            duration_ms = max(duration_ms, max_end)
        self._time_axis.set_duration(duration_ms)
        self._segment_bar.set_duration(duration_ms)

    def set_source(self, url: str) -> None:
        self._source = url
        if not _HAS_MULTIMEDIA:
            return
        self._duration_ms = 0
        self._timeline.reset()
        if not url:
            return
        self._timeline.set_loading(True)
        if self._cache.is_cached(url):
            self._use_local(str(self._cache.local_path(url)))
        else:
            self._video.set_hint_text("正在下载视频…")
            self._video.set_hint_visible(True)
            self._cache.ensure(url)

    def _on_cache_ready(self, url: str, local_path: str) -> None:
        if url != self._source:
            return
        self._video.set_hint_visible(False)
        self._use_local(local_path)

    def _on_cache_failed(self, url: str, message: str) -> None:
        if url != self._source:
            return
        get_logger().error(f"视频缓存失败: {message}")
        self._video.set_hint_visible(False)
        self._timeline.set_failure(message)
        self._reload_button.show()
        self._reload_button.raise_()

    def _reload(self) -> None:
        self._reload_button.hide()
        self._timeline.set_failure(None)
        if self._source:
            self.set_source(self._source)

    def _use_local(self, local_path: str) -> None:
        get_logger().info(f"使用本地视频: {local_path}")
        self._player.setSource(QUrl.fromLocalFile(local_path))
        peaks = load_peaks(local_path)
        if peaks is not None:
            self._timeline.set_peaks(peaks)
        else:
            self._decoder.decode(local_path)

    def _on_waveform_failed(self, message: str) -> None:
        get_logger().info(f"波形解码失败: {message}")
        self._timeline.set_loading(False)

    def _seek(self, fraction: float) -> None:
        if self._duration_ms > 0:
            self._player.setPosition(int(fraction * self._duration_ms))

    def _toggle_play(self) -> None:
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()
        else:
            _activate(self)
            self._player.play()

    def pause(self) -> None:
        if _HAS_MULTIMEDIA:
            self._player.pause()

    def _on_playback_state(self, state) -> None:
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self._video.set_hint_visible(not playing)
        if not playing:
            global _active_area
            if _active_area is self:
                _active_area = None

    def _on_position_changed(self, position_ms: int) -> None:
        if self._duration_ms > 0:
            self._timeline.set_position(position_ms / self._duration_ms)

    def _on_duration_changed(self, duration_ms: int) -> None:
        self._duration_ms = duration_ms
        self._update_effective_duration()

    def _on_error(self, error, error_string: str) -> None:
        get_logger().error(f"视频播放错误: {error_string}")
        self._video.set_hint_text(f"播放失败: {error_string}")
        self._video.set_hint_visible(True)
