#!/usr/bin/env python3
"""Register a new school and class year without overwriting another dataset."""

import argparse
import json
import re
import unicodedata
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from school_support import INDEX_PATH, SCHOOLS_DIR, load_school_index


def instagram_handle(value):
    handle = value.strip().lstrip("@")
    if "://" in handle:
        url = urlsplit(handle)
        if url.scheme != "https" or url.netloc.casefold() not in {"instagram.com", "www.instagram.com"}:
            raise ValueError("Use an HTTPS Instagram profile URL or a username.")
        handle = url.path.strip("/")
    if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", handle) or handle in {".", ".."}:
        raise ValueError("Use an Instagram profile URL or a username, not an individual post link.")
    return handle.lower()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def school_id_for(name, year):
    if not name.strip() or not 2000 <= year <= 2099:
        raise ValueError("Provide a school name and a four-digit class year from 2000 to 2099.")
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    return f"{slug or 'school'}-{year}"


def add_school(name, year, handle="", school_id="", name_zh="", make_default=False, timezone="UTC"):
    default_id = school_id_for(name, year)
    school_id = school_id or default_id
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", school_id):
        raise ValueError("The ID may contain only lowercase letters, digits, and single hyphens.")
    if timezone != "UTC":
        try:
            ZoneInfo(timezone)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Use UTC or a valid IANA timezone, such as America/New_York.") from None

    handle = instagram_handle(handle) if handle else ""
    index = load_school_index()
    school_dir = SCHOOLS_DIR / school_id
    index.setdefault("schools", [])
    if school_dir.exists() or any(entry["id"] == school_id for entry in index["schools"]):
        raise ValueError(f"Dataset {school_id} already exists; edit its config instead.")

    relative = f"schools/{school_id}"
    config = {
        "nameEn": f"{name.strip()} Class of {year}",
        "nameZh": f"{name_zh.strip()} {year}届" if name_zh.strip() else "",
        "eyebrow": f"{name.strip()} · Class of {year}",
        "pageTitleEn": "College Destinations",
        "instagramUsername": handle,
        "instagramHandle": f"@{handle}" if handle else "",
        "instagramUrl": f"https://www.instagram.com/{handle}/" if handle else "",
        "postTimezone": timezone,
        "studentsPath": f"{relative}/data/students.json",
        "rankingsPath": "data/college_rankings.json",
        "assetsBasePath": relative,
    }
    (school_dir / "data").mkdir(parents=True)
    (school_dir / "assets" / "images").mkdir(parents=True)
    write_json(school_dir / "config.json", config)
    write_json(school_dir / "data" / "students.json", [])
    index["schools"].append({"id": school_id, "configPath": f"{relative}/config.json"})
    if make_default or len(index["schools"]) == 1:
        index["defaultSchool"] = school_id
    write_json(INDEX_PATH, index)
    return school_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--year", required=True, type=int)
    parser.add_argument("--instagram", default="", help="Profile URL or username. Optional for CSV imports.")
    parser.add_argument("--id", default="", help="Override the generated dataset ID.")
    parser.add_argument("--name-zh", default="", help="Optional Chinese school name.")
    parser.add_argument("--timezone", default="UTC", help="Timezone used to display Instagram post dates.")
    parser.add_argument("--make-default", action="store_true")
    args = parser.parse_args()
    try:
        school_id = add_school(args.name, args.year, args.instagram, args.id, args.name_zh, args.make_default, args.timezone)
    except ValueError as exc:
        parser.error(str(exc))
    print(f"Added {school_id}. Use --school {school_id} when importing data.")


if __name__ == "__main__":
    main()
