"""真实音频波形: 用 QAudioDecoder 从本地视频解码音频并生成峰值，带峰值缓存。"""

from __future__ import annotations

import json
from array import array
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal

from workbench.core.logger import get_logger

try:
    from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat

    _HAS_MULTIMEDIA = True
except ImportError:
    _HAS_MULTIMEDIA = False


def peaks_cache_path(local_path: str) -> Path:
    return Path(local_path).with_suffix(".peaks.json")


def load_peaks(local_path: str) -> list[float] | None:
    path = peaks_cache_path(local_path)
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        get_logger().info(f"波形峰值缓存读取失败: {exc}")
        return None
    if isinstance(raw, list) and raw:
        try:
            return [float(x) for x in raw]
        except (TypeError, ValueError) as exc:
            get_logger().info(f"波形峰值缓存格式无效: {exc}")
            return None
    return None


def save_peaks(local_path: str, peaks: list[float]) -> None:
    try:
        peaks_cache_path(local_path).write_text(
            json.dumps(peaks, ensure_ascii=False), encoding="utf-8"
        )
    except OSError as exc:
        get_logger().info(f"波形峰值缓存写入失败: {exc}")


class WaveformDecoder(QObject):
    """Asynchronously decodes a local video's audio track into peak samples."""

    peaks_ready = Signal(object)  # list[float]
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None, bucket_count: int = 400) -> None:
        super().__init__(parent)
        self._bucket_count = bucket_count
        self._samples: array = array("h")
        self._decoder: QAudioDecoder | None = None
        self._local_path = ""

    def decode(self, local_path: str) -> None:
        if not _HAS_MULTIMEDIA:
            self.failed.emit("音频解码不可用（缺少 QtMultimedia）")
            return
        self._local_path = local_path
        self._samples = array("h")

        decoder = QAudioDecoder(self)
        fmt = QAudioFormat()
        fmt.setSampleRate(8000)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        decoder.setAudioFormat(fmt)
        decoder.setSource(QUrl.fromLocalFile(local_path))
        decoder.bufferReady.connect(self._on_buffer_ready)
        decoder.finished.connect(self._on_finished)
        decoder.error.connect(self._on_error)
        self._decoder = decoder
        decoder.start()

    def _on_buffer_ready(self) -> None:
        decoder = self._decoder
        if decoder is None:
            return
        while decoder.bufferAvailable():
            buffer = decoder.read()
            if not buffer.isValid():
                break
            if buffer.format().sampleFormat() == QAudioFormat.SampleFormat.Int16:
                self._samples.frombytes(bytes(buffer.data()))

    def _on_finished(self) -> None:
        if not self._samples:
            self.failed.emit("音频为空（可能无音轨）")
            self._cleanup()
            return
        peaks = self._compute_peaks()
        if self._local_path:
            save_peaks(self._local_path, peaks)
        self.peaks_ready.emit(peaks)
        self._cleanup()

    def _on_error(self, error) -> None:
        self.failed.emit(f"音频解码失败: {error}")
        self._cleanup()

    def _compute_peaks(self) -> list[float]:
        count = self._bucket_count
        total = len(self._samples)
        per_bucket = max(1, total // count)
        peaks: list[float] = []
        for start in range(0, total, per_bucket):
            chunk = self._samples[start : start + per_bucket]
            if chunk:
                peak = max(max(chunk), -min(chunk))
                peaks.append(peak / 32768.0)
            else:
                peaks.append(0.0)

        loudest = max(peaks) if peaks else 1.0
        if loudest <= 0:
            return [0.04] * count
        return [max(0.04, p / loudest) for p in peaks]

    def _cleanup(self) -> None:
        if self._decoder is not None:
            self._decoder.deleteLater()
            self._decoder = None
        self._samples = array("h")
