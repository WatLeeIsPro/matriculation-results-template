const importForm = document.querySelector("#importForm");
const review = document.querySelector("#review");
const reviewForm = document.querySelector("#reviewForm");
const records = document.querySelector("#records");
const status = document.querySelector("#status");
const result = document.querySelector("#result");
const openPreview = document.querySelector("#openPreview");
let jobId = "";

const now = new Date();
importForm.elements.year.value = now.getFullYear() + (now.getMonth() >= 6 ? 1 : 0);

async function api(path, body) {
  const response = await fetch(path, body ? {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  } : {});
  if (!response.headers.get("content-type")?.includes("application/json")) {
    throw new Error("The local setup app could not complete the request.");
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function labelInput(text, name, type, value) {
  const label = document.createElement("label");
  label.textContent = text;
  const input = document.createElement("input");
  input.name = name;
  input.type = type;
  if (type === "checkbox") input.checked = Boolean(value);
  else input.value = value || "";
  label.append(input);
  return label;
}

function showReview(rows) {
  records.replaceChildren(...rows.map((row, index) => {
    const card = document.createElement("fieldset");
    card.className = "review-card";
    card.dataset.index = String(index);
    const legend = document.createElement("legend");
    legend.textContent = `Announcement ${index + 1}`;
    card.append(legend);
    const needsReview = (row.parsing_confidence ?? 0) < 0.72
      || !row.name || row.name === "Unknown Student" || !row.college_en || row.college_en === "Unknown College";
    const include = labelInput(needsReview ? "Include after review" : "Include", "include", "checkbox", !needsReview);
    include.className = "review-check";
    const rowContent = document.createElement("div");
    rowContent.className = "review-content";
    if (row.source_image?.startsWith("assets/images/")) {
      const img = document.createElement("img");
      img.src = `/api/job/${jobId}/images/${encodeURIComponent(row.source_image.split("/").at(-1))}`;
      img.alt = "Original announcement image";
      img.loading = "lazy";
      rowContent.append(img);
    }
    const fields = document.createElement("div");
    fields.className = "review-fields";
    const athlete = labelInput("Athletic recruit", "athlete_commit", "checkbox", row.athlete_commit);
    athlete.className = "review-check";
    fields.append(
      labelInput("Student name", "name", "text", row.name),
      labelInput("College", "college_en", "text", row.college_en),
      labelInput("Major", "major_en", "text", row.major_en),
      labelInput("Post date", "post_date", "date", row.post_date),
      athlete,
    );
    rowContent.append(fields);
    card.append(include, rowContent);
    return card;
  }));
  review.hidden = false;
}

importForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = importForm.querySelector("button[type=submit]");
  const payload = Object.fromEntries(new FormData(importForm));
  importForm.elements.token.value = "";
  button.disabled = true;
  review.hidden = true;
  openPreview.hidden = true;
  result.textContent = "";
  status.textContent = "Reading announcements…";
  try {
    const started = await api("/api/import", payload);
    delete payload.token;
    jobId = started.id;
    for (;;) {
      const job = await api(`/api/job/${jobId}`);
      if (job.status === "failed") throw new Error(job.error);
      if (job.status === "ready") {
        status.textContent = `${job.rows.length} parsed announcements ready to review.`;
        showReview(job.rows);
        break;
      }
      await new Promise((resolve) => setTimeout(resolve, 1000));
    }
  } catch (error) {
    status.textContent = error.message;
  } finally {
    delete payload.token;
    button.disabled = false;
  }
});

reviewForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = reviewForm.querySelector("button[type=submit]");
  const rows = [...records.querySelectorAll("fieldset")].flatMap((row) => {
    const inputs = row.elements;
    if (!inputs.namedItem("include").checked) return [];
    return [{
      index: Number(row.dataset.index),
      name: inputs.namedItem("name").value,
      college_en: inputs.namedItem("college_en").value,
      major_en: inputs.namedItem("major_en").value,
      post_date: inputs.namedItem("post_date").value,
      athlete_commit: inputs.namedItem("athlete_commit").checked,
    }];
  });
  button.disabled = true;
  openPreview.hidden = true;
  result.textContent = "Building directory…";
  try {
    const saved = await api("/api/save", { id: jobId, rows });
    result.textContent = `Directory built with ${saved.count} student records.`;
    openPreview.href = saved.preview;
    openPreview.hidden = false;
  } catch (error) {
    result.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
