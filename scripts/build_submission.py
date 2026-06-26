from __future__ import annotations

import argparse
import os
import re
import zipfile
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROJECT_NAME = "基于BLIP图像字幕生成与语音播报的视障辅助系统"
MAX_SUBMISSION_BYTES = 200 * 1024 * 1024

ROOT_FILES = {
    ".gitignore",
    "app.py",
    "pyproject.toml",
    "README.md",
    "requirements.txt",
    "requirements-lock.txt",
    "课程设计报告-初稿.docx",
    "答辩演示文稿-初稿.pptx",
}
SOURCE_DIRECTORIES = ("configs", "docs", "scripts", "src", "tests")
OUTPUT_FILES = (
    "outputs/acceptance/acceptance_report.json",
    "outputs/data/data_summary.json",
    "outputs/training/history.csv",
    "outputs/training/parameter_stats.json",
    "outputs/training/training_summary.json",
)
OUTPUT_DIRECTORIES = (
    "outputs/training/best_adapter",
    "outputs/figures",
)
SKIP_PARTS = {
    "__pycache__",
    ".pytest_cache",
    ".git",
    ".idea",
    ".vscode",
}
SKIP_SUFFIXES = {".pyc", ".pyo", ".tmp", ".log"}


def _safe_name(value: str) -> str:
    value = re.sub(r'[<>:"/\\|?*]+', "-", value.strip())
    return re.sub(r"\s+", "", value) or "未命名项目"


def _should_include(path: Path) -> bool:
    return (
        path.is_file()
        and not any(part in SKIP_PARTS for part in path.parts)
        and path.suffix.lower() not in SKIP_SUFFIXES
    )


def _iter_directory(directory: Path):
    if not directory.exists():
        return
    for path in sorted(directory.rglob("*")):
        if _should_include(path):
            yield path


def _add_file(
    archive: zipfile.ZipFile,
    path: Path,
    package_root: str,
    archive_relative: Path | None = None,
) -> None:
    relative = archive_relative or path.relative_to(ROOT)
    archive.write(path, (Path(package_root) / relative).as_posix())


def _demo_images(limit: int = 3) -> list[Path]:
    curated_dir = ROOT / "demo_images"
    if curated_dir.exists():
        curated = [
            path
            for path in sorted(curated_dir.iterdir())
            if path.is_file()
            and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        ]
        if curated:
            return curated[:limit]

    image_dir = ROOT / "data" / "flickr30k_images"
    if not image_dir.exists():
        return []
    supported = {".jpg", ".jpeg", ".png", ".webp"}
    return [
        path
        for path in sorted(image_dir.iterdir())
        if path.is_file() and path.suffix.lower() in supported
    ][:limit]


def build_submission(
    group: str,
    project_name: str,
    output_dir: Path,
    include_predictions: bool = False,
) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    package_root = f"{_safe_name(group)}-{_safe_name(project_name)}"
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / f"{package_root}_{timestamp}.zip"

    included: list[str] = []
    missing: list[str] = []

    with zipfile.ZipFile(
        destination,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=6,
    ) as archive:
        for name in sorted(ROOT_FILES):
            path = ROOT / name
            if path.exists():
                _add_file(archive, path, package_root)
                included.append(name)
            else:
                missing.append(name)

        for directory_name in SOURCE_DIRECTORIES:
            directory = ROOT / directory_name
            for path in _iter_directory(directory):
                _add_file(archive, path, package_root)
                included.append(path.relative_to(ROOT).as_posix())

        for name in OUTPUT_FILES:
            path = ROOT / name
            if path.exists():
                _add_file(archive, path, package_root)
                included.append(name)

        for directory_name in OUTPUT_DIRECTORIES:
            directory = ROOT / directory_name
            for path in _iter_directory(directory):
                _add_file(archive, path, package_root)
                included.append(path.relative_to(ROOT).as_posix())

        evaluation_dir = ROOT / "outputs" / "evaluation"
        if evaluation_dir.exists():
            patterns = ("*_metrics.json",)
            if include_predictions:
                patterns += ("*_predictions.csv",)
            for pattern in patterns:
                for path in sorted(evaluation_dir.glob(pattern)):
                    _add_file(archive, path, package_root)
                    included.append(path.relative_to(ROOT).as_posix())

        for path in _demo_images():
            relative = Path("demo_images") / path.name
            _add_file(archive, path, package_root, relative)
            included.append(relative.as_posix())

        manifest = [
            "BLIP视障辅助系统提交包清单",
            f"生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}",
            f"项目目录：{package_root}",
            "",
            "已排除：Flickr30k完整数据集、Hugging Face模型缓存、TTS模型缓存、运行日志。",
            "原因：课程要求提交包尽量控制在200MB以内；数据集与模型获取方式见README.md。",
            "",
            f"文件数量：{len(included)}",
        ]
        if missing:
            manifest.extend(("", "生成时尚未存在的可选文件：", *missing))
        archive.writestr(
            (Path(package_root) / "SUBMISSION_MANIFEST.txt").as_posix(),
            "\n".join(manifest).encode("utf-8"),
        )

    size = destination.stat().st_size
    if size > MAX_SUBMISSION_BYTES:
        raise RuntimeError(
            f"提交包大小为 {size / 1024 / 1024:.1f} MB，超过 200 MB：{destination}"
        )
    return destination


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="生成小于200MB的课程设计提交包")
    parser.add_argument(
        "--group",
        default=os.environ.get("BLIP_GROUP_NO", "组号待填写"),
        help="课程小组号，例如 08组",
    )
    parser.add_argument(
        "--project-name",
        default=DEFAULT_PROJECT_NAME,
        help="提交目录中的项目名称",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "submission",
        help="ZIP 输出目录",
    )
    parser.add_argument(
        "--include-predictions",
        action="store_true",
        help="同时包含完整测试集预测 CSV",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    destination = build_submission(
        group=args.group,
        project_name=args.project_name,
        output_dir=args.output_dir,
        include_predictions=args.include_predictions,
    )
    print(
        f"Generated: {destination} "
        f"({destination.stat().st_size / 1024 / 1024:.2f} MB)"
    )


if __name__ == "__main__":
    main()
