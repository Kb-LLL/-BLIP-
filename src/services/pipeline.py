from __future__ import annotations

from pathlib import Path
from typing import Callable, Iterable

from PIL import Image

from src.common import load_yaml, project_path
from src.services.captioner import BlipCaptioner
from src.services.database import MySQLResultStore
from src.services.export import export_results
from src.services.heatmap import create_attention_heatmap
from src.services.keywords import ChineseKeywordExtractor
from src.services.translator import ChineseTranslator
from src.services.tts import SpeechSynthesizer
from src.services.types import CaptionResult


class VisionAssistantPipeline:
    def __init__(self, config_path: str | Path = "configs/app.yaml") -> None:
        config = load_yaml(config_path)
        caption = config["caption"]
        translation = config["translation"]
        keywords = config["keywords"]
        tts = config["tts"]
        runtime = config["runtime"]
        database = config.get("database", {})
        self.output_dir = project_path(runtime["output_dir"])
        self.max_batch_size = int(runtime["max_batch_size"])
        self.captioner = BlipCaptioner(
            model_name=caption["model_name"],
            adapter_path=project_path(caption["adapter_path"]),
            device=caption["device"],
            max_length=int(caption["max_length"]),
            num_beams=int(caption["num_beams"]),
        )
        self.translator = ChineseTranslator(
            translation["model_name"], translation["device"]
        )
        self.keywords = ChineseKeywordExtractor(
            keywords["model_name"], int(keywords["top_n"])
        )
        self.tts = SpeechSynthesizer(
            tts["model_name"],
            project_path(tts["output_dir"]),
            bool(tts["prefer_coqui"]),
            int(tts.get("timeout_seconds", 300)),
        )
        self.database = MySQLResultStore(database)

    def _save_to_database(self, result: CaptionResult, source: str) -> None:
        write_result = self.database.save_result(result, source=source)
        result.database_id = write_result.inserted_id
        result.database_error = write_result.error

    @staticmethod
    def _load_image(image: Image.Image | str | Path) -> tuple[Image.Image, str]:
        if isinstance(image, Image.Image):
            return image.convert("RGB"), "camera_image.jpg"
        path = Path(image)
        with Image.open(path) as source:
            loaded = source.convert("RGB")
        return loaded, path.name

    def process(
        self,
        image: Image.Image | str | Path,
        with_audio: bool = True,
        with_heatmap: bool = True,
        source: str = "single",
    ) -> CaptionResult:
        loaded, filename = self._load_image(image)
        caption_en, score, elapsed = self.captioner.generate(loaded)
        caption_zh = self.translator.translate(caption_en)
        keywords = self.keywords.extract(caption_zh)
        audio_path = None
        error = None
        if with_audio:
            try:
                audio_path = self.tts.synthesize(caption_zh)
            except Exception as exc:
                error = f"语音生成失败：{exc}"
        heatmap_path = None
        if with_heatmap:
            heatmap_path = create_attention_heatmap(
                self.captioner.model,
                self.captioner.processor,
                loaded,
                self.output_dir / "heatmaps",
                self.captioner.device,
            )
        result = CaptionResult(
            filename=filename,
            caption_en=caption_en,
            caption_zh=caption_zh,
            keywords=keywords,
            audio_path=audio_path,
            model_name=(
                f"{self.captioner.model_name} + Flickr30k LoRA"
                if self.captioner.adapter_path
                and self.captioner.adapter_path.exists()
                else self.captioner.model_name
            ),
            generation_time=elapsed,
            sequence_score=score,
            heatmap_path=heatmap_path,
            error=error,
        )
        self._save_to_database(result, source=source)
        return result

    def process_batch(
        self,
        files: Iterable[str | Path],
        progress: Callable[[int, int], None] | None = None,
    ) -> tuple[list[CaptionResult], str, str | None]:
        paths = list(files)
        if not paths:
            raise ValueError("请至少上传一张图片。")
        if len(paths) > self.max_batch_size:
            raise ValueError(f"单次最多处理 {self.max_batch_size} 张图片。")
        results = []
        for index, path in enumerate(paths, start=1):
            try:
                result = self.process(
                    path,
                    with_audio=True,
                    with_heatmap=False,
                    source="batch",
                )
            except Exception as exc:
                result = CaptionResult(
                    filename=Path(path).name,
                    caption_en="",
                    caption_zh="",
                    keywords=[],
                    audio_path=None,
                    model_name=(
                        f"{self.captioner.model_name} + Flickr30k LoRA"
                        if self.captioner.adapter_path
                        and self.captioner.adapter_path.exists()
                        else self.captioner.model_name
                    ),
                    generation_time=0.0,
                    sequence_score=None,
                    error=str(exc),
                )
                self._save_to_database(result, source="batch")
            results.append(result)
            if progress:
                progress(index, len(paths))
        xlsx_path, zip_path = export_results(
            results, self.output_dir / "exports"
        )
        export_write = self.database.save_batch_export(results, xlsx_path, zip_path)
        if export_write.error:
            for result in results:
                if not result.database_error:
                    result.database_error = (
                        f"批量导出记录写入 MySQL 失败：{export_write.error}"
                    )
        return results, xlsx_path, zip_path
