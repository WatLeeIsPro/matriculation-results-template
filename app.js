const DEFAULT_SORT = { sortField: "date", sortDirection: "desc" };
const LANGUAGE_KEY = "lc-results-language";

function savedLanguage() {
  try {
    return localStorage.getItem(LANGUAGE_KEY) === "zh" ? "zh" : "en";
  } catch {
    return "en";
  }
}

const state = {
  students: [],
  filters: [],
  query: "",
  ...DEFAULT_SORT,
  language: savedLanguage(),
  loadFailed: false,
  schools: [],
  activeSchool: null,
  defaultSchoolId: "",
  rankingEdition: "",
};

const els = {
  datasetBar: document.querySelector("#datasetBar"),
  languageButtons: document.querySelectorAll("[data-language]"),
  datasetCurrentLabel: document.querySelector("#datasetCurrentLabel"),
  schoolSelect: document.querySelector("#schoolSelect"),
  pageEyebrow: document.querySelector("#pageEyebrow"),
  pageTitle: document.querySelector("#pageTitle"),
  pageSubtitle: document.querySelector("#pageSubtitle"),
  searchPanel: document.querySelector("#searchPanel"),
  searchInput: document.querySelector("#searchInput"),
  sortSelect: document.querySelector("#sortSelect"),
  directionButton: document.querySelector("#directionButton"),
  resetButton: document.querySelector("#resetButton"),
  resultCount: document.querySelector("#resultCount"),
  searchCount: document.querySelector("#searchCount"),
  filterChips: document.querySelector("#filterChips"),
  studentList: document.querySelector("#studentList"),
  emptyState: document.querySelector("#emptyState"),
  rankingButton: document.querySelector("#rankingButton"),
  rankingDialog: document.querySelector("#rankingDialog"),
  rankingSummary: document.querySelector("#rankingSummary"),
  rankingChart: document.querySelector("#rankingChart"),
};

const COPY = {
  dataset: ["Class results", "数据集切换"],
  classYear: ["Class year", "届别"],
  search: ["Search", "搜索"],
  rankings: ["Rankings", "排名分布"],
  language: ["Language", "语言"],
  loading: ["Loading…", "载入中…"],
  loadingResults: ["Loading class results…", "正在读取数据集配置…"],
  destinations: ["College Destinations", "大学去向总览"],
  source: ["Based on public announcements from", "来自公开公告："],
  searchSort: ["Search and sort", "搜索和排序"],
  searchFilters: ["Search and filters", "搜索和筛选"],
  closeSearch: ["Close search", "关闭搜索"],
  searchHint: ["Name, college, major, or rank", "姓名、学校/简称、专业或排名"],
  sort: ["Sort by", "排序"],
  lastName: ["Last name", "学生姓氏"],
  nationalRank: ["National university rank", "全美大学排名"],
  liberalArtsRank: ["Liberal arts college rank", "文理学院排名"],
  regionalNorthRank: ["Regional university rank (North)", "北部地区大学排名"],
  regionalSouthRank: ["Regional university rank (South)", "南部地区大学排名"],
  regionalCollegeNorthRank: ["Regional college rank (North)", "北部地区学院排名"],
  postDate: ["Post date", "公告日期"],
  reverseSort: ["Reverse sort order", "切换排序方向"],
  ascending: ["Ascending", "升序"],
  descending: ["Descending", "降序"],
  oldest: ["Oldest first", "最早在前"],
  newest: ["Newest first", "最新在前"],
  reset: ["Reset", "重置"],
  filters: ["Filters", "筛选标签"],
  rankingBreakdown: ["U.S. News Rankings", "U.S. News 排名分布"],
  closeRankings: ["Close rankings", "关闭排名分布"],
  national: ["National Universities", "全美大学"],
  liberalArts: ["National Liberal Arts Colleges", "文理学院"],
  regionalNorth: ["Regional Universities (North)", "北部地区大学"],
  regionalSouth: ["Regional Universities (South)", "南部地区大学"],
  regionalCollegeNorth: ["Regional Colleges (North)", "北部地区学院"],
  rankingEdition: ["U.S. News Best Colleges", "《美国新闻》最佳大学"],
  unranked: ["No verified rank", "暂无排名"],
  noEntries: ["No records", "暂无记录"],
  rank: ["Rank", "排名"],
  notAvailable: ["Not available", "暂无"],
  noResults: ["No results found", "没有找到结果"],
  noResultsHint: ["Try a different search or remove a filter.", "请换一个关键词，或移除部分筛选标签。"],
  loadFailed: ["Could not load results", "数据载入失败"],
  loadFailedHint: ["Check the dataset configuration and try again.", "请确认 schools 目录中的数据集配置后重试。"],
  college: ["College", "院校"],
  unknownCollege: ["College not listed", "未知学校"],
  major: ["Major", "专业"],
  notListed: ["Not listed", "未公布"],
  committed: ["Committed", "已承诺"],
  undecided: ["Undecided", "未决定"],
  athlete: ["Athletic recruit", "体育录取"],
  regular: ["Regular admission (non-athletic)", "常规录取（非体育）"],
  select: ["Select", "选择"],
  deselect: ["Deselect", "取消"],
  noDate: ["Date not listed", "日期暂无"],
  announcement: ["Announcement", "公告链接"],
};

