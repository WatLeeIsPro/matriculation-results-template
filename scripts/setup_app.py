#!/usr/bin/env python3
"""Local-only setup app: authorize, OCR, review, then build the directory."""

import argparse
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit
from uuid import uuid4

from add_school import add_school, instagram_handle, school_id_for
from build_data import load_student_input
from fetch_instagram import TOKEN_ENV, instagram_posts
from ocr_extract import ocr_post
from parse_students import parse_records, zh_college, zh_major
from school_support import ROOT, ensure_school_dirs, list_school_entries, load_school_config


FIELDS = ("name", "college_en", "major_en", "athlete_commit", "post_date")
DIST = ROOT / "dist"
MAX_BODY = 256 * 1024


def build_site():
    subprocess.run(["node", "scripts/build_site.cjs"], cwd=ROOT, check=True)


def begin_job(payload):
    name = str(payload.get("name", "")).strip()
    year = int(payload.get("year", 0))
    handle = instagram_handle(str(payload.get("profile", "")))
    limit = int(payload.get("limit", 12))
    if len(name) > 120 or not 1 <= limit <= 50:
        raise ValueError("Use a school name up to 120 characters and an import limit from 1 to 50.")
    school_id = school_id_for(name, year)
    if any(entry["id"] == school_id for entry in list_school_entries()):
        config = load_school_config(school_id)
        if config.get("instagramUsername") != handle:
            raise ValueError("This school and year already use a different Instagram account.")
    return {
        "id": uuid4().hex, "school_id": school_id, "name": name, "year": year,
        "handle": handle, "limit": limit, "status": "importing",
        "temp": tempfile.TemporaryDirectory(prefix="matriculation-review-"),
    }


def extract(job, token):
    stage = Path(job["temp"].name)
    try:
        rows = []
        for post in instagram_posts(
            {"instagramUsername": job["handle"], "school_dir": stage}, job["limit"], token=token
        ):
            scanned = ocr_post(post, stage, stage / "ocr")
            if not scanned["raw_ocr_text"]:
                raise ValueError("OCR could not read an image. Install Tesseract or Apple Vision and try again.")
            rows.extend(parse_records(scanned))
        if not rows:
            raise ValueError("No announcements could be parsed from the imported images.")
        job["rows"] = rows
        job["status"] = "ready"
    except (OSError, RuntimeError, ValueError) as error:
        job["error"] = str(error)
        job["status"] = "failed"
    except Exception:
        job["error"] = "The importer stopped unexpectedly. Check the image format and try again."
        job["status"] = "failed"


def save_job(job, edits):
    if not isinstance(edits, list) or not edits:
        raise ValueError("Select at least one reviewed announcement.")
    stage = Path(job["temp"].name)
    reviewed = []
    seen = set()
    for edit in edits:
        index = edit.get("index") if isinstance(edit, dict) else None
        if type(index) is not int or index in seen or not 0 <= index < len(job["rows"]):
            raise ValueError("Invalid review selection.")
        seen.add(index)
        original = job["rows"][index]
        record = {**original, **{field: edit[field] for field in FIELDS if field in edit}}
        record["college_en"] = str(record["college_en"]).strip()
        record["major_en"] = str(record["major_en"]).strip()
        record["college_zh"] = zh_college(record["college_en"])
        record["major_zh"] = zh_major(record["major_en"]) if record["major_en"] else ""
        reviewed.append(record)

    candidates = stage / "reviewed.json"
    candidates.write_text(json.dumps(reviewed, ensure_ascii=False), encoding="utf-8")
    reviewed = load_student_input(candidates, stage)
    school_id = job["school_id"]
    if not any(entry["id"] == school_id for entry in list_school_entries()):
        add_school(job["name"], job["year"], job["handle"], school_id, make_default=True)
    school = ensure_school_dirs(school_id)
    if school.get("instagramUsername") != job["handle"]:
        raise ValueError("School configuration changed during import.")
    for row in reviewed:
        source = row["source_image"]
        if source:
            shutil.copy2(stage / source, school["school_dir"] / source)

    current_path = ROOT / school["studentsPath"]
    existing = json.loads(current_path.read_text(encoding="utf-8"))
    replaced_posts = {row["post_link"] for row in reviewed if row["post_link"]}
    combined = [row for row in existing if row.get("post_link") not in replaced_posts] + reviewed
    candidates.write_text(json.dumps(combined, ensure_ascii=False), encoding="utf-8")
    subprocess.run(
        [sys.executable, "scripts/build_data.py", "--school", school_id, "--input", str(candidates)],
        cwd=ROOT, check=True,
    )
    build_site()
    return {"count": len(combined), "preview": f"/preview/?school={school_id}"}


