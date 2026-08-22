"""视觉特征文本的解析、格式化与排序（说话人 / 唱歌人）。

视觉特征字段为固定格式的多行文本，每条记录形如::

    说话人1:
        外貌特征: 短发，...
        年龄与性别: 中年，男性

说话人与唱歌人各自独立编号，输出时按「先说话人、后唱歌人」且按序号升序排列。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

KIND_SPEAKER = "说话人"
KIND_SINGER = "唱歌人"
KIND_HARMONY = "和声"
KINDS = (KIND_SPEAKER, KIND_SINGER)

AGES = ("儿童", "少年", "青年", "中年", "老年")
GENDERS = ("男性", "女性", "无法确定")
APPEARANCE_PRESETS = ("画外音",)

HARMONY_APPEARANCES = ("和声", "画外音（和声）")
HARMONY_AGES = ("和声",)
HARMONY_GENDERS = ("男性和声", "女性和声", "男女都有", "无法确定")

VISUAL_FEATURE_LABEL = "视觉特征"
INDENT = "    "

_HEADER_RE = re.compile(r"^(说话人|唱歌人|和声)(\d+):\s*$")


@dataclass
class VisualFeatureEntry:
    kind: str
    index: int
    appearance: str
    age: str
    gender: str


def parse_entries(text: str) -> list[VisualFeatureEntry]:
    """按行解析文本为条目列表；缺少外貌特征的残缺块会被忽略。"""
    entries: list[VisualFeatureEntry] = []
    current: dict | None = None

    def flush() -> None:
        nonlocal current
        if current is not None and current.get("appearance") is not None:
            entries.append(
                VisualFeatureEntry(
                    kind=current["kind"],
                    index=current["index"],
                    appearance=current["appearance"],
                    age=current.get("age", ""),
                    gender=current.get("gender", ""),
                )
            )
        current = None

    for line in (text or "").splitlines():
        stripped = line.strip()
        match = _HEADER_RE.match(stripped)
        if match:
            flush()
            current = {
                "kind": match.group(1),
                "index": int(match.group(2)),
                "appearance": None,
                "age": "",
                "gender": "",
            }
            continue
        if current is None:
            continue
        if stripped.startswith("外貌特征:"):
            current["appearance"] = stripped[len("外貌特征:"):].strip()
        elif stripped.startswith("年龄与性别:"):
            rest = stripped[len("年龄与性别:"):].strip()
            parts = re.split(r"[，,]", rest, maxsplit=1)
            current["age"] = parts[0].strip()
            current["gender"] = parts[1].strip() if len(parts) > 1 else ""
    flush()
    return entries


def next_index(entries: list[VisualFeatureEntry], kind: str) -> int:
    max_index = 0
    for entry in entries:
        if entry.kind == kind:
            max_index = max(max_index, entry.index)
    return max_index + 1


def format_entry(entry: VisualFeatureEntry) -> str:
    return "\n".join(
        (
            f"{entry.kind}{entry.index}:",
            f"{INDENT}外貌特征: {entry.appearance}",
            f"{INDENT}年龄与性别: {entry.age}，{entry.gender}",
        )
    )


def format_entries(entries: list[VisualFeatureEntry]) -> str:
    return "\n\n".join(format_entry(entry) for entry in entries)


def sort_entries(entries: list[VisualFeatureEntry]) -> list[VisualFeatureEntry]:
    order = {KIND_SPEAKER: 0, KIND_SINGER: 1, KIND_HARMONY: 2}
    return sorted(entries, key=lambda e: (order.get(e.kind, 9), e.index))


def normalize_text(text: str) -> str:
    """解析并按规则排序后重新格式化；无法解析时原样返回。"""
    entries = parse_entries(text)
    if not entries:
        return (text or "").strip()
    return format_entries(sort_entries(entries))