const RANKING_CATEGORIES = {
  "National Universities": ["national", "nationalRank"],
  "National Liberal Arts Colleges": ["liberalArts", "liberalArtsRank"],
  "Regional Universities North": ["regionalNorth", "regionalNorthRank"],
  "Regional Universities South": ["regionalSouth", "regionalSouthRank"],
  "Regional Colleges North": ["regionalCollegeNorth", "regionalCollegeNorthRank"],
};

function t(key, language = state.language) {
  return COPY[key][language === "zh" ? 1 : 0];
}

function studentCount(count) {
  return state.language === "zh" ? `${count} 人` : `${count} ${count === 1 ? "student" : "students"}`;
}

function primaryCollege(student) {
  return (state.language === "zh" ? student.college_zh : student.college_en)
    || student.college_en || student.college_zh || t("unknownCollege");
}

function schoolLabel(school) {
  if (!school) return "";
  return (state.language === "zh" ? school.nameZh : school.nameEn) || school.nameEn || school.nameZh || school.id;
}

function normalize(value) {
  return String(value ?? "")
    .toLowerCase()
    .normalize("NFKC")
    .replace(/\s+/g, " ")
    .trim();
}

function compactCollege(value) {
  return normalize(value).replace(/[^a-z0-9\u4e00-\u9fff]/g, "");
}

function normalizeRankingCategory(category) {
  const clean = String(category || "").trim();
  const key = normalize(clean);
  if (key === "national university" || key === "national universities") return "National Universities";
  if (key === "national liberal arts college" || key === "national liberal arts colleges") return "National Liberal Arts Colleges";
  return clean;
}

function hasCommitText(student) {
  return /\bcommit(?:ted)?\b/i.test(student.raw_ocr_text || "");
}

function majorStatusKey(student) {
  const majorEn = normalize(student.major_en);
  const majorZh = normalize(student.major_zh);
  if (majorEn === "committed" || majorZh === "已承诺") return "committed";
  if (majorEn === "undecided" || majorZh === "未决定") return "undecided";
  if (majorEn === "not listed" || majorZh === "未公布" || (!majorEn && !majorZh)) {
    return hasCommitText(student) ? "committed" : "undecided";
  }
  return "";
}

function isAthleteCommit(student) {
  return Boolean(student.athlete_commit);
}

function formatMajor(student) {
  const status = majorStatusKey(student);
  if (status) return t(status);
  if (state.language === "en") return student.major_en || student.major_zh || t("notListed");
  if (!student.major_zh || !student.major_en || student.major_zh === student.major_en) {
    return student.major_zh || student.major_en || t("notListed");
  }
  return `${student.major_zh} (${student.major_en})`;
}

