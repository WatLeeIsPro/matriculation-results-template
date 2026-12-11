#!/usr/bin/env python3
"""Parse OCR/caption text into student matriculation records."""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from school_support import ROOT, default_school_id, ensure_school_dirs

COLLEGE_ZH = {
    "American University": "美利坚大学",
    "Amherst College": "阿默斯特学院",
    "Assumption University": "圣母升天大学",
    "Babson College": "巴布森学院",
    "Bates College": "贝茨学院",
    "Bocconi University": "博科尼大学",
    "Boston College": "波士顿学院",
    "Boston University": "波士顿大学",
    "Bowdoin College": "鲍登学院",
    "Brandeis University": "布兰迪斯大学",
    "Brown University": "布朗大学",
    "Bryant University": "布莱恩特大学",
    "Bucknell University": "巴克内尔大学",
    "Carnegie Mellon University": "卡内基梅隆大学",
    "California Institute of Technology": "加州理工学院",
    "Claremont McKenna College": "克莱蒙特·麦肯纳学院",
    "Clemson University": "克莱姆森大学",
    "Colby College": "科尔比学院",
    "Colgate University": "科尔盖特大学",
    "College of Charleston": "查尔斯顿学院",
    "College of William & Mary": "威廉与玛丽学院",
    "College of the Holy Cross": "圣十字学院",
    "Colorado College": "科罗拉多学院",
    "Columbia University": "哥伦比亚大学",
    "Connecticut College": "康涅狄格学院",
    "Cornell University": "康奈尔大学",
    "Dartmouth College": "达特茅斯学院",
    "Davidson College": "戴维森学院",
    "Denison University": "丹尼森大学",
    "Dickinson College": "迪金森学院",
    "Duke University": "杜克大学",
    "Elon University": "依隆大学",
    "Emory University": "埃默里大学",
    "Florida State University": "佛罗里达州立大学",
    "Fordham University": "福特汉姆大学",
    "Franklin & Marshall College": "富兰克林与马歇尔学院",
    "George Washington University": "乔治华盛顿大学",
    "Georgetown University": "乔治城大学",
    "Gettysburg College": "葛底斯堡学院",
    "Georgia Institute of Technology": "佐治亚理工学院",
    "Hamilton College": "汉密尔顿学院",
    "Harvard University": "哈佛大学",
    "High Point University": "海波因特大学",
    "Hofstra University": "霍夫斯特拉大学",
    "Howard University": "霍华德大学",
    "IE University": "IE大学",
    "Imperial College London": "帝国理工学院",
    "Indiana University": "印第安纳大学",
    "Indiana University Bloomington": "印第安纳大学伯明顿分校",
    "Ithaca College": "伊萨卡学院",
    "Johns Hopkins University": "约翰斯·霍普金斯大学",
    "Lafayette College": "拉法叶学院",
    "Kenyon College": "凯尼恩学院",
    "Lehigh University": "里海大学",
    "Loyola Marymount University": "洛约拉马利蒙特大学",
    "McGill University": "麦吉尔大学",
    "Middlebury College": "明德学院",
    "Miami University": "迈阿密大学（俄亥俄）",
    "New York University": "纽约大学",
    "Northeastern University": "东北大学",
    "Northwestern University": "西北大学",
    "Penn State University": "宾夕法尼亚州立大学",
    "Pomona College": "波莫纳学院",
    "Providence College": "普罗维登斯学院",
    "Princeton University": "普林斯顿大学",
    "Purdue University": "普渡大学",
    "Quinnipiac University": "昆尼皮亚克大学",
    "Rice University": "莱斯大学",
    "Rochester Institute of Technology": "罗切斯特理工学院",
    "Roger Williams University": "罗杰威廉姆斯大学",
    "Rensselaer Polytechnic Institute": "伦斯勒理工学院",
    "Saint John's University": "圣约翰大学",
    "Saint Lawrence University": "圣劳伦斯大学",
    "Santa Clara University": "圣克拉拉大学",
    "Skidmore College": "斯基德莫尔学院",
    "Southern Methodist University": "南卫理公会大学",
    "Stanford University": "斯坦福大学",
    "Swarthmore College": "斯沃斯莫尔学院",
    "Syracuse University": "雪城大学",
    "The Ohio State University": "俄亥俄州立大学",
    "Trinity College": "三一学院",
    "Tufts University": "塔夫茨大学",
    "Tulane University": "杜兰大学",
    "United States Coast Guard Academy": "美国海岸警卫队学院",
    "United States Naval Academy": "美国海军学院",
    "University of Alabama": "阿拉巴马大学",
    "University of California Berkeley": "加州大学伯克利分校",
    "University of California Davis": "加州大学戴维斯分校",
    "University of California Los Angeles": "加州大学洛杉矶分校",
    "University of California San Diego": "加州大学圣迭戈分校",
    "University of California Santa Barbara": "加州大学圣塔芭芭拉分校",
    "University of Chicago": "芝加哥大学",
    "University of Colorado Boulder": "科罗拉多大学博尔德分校",
    "University of Connecticut": "康涅狄格大学",
    "University of Delaware": "特拉华大学",
    "University of Illinois Urbana-Champaign": "伊利诺伊大学厄巴纳-香槟分校",
    "University of Miami": "迈阿密大学",
    "University of Michigan": "密歇根大学",
    "University of Nevada Reno": "内华达大学里诺分校",
    "University of New Hampshire": "新罕布什尔大学",
    "University of North Carolina at Chapel Hill": "北卡罗来纳大学教堂山分校",
    "University of Notre Dame": "圣母大学",
    "University of Pennsylvania": "宾夕法尼亚大学",
    "University of Richmond": "里士满大学",
    "University of Southern California": "南加州大学",
    "University of St Andrews": "圣安德鲁斯大学",
    "University of Tampa": "坦帕大学",
    "University of Tennessee": "田纳西大学",
    "University of Texas at Austin": "德克萨斯大学奥斯汀分校",
    "University of Toronto": "多伦多大学",
    "University of Vermont": "佛蒙特大学",
    "University of Virginia": "弗吉尼亚大学",
    "University of Wisconsin Madison": "威斯康星大学麦迪逊分校",
    "Vanderbilt University": "范德堡大学",
    "Vassar College": "瓦萨学院",
    "Villanova University": "维拉诺瓦大学",
    "Wake Forest University": "维克森林大学",
    "Washington and Lee University": "华盛顿与李大学",
    "Wellesley College": "卫斯理学院",
    "Western University": "西安大略大学",
    "Washington University in St. Louis": "圣路易斯华盛顿大学",
    "Wesleyan University": "卫斯理大学",
    "Williams College": "威廉姆斯学院",
    "Worcester Polytechnic Institute": "伍斯特理工学院",
    "Yale University": "耶鲁大学",
}

