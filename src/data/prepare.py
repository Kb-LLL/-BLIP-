from __future__ import annotations

import argparse
import csv
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from PIL import Image

from src.common import project_path, write_json


NORMAL_LINE = re.compile(
    r"^(?P<image>[^|]+)\|\s*(?P<number>\d+)\|\s*(?P<caption>.*)$"
)
MALFORMED_LINE = re.compile(
    r"^(?P<image>[^|]+)\|\s*(?P<number>\d+)\s{2,}(?P<caption>.+)$"
)


def clean_caption(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text.replace(" .", ".").replace(" ,", ",")


def parse_flickr30k_captions(path: str | Path) -> tuple[pd.DataFrame, list[dict]]:
    """Parse Flickr30k captions while recovering the known missing delimiter."""
    rows: list[dict] = []
    repairs: list[dict] = []
    source = project_path(path)
    with source.open("r", encoding="utf-8-sig", errors="replace") as file:
        header = next(file, "")
        if "image_name" not in header or "comment" not in header:
            raise ValueError(f"Unrecognized caption header in {source}")

        for line_number, raw_line in enumerate(file, start=2):
            line = raw_line.rstrip("\r\n")
            match = NORMAL_LINE.match(line)
            repaired = False
            if match is None:
                match = MALFORMED_LINE.match(line)
                repaired = match is not None
            if match is None:
                repairs.append(
                    {
                        "line_number": line_number,
                        "status": "skipped",
                        "original": line,
                    }
                )
                continue

            caption = clean_caption(match.group("caption"))
            if not caption:
                repairs.append(
                    {
                        "line_number": line_number,
                        "status": "empty_caption_skipped",
                        "original": line,
                    }
                )
                continue
            row = {
                "image_name": match.group("image").strip(),
                "caption_number": int(match.group("number")),
                "caption": caption,
            }
            rows.append(row)
            if repaired:
                repairs.append(
                    {
                        "line_number": line_number,
                        "status": "missing_delimiter_repaired",
                        "original": line,
                        "repaired": (
                            f"{row['image_name']}| {row['caption_number']}| "
                            f"{row['caption']}"
                        ),
                    }
                )

    frame = pd.DataFrame(rows)
    if frame.empty:
        raise ValueError(f"No captions parsed from {source}")
    return frame, repairs


def split_image_names(
    names: list[str],
    seed: int = 42,
    train_ratio: float = 0.8,
    val_ratio: float = 0.1,
) -> dict[str, list[str]]:
    unique_names = sorted(set(names))
    random.Random(seed).shuffle(unique_names)
    train_end = int(len(unique_names) * train_ratio)
    val_end = train_end + int(len(unique_names) * val_ratio)
    return {
        "train": unique_names[:train_end],
        "val": unique_names[train_end:val_end],
        "test": unique_names[val_end:],
    }


def _check_images(image_dir: Path, names: set[str]) -> tuple[list[str], list[str]]:
    existing = {path.name for path in image_dir.glob("*.jpg")}
    return sorted(names - existing), sorted(existing - names)


def prepare_dataset(
    captions_file: str | Path = "data/results.csv",
    image_dir: str | Path = "data/flickr30k_images",
    output_dir: str | Path = "outputs/data",
    seed: int = 42,
    train_ratio: float = 0.8,
    val_ratio: float = 0.1,
    verify_images: bool = True,
) -> dict:
    captions, repairs = parse_flickr30k_captions(captions_file)
    image_root = project_path(image_dir)
    target = project_path(output_dir)
    target.mkdir(parents=True, exist_ok=True)

    grouped_sizes = captions.groupby("image_name").size()
    bad_caption_counts = grouped_sizes[grouped_sizes != 5]
    if not bad_caption_counts.empty:
        raise ValueError(
            "Every Flickr30k image must have five captions after cleaning: "
            f"{bad_caption_counts.to_dict()}"
        )

    image_names = set(captions["image_name"])
    missing_images, unreferenced_images = _check_images(image_root, image_names)
    if missing_images:
        raise FileNotFoundError(
            f"{len(missing_images)} captioned images are missing; first: "
            f"{missing_images[:5]}"
        )

    splits = split_image_names(
        captions["image_name"].tolist(), seed, train_ratio, val_ratio
    )
    name_to_split = {
        image_name: split
        for split, split_names in splits.items()
        for image_name in split_names
    }
    captions["split"] = captions["image_name"].map(name_to_split)
    captions["image_path"] = captions["image_name"].map(
        lambda name: str((image_root / name).resolve())
    )

    captions.to_csv(target / "captions_clean.csv", index=False, encoding="utf-8-sig")
    for split in ("train", "val", "test"):
        split_frame = captions[captions["split"] == split].copy()
        split_frame.to_csv(
            target / f"{split}.csv", index=False, encoding="utf-8-sig"
        )

    lengths = captions["caption"].str.split().str.len()
    summary = {
        "seed": seed,
        "total_images": int(captions["image_name"].nunique()),
        "total_captions": int(len(captions)),
        "captions_per_image": {
            str(key): int(value)
            for key, value in Counter(grouped_sizes.tolist()).items()
        },
        "split_images": {key: len(value) for key, value in splits.items()},
        "split_captions": {
            split: int((captions["split"] == split).sum()) for split in splits
        },
        "caption_words": {
            "min": int(lengths.min()),
            "mean": round(float(lengths.mean()), 3),
            "median": float(lengths.median()),
            "max": int(lengths.max()),
        },
        "repairs": repairs,
        "missing_images": missing_images,
        "unreferenced_images": unreferenced_images,
    }

    if verify_images:
        corrupt: list[str] = []
        for name in sorted(image_names):
            try:
                with Image.open(image_root / name) as image:
                    image.verify()
            except Exception:
                corrupt.append(name)
        summary["corrupt_images"] = corrupt
        if corrupt:
            raise ValueError(f"Found corrupt images: {corrupt[:10]}")

    write_json(target / "data_summary.json", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare the Flickr30k dataset")
    parser.add_argument("--captions-file", default="data/results.csv")
    parser.add_argument("--image-dir", default="data/flickr30k_images")
    parser.add_argument("--output-dir", default="outputs/data")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--skip-image-verification", action="store_true")
    args = parser.parse_args()
    summary = prepare_dataset(
        captions_file=args.captions_file,
        image_dir=args.image_dir,
        output_dir=args.output_dir,
        seed=args.seed,
        verify_images=not args.skip_image_verification,
    )
    print(f"Prepared {summary['total_images']:,} images.")
    print(f"Split: {summary['split_images']}")
    print(f"Repairs: {len(summary['repairs'])}")


if __name__ == "__main__":
    main()

