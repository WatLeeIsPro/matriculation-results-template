const fs = require("node:fs");
const path = require("node:path");

const root = path.resolve(__dirname, "..");
const publish = path.join(root, "dist");
const readJson = (file) => JSON.parse(fs.readFileSync(path.join(root, file), "utf8"));

function sourcePath(file) {
  const source = path.resolve(root, file);
  if (!source.startsWith(`${root}${path.sep}`)) throw new Error(`Invalid site path: ${file}`);
  return source;
}

function publishPath(file) {
  const target = path.join(publish, path.relative(root, sourcePath(file)));
  fs.mkdirSync(path.dirname(target), { recursive: true });
  return target;
}

function copy(file, destination = file) {
  fs.copyFileSync(sourcePath(file), publishPath(destination));
}

const registry = "schools/index.json";
const studentFields = [
  "name", "college_en", "college_zh", "college_search_aliases",
  "major_en", "major_zh", "athlete_commit", "post_date", "post_link",
  "usnews_ranking", "ranking_category", "source_image",
];
fs.rmSync(publish, { recursive: true, force: true });
for (const file of ["index.html", "styles.css", "app.js", registry]) copy(file);

for (const { configPath } of readJson(registry).schools) {
  const { studentsPath, rankingsPath, assetsBasePath } = readJson(configPath);
  for (const file of [configPath, rankingsPath]) copy(file);
  const students = readJson(studentsPath);
  // Raw OCR, reviewer notes, and any unrecognized fields stay out of the published site.
  const publicStudents = students.map((record) =>
    Object.fromEntries(studentFields.filter((key) => Object.hasOwn(record, key)).map((key) => [key, record[key]]))
  );
  fs.writeFileSync(publishPath(studentsPath), JSON.stringify(publicStudents));
  for (const { source_image: image } of students) {
    if (!image) continue;
    if (!/^assets\/images\//.test(image) || image.split("/").includes("..") || image.includes("\\")) {
      throw new Error(`Images must be local files under assets/images/: ${image}`);
    }
    const source = path.join(assetsBasePath || "", image);
    const storedImage = [source, path.join(path.dirname(source), path.basename(source).toLowerCase())]
      .find((file) => fs.existsSync(sourcePath(file)));
    if (!storedImage) throw new Error(`Missing announcement image: ${source}`);
    copy(storedImage, source);
  }
}
