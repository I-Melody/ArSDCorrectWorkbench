"""视频片段模型: 从题包中提取视频切分片段（起止时间 + 对话人），并回写。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from workbench.core.schema import COMPONENT_VIDEO_SEGMENT, TaskScheme
from workbench.core.taskpack import TaskPack

_SPEAKER_NAME_RE = re.compile(r"^([A-Za-z]+)_(\d+)$")
SPEAKER_KINDS = ("SPEAKER", "SINGER")


def speaker_sort_key(speaker: str) -> tuple[int, int, str]:
    """标签行排序键：先 SPEAKER 后 SINGER，其余靠后；同类型内按编号升序。"""
    name = (speaker or "").strip().upper()
    match = _SPEAKER_NAME_RE.match(name)
    if match and match.group(1) in SPEAKER_KINDS:
        return (SPEAKER_KINDS.index(match.group(1)), int(match.group(2)), name)
    return (len(SPEAKER_KINDS), 0, name)


@dataclass
class VideoSegment:
    id: Any
    start_ms: int
    end_ms: int
    speaker: str


def new_segment_id(segments: list[VideoSegment]) -> Any:
    """Return an id not already present, preferring max(int) + 1."""
    existing = {segment.id for segment in segments}
    max_int = 0
    for segment in segments:
        try:
            max_int = max(max_int, int(segment.id))
        except (TypeError, ValueError):
            pass
    candidate = max_int + 1
    while candidate in existing:
        candidate += 1
    return candidate


def _segment_field_label(scheme: TaskScheme) -> str | None:
    for field in scheme.answer_fields:
        if field.component_name == COMPONENT_VIDEO_SEGMENT:
            return field.label
    return None


def extract_segments(scheme: TaskScheme, pack: TaskPack) -> list[VideoSegment]:
    """Read the DtVideoSegment answer's ``timeSegments`` into editable models."""
    label = _segment_field_label(scheme)
    if label is None:
        return []
    value = pack.answers.get(label)
    if not isinstance(value, dict):
        return []

    segments: list[VideoSegment] = []
    for item in value.get("timeSegments") or []:
        if not isinstance(item, dict):
            continue
        speaker = ""
        for answer in item.get("segmentAnswers") or []:
            if isinstance(answer, dict) and answer.get("title") == "对话人":
                speaker = str(answer.get("value") or "")
                break
        start = float(item.get("startTime") or 0)
        end = float(item.get("endTime") or start)
        segments.append(
            VideoSegment(
                id=item.get("id"),
                start_ms=round(start * 1000),
                end_ms=round(end * 1000),
                speaker=speaker,
            )
        )
    return segments


def apply_segments(
    scheme: TaskScheme, pack: TaskPack, segments: list[VideoSegment]
) -> None:
    """Sync ``pack.answers`` timeSegments to the edited segment list.

    Existing items are updated in place (matched by id); items removed from the
    list are dropped; new ids are appended with a fresh timeSegment dict.
    """
    label = _segment_field_label(scheme)
    if label is None:
        return
    value = pack.answers.get(label)
    if not isinstance(value, dict):
        return
    existing = value.get("timeSegments")
    if not isinstance(existing, list):
        existing = []

    by_id: dict[Any, dict] = {
        item.get("id"): item for item in existing if isinstance(item, dict)
    }
    fps = value.get("fps") or 0
    try:
        fps = float(fps)
    except (TypeError, ValueError):
        fps = 0

    rebuilt: list[dict] = []
    for segment in sorted(segments, key=lambda s: (s.start_ms, s.end_ms)):
        start_seconds = round(segment.start_ms / 1000.0, 3)
        end_seconds = round(segment.end_ms / 1000.0, 3)
        item = by_id.get(segment.id)
        if item is None:
            item = {
                "id": segment.id,
                "label": "新片段",
                "startTime": start_seconds,
                "endTime": end_seconds,
                "startFrame": int(segment.start_ms / 1000.0 * fps) if fps > 0 else 0,
                "endFrame": int(segment.end_ms / 1000.0 * fps) if fps > 0 else 0,
                "segmentAnswers": [{"title": "对话人", "value": segment.speaker}],
            }
        else:
            item["startTime"] = start_seconds
            item["endTime"] = end_seconds
            if fps > 0:
                item["startFrame"] = int(segment.start_ms / 1000.0 * fps)
                item["endFrame"] = int(segment.end_ms / 1000.0 * fps)
            _set_speaker(item, segment.speaker)
        rebuilt.append(item)

    value["timeSegments"] = rebuilt


def _set_speaker(item: dict, speaker: str) -> None:
    answers = item.get("segmentAnswers")
    if not isinstance(answers, list):
        answers = []
        item["segmentAnswers"] = answers
    for answer in answers:
        if isinstance(answer, dict) and answer.get("title") == "对话人":
            answer["value"] = speaker
            return
    answers.append({"title": "对话人", "value": speaker})


def organize_speakers(segments: list[VideoSegment]) -> None:
    """就地规范化并重排片段说话人名称。

    1. 小写英文全部转为大写。
    2. 编号为一位数时补零为两位（``SPEAKER_1`` → ``SPEAKER_01``）。
    3. 编号以 ``00`` 开头时从 ``01`` 起重新顺延（由第 4 步重排一并完成）。
    4. 每种类型（SPEAKER / SINGER）独立地按其首个片段的最早出现时间排序，
       并从 ``01`` 起重新编号；非 SPEAKER/SINGER 名称仅转大写、不重排。
    """
    if not segments:
        return

    normalized: list[tuple[str, str | None]] = []
    for segment in segments:
        name = (segment.speaker or "").strip().upper()
        kind: str | None = None
        match = _SPEAKER_NAME_RE.match(name)
        if match and match.group(1) in SPEAKER_KINDS:
            kind = match.group(1)
            name = f"{kind}_{int(match.group(2)):02d}"
        normalized.append((name, kind))

    mapping: dict[str, str] = {}
    for kind in SPEAKER_KINDS:
        earliest: dict[str, int] = {}
        for segment, (name, seg_kind) in zip(segments, normalized):
            if seg_kind != kind:
                continue
            start = segment.start_ms
            earliest[name] = start if name not in earliest else min(earliest[name], start)
        for index, name in enumerate(sorted(earliest, key=lambda n: earliest[n]), 1):
            mapping[name] = f"{kind}_{index:02d}"

    for segment, (name, kind) in zip(segments, normalized):
        segment.speaker = mapping[name] if kind is not None else name