COLLEGE_ALIASES = {
    "BabsonCollege": "Babson College",
    "BAMA": "University of Alabama",
    "BATES": "Bates College",
    "BOCCONI": "Bocconi University",
    "BRYANT": "Bryant University",
    "CALTECH": "California Institute of Technology",
    "Coast Guard Academy": "United States Coast Guard Academy",
    "CONN COLLEGE": "Connecticut College",
    "COLGATE": "Colgate University",
    "Go Raiders": "Colgate University",
    "GTOWN": "Georgetown University",
    "Georgetown": "Georgetown University",
    "HOWARD": "Howard University",
    "LalAmhers College": "Amherst College",
    "Imperial College": "Imperial College London",
    "KENYON": "Kenyon College",
    "College of William and Mary": "College of William & Mary",
    "MCGILL": "McGill University",
    "MIAMI UNIVERSITY": "Miami University",
    "ST JOHNS UNI": "Saint John's University",
    "ST JOHNS UNIVERSITY": "Saint John's University",
    "ST. JOHN'S UNIVERSITY": "Saint John's University",
    "ST LAWRENCE UNIVERSITY": "Saint Lawrence University",
    "ST. LAWRENCE UNIVERSITY": "Saint Lawrence University",
    "SWARTHMORE": "Swarthmore College",
    "University of California, San Diego": "University of California San Diego",
    "UNIVERSITY OF CALIFORNIA - DAVIS": "University of California Davis",
    "UNIVERSITY OF ILLINOIS": "University of Illinois Urbana-Champaign",
    "University of North Carolina": "University of North Carolina at Chapel Hill",
    "Pennsylvania State University": "Penn State University",
    "PROVIDENCE": "Providence College",
    "StanfordUniversity": "Stanford University",
    "The Ohio State": "The Ohio State University",
    "Uni of Toronto": "University of Toronto",
    "UCLA": "University of California Los Angeles",
    "UC Berkeley": "University of California Berkeley",
    "UCSB": "University of California Santa Barbara",
    "UNIVERSITY OF CALIFORNIA SANTA BARBARA": "University of California Santa Barbara",
    "UConn": "University of Connecticut",
    "UNC Chapel Hill": "University of North Carolina at Chapel Hill",
    "UPenn": "University of Pennsylvania",
    "USC": "University of Southern California",
    "VASSAR": "Vassar College",
    "WELLESLEY": "Wellesley College",
    "WESTERN": "Western University",
    "WPI": "Worcester Polytechnic Institute",
}