class SetupServer(ThreadingHTTPServer):
    request_queue_size = 8
    job = None
    lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        return

    def reply(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def json(self, status, payload):
        self.reply(status, json.dumps(payload, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def file(self, base, path):
        target = (base / path).resolve()
        if not target.is_relative_to(base.resolve()) or not target.is_file():
            self.send_error(404)
            return
        kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.reply(200, target.read_bytes(), kind)

    def local_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.local_host():
            self.send_error(403)
            return
        path = unquote(urlsplit(self.path).path)
        if path in {"/", "/setup/", "/setup/index.html"}:
            self.file(ROOT / "setup", "index.html")
        elif path in {"/setup/setup.js", "/setup/setup.css"}:
            self.file(ROOT / "setup", path.rsplit("/", 1)[-1])
        elif path.startswith("/preview/"):
            self.file(DIST, path[len("/preview/"):] or "index.html")
        elif path.startswith("/api/job/"):
            job = self.server.job
            match = re.fullmatch(r"/api/job/([a-f0-9]{32})(?:/images/([^/]+))?", path)
            if not match or not job or job["id"] != match[1]:
                self.send_error(404)
            elif match[2]:
                self.file(Path(job["temp"].name) / "assets" / "images", match[2])
            else:
                rows = [
                    {key: row.get(key) for key in (*FIELDS, "post_link", "source_image", "parsing_confidence")}
                    for row in job.get("rows", [])
                ]
                self.json(200, {"status": job["status"], "error": job.get("error"), "rows": rows})
        else:
            self.send_error(404)

    def do_POST(self):
        if not self.local_host() or self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 1 <= size <= MAX_BODY or self.headers.get_content_type() != "application/json":
                raise ValueError("Invalid request body.")
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise ValueError("Invalid request.")
            with self.server.lock:
                job = self.server.job
                if self.path == "/api/import":
                    if job and job["status"] == "importing":
                        self.json(409, {"error": "An import is already running."})
                        return
                    token = str(payload.get("token") or os.environ.get(TOKEN_ENV) or "").strip()
                    if not token:
                        raise ValueError("Enter the account owner's Meta access token.")
                    new_job = begin_job(payload)
                    if job:
                        job["temp"].cleanup()
                    self.server.job = new_job
                    threading.Thread(target=extract, args=(new_job, token), daemon=True).start()
                    self.json(202, {"id": new_job["id"]})
                elif self.path == "/api/save" and job and job["status"] == "ready" and payload.get("id") == job["id"]:
                    self.json(200, save_job(job, payload.get("rows")))
                else:
                    self.json(404, {"error": "No reviewed import is available."})
        except (ValueError, TypeError, OSError) as error:
            self.json(400, {"error": str(error)})
        except subprocess.CalledProcessError:
            self.json(500, {"error": "Could not build the dataset. Check the terminal for details."})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    build_site()
    with SetupServer(("127.0.0.1", args.port), Handler) as server:
        print(f"Setup app: http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if server.job:
                server.job["temp"].cleanup()


if __name__ == "__main__":
    main()
