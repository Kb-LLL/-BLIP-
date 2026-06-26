from __future__ import annotations

import shutil
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Iterable

import pandas as pd

from src.services.simple_xlsx import write_xlsx
from src.services.types import CaptionResult


def export_results(
    results: Iterable[CaptionResult],
    output_dir: str | Path = "outputs/runtime/exports",
) -> tuple[str, str | None]:
    rows = list(results)
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    token = uuid.uuid4().hex[:8]
    xlsx_path = destination / f"识别结果_{stamp}_{token}.xlsx"

    public_rows = [
        {
            "图片名": row.filename,
            "中文描述": row.caption_zh,
            "关键词": "、".join(row.keywords),
            "模型": row.model_name,
            "处理耗时(秒)": round(row.generation_time, 3),
            "可信度参考": row.sequence_score,
            "音频文件": Path(row.audio_path).name if row.audio_path else "",
            "生成时间": datetime.now().isoformat(timespec="seconds"),
            "错误": row.error or "",
        }
        for row in rows
    ]
    technical_rows = [
        {
            "image_name": row.filename,
            "caption_en": row.caption_en,
            "caption_zh": row.caption_zh,
            "sequence_score": row.sequence_score,
            "heatmap_path": row.heatmap_path or "",
        }
        for row in rows
    ]
    try:
        with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
            pd.DataFrame(public_rows).to_excel(
                writer, sheet_name="识别结果", index=False
            )
            pd.DataFrame(technical_rows).to_excel(
                writer, sheet_name="技术详情", index=False
            )
    except (ImportError, ModuleNotFoundError):
        write_xlsx(
            xlsx_path,
            {"识别结果": public_rows, "技术详情": technical_rows},
        )

    audio_rows = [row for row in rows if row.audio_path and Path(row.audio_path).exists()]
    if not audio_rows:
        return str(xlsx_path), None
    zip_path = destination / f"语音结果_{stamp}_{token}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        used_names: set[str] = set()
        for index, row in enumerate(audio_rows, start=1):
            source = Path(row.audio_path)
            safe_stem = Path(row.filename).stem[:60] or f"image_{index}"
            name = f"{safe_stem}{source.suffix}"
            if name in used_names:
                name = f"{safe_stem}_{index}{source.suffix}"
            used_names.add(name)
            archive.write(source, arcname=name)
    return str(xlsx_path), str(zip_path)
