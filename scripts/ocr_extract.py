#!/usr/bin/env python3
"""Preprocess local Instagram images and extract OCR text.

Engine order:
1. Apple Vision OCR via scripts/vision_ocr.swift on macOS.
2. tesseract CLI if installed.
3. pytesseract/Pillow if installed.
4. accessibility_caption fallback from Instagram metadata.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from school_support import ROOT, default_school_id, ensure_school_dirs
VISION_SCRIPT = ROOT / "scripts" / "vision_ocr.swift"


def display_path(path: Path) -> str:
    candidate = path if path.is_absolute() else (ROOT / path)
    try:
        return str(candidate.relative_to(ROOT))
    except ValueError:
        return str(path)


def read_posts(path: Path) -> List[Dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload.get("posts", [])


def try_pillow_preprocess(source: Path, destination: Path) -> bool:
    try:
        from PIL import Image, ImageOps, ImageFilter
    except Exception:
        return False

    image = Image.open(source).convert("RGB")
    gray = ImageOps.grayscale(image)
    # Autocrop near-white margins, then add a little padding back to avoid
    # clipping border text on announcement templates.
    inverted = ImageOps.invert(gray)
    bbox = inverted.point(lambda p: 255 if p > 12 else 0).getbbox()
    if bbox:
        image = image.crop(bbox)
        image = ImageOps.expand(image, border=24, fill="white")
    image = ImageOps.grayscale(image)
    image = ImageOps.autocontrast(image)
    image = image.filter(ImageFilter.SHARPEN)
    scale = 2 if max(image.size) < 1800 else 1
    if scale > 1:
        image = image.resize((image.width * scale, image.height * scale))
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination)
    return True


def preprocess_image(source: Path, code: str, processed_dir: Path) -> Path:
    destination = processed_dir / "images" / f"{code}_ocr.png"
    if destination.exists():
        return destination
    if try_pillow_preprocess(source, destination):
        return destination

    # Lightweight fallback: preserve a separate processed path for reproducible
    # downstream OCR even when Pillow is not installed.
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    return destination


def run_command(command: List[str], timeout: int = 45) -> Tuple[bool, str]:
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=ROOT,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    text = completed.stdout.strip()
    if completed.returncode == 0 and text:
        return True, text
    return False, (completed.stderr or completed.stdout).strip()


def vision_command(processed_dir: Path) -> List[str]:
    vision_binary = processed_dir / "vision_ocr"
    swift_module_cache = processed_dir / "swift-module-cache"
    if shutil.which("swiftc") and VISION_SCRIPT.exists():
        if not vision_binary.exists() or vision_binary.stat().st_mtime < VISION_SCRIPT.stat().st_mtime:
            vision_binary.parent.mkdir(parents=True, exist_ok=True)
            swift_module_cache.mkdir(parents=True, exist_ok=True)
            completed = subprocess.run(
                [
                    "swiftc",
                    "-module-cache-path",
                    str(swift_module_cache),
                    str(VISION_SCRIPT),
                    "-o",
                    str(vision_binary),
                ],
                check=False,
                capture_output=True,
                text=True,
                cwd=ROOT,
            )
            if completed.returncode != 0:
                return ["swift", "-module-cache-path", str(swift_module_cache), str(VISION_SCRIPT)]
        return [str(vision_binary)]
    swift_module_cache.mkdir(parents=True, exist_ok=True)
    return ["swift", "-module-cache-path", str(swift_module_cache), str(VISION_SCRIPT)]


def apple_vision_ocr(image_path: Path, processed_dir: Path) -> Tuple[bool, str]:
    if platform.system() != "Darwin" or not shutil.which("swift") or not VISION_SCRIPT.exists():
        return False, "Apple Vision OCR unavailable"
    return run_command(vision_command(processed_dir) + [str(image_path)], timeout=60)


def tesseract_ocr(image_path: Path) -> Tuple[bool, str]:
    if not shutil.which("tesseract"):
        return False, "tesseract unavailable"
    return run_command(["tesseract", str(image_path), "stdout", "--psm", "6"], timeout=45)


def pytesseract_ocr(image_path: Path) -> Tuple[bool, str]:
    try:
        import pytesseract
        from PIL import Image
    except Exception:
        return False, "pytesseract unavailable"
    try:
        text = pytesseract.image_to_string(Image.open(image_path), config="--psm 6")
        return bool(text.strip()), text.strip()
    except Exception as exc:
        return False, str(exc)


def merge_texts(*texts: str) -> str:
    seen = set()
    merged: List[str] = []
    for text in texts:
        for line in (text or "").splitlines():
            clean = " ".join(line.strip().split())
            if clean and clean.lower() not in seen:
                seen.add(clean.lower())
                merged.append(clean)
    return "\n".join(merged)


def ocr_post(post: Dict, school_dir: Path, processed_dir: Path) -> Dict:
    image_path = school_dir / post.get("local_image", "")
    code = post.get("code", image_path.stem)
    engines = []
    ocr_texts = []

    if image_path.is_file():
        processed = preprocess_image(image_path, code, processed_dir)
        for name, runner in [
            ("apple_vision", lambda p: apple_vision_ocr(p, processed_dir)),
            ("tesseract_cli", tesseract_ocr),
            ("pytesseract", pytesseract_ocr),
        ]:
            ok, text = runner(processed)
            if ok:
                engines.append(name)
                ocr_texts.append(text)
            elif name == "apple_vision":
                # Keep only the first unavailable reason to make reports readable.
                engines.append(f"{name}_unavailable")
    else:
        processed = None

    fallback = post.get("accessibility_caption", "")
    raw_ocr_text = merge_texts(*ocr_texts, fallback)
    return {
        "code": code,
        "post_url": post.get("post_url", ""),
        "post_date": post.get("post_date", ""),
        "caption": post.get("caption", ""),
        "accessibility_caption": fallback,
        "source_image": post.get("local_image", ""),
        "processed_image": str(processed.relative_to(school_dir)) if processed else "",
        "raw_ocr_text": raw_ocr_text,
        "ocr_engines": engines,
        "usertags": post.get("usertags", []),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run OCR over downloaded Instagram images.")
    parser.add_argument("--school", default=default_school_id())
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--max-workers", type=int, default=None)
    args = parser.parse_args()

    school = ensure_school_dirs(args.school)
    processed_dir = school["processed_dir"]
    processed_dir.mkdir(parents=True, exist_ok=True)
    input_path = args.input or (school["raw_dir"] / "posts.json")
    output_path = args.output or (processed_dir / "ocr_results.json")
    posts = read_posts(input_path)
    max_workers = args.max_workers or min(8, max(1, (os.cpu_count() or 4) // 2))

    if len(posts) <= 1 or max_workers <= 1:
        results = [ocr_post(post, school["school_dir"], processed_dir) for post in posts]
    else:
        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(ocr_post, post, school["school_dir"], processed_dir)
                for post in posts
            ]
            for future in concurrent.futures.as_completed(futures):
                results.append(future.result())
        order = {post.get("code"): index for index, post in enumerate(posts)}
        results.sort(key=lambda item: order.get(item.get("code"), len(posts)))

    output_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OCR results written to {display_path(output_path)} ({len(results)} posts)")


if __name__ == "__main__":
    main()