function formatRanking(student, language = state.language) {
  const category = normalizeRankingCategory(student.ranking_category);
  const label = t(RANKING_CATEGORIES[category]?.[1] || "rank", language);
  return `${label}: ${Number.isFinite(student.usnews_ranking) ? `#${student.usnews_ranking}` : t("notAvailable", language)}`;
}

function formatAthlete(student, language = state.language) {
  return t(isAthleteCommit(student) ? "athlete" : "regular", language);
}

function formatDate(dateString) {
  if (!dateString) return t("noDate");
  const date = new Date(`${dateString}T00:00:00`);
  if (Number.isNaN(date.getTime())) return dateString;
  return new Intl.DateTimeFormat(document.documentElement.lang, { year: "numeric", month: "short", day: "numeric" }).format(date);
}

function lastName(name) {
  const parts = String(name || "").match(/[A-Za-z'-]+/g) || [];
  return normalize(parts.length ? parts[parts.length - 1] : name);
}

function joinPath(base, relativePath) {
  const baseClean = String(base || "").replace(/\/+$/, "");
  const relClean = String(relativePath || "").replace(/^\/+/, "");
  return `${baseClean}/${relClean}`;
}

function resolveAssetPath(assetPath) {
  if (!assetPath) return "";
  if (!/^assets\/images\//.test(assetPath) || assetPath.split("/").includes("..") || assetPath.includes("\\")) return "";
  if (!state.activeSchool?.assetsBasePath) return assetPath;
  return joinPath(state.activeSchool.assetsBasePath, assetPath);
}

function publicPostUrl(value) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" && !url.username && !url.password ? url.href : "";
  } catch {
    return "";
  }
}

function buildCollegeMetadataLookup(rankings) {
  const lookup = new Map();
  rankings.forEach((entry) => {
    [entry.college_en, ...(entry.aliases || [])].forEach((name) => {
      if (name) lookup.set(compactCollege(name), entry);
    });
  });
  return lookup;
}

function enrichedStudents(students, rankings) {
  const lookup = buildCollegeMetadataLookup(rankings);
  return students.map((student) => {
    const key = compactCollege(student.college_en);
    const metadata = lookup.get(key) || {};
    const ranking = metadata.usnews_ranking ?? student.usnews_ranking ?? null;
    const rankingCategory = normalizeRankingCategory(metadata.category || student.ranking_category || "");
    const aliases = [
      ...(student.college_search_aliases || []),
      ...(metadata.aliases || []),
      student.college_zh,
      student.college_en,
    ].filter(Boolean);

    return {
      ...student,
      usnews_ranking: ranking,
      ranking_category: rankingCategory || null,
      college_search_aliases: [...new Set(aliases.map((alias) => String(alias).trim()).filter(Boolean))],
    };
  });
}

function searchBlob(student) {
  const status = majorStatusKey(student);
  return normalize([
    student.name,
    student.major_en,
    student.major_zh,
    status && t(status, "en"),
    status && t(status, "zh"),
    formatRanking(student, "en"),
    formatRanking(student, "zh"),
    formatAthlete(student, "en"),
    formatAthlete(student, "zh"),
    student.post_date,
    isAthleteCommit(student) ? "athlete commit 体育 运动员 体育录取" : "非体育录取 常规录取",
  ].join(" "));
}

function collegeMatchesTerm(student, term) {
  const aliases = (student.college_search_aliases || [student.college_zh, student.college_en])
    .filter(Boolean)
    .map(normalize);
  const isShortChinese = /[\u4e00-\u9fff]/.test(term) && term.length <= 2;

  if (isShortChinese) {
    return aliases.some((alias) => alias === term || alias.startsWith(term) || (alias.length <= 4 && alias.includes(term)));
  }
  return aliases.some((alias) => alias.includes(term));
}

function termMatches(student, term) {
  return searchBlob(student).includes(term) || collegeMatchesTerm(student, term);
}

function filterMatches(student, filter) {
  if (filter.type === "college") return student.college_en === filter.value;
  if (filter.type === "major") return student.major_en === filter.value;
  if (filter.type === "athlete") return isAthleteCommit(student) === filter.value;
  if (filter.type === "ranking") return filter.value === "ranked" ? Number.isFinite(student.usnews_ranking) : !Number.isFinite(student.usnews_ranking);
  return true;
}

function getFilteredStudents() {
  const terms = normalize(state.query).split(" ").filter(Boolean);
  return state.students.filter((student) => {
    const textMatch = terms.every((term) => termMatches(student, term));
    const filterMatch = state.filters.every((filter) => filterMatches(student, filter));
    return textMatch && filterMatch;
  });
}

function sortStudents(students) {
  const direction = state.sortDirection === "asc" ? 1 : -1;
  const rankCategory = {
    ranking: "National Universities",
    liberalArtsRanking: "National Liberal Arts Colleges",
  }[state.sortField];
  const sorted = [...students];
  sorted.sort((a, b) => {
    if (rankCategory) {
      const aInCategory = a.ranking_category === rankCategory && Number.isFinite(a.usnews_ranking);
      const bInCategory = b.ranking_category === rankCategory && Number.isFinite(b.usnews_ranking);
      if (aInCategory !== bInCategory) return aInCategory ? -1 : 1;
      if (!aInCategory && !bInCategory) return lastName(a.name).localeCompare(lastName(b.name), "en") || a.name.localeCompare(b.name, "zh-Hans");
      const rankCompare = (a.usnews_ranking - b.usnews_ranking) * direction;
      return rankCompare || lastName(a.name).localeCompare(lastName(b.name), "en") || a.name.localeCompare(b.name, "zh-Hans");
    }

    if (state.sortField === "date") {
      const at = Date.parse(a.post_date || "");
      const bt = Date.parse(b.post_date || "");
      return ((Number.isNaN(at) ? 0 : at) - (Number.isNaN(bt) ? 0 : bt)) * direction;
    }

    return (lastName(a.name).localeCompare(lastName(b.name), "en") || a.name.localeCompare(b.name, "zh-Hans")) * direction;
  });
  return sorted;
}

function chip(className, text) {
  const span = document.createElement("span");
  span.className = `tag ${className}`;
  span.textContent = text;
  return span;
}

function infoLine(labelText, valueClass = "") {
  const row = document.createElement("div");
  row.className = "info-line";

  const label = document.createElement("span");
  label.className = "info-label";
  label.textContent = labelText;

  const value = document.createElement("div");
  value.className = `info-value ${valueClass}`.trim();

  row.append(label, value);
  return { row, value };
}

function collegeInfo(student) {
  const { row, value } = infoLine(t("college"), "college-value");
  const college = document.createElement("strong");
  college.textContent = primaryCollege(student);
  value.append(college);
  if (state.language === "zh" && student.college_zh && student.college_en !== student.college_zh && student.college_en) {
    const english = document.createElement("span");
    english.className = "english-name";
    english.lang = "en";
    english.textContent = `(${student.college_en})`;
    value.append(" ", english);
  }
  return row;
}

function majorInfo(student) {
  const { row, value } = infoLine(t("major"), "major-value");
  value.textContent = formatMajor(student);
  return row;
}

function renderCard(student) {
  const article = document.createElement("article");
  article.className = "student-card";

  const imagePath = resolveAssetPath(student.source_image);
  if (imagePath) {
    const img = document.createElement("img");
    img.className = "thumb";
    img.src = imagePath;
    img.alt = state.language === "zh" ? `${student.name} 公告图片` : `Announcement for ${student.name}`;
    img.loading = "lazy";
    img.onerror = () => {
      img.remove();
      article.classList.add("without-image");
    };
    article.append(img);
  } else {
    article.classList.add("without-image");
  }

  const main = document.createElement("div");
  main.className = "card-main";

  const top = document.createElement("div");
  top.className = "card-top";

  const name = document.createElement("h2");
  name.className = "student-name";
  name.textContent = student.name;
  top.append(name);

  const info = document.createElement("div");
  info.className = "info-block";
  info.append(collegeInfo(student), majorInfo(student));

  const row = document.createElement("div");
  row.className = "chip-row";
  row.append(chip("tag-ranking", formatRanking(student)));
  if (isAthleteCommit(student)) row.append(chip("tag-athlete", formatAthlete(student)));
  info.append(row);

  const footer = document.createElement("div");
  footer.className = "card-footer";
  const date = document.createElement("span");
  date.className = "date-text";
  date.textContent = `${t("postDate")}: ${formatDate(student.post_date)}`;
  footer.append(date);
  const postUrl = publicPostUrl(student.post_link);
  if (postUrl) {
    const link = document.createElement("a");
    link.className = "post-link";
    link.href = postUrl;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = t("announcement");
    footer.append(link);
  }

  main.append(top, info, footer);
  article.append(main);
  return article;
}

function addFilter(filter) {
  const index = state.filters.findIndex((item) => item.type === filter.type && item.value === filter.value);
  if (index >= 0) {
    state.filters.splice(index, 1);
  } else {
    state.filters.push(filter);
  }
  render();
  renderFilterSuggestions();
}

function renderFilterSuggestions() {
  const fragment = document.createDocumentFragment();
  const suggestions = [
    { type: "athlete", value: true, label: t("athlete") },
    { type: "athlete", value: false, label: t("regular") },
  ];

  suggestions.forEach((filter) => {
    const button = document.createElement("button");
    button.className = "filter-chip";
    button.type = "button";
    const selected = state.filters.some((item) => item.type === filter.type && item.value === filter.value);
    const label = document.createElement("span");
    label.className = "filter-chip-label";
    label.textContent = filter.label;
    button.append(label);
    button.classList.toggle("is-selected", selected);
    button.setAttribute("aria-pressed", String(selected));
    button.setAttribute("aria-label", `${t(selected ? "deselect" : "select")} ${filter.label}`);
    if (selected) {
      const remove = document.createElement("span");
      remove.className = "filter-chip-remove";
      remove.textContent = "×";
      remove.setAttribute("aria-hidden", "true");
      remove.addEventListener("click", (event) => {
        event.stopPropagation();
        addFilter(filter);
      });
      button.append(remove);
    }
    button.addEventListener("click", () => addFilter(filter));
    fragment.append(button);
  });

  els.filterChips.replaceChildren(fragment);
}

function renderSchoolChrome() {
  const school = state.activeSchool;
  const chinese = state.language === "zh";
  els.datasetCurrentLabel.textContent = schoolLabel(school) || t("loading");
  els.pageEyebrow.textContent = school?.eyebrow || schoolLabel(school) || t("loading");
  els.pageTitle.textContent = (chinese ? school?.pageTitle : school?.pageTitleEn) || t("destinations");
  const handle = school?.instagramHandle || (school?.instagramUsername && `@${school.instagramUsername}`);
  els.pageSubtitle.textContent = (chinese ? school?.subtitle : school?.subtitleEn)
    || (handle ? `${t("source")} ${handle}` : school ? "" : t("loadingResults"));
  document.title = school ? `${schoolLabel(school)} · ${t("destinations")}` : t("destinations");
  syncStickyOffset();
}

function renderSchoolSelect() {
  const fragment = document.createDocumentFragment();
  state.schools.forEach((school) => {
    const option = document.createElement("option");
    option.value = school.id;
    option.textContent = schoolLabel(school);
    if (state.activeSchool?.id === school.id) option.selected = true;
    fragment.append(option);
  });
  els.schoolSelect.replaceChildren(fragment);
}

function renderRankingChart() {
  const groups = new Map(Object.entries(RANKING_CATEGORIES)
    .map(([category, [label]]) => [category, { label: t(label), rows: new Map() }]));
  groups.set("unranked", { label: t("unranked"), rows: new Map() });
  for (const student of state.students) {
    const hasRank = Number.isFinite(student.usnews_ranking) && groups.has(student.ranking_category);
    const { rows } = groups.get(hasRank ? student.ranking_category : "unranked");
    const college = primaryCollege(student);
    const key = compactCollege(student.college_en || college);
    const entry = rows.get(key) || { college, english: student.college_en, rank: hasRank ? student.usnews_ranking : null, count: 0 };
    entry.count += 1;
    rows.set(key, entry);
  }

  const edition = [t("rankingEdition"), state.rankingEdition].filter(Boolean).join(" ");
  els.rankingSummary.textContent = [schoolLabel(state.activeSchool), edition, studentCount(state.students.length)]
    .filter(Boolean).join(" · ");
  els.rankingChart.replaceChildren();
  const maxCount = Math.max(1, ...[...groups.values()].flatMap(({ rows }) => [...rows.values()].map(({ count }) => count)));

  for (const [category, { label, rows }] of groups) {
    const section = document.createElement("section");
    const heading = document.createElement("h3");
    const total = [...rows.values()].reduce((sum, row) => sum + row.count, 0);
    if (!total && category.startsWith("Regional")) continue;
    heading.textContent = `${label} · ${studentCount(total)}`;
    section.append(heading);
    if (!total) {
      const empty = document.createElement("p");
      empty.textContent = t("noEntries");
      section.append(empty);
      els.rankingChart.append(section);
      continue;
    }

    const list = document.createElement("ul");
    list.className = "rank-bars";
    list.dataset.category = category;
    const entries = [...rows.values()].sort((a, b) => (a.rank ?? Infinity) - (b.rank ?? Infinity)
      || b.count - a.count || a.college.localeCompare(b.college, document.documentElement.lang));
    for (const { college, english, rank, count } of entries) {
      const row = document.createElement("li");
      const name = document.createElement("span");
      name.className = "rank-school";
      name.textContent = rank === null ? college : `#${rank} ${college}`;
      if (english && english !== college) {
        const translation = document.createElement("small");
        translation.textContent = english;
        name.append(translation);
      }
      const track = document.createElement("span");
      track.className = "rank-track";
      track.setAttribute("aria-hidden", "true");
      const bar = document.createElement("span");
      bar.style.width = `${(count / maxCount) * 100}%`;
      track.append(bar);
      const value = document.createElement("span");
      value.className = "rank-value";
      value.textContent = state.language === "zh" ? studentCount(count) : String(count);
      row.append(name, track, value);
      list.append(row);
    }
    section.append(list);
    els.rankingChart.append(section);
  }
}

function render() {
  const filtered = sortStudents(getFilteredStudents());
  els.resultCount.textContent = state.language === "zh"
    ? `共 ${filtered.length} / ${state.students.length} 位学生`
    : `${filtered.length} of ${studentCount(state.students.length)}`;
  els.searchCount.textContent = els.resultCount.textContent;
  const ascending = state.sortDirection === "asc";
  els.directionButton.textContent = state.sortField === "date"
    ? t(ascending ? "oldest" : "newest")
    : t(ascending ? "ascending" : "descending");

  const fragment = document.createDocumentFragment();
  filtered.forEach((student) => fragment.append(renderCard(student)));
  els.studentList.replaceChildren(fragment);
  els.emptyState.hidden = filtered.length !== 0;
}

function renderLanguage() {
  document.documentElement.lang = state.language === "zh" ? "zh-CN" : "en";
  document.querySelectorAll("[data-i18n]").forEach((node) => {
    node.textContent = t(node.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-aria]").forEach((node) => {
    node.setAttribute("aria-label", t(node.dataset.i18nAria));
  });
  els.searchInput.placeholder = t(els.searchInput.dataset.i18nPlaceholder);
  els.languageButtons.forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.language === state.language));
  });

  renderSchoolChrome();
  if (state.activeSchool) {
    renderSchoolSelect();
    renderFilterSuggestions();
    render();
    if (els.rankingDialog.open) renderRankingChart();
  } else {
    els.resultCount.textContent = t(state.loadFailed ? "loadFailed" : "loading");
    els.directionButton.textContent = t("newest");
    if (state.loadFailed) {
      els.emptyState.hidden = false;
      els.emptyState.querySelector("h2").textContent = t("loadFailed");
      els.emptyState.querySelector("p").textContent = t("loadFailedHint");
    }
  }
}

