# -*- coding: utf-8 -*-
"""Rename herb images to Chinese herb names and remove bad matches from manifest.

This keeps downloaded files on disk but only exposes curated, herb-matching
images through manifest.json.  The web app and database read image paths from
that manifest.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
IMAGE_DIR = PROJECT_ROOT / "static" / "images" / "herbs"
MANIFEST_PATH = IMAGE_DIR / "manifest.json"


# Only keep entries whose current image visibly corresponds to the herb or its
# accepted source plant/material. Everything else falls back to default.svg.
CURATED_KEEP = {
    "五味子",
    "小茴香",
    "山茱萸",
    "山药",
    "干姜",
    "当归",
    "杜仲",
    "红花",
    "人参",
    "半夏",
    "木通",
    "枸杞",
    "桂枝",
    "枳壳",
    "栀子",
    "橘皮",
    "没药",
    "炙甘草",
    "甘草",
    "生地",
    "白芍",
    "陈皮",
}


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    new_manifest = {}
    rejected_dir = IMAGE_DIR / "rejected"
    rejected_dir.mkdir(exist_ok=True)

    for herb, info in manifest.items():
        old_url = info.get("image_url", "")
        old_path = PROJECT_ROOT / old_url.lstrip("/")
        if herb not in CURATED_KEEP or not old_path.exists():
            if old_path.exists() and old_path.name != "default.svg":
                rejected_path = rejected_dir / old_path.name
                if not rejected_path.exists():
                    shutil.move(str(old_path), str(rejected_path))
            continue

        suffix = old_path.suffix.lower() or ".jpg"
        new_path = IMAGE_DIR / f"{herb}{suffix}"
        if old_path.resolve() != new_path.resolve():
            if new_path.exists():
                old_path.unlink()
            else:
                shutil.move(str(old_path), str(new_path))

        new_info = dict(info)
        new_info["image_url"] = f"/static/images/herbs/{new_path.name}"
        new_manifest[herb] = new_info

    MANIFEST_PATH.write_text(
        json.dumps(new_manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"kept {len(new_manifest)} curated herb images")
    print("renamed files:")
    for herb, info in new_manifest.items():
        print(f"{herb}: {info['image_url']}")


if __name__ == "__main__":
    main()
