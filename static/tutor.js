"use strict";

const byId = (id) => document.getElementById(id);
const form = byId("query-form");
const editor = byId("query");
const status = byId("error");
let current = null;
let busy = false;

function makeTable(columns, rows) {
  const table = document.createElement("table");
  const header = table.createTHead().insertRow();
  for (const column of columns) {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = column;
    header.append(th);
  }
  const body = table.createTBody();
  for (const row of rows) {
    const tr = body.insertRow();
    for (const value of row) {
      const td = tr.insertCell();
      td.textContent = value === null ? "NULL" : String(value);
      if (value === null) td.classList.add("null");
    }
  }
  return table;
}

async function request(path, method = "GET", data, headers = {}) {
  const options = {method, cache: "no-store", headers};
  if (data) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(data);
  }
  const response = await fetch(path, options);
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(typeof payload.detail === "string" ? payload.detail : "Please check the query and try again.");
  }
  return response.json();
}

function show(session, feedback) {
  const stageChanged = current?.stage !== session.stage || current?.id !== session.id;
  current = session;
  sessionStorage.setItem("sql-tutor-session", session.id);
  byId("mode-label").textContent = session.mode === "pilot" ? "Learner pilot" : "Practice demo";
  byId("welcome").hidden = true;
  byId("lesson").hidden = session.stage === "done";
  byId("done").hidden = session.stage !== "done";
  if (session.stage === "done") {
    sessionStorage.removeItem("sql-tutor-session");
    byId("restart").focus();
    return;
  }
  if (stageChanged) editor.value = "";
  byId("stage").textContent = {pre: "Pre-test · no hints", practice: "Practice", post: "Final exercise · no hints"}[session.stage];
  byId("title").textContent = session.lesson.title;
  byId("prompt").textContent = session.lesson.prompt;
  byId("submit").textContent = session.stage === "practice" ? "Run query" : "Submit assessment";
  byId("advance").hidden = session.stage !== "practice" || session.practice_attempts === 0;
  byId("schema").replaceChildren(...session.lesson.tables.map((data) => {
    const section = document.createElement("section");
    const label = document.createElement("h2");
    const scroll = document.createElement("div");
    label.textContent = data.name;
    scroll.className = "table-scroll";
    scroll.append(makeTable(data.columns, data.rows));
    section.append(label, scroll);
    return section;
  }));
  byId("feedback").hidden = !feedback;
  byId("results").replaceChildren();
  if (feedback) {
    byId("feedback-title").textContent = feedback.correct ? "Correct on both datasets" : "Review your query";
    byId("hint").textContent = feedback.hint || "You can continue to the final exercise when ready.";
    if (feedback.columns.length) {
      byId("results").append(makeTable(feedback.columns, feedback.rows));
      if (!feedback.rows.length) byId("results").append("No rows returned.");
    }
  }
  if (stageChanged) editor.focus();
}

async function run(action) {
  if (busy) return;
  busy = true;
  status.hidden = true;
  const controls = document.querySelectorAll("button");
  controls.forEach((button) => { button.disabled = true; });
  try {
    await action();
  } catch (error) {
    status.textContent = error.message;
    status.hidden = false;
  } finally {
    busy = false;
    controls.forEach((button) => { button.disabled = false; });
  }
}

const scenario = byId("scenario");
request("/api/practice-scenarios").then((items) => {
  for (const item of items) scenario.add(new Option(item.title, item.id));
  byId("scenario-picker").hidden = !items.length;
}).catch(() => {
  // The default demo is still available when the catalog cannot be loaded.
});
byId("demo").addEventListener("click", () => run(async () => {
  const selection = scenario.value ? "?scenario=" + encodeURIComponent(scenario.value) : "";
  show(await request("/api/sessions/demo" + selection, "POST"));
}));
const inviteField = byId("pilot-invite-field");
const inviteInput = byId("pilot-invite");
request("/api/pilot-enrollment").then(({invite_required}) => {
  inviteField.hidden = !invite_required;
}).catch(() => {
  inviteField.hidden = false;
});
byId("pilot").addEventListener("click", () => run(async () => {
  const invite = inviteInput.value.trim();
  const headers = invite ? {"X-Pilot-Invite": invite} : {};
  const participant = await request("/api/sessions/pilot", "POST", undefined, headers);
  inviteInput.value = "";
  show(participant);
}));
const saved = sessionStorage.getItem("sql-tutor-session");
if (saved) {
  byId("resume").hidden = false;
  byId("resume").addEventListener("click", () => run(async () => show(await request("/api/session/" + saved))));
}
form.addEventListener("submit", (event) => {
  event.preventDefault();
  run(async () => {
    const result = await request("/api/session/" + current.id + "/attempt", "POST",
      {stage: current.stage, query: editor.value});
    show(result.session, result.feedback);
  });
});
byId("advance").addEventListener("click", () => run(async () =>
  show(await request("/api/session/" + current.id + "/advance", "POST"))));
byId("restart").addEventListener("click", () => location.reload());
