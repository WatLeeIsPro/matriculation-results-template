#!/usr/bin/env python3
"""Import authorized Instagram images or a folder of manually exported images."""

import argparse
import datetime as dt
import getpass
import json
import os
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from instagram_api import api_posts
from school_support import default_school_id, ensure_school_dirs


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_BYTES = 15 * 1024 * 1024
TOKEN_ENV = "INSTAGRAM_ACCESS_TOKEN"


def manual_posts(folder, school):
    manifest = folder / "metadata.json"
    metadata = json.loads(manifest.read_text(encoding="utf-8-sig")) if manifest.is_file() else {}
    if not isinstance(metadata, dict):
        raise ValueError("metadata.json must map image filenames or stems to metadata objects.")
    images = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES)
    if not images:
        raise ValueError("No JPG, PNG, or WebP images found in the manual import folder.")
    codes = set()
    for image in images:
        code = image.stem
        if code.casefold() in codes:
            raise ValueError("Image stems must be unique, even when the file extensions differ.")
        details = metadata.get(image.name, metadata.get(code, {}))
        if not isinstance(details, dict):
            raise ValueError(f"Invalid metadata for {image.name}.")
        target = school["images_dir"] / image.name
        if image.resolve() != target.resolve():
            shutil.copy2(image, target)
        codes.add(code.casefold())
        yield {
            "code": code,
            "post_url": details.get("post_url", ""),
            "post_date": details.get("post_date", ""),
            "caption": details.get("caption", ""),
            "local_image": target.relative_to(school["school_dir"]).as_posix(),
        }


def download_image(url, destination):
    if destination.is_file() and destination.stat().st_size:
        return
    request = urllib.request.Request(url, headers={"User-Agent": "MatriculationTemplate/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            if not response.headers.get_content_type().startswith("image/"):
                raise ValueError("Instagram did not return an image.")
            data = response.read(MAX_IMAGE_BYTES + 1)
    except urllib.error.URLError:
        raise RuntimeError(f"Could not download Instagram image {destination.name}.") from None
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise ValueError(f"Instagram image {destination.name} is empty or too large.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)


def instagram_posts(school, limit, token=None):
    handle = school.get("instagramUsername")
    if not handle:
        raise ValueError("Set an Instagram username in the school config, or use --manual-dir.")
    allow_prompt = token is None
    token = token or os.environ.get(TOKEN_ENV, "")
    if not token and allow_prompt and sys.stdin.isatty():
        token = getpass.getpass(f"Meta access token for @{handle}: ")
    if not token:
        raise ValueError(f"Set {TOKEN_ENV} or run from an interactive terminal. Do not save tokens in the repo.")
    zone = school.get("postTimezone") or "UTC"
    try:
        timezone = dt.timezone.utc if zone == "UTC" else ZoneInfo(zone)
    except ZoneInfoNotFoundError:
        raise ValueError(f"Timezone {zone} is unavailable. Install tzdata or use UTC.") from None

    for post in api_posts(handle, token, timezone=timezone, limit=limit):
        image_url = post.pop("image_url")
        download_image(image_url, school["school_dir"] / post["local_image"])
        yield post


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--school", default=default_school_id())
    parser.add_argument("--manual-dir", type=Path, help="Folder of images with optional metadata.json")
    parser.add_argument("--limit", type=int, help="Maximum number of image posts from the Instagram API")
    args = parser.parse_args()
    if args.limit is not None and (args.limit < 1 or args.manual_dir):
        parser.error("--limit must be positive and is only used with the Instagram API.")

    try:
        school = ensure_school_dirs(args.school)
        posts = list(manual_posts(args.manual_dir, school) if args.manual_dir else instagram_posts(school, args.limit))
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))

    output = school["raw_dir"] / "posts.json"
    output.write_text(json.dumps({"posts": posts}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Imported {len(posts)} posts to {output}")


if __name__ == "__main__":
    main()
