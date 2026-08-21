"""单个题目视图: content (left) + video (center) + answers (right)."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QWidget

from workbench.core.schema import TaskScheme
from workbench.core.segments import apply_segments, extract_segments
from workbench.core.taskpack import TaskPack
from workbench.render.content_view import ContentView
from workbench.render.fields import AnswerPanel
from workbench.render.video_area import VideoArea


class TaskItemView(QWidget):
    save_requested = Signal()
    submit_requested = Signal()

    def __init__(
        self,
        scheme: TaskScheme,
        pack: TaskPack,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._scheme = scheme
        self._pack = pack
        self._video_loaded = False

        self._content = ContentView(scheme.content_fields, pack.content)
        self._video = VideoArea()
        self._video.segments_changed.connect(self._on_segments_changed)
        self._answers = AnswerPanel(scheme.answer_fields, pack.answers)

        self._answers.save_requested.connect(self.save_requested)
        self._answers.submit_requested.connect(self.submit_requested)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        layout.addWidget(self._content, 1)
        layout.addWidget(self._video, 3)
        layout.addWidget(self._answers, 2)

    @property
    def pack(self) -> TaskPack:
        return self._pack

    def current_answers(self) -> dict:
        return self._answers.values()

    def ensure_video_loaded(self) -> None:
        if not self._video_loaded:
            self._video_loaded = True
            self._video.set_source(self._pack.video_url)
            self._video.set_segments(extract_segments(self._scheme, self._pack))

    def _on_segments_changed(self, segments: list) -> None:
        apply_segments(self._scheme, self._pack, segments)
