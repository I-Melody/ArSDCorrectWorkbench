"""题包 model: one annotatable data item (题目)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class TaskPack:
    data_id: str
    content: dict[str, str] = field(default_factory=dict)
    video_url: str = ""
    answers: dict[str, Any] = field(default_factory=dict)  # field label -> value
    subtask_id: str = ""
    raw: dict[str, Any] = field(default_factory=dict)  # original dataList item
