import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import add_school
import build_data
import fetch_instagram
import instagram_api
import school_support
import setup_app


class StarterTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_add_school_registers_default_and_leaves_other_schools(self):
        registry = self.folder / "index.json"
        existing = {"defaultSchool": "previous", "schools": [{"id": "previous"}]}
        with patch.multiple(add_school, INDEX_PATH=registry, SCHOOLS_DIR=self.folder), patch.object(
            add_school, "load_school_index", return_value=existing
        ):
            school_id = add_school.add_school("Example West", 2028, "https://www.instagram.com/example.west/", make_default=True)
            self.assertEqual(school_id, "example-west-2028")
            with self.assertRaisesRegex(ValueError, "already exists"):
                add_school.add_school("Example West", 2028)
        config = json.loads((self.folder / school_id / "config.json").read_text())
        index = json.loads(registry.read_text())
        self.assertEqual(config["instagramUsername"], "example.west")
        self.assertEqual(index["defaultSchool"], school_id)
        self.assertEqual(index["schools"][0], {"id": "previous"})

    def test_add_school_rejects_post_url_and_path_traversal(self):
        with self.assertRaisesRegex(ValueError, "profile URL"):
            add_school.instagram_handle("https://instagram.com/p/not-a-profile/")
        with self.assertRaisesRegex(ValueError, "ID"):
            add_school.add_school("Example West", 2028, school_id="../escape")

    def test_csv_input_parses_boolean_aliases_and_blank_major(self):
        records = build_data.load_student_input(ROOT / "examples" / "students.csv", self.folder)
        self.assertTrue(records[1]["athlete_commit"])
        self.assertEqual(records[1]["college_search_aliases"][0], "Amherst")
        self.assertEqual(records[2]["major_en"], "Undecided")

    def test_unsafe_post_url_is_rejected(self):
        records = [{"name": "Test Example", "college_en": "Example College", "post_link": "javascript:bad()"}]
        source = self.folder / "students.json"
        source.write_text(json.dumps(records))
        with self.assertRaisesRegex(ValueError, "public HTTPS"):
            build_data.load_student_input(source, self.folder)

    def test_manual_import_uses_metadata_and_keeps_assets_isolated(self):
        incoming = self.folder / "incoming"
        incoming.mkdir()
        (incoming / "first.jpg").write_bytes(b"image fixture")
        (incoming / "metadata.json").write_text('{"first": {"post_date": "2026-12-03"}}')
        school_dir = self.folder / "dataset"
        images_dir = school_dir / "assets" / "images"
        images_dir.mkdir(parents=True)
        records = list(fetch_instagram.manual_posts(incoming, {"school_dir": school_dir, "images_dir": images_dir}))
        self.assertEqual(records[0]["post_date"], "2026-12-03")
        self.assertEqual(records[0]["local_image"], "assets/images/first.jpg")
        self.assertEqual((images_dir / "first.jpg").read_bytes(), b"image fixture")

    def test_api_uses_authorized_handle_and_honors_image_limit(self):
        profile = {"username": "example.west", "user_id": "123"}
        page = {"data": [{
            "media_type": "IMAGE",
            "media_url": "https://scontent.cdninstagram.com/example.jpg",
            "permalink": "https://www.instagram.com/p/First_Post/",
            "timestamp": "2026-12-03T12:00:00+0000",
        }]}
        with patch.object(instagram_api, "read_api", side_effect=[profile, page]) as read:
            posts = list(instagram_api.api_posts("example.west", "mock-token", limit=1))
        self.assertEqual(posts[0]["code"], "First_Post")
        self.assertEqual(posts[0]["post_date"], "2026-12-03")
        self.assertEqual(read.call_args.args[0], "123/media")
        with patch.object(instagram_api, "read_api", return_value=profile) as read:
            with self.assertRaisesRegex(RuntimeError, "did not identify"):
                list(instagram_api.api_posts("different.school", "mock-token"))
            read.assert_called_once()

    def test_link_app_parses_posts_without_publishing(self):
        with patch.object(setup_app, "list_school_entries", return_value=[]):
            job = setup_app.begin_job({
                "name": "Example West", "year": 2027, "profile": "https://instagram.com/example.west/",
            })
        self.addCleanup(job["temp"].cleanup)
        post = {"code": "First", "post_url": "https://www.instagram.com/p/First/", "post_date": "2026-12-05"}
        scanned = {**post, "raw_ocr_text": "Avery Example\nPrinceton University\nEconomics"}
        with patch.object(setup_app, "instagram_posts", return_value=iter([post])) as posts, patch.object(
            setup_app, "ocr_post", return_value=scanned
        ):
            setup_app.extract(job, "test-token")
        self.assertEqual(job["status"], "ready")
        self.assertEqual(job["rows"][0]["college_en"], "Princeton University")
        self.assertNotIn("token", job)
        self.assertEqual(posts.call_args.kwargs["token"], "test-token")

    @unittest.skipUnless(shutil.which("node"), "Node.js required for the static build")
    def test_save_review_builds_only_the_selected_record(self):
        fixture = self.folder / "starter"
        shutil.copytree(ROOT, fixture, ignore=shutil.ignore_patterns(".git", "__pycache__", "dist"))
        schools = fixture / "schools"
        registry = schools / "index.json"
        with patch.multiple(school_support, ROOT=fixture, SCHOOLS_DIR=schools, INDEX_PATH=registry), patch.multiple(
            add_school, SCHOOLS_DIR=schools, INDEX_PATH=registry
        ), patch.object(setup_app, "ROOT", fixture):
            job = setup_app.begin_job({"name": "Example West", "year": 2027, "profile": "example.west"})
            self.addCleanup(job["temp"].cleanup)
            job["rows"] = [
                {"name": "Avery Example", "college_en": "Princeton University", "major_en": "Economics",
                 "post_date": "2026-12-03", "raw_ocr_text": "private review material"},
                {"name": "Quinn Example", "college_en": "Amherst College", "major_en": "Mathematics"},
            ]
            saved = setup_app.save_job(job, [{"index": 0, "major_en": "History"}])
        self.assertEqual(saved["count"], 1)
        data_path = fixture / "dist" / "schools" / "example-west-2027" / "data" / "students.json"
        public_data = json.loads(data_path.read_text(encoding="utf-8"))
        self.assertEqual(len(public_data), 1)
        self.assertEqual(public_data[0]["major_en"], "History")
        self.assertEqual(public_data[0]["usnews_ranking"], 1)
        self.assertNotIn("raw_ocr_text", public_data[0])
        self.assertFalse((fixture / "dist" / "setup").exists())


if __name__ == "__main__":
    unittest.main()