function currentSchoolIdFromUrl() {
  const params = new URLSearchParams(window.location.search);
  return params.get("school") || "";
}

function updateSchoolInUrl(schoolId) {
  const url = new URL(window.location.href);
  url.searchParams.set("school", schoolId);
  window.history.replaceState({}, "", url);
}

function syncStickyOffset() {
  const height = els.datasetBar?.offsetHeight || 0;
  document.documentElement.style.setProperty("--sticky-offset", `${height + 12}px`);
}

function schoolYear(school) {
  const match = `${school.id} ${school.nameEn || ""} ${school.nameZh || ""}`.match(/\b(20\d{2})\b/);
  return Number(match?.[1] || 0);
}

async function fetchJson(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`Failed to load ${path}`);
  return response.json();
}

async function loadSchoolRegistry() {
  const index = await fetchJson("schools/index.json");
  state.defaultSchoolId = index.defaultSchool || "";
  const schools = await Promise.all(
    (index.schools || []).map(async (entry) => {
      const config = await fetchJson(entry.configPath);
      return { ...entry, ...config };
    })
  );
  state.schools = schools.sort((a, b) => schoolYear(b) - schoolYear(a));
}

async function switchSchool(schoolId, { updateUrl = true } = {}) {
  const school = state.schools.find((item) => item.id === schoolId) || state.schools[0];
  if (!school) throw new Error("No school dataset configured");

  const [students, rankings] = await Promise.all([
    fetchJson(school.studentsPath),
    fetchJson(school.rankingsPath),
  ]);

  state.activeSchool = school;
  state.students = enrichedStudents(students, rankings);
  const editions = [...new Set(rankings.map((entry) => entry.ranking_edition).filter(Number.isInteger))];
  state.rankingEdition = editions.length === 1 ? String(editions[0]) : "";
  state.filters = [];
  state.query = "";
  els.searchInput.value = "";
  renderSchoolSelect();
  renderSchoolChrome();
  renderFilterSuggestions();
  render();
  if (updateUrl) updateSchoolInUrl(school.id);
}

