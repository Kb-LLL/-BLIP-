from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(slots=True)
class CaptionResult:
    filename: str
    caption_en: str
    caption_zh: str
    keywords: list[str]
    audio_path: str | None
    model_name: str
    generation_time: float
    sequence_score: float | None
    heatmap_path: str | None = None
    error: str | None = None
    database_id: int | None = None
    database_error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["keywords_text"] = "、".join(self.keywords)
        return payload
