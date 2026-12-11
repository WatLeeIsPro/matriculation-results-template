#!/usr/bin/env python3
"""Build final webpage data files from parsed student records."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
from pathlib import Path
from typing import Dict, List
from urllib.parse import urlsplit

from school_support import ROOT, default_school_id, ensure_school_dirs

COLLEGE_SEARCH_ALIASES = {
    "Amherst College": ["阿默斯特", "安默斯特"],
    "Babson College": ["巴布森"],
    "Boston College": ["BC", "波士顿学院"],
    "Boston University": ["BU", "波大", "波士顿大学"],
    "Bowdoin College": ["鲍登"],
    "Brandeis University": ["布兰迪斯"],
    "Brown University": ["布朗"],
    "Bryant University": ["Bryant", "布莱恩特"],
    "Bucknell University": ["巴克内尔"],
    "California Institute of Technology": ["Caltech", "加州理工"],
    "Carnegie Mellon University": ["CMU", "卡梅", "卡内基梅隆"],
    "Claremont McKenna College": ["CMC", "克莱蒙特麦肯纳"],
    "Colby College": ["科尔比"],
    "Colgate University": ["科尔盖特", "科罗盖特"],
    "College of William & Mary": ["W&M", "William and Mary", "威廉玛丽", "威廉与玛丽"],
    "Columbia University": ["哥大", "哥伦比亚", "Columbia"],
    "Connecticut College": ["康涅狄格学院", "Conn College"],
    "Cornell University": ["康奈尔", "Cornell"],
    "Dartmouth College": ["达特茅斯", "Dartmouth"],
    "Duke University": ["杜克", "Duke"],
    "Emory University": ["埃默里", "Emory"],
    "Franklin & Marshall College": ["F&M", "富兰克林马歇尔"],
    "George Washington University": ["GW", "GWU", "乔治华盛顿"],
    "Georgetown University": ["乔治城", "Georgetown"],
    "Hamilton College": ["汉密尔顿"],
    "Harvard University": ["哈佛", "Harvard"],
    "Howard University": ["Howard", "霍华德"],
    "Johns Hopkins University": ["JHU", "霍普金斯", "约翰霍普金斯"],
    "Kenyon College": ["Kenyon", "凯尼恩"],
    "Lafayette College": ["拉法叶"],
    "McGill University": ["McGill", "麦吉尔"],
    "Miami University": ["Miami Ohio", "迈阿密大学俄亥俄"],
    "Middlebury College": ["明德", "Middlebury"],
    "New York University": ["NYU", "纽大", "纽约大学"],
    "Northeastern University": ["NEU", "东北大学"],
    "Northwestern University": ["西北", "西北大学", "Northwestern"],
    "Penn State University": ["PSU", "Penn State", "宾州州立"],
    "Pomona College": ["Pomona", "波莫纳"],
    "Providence College": ["Providence", "普罗维登斯学院"],
    "Rensselaer Polytechnic Institute": ["RPI", "伦斯勒理工"],
    "Saint John's University": ["St. John's", "圣约翰大学"],
    "Saint Lawrence University": ["St. Lawrence", "圣劳伦斯大学"],
    "Stanford University": ["斯坦福", "Stanford"],
    "Swarthmore College": ["Swarthmore", "斯沃斯莫尔"],
    "Syracuse University": ["雪城", "Syracuse"],
    "Trinity College": ["三一", "Trinity"],
    "Tufts University": ["塔夫茨", "Tufts"],
    "Tulane University": ["杜兰", "Tulane"],
    "United States Coast Guard Academy": ["USCGA", "海岸警卫队学院"],
    "University of Alabama": ["Bama", "阿拉巴马"],
    "University of California Berkeley": ["UC Berkeley", "UCB", "Cal", "伯克利", "加州伯克利"],
    "University of California Davis": ["UC Davis", "加州戴维斯", "加州大学戴维斯"],
    "University of California Los Angeles": ["UCLA", "加州洛杉矶", "加州大学洛杉矶"],
    "University of California San Diego": ["UCSD", "加州圣迭戈", "加州大学圣迭戈"],
    "University of California Santa Barbara": ["UCSB", "加州圣塔芭芭拉", "加州大学圣塔芭芭拉"],
    "University of Chicago": ["UChicago", "芝大", "芝加哥大学"],
    "University of Connecticut": ["UConn", "康涅狄格大学"],
    "University of Illinois Urbana-Champaign": ["UIUC", "伊利诺伊香槟", "伊利诺伊大学香槟"],
    "University of Miami": ["UMiami", "迈阿密大学"],
    "University of North Carolina at Chapel Hill": ["UNC", "UNC Chapel Hill", "北卡", "教堂山"],
    "University of Notre Dame": ["Notre Dame", "圣母", "圣母大学"],
    "University of Pennsylvania": ["UPenn", "Penn", "宾大", "宾夕法尼亚大学"],
    "University of Richmond": ["Richmond", "里士满"],
    "University of Southern California": ["USC", "南加大", "南加州"],
    "University of St Andrews": ["St Andrews", "圣安德鲁斯"],
    "University of Toronto": ["UofT", "Toronto", "多伦多大学"],
    "University of Texas at Austin": ["UT Austin", "德州奥斯汀", "德克萨斯奥斯汀"],
    "University of Virginia": ["UVA", "弗吉尼亚"],
    "University of Wisconsin Madison": ["UW Madison", "威斯康星麦迪逊"],
    "Vanderbilt University": ["Vandy", "范德堡"],
    "Vassar College": ["Vassar", "瓦萨"],
    "Wake Forest University": ["维克森林"],
    "Wellesley College": ["Wellesley", "卫斯理学院"],
    "Wesleyan University": ["卫斯理"],
    "Williams College": ["威廉姆斯"],
    "Worcester Polytechnic Institute": ["WPI", "伍斯特理工"],
    "Yale University": ["耶鲁", "Yale"],
}

CATEGORY_ALIASES = {
    "national university": "National Universities",
    "national universities": "National Universities",
    "national liberal arts college": "National Liberal Arts Colleges",
    "national liberal arts colleges": "National Liberal Arts Colleges",
}


def normalize_college(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def normalize_category(category: str) -> str:
    clean = str(category or "").strip()
    return CATEGORY_ALIASES.get(clean.casefold(), clean)


def unique_values(values: List[str]) -> List[str]:
    seen = set()
    result = []
    for value in values:
        clean = str(value or "").strip()
        key = clean.casefold()
        if clean and key not in seen:
            seen.add(key)
            result.append(clean)
    return result


def load_rankings(path: Path) -> Dict[str, Dict]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    lookup: Dict[str, Dict] = {}
    for entry in raw:
        entry = {**entry, "category": normalize_category(entry.get("category", ""))}
        names = [entry.get("college_en", "")] + entry.get("aliases", [])
        for name in names:
            if name:
                lookup[normalize_college(name)] = entry
    return lookup


def last_name_key(name: str) -> str:
    parts = re.findall(r"[A-Za-z'-]+", name or "")
    return (parts[-1] if parts else name).lower()


def load_student_input(path: Path, school_dir: Path) -> List[Dict]:
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            if not {"name", "college_en"} <= set(reader.fieldnames or []):
                raise ValueError("CSV must contain the name and college_en columns.")
            rows = list(reader)
    elif path.suffix.lower() == ".json":
        rows = json.loads(path.read_text(encoding="utf-8-sig"))
    else:
        raise ValueError("Use a CSV or JSON file.")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Student data must contain a nonempty list of records.")

    records = []
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict) or None in row:
            raise ValueError(f"Record {index} must match the expected columns.")
        record = {
            field: str(row.get(field) or "").strip()
            for field in ("name", "college_en", "college_zh", "major_en", "major_zh",
                          "post_date", "post_link", "source_image", "raw_ocr_text")
        }
        if not record["name"] or not record["college_en"] or any(
            record[field] == placeholder
            for field, placeholder in [("name", "Unknown Student"), ("college_en", "Unknown College")]
        ):
            raise ValueError(f"Record {index}: supply a verified student and college name.")
        if record["post_date"]:
            try:
                record["post_date"] = dt.date.fromisoformat(record["post_date"]).isoformat()
            except ValueError:
                raise ValueError(f"Record {index}: use YYYY-MM-DD for post_date.") from None
        if record["post_link"]:
            link = urlsplit(record["post_link"])
            if link.scheme != "https" or not link.hostname or link.username is not None:
                raise ValueError(f"Record {index}: post_link must be a public HTTPS URL.")
        if record["source_image"]:
            image_path = school_dir / record["source_image"]
            image_dir = (school_dir / "assets" / "images").resolve()
            if not image_path.resolve().is_relative_to(image_dir) or not image_path.is_file():
                raise ValueError(f"Record {index}: source_image must be a file under assets/images/.")
            record["source_image"] = image_path.resolve().relative_to(school_dir.resolve()).as_posix()

        athlete = str(row.get("athlete_commit", False)).strip().casefold()
        if athlete not in {"", "true", "false", "yes", "no", "1", "0", "none"}:
            raise ValueError(f"Record {index}: athlete_commit must be true or false.")
        record["athlete_commit"] = athlete in {"true", "yes", "1"}
        aliases = row.get("college_search_aliases") or []
        record["college_search_aliases"] = aliases.split("|") if isinstance(aliases, str) else aliases
        if not isinstance(record["college_search_aliases"], list):
            raise ValueError(f"Record {index}: aliases must be a list or separated by |.")
        if not record["major_en"] and not record["major_zh"]:
            record["major_en"] = "Committed" if re.search(r"\bcommit(?:ted)?\b", record["raw_ocr_text"], re.I) else "Undecided"
        records.append(record)
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge parsed records with ranking lookup.")
    parser.add_argument("--school", default=default_school_id())
    parser.add_argument("--input", type=Path, help="Reviewed student records in CSV or JSON format")
    parser.add_argument("--rankings", type=Path)
    parser.add_argument("--json-output", type=Path)
    parser.add_argument("--csv-output", type=Path)
    args = parser.parse_args()

    school = ensure_school_dirs(args.school)
    data_dir = school["data_dir"]
    processed_dir = school["processed_dir"]

    input_path = args.input or (processed_dir / "parsed_students.json")
    configured_rankings = school.get("rankingsPath")
    rankings_path = args.rankings or (
        ROOT / configured_rankings if configured_rankings else data_dir / "college_rankings.json"
    )
    json_output = args.json_output or (data_dir / "students.json")
    csv_output = args.csv_output or (data_dir / "students.csv")
    try:
        records = load_student_input(input_path, school["school_dir"])
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    ranking_lookup = load_rankings(rankings_path)
    for record in records:
        record.pop("raw_ocr_text", None)
        ranking_entry = ranking_lookup.get(normalize_college(record.get("college_en", "")), {})
        ranking = ranking_entry.get("usnews_ranking")
        record["usnews_ranking"] = ranking if ranking is not None else None
        record["ranking_category"] = ranking_entry.get("category") or None
        record["college_search_aliases"] = unique_values(
            [
                record.get("college_zh", ""),
                record.get("college_en", ""),
                *record["college_search_aliases"],
                *ranking_entry.get("aliases", []),
                *COLLEGE_SEARCH_ALIASES.get(record.get("college_en", ""), []),
            ]
        )

    records.sort(key=lambda row: (last_name_key(row["name"]), row["name"].lower()))
    json_output.parent.mkdir(parents=True, exist_ok=True)
    json_output.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    fieldnames = [
        "name",
        "college_en",
        "college_zh",
        "college_search_aliases",
        "major_en",
        "major_zh",
        "athlete_commit",
        "post_date",
        "post_link",
        "usnews_ranking",
        "ranking_category",
        "source_image",
    ]
    with csv_output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow({field: record.get(field, "") for field in fieldnames})

    print(f"Built {len(records)} records")
    print(f"Wrote {json_output} and {csv_output}")


if __name__ == "__main__":
    main()