MAJOR_ZH = {
    "American Studies and Studio Art": "美国研究与工作室艺术",
    "Applied Economics and Management": "应用经济学与管理",
    "Architecture": "建筑学",
    "Art History": "艺术史",
    "Biochemistry": "生物化学",
    "Biological Sciences": "生物科学",
    "Biological Sciences and Public Policy": "生物科学与公共政策",
    "Biology": "生物学",
    "Biology and Behavioral Sciences": "生物学与行为科学",
    "Biology and Neuroscience": "生物学与神经科学",
    "Biomedical Engineering": "生物医学工程",
    "Biomedical Sciences and Forensic Science": "生物医学科学与法医学",
    "Biomedical and Chemical Engineering": "生物医学与化学工程",
    "Business": "商科",
    "Business Administration": "工商管理",
    "Business Management": "商业管理",
    "Business and Finance": "商科与金融",
    "Business and Political Science": "商科与政治学",
    "CEGU/Economics and Music": "城市环境与经济学及音乐",
    "Chemical and Biomolecular Engineering": "化学与生物分子工程",
    "Chemistry": "化学",
    "Communications": "传播学",
    "Comparative Literature": "比较文学",
    "Computer Science": "计算机科学",
    "Data Science": "数据科学",
    "Dramatic Writing": "戏剧写作",
    "Economics": "经济学",
    "Economics and Engineering": "经济学与工程",
    "Economics and History": "经济学与历史",
    "Economics and Psychology": "经济学与心理学",
    "Electrical and Computer Engineering": "电气与计算机工程",
    "English and Government": "英语文学与政府学",
    "Engineering": "工程学",
    "English": "英语文学",
    "Environmental Science": "环境科学",
    "Environmental Sciences": "环境科学",
    "Environmental Policy": "环境政策",
    "Environmental Studies": "环境研究",
    "Finance": "金融",
    "Game Design and Development": "游戏设计与开发",
    "Government and Environmental Science": "政府学与环境科学",
    "History": "历史",
    "History and Political Science": "历史与政治学",
    "History of Medecine": "医学史",
    "Human Resource Management": "人力资源管理",
    "Industrial and International Design": "工业与国际设计",
    "Industrial and Labor Relations": "工业与劳动关系",
    "International Business": "国际商务",
    "International Relations": "国际关系",
    "International Relations and Political Science": "国际关系与政治学",
    "Linguistics and Cognitive Science": "语言学与认知科学",
    "Marketing": "市场营销",
    "Marketing and Sports Media": "市场营销与体育媒体",
    "Mathematics": "数学",
    "Mathematical Sciences": "数学科学",
    "Mathematics and Physics": "数学与物理学",
    "Mechanical Engineering": "机械工程",
    "Mechanical and Aerospace Engineering": "机械与航空航天工程",
    "Neuroscience": "神经科学",
    "Neuroscience and Behavioral Biology": "神经科学与行为生物学",
    "Neuroscience and Statistics": "神经科学与统计学",
    "Nursing": "护理学",
    "Committed": "已承诺",
    "Not listed": "未公布",
    "Physics": "物理学",
    "Physics and Computer Science": "物理与计算机科学",
    "Political Science": "政治学",
    "Political Science and East Asian Studies": "政治学与东亚研究",
    "Psychology": "心理学",
    "Psychology and International Business": "心理学与国际商务",
    "Public Policy": "公共政策",
    "Public Policy and Political Science": "公共政策与政治学",
    "Sociology": "社会学",
    "Sports Media": "体育媒体",
    "Sports Medicine": "运动医学",
    "Theoretical Physics": "理论物理",
    "Undecided": "未决定",
}

SPORT_WORDS = {
    "baseball",
    "basketball",
    "cross country",
    "field hockey",
    "football",
    "golf",
    "lacrosse",
    "rowing",
    "soccer",
    "softball",
    "squash",
    "swim",
    "swimming",
    "tennis",
    "track",
    "track and field",
    "volleyball",
    "water polo",
    "wrestling",
}

STOP_LINES = {
    "commit",
    "committed",
    "major",
    "university",
    "college",
    "academy",
    "school",
}