async function init() {
  try {
    await loadSchoolRegistry();
    const requestedSchoolId = currentSchoolIdFromUrl() || state.defaultSchoolId || state.schools[0]?.id;
    await switchSchool(requestedSchoolId, { updateUrl: Boolean(requestedSchoolId) });
  } catch (error) {
    state.loadFailed = true;
    renderLanguage();
    console.error(error);
  }
}

els.searchInput.addEventListener("input", (event) => {
  state.query = event.target.value;
  render();
});

els.searchInput.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.isComposing) return;
  event.preventDefault();
  els.searchPanel.hidePopover();
});

els.rankingButton.addEventListener("click", () => {
  renderRankingChart();
  els.rankingDialog.showModal();
});

els.rankingDialog.addEventListener("click", (event) => {
  if (event.target !== els.rankingDialog) return;
  const { left, right, top, bottom } = els.rankingDialog.getBoundingClientRect();
  if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) els.rankingDialog.close();
});

els.sortSelect.addEventListener("change", (event) => {
  state.sortField = event.target.value;
  render();
});

els.directionButton.addEventListener("click", () => {
  state.sortDirection = state.sortDirection === "asc" ? "desc" : "asc";
  render();
});

els.resetButton.addEventListener("click", () => {
  state.query = "";
  state.filters = [];
  Object.assign(state, DEFAULT_SORT);
  els.searchInput.value = "";
  els.sortSelect.value = state.sortField;
  render();
  renderFilterSuggestions();
});

els.schoolSelect.addEventListener("change", async (event) => {
  await switchSchool(event.target.value);
});

els.languageButtons.forEach((button) => {
  button.addEventListener("click", () => {
    state.language = button.dataset.language;
    try {
      localStorage.setItem(LANGUAGE_KEY, state.language);
    } catch {
      // The switch still works for this visit when storage is unavailable.
    }
    renderLanguage();
  });
});

window.addEventListener("resize", syncStickyOffset);

renderLanguage();
init();
