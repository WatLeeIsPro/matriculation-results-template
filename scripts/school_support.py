#!/usr/bin/env python3
"""Helpers for resolving per-school dataset paths and configuration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional


ROOT = Path(__file__).resolve().parents[1]
SCHOOLS_DIR = ROOT / "schools"
INDEX_PATH = SCHOOLS_DIR / "index.json"
DEFAULT_SCHOOL_ID = "example-high-school-2027"


def load_school_index() -> Dict:
    if not INDEX_PATH.exists():
        return {"defaultSchool": DEFAULT_SCHOOL_ID, "schools": []}
    return json.loads(INDEX_PATH.read_text(encoding="utf-8"))


def list_school_entries() -> List[Dict]:
    return load_school_index().get("schools", [])


def default_school_id() -> str:
    index = load_school_index()
    return index.get("defaultSchool") or DEFAULT_SCHOOL_ID


def load_school_config(school_id: Optional[str] = None) -> Dict:
    school_id = school_id or default_school_id()
    entries = list_school_entries()
    entry = next((item for item in entries if item.get("id") == school_id), None)
    if not entry:
        raise FileNotFoundError(f"Unknown school id: {school_id}")

    config_path = ROOT / entry["configPath"]
    config = json.loads(config_path.read_text(encoding="utf-8"))
    school_dir = config_path.parent
    return {
        **config,
        "id": school_id,
        "config_path": config_path,
        "school_dir": school_dir,
        "data_dir": school_dir / "data",
        "assets_dir": school_dir / "assets",
        "images_dir": school_dir / "assets" / "images",
        "raw_dir": school_dir / "data" / "raw",
        "processed_dir": school_dir / "data" / "processed",
        "review_dir": school_dir / "data" / "review",
    }


def ensure_school_dirs(school_id: Optional[str] = None) -> Dict:
    config = load_school_config(school_id)
    for key in ["data_dir", "assets_dir", "images_dir", "raw_dir", "processed_dir", "review_dir"]:
        config[key].mkdir(parents=True, exist_ok=True)
    return config
