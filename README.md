# Matriculation Results Template

A student-run directory for college destination announcements. Add multiple schools or class years, then switch between them in one site. The directory starts in English, supports Chinese, and sorts newest first. It includes bilingual search, athlete filters, and separate ranking groups.

The starter contains only fictional student records. No school credentials or imported announcement images are included.

## 1. Open the setup app

Install Python 3.10+ and Node.js 20+. No JavaScript packages are required. Run these commands from the repository root:

```sh
python3 scripts/setup_app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). On Windows, use `python` in place of `python3` if needed. Choose **Preview directory** to see the demo. For your own school, enter its Instagram profile link, school name, class year, and the account owner's Meta access token. Choose **Import and parse**, review the entries against the original graphics, then choose **Save and build**. To parse graphics, install Tesseract or have the macOS Apple Vision helper available. Once `INSTAGRAM_ACCESS_TOKEN` is set in the local run environment, you can leave the token field blank.

The setup app runs only on your machine. The token is not saved to files or included in the website. **Save and build** updates the local site, not your hosting provider. Re-import the same class to replace reviewed rows for those posts; all other posts and classes stay in place. The web app does not need to run on your host: only the static directory is deployed.

## 2. Add your school

```sh
python3 scripts/add_school.py --name "Your School" --year 2027 --instagram yourschooldecisions --make-default
```

The new ID is `your-school-2027`. Use it in the import commands. The name or profile URL can be changed in `schools/your-school-2027/config.json`. Use `--name-zh` for a Chinese school name and `--timezone America/New_York` (or your local zone) to set Instagram post dates. The default timezone is UTC; install `tzdata` on systems without an IANA timezone database.

You can leave off `--instagram` on a spreadsheet-only dataset. Repeat the command for other years. Remove the example entry from `schools/index.json` when you no longer want the demo in the selector.

## 3. Choose an import path

### Option A: Import a spreadsheet or JSON

Use [examples/students.csv](examples/students.csv) as a starting point. The only required columns are `name` and `college_en`. The optional columns include Chinese names and majors, an athlete flag (`true` or `false`), a date (`YYYY-MM-DD`), a public HTTPS post link, and aliases separated by `|`. JSON uses an array of records and may list aliases as an array.

```sh
python3 scripts/build_data.py --school your-school-2027 --input imports/your-school/students.csv
node scripts/build_site.cjs
```

An import replaces the selected school's generated JSON and CSV. To add to an existing dataset, merge the rows in your input and rebuild. Other datasets are not touched.

### Option B: Import Instagram graphics and run OCR

Use only accounts and materials you have permission to access and publish. Automatic downloading uses the [official Instagram API](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/get-started), which needs a token authorized for the configured professional (Creator or Business) account. A public profile link alone does not grant API access.

Generate a token in the [Meta App Dashboard](https://developers.facebook.com/apps). Run the command below from a terminal and paste the token at the hidden prompt. For an existing CI setup, the equivalent environment variable is `INSTAGRAM_ACCESS_TOKEN`. Never commit a token, password, or session cookie. This starter does not enable scheduled imports or auto-publishing.

```sh
python3 scripts/fetch_instagram.py --school your-school-2027 --limit 12
```

The importer reads photos and the first available photo in a carousel. It skips video-only posts. Omit `--limit` to read all available image posts. If you cannot authorize API access, place permitted images (JPG, PNG, or WebP) in a local folder and use the manual importer. Add optional `metadata.json` keyed by image filename or stem; [see the sample](examples/metadata.json).

```sh
python3 scripts/fetch_instagram.py --school your-school-2027 --manual-dir imports/your-school
```

Next, install Tesseract (recommended on Windows/Linux) or use the built-in Apple Vision helper on macOS when Xcode Command Line Tools are present. Pillow and pytesseract are optional:

```sh
python3 -m pip install -r requirements.txt
python3 scripts/ocr_extract.py --school your-school-2027
python3 scripts/parse_students.py --school your-school-2027
```

**Review before publishing.** Check `schools/your-school-2027/data/processed/parsed_students.json` against the images. `data/review/uncertain_records.json` flags uncertain OCR. Correct or remove those entries in the parsed file, confirm the college, major and athlete status, and then run:

```sh
python3 scripts/build_data.py --school your-school-2027
node scripts/build_site.cjs
```

## Rankings and photos

Add verified ranking entries to [data/college_rankings.json](data/college_rankings.json). Each entry has a college name, category, rank, edition, and source URL. Keep one edition per lookup. National Universities, National Liberal Arts Colleges, and regional categories are not compared by raw rank. Missing rankings remain blank in the data and display as unavailable. Individual schools can point to a different lookup using `rankingsPath`.

Photos are optional. To include a photo in a CSV or JSON import, place a copy you can publish in the school folder's `assets/images/` directory and set `source_image` to a path such as `assets/images/announcement-01.jpg`. Dates and announcement links are optional too.

## Share and deploy

- **GitHub + Discord:** Create a new repository from this starter and turn on **Settings → Template repository**. Share that repository link in Discord. Students choose **Use this template** to get independent copies. [GitHub template instructions](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-template-repository)
- **Netlify:** Connect your own GitHub copy. The included `netlify.toml` builds and publishes only `dist/`. A normal Git push can publish updates; the included GitHub check only tests the build. The local setup UI is not served to visitors.
- **Privacy:** GitHub repository visibility and website visibility are separate. Publish only approved student details and images. Keep original exports, OCR text, review files, and credentials local. The static build does not include those files. Commit only the intended dataset files and approved photos.

Run the starter checks with `python3 -m unittest discover -s tests -v`.
