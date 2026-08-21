"""视频本地缓存: 下载视频到本地磁盘，已缓存的视频不再重复下载。"""

from __future__ import annotations

import hashlib
from pathlib import Path
from urllib.parse import urlparse

from PySide6.QtCore import QFile, QIODevice, QObject, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from workbench.core.logger import get_logger

CACHE_DIR = Path.home() / ".sd_workbench" / "video_cache"
MAX_CACHE_BYTES = 2 * 1024 * 1024 * 1024  # 2 GiB


class VideoCache(QObject):
    """Downloads and caches videos keyed by their stable URL path (ignoring the
    signed query string), so the same video is fetched at most once per machine.

    The cache is bounded: once total size exceeds ``max_bytes``, the least
    recently used videos (by file mtime) are evicted, along with their cached
    waveform files (``.peaks.json``).
    """

    ready = Signal(str, str)  # url, local_path
    failed = Signal(str, str)  # url, error message

    def __init__(
        self,
        cache_dir: Path | None = None,
        max_bytes: int = MAX_CACHE_BYTES,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._dir = Path(cache_dir) if cache_dir else CACHE_DIR
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max_bytes = max_bytes
        self._manager = QNetworkAccessManager(self)
        self._downloads: dict[QNetworkReply, dict] = {}
        self._cleanup_stale_parts()

    def local_path(self, url: str) -> Path:
        path = urlparse(url).path
        suffix = Path(path).suffix or ".mp4"
        digest = hashlib.sha1(path.encode("utf-8")).hexdigest()
        return self._dir / f"{digest}{suffix}"

    def is_cached(self, url: str) -> bool:
        path = self.local_path(url)
        return path.exists() and path.stat().st_size > 0

    def ensure(self, url: str) -> None:
        """Emit ``ready`` with the local path, downloading first if necessary."""
        if not url:
            return
        path = self.local_path(url)
        if self.is_cached(url):
            self.ready.emit(url, str(path))
            return

        tmp = path.with_suffix(path.suffix + ".part")
        tmp.unlink(missing_ok=True)
        file = QFile(str(tmp))
        if not file.open(QIODevice.OpenModeFlag.WriteOnly | QIODevice.OpenModeFlag.Truncate):
            self.failed.emit(url, f"无法写入缓存文件: {tmp}")
            return

        request = QNetworkRequest(QUrl(url))
        reply = self._manager.get(request)
        self._downloads[reply] = {
            "url": url,
            "path": path,
            "tmp": tmp,
            "file": file,
        }
        reply.readyRead.connect(lambda r=reply: self._on_ready_read(r))
        reply.finished.connect(lambda r=reply: self._on_finished(r))

    def _on_ready_read(self, reply: QNetworkReply) -> None:
        info = self._downloads.get(reply)
        if info is None:
            return
        info["file"].write(bytes(reply.readAll()))

    def _on_finished(self, reply: QNetworkReply) -> None:
        info = self._downloads.pop(reply, None)
        if info is None:
            return
        info["file"].close()
        reply.deleteLater()

        url = info["url"]
        if reply.error() != QNetworkReply.NetworkError.NoError:
            info["tmp"].unlink(missing_ok=True)
            self.failed.emit(url, f"下载失败: {reply.errorString()}")
            return
        info["tmp"].replace(info["path"])
        self.ready.emit(url, str(info["path"]))
        self.prune()

    def set_max_bytes(self, max_bytes: int) -> None:
        """Update the size limit and prune immediately to enforce the new bound."""
        self._max_bytes = int(max_bytes)
        self.prune()

    def clear(self) -> int:
        """Delete every cached file and abort in-progress downloads.

        Returns the number of files removed.
        """
        for reply in list(self._downloads):
            reply.abort()
        removed = 0
        for path in self._dir.iterdir():
            if path.is_file():
                try:
                    path.unlink()
                    removed += 1
                except OSError as exc:
                    get_logger().info(f"清空缓存时跳过被占用文件: {path.name} ({exc})")
        return removed

    def prune(self, limit_bytes: int | None = None) -> int:
        """Evict least-recently-used videos until under the size limit.

        Returns the number of videos removed.
        """
        limit = limit_bytes if limit_bytes is not None else self._max_bytes
        videos = sorted(
            (p for p in self._dir.iterdir() if self._is_video(p)),
            key=lambda p: p.stat().st_mtime,
        )
        total = sum(p.stat().st_size for p in videos)
        removed = 0
        for video in videos:
            if total <= limit:
                break
            try:
                size = video.stat().st_size
                video.unlink()
            except OSError as exc:
                # 文件正被占用（播放器等），跳过，留待下次清理
                get_logger().info(f"清理缓存时跳过被占用文件: {video.name} ({exc})")
                continue
            video.with_suffix(".peaks.json").unlink(missing_ok=True)
            total -= size
            removed += 1
        return removed

    def total_bytes(self) -> int:
        return sum(
            p.stat().st_size for p in self._dir.iterdir() if self._is_video(p)
        )

    @staticmethod
    def _is_video(path: Path) -> bool:
        return path.is_file() and path.suffix not in (".part", ".json")

    def _cleanup_stale_parts(self) -> None:
        for part in self._dir.glob("*.part"):
            try:
                part.unlink()
            except OSError as exc:
                get_logger().info(f"清理临时文件失败: {part.name} ({exc})")


_cache: VideoCache | None = None


def get_video_cache() -> VideoCache:
    global _cache
    if _cache is None:
        _cache = VideoCache()
    return _cache