GENERIC_POST_PATTERNS = [
    r"celebrate your college decision",
    r"look how far we[’']?ve already come",
    r"dorms will open",
    r"\bsenior sunrise\b",
]


def display_path(path: Path) -> str:
    candidate = path if path.is_absolute() else (ROOT / path)
    try:
        return str(candidate.relative_to(ROOT))
    except ValueError:
        return str(path)


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("“", '"').replace("”", '"').replace("’", "'")
    text = re.sub(r"[^\S\n]+", " ", text)
    return text.strip()


def compact(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", normalize_text(text).lower())


MAJOR_SPECIAL_VALUES = {"Committed", "Not listed", "Undecided"}
MAJOR_CANDIDATES = sorted(
    [major for major in MAJOR_ZH if major not in MAJOR_SPECIAL_VALUES],
    key=lambda item: len(compact(item)),
    reverse=True,
)


def likely_template_post(record: Dict) -> bool:
    text = f"{record.get('caption', '')}\n{record.get('raw_ocr_text', '')}".lower()
    if "new template" in text:
        return True
    return any(re.search(pattern, text) for pattern in GENERIC_POST_PATTERNS)


def title_case_name(name: str) -> str:
    return " ".join(part[:1].upper() + part[1:].lower() if part else part for part in normalize_text(name).split())


def primary_tag_name(record: Dict) -> str:
    tags = record.get("usertags") or []
    if not tags:
        return ""
    return normalize_text(tags[0].get("full_name", ""))


def letters_only(text: str) -> str:
    return "".join(char for char in normalize_text(text) if char.isalpha())


def infer_name(record: Dict, lines: List[str]) -> Tuple[str, float]:
    for line in lines[:6]:
        clean = "".join(char for char in line if char.isalpha() or char in " .'-").strip()
        words = clean.split()
        lower = clean.lower()
        school_or_field = any(token in lower for token in STOP_LINES)
        looks_like_name = (
            2 <= len(words) <= 4
            and not school_or_field
            and sum(1 for word in words if word[:1].isupper()) >= min(2, len(words))
        )
        if looks_like_name:
            candidate = title_case_name(clean)
            tag_name = primary_tag_name(record)
            if tag_name and len(tag_name.split()) >= 2 and len(letters_only(tag_name)) > len(letters_only(candidate)) + 2:
                return title_case_name(tag_name), 0.88
            return candidate, 0.92

    # Accessibility captions often preserve the poster text when Vision OCR
    # fails on decorative layouts. Use the leading words from that quoted text.
    quoted = re.search(r"text that says '([^']+)'", record.get("accessibility_caption", ""))
    if quoted:
        clean = re.sub(r"[^A-Za-z .'-]", " ", quoted.group(1))
        clean = re.sub(r"\s+", " ", clean).strip()
        words = clean.split()
        if len(words) >= 2:
            return " ".join(words[:2]), 0.72

    tags = record.get("usertags") or []
    if tags and tags[0].get("full_name"):
        return title_case_name(tags[0]["full_name"].strip()), 0.65
    return "Unknown Student", 0.15


def infer_college(text: str, lines: List[str]) -> Tuple[str, float]:
    text_compact = compact(text)
    candidates = {college: college for college in COLLEGE_ZH}
    candidates.update({alias: canonical for alias, canonical in COLLEGE_ALIASES.items()})
    best_name = ""
    best_score = 0.0
    for candidate, canonical in candidates.items():
        c = compact(candidate)
        if not c:
            continue
        if len(c) < 5:
            found = re.search(rf"\b{re.escape(candidate)}\b", text, re.I) is not None
        else:
            found = c in text_compact
        if found:
            score = len(c) / max(len(text_compact), 1)
            if score > best_score or len(canonical) > len(best_name):
                best_name = canonical
                best_score = score
    if best_name:
        return best_name, 0.92

    for line in lines:
        if re.search(r"\b(University|College|Academy|Institute|School)\b", line, re.I):
            clean = re.sub(r"[^A-Za-z&.,' -]", " ", line)
            clean = re.sub(r"\s+", " ", clean).strip(" -,.")
            if "text that says" in clean.lower():
                quoted = re.search(r"text that says '([^']+)'", line, re.I)
                if quoted:
                    clean = re.sub(r"[^A-Za-z&.,' -]", " ", quoted.group(1))
                    clean = re.sub(r"\s+", " ", clean).strip(" -,.")
            # Keep the school phrase and discard surrounding OCR noise.
            school_match = re.search(
                r"([A-Z][A-Za-z&.' -]+?(?:University|College|Academy|Institute|School)"
                r"(?:\s+(?:of|at|in)\s+[A-Z][A-Za-z&.' -]+)?)",
                clean,
            )
            if school_match:
                clean = school_match.group(1).strip(" -,.")
            clean = re.sub(r"\b(Commit|Major|committed|to)\b.*$", "", clean, flags=re.I).strip()
            if clean:
                return clean, 0.55
    return "Unknown College", 0.1


def clean_major(raw: str) -> str:
    raw = normalize_text(raw)
    raw = re.sub(r"\bMajor\b.*$", "", raw, flags=re.I)
    raw = re.sub(r"\b(and|&)\s*$", "", raw, flags=re.I)
    raw = re.sub(r"[^A-Za-z&/ ,.-]", " ", raw)
    raw = re.sub(r"\s+", " ", raw).strip(" -,.")
    return raw


def canonical_major(text: str) -> str:
    alias_map = {
        compact("Computer"): "Computer Science",
        compact("Computer Science"): "Computer Science",
        compact("Environmental Policy G"): "Environmental Policy",
        compact("Environmental Policy"): "Environmental Policy",
        compact("Mathematical Sciences"): "Mathematical Sciences",
        compact("Sports Medicine"): "Sports Medicine",
    }
    text_key = compact(text)
    if text_key in alias_map:
        return alias_map[text_key]
    for major in MAJOR_CANDIDATES:
        if compact(major) == text_key:
            return major
    return text


def infer_major(text: str, lines: List[str]) -> Tuple[str, float]:
    content_lines = []
    for line in lines:
        lower = line.lower()
        if lower.startswith("photo shared by") or lower.startswith("photo by "):
            break
        content_lines.append(line)

    # Prefer explicit "X Major" text from OCR.
    for line in content_lines:
        match = re.search(r"([A-Za-z][A-Za-z&/ ,.-]{2,80}?)\s+Major\b", line, re.I)
        if match:
            major = clean_major(match.group(1))
            if major and major.lower() not in {"commit", "committed"}:
                return major.title() if major.isupper() else major, 0.9

    # Accessibility text often has the full phrase in one sentence.
    primary_text = "\n".join(content_lines[:8])
    match = re.search(r"([A-Za-z][A-Za-z&/ ,.-]{2,80}?)\s+Major", primary_text, re.I)
    if match:
        major = clean_major(match.group(1))
        tokens = major.split()
        if len(tokens) > 8:
            major = " ".join(tokens[-5:])
        return major, 0.65

    text_compact = compact(primary_text or text)
    for major in MAJOR_CANDIDATES:
        if compact(major) in text_compact:
            return major, 0.78

    college_index = next(
        (
            index
            for index, line in enumerate(content_lines)
            if re.search(r"\b(University|College|Academy|Institute|School)\b", line, re.I)
        ),
        None,
    )
    if college_index is not None:
        major_lines = []
        college_compact = compact(content_lines[college_index])
        for line in content_lines[college_index + 1:college_index + 5]:
            lower = line.lower()
            if "photo shared by" in lower or "photo by" in lower or "tagging @" in lower:
                break
            if re.fullmatch(r"[\d\s]+", line):
                continue
            if re.search(r"\b(University|College|Academy|Institute|School)\b", line, re.I):
                continue
            clean = clean_major(line)
            if not clean:
                continue
            if "commit" in clean.lower():
                continue
            major_lines.append(clean)
        if major_lines:
            if len(major_lines[-1]) == 1:
                major_lines = major_lines[:-1]
            while major_lines and compact(major_lines[-1]) and compact(major_lines[-1]) in college_compact:
                major_lines = major_lines[:-1]
            if not major_lines:
                return "Not listed", 0.35
            major = canonical_major(" ".join(major_lines))
            if compact(major) and compact(major) in college_compact:
                return "Not listed", 0.35
            return major.title() if major.isupper() else major, 0.72

    if re.search(r"\bundecided\b", text, re.I):
        return "Undecided", 0.7
    return "Not listed", 0.35


def infer_athlete(text: str) -> bool:
    lower = normalize_text(text).lower()
    if "commit" not in lower and "recruited" not in lower:
        return False
    return any(sport in lower for sport in SPORT_WORDS)


def zh_college(name: str) -> str:
    if name in COLLEGE_ZH:
        return COLLEGE_ZH[name]
    if not name or name == "Unknown College":
        return "未知学校"
    return name.replace("University", "大学").replace("College", "学院").replace("Academy", "学院")


def zh_major(major: str) -> str:
    if not major or major == "Not listed":
        return "未公布"
    if major in MAJOR_ZH:
        return MAJOR_ZH[major]
    parts = [part.strip() for part in re.split(r"\s+and\s+|&|/", major) if part.strip()]
    translated = [MAJOR_ZH.get(part, part) for part in parts]
    if translated and translated != parts:
        return "与".join(translated)
    return major


def parse_record(record: Dict) -> Optional[Dict]:
    if likely_template_post(record):
        return None
    raw_text = normalize_text(record.get("raw_ocr_text", ""))
    caption = normalize_text(record.get("caption", ""))
    combined = normalize_text("\n".join([raw_text, caption, record.get("accessibility_caption", "")]))
    lines = [line.strip() for line in combined.splitlines() if line.strip()]

    name, name_score = infer_name(record, lines)
    college, college_score = infer_college(combined, lines)
    major, major_score = infer_major(combined, lines)
    if major == "Not listed":
        if re.search(r"\bcommit(?:ted)?\b", combined, re.I):
            major, major_score = "Committed", 0.52
        else:
            major, major_score = "Undecided", 0.42
    athlete = infer_athlete(combined)
    confidence = round((name_score * 0.35) + (college_score * 0.35) + (major_score * 0.2) + 0.1, 2)

    return {
        "name": name,
        "college_en": college,
        "college_zh": zh_college(college),
        "major_en": major,
        "major_zh": zh_major(major),
        "athlete_commit": athlete,
        "post_date": record.get("post_date", ""),
        "post_link": record.get("post_url", ""),
        "usnews_ranking": None,
        "raw_ocr_text": raw_text,
        "source_image": record.get("source_image", ""),
        "parsing_confidence": confidence,
        "source_code": record.get("code", ""),
    }


def is_name_line(line: str) -> bool:
    clean = re.sub(r"[^A-Za-z .'-]", "", line).strip()
    words = clean.split()
    if not (2 <= len(words) <= 4):
        return False
    lower = clean.lower()
    if clean.isupper():
        return False
    return not any(token in lower for token in STOP_LINES)


def split_multi_student_blocks(record: Dict) -> List[str]:
    """Return OCR text blocks when one post appears to contain multiple students.

    Current LC decision graphics are one student per post, but this keeps the
    parser ready for carousel/collage exports where several name/school blocks
    appear in a single image.
    """

    lines = [line.strip() for line in normalize_text(record.get("raw_ocr_text", "")).splitlines() if line.strip()]
    starts: List[int] = []
    for index, line in enumerate(lines):
        window = "\n".join(lines[index + 1:index + 6])
        if is_name_line(line) and re.search(r"\b(University|College|Academy|Institute|School)\b", window, re.I):
            if not starts or index - starts[-1] > 3:
                starts.append(index)
    if len(starts) <= 1:
        return []

    blocks = []
    for offset, start in enumerate(starts):
        end = starts[offset + 1] if offset + 1 < len(starts) else len(lines)
        blocks.append("\n".join(lines[start:end]))
    return blocks


def parse_records(record: Dict) -> List[Dict]:
    blocks = split_multi_student_blocks(record)
    if not blocks:
        parsed = parse_record(record)
        return [parsed] if parsed else []

    parsed_records = []
    for index, block in enumerate(blocks, start=1):
        clone = dict(record)
        clone["raw_ocr_text"] = block
        clone["code"] = f"{record.get('code', '')}#{index}"
        parsed = parse_record(clone)
        if parsed:
            parsed_records.append(parsed)
    return parsed_records


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse OCR output into student records.")
    parser.add_argument("--school", default=default_school_id())
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--review-output", type=Path)
    args = parser.parse_args()

    school = ensure_school_dirs(args.school)
    input_path = args.input or (school["processed_dir"] / "ocr_results.json")
    output_path = args.output or (school["processed_dir"] / "parsed_students.json")
    review_output = args.review_output or (school["review_dir"] / "uncertain_records.json")

    rows = json.loads(input_path.read_text(encoding="utf-8"))
    parsed = [item for row in rows for item in parse_records(row)]
    uncertain = [
        row for row in parsed
        if row["parsing_confidence"] < 0.72
        or row["college_en"] == "Unknown College"
        or row["name"] == "Unknown Student"
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    review_output.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
    review_output.write_text(json.dumps(uncertain, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Parsed {len(parsed)} student records")
    print(f"Flagged {len(uncertain)} records for review at {display_path(review_output)}")


if __name__ == "__main__":
    main()
