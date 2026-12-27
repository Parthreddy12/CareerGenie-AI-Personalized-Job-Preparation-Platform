/* CareerGenie AI - Coding practice */
const STARTERS = {
  Python: "# Read input, then print the answer\n",
  Java: "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner sc = new Scanner(System.in);\n        \n    }\n}\n",
  C: "#include <stdio.h>\n\nint main(void) {\n    \n    return 0;\n}\n",
  "C++": "#include <iostream>\nusing namespace std;\n\nint main() {\n    \n    return 0;\n}\n",
};
const $ = (id) => document.getElementById(id);
let data = null, index = 0, key = null;

/* Drafts stay in this browser; storage may be blocked, so failures are ignored. */
const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* ignore */ } },
};

async function api(path, body) {
  const options = { headers: { "X-CG-Request": "1" }, credentials: "include" };
  if (body) {
    options.method = "POST";
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const url = window.CG_CONFIG ? window.CG_CONFIG.apiUrl("/api/coding" + path) : "/api/coding" + path;
  let res, json;
  try {
    res = await fetch(url, options);
  } catch {
    throw new Error("Cannot reach the server. Is it running?");
  }
  try {
    json = await res.json();
  } catch {
    throw new Error(`Unexpected server response (HTTP ${res.status}).`);
  }
  if (!json || typeof json !== "object") {
    throw new Error(`Unexpected server response (HTTP ${res.status}).`);
  }
  if (!json.ok) throw new Error((json.error && json.error.message) || `Request failed (HTTP ${res.status}).`);
  return json.data;
}

const list = () => data.problems.filter((p) => p.level === $("level").value);
const current = () => list()[index];

function saveDraft() { if (key) store.set(key, $("code").value); }

function loadDraft() {
  key = "cg-code:" + current().id + ":" + $("language").value;
  $("code").value = store.get(key) || STARTERS[$("language").value];
}

function setBusy(busy) {
  ["runBtn", "submitBtn", "reviewBtn", "resetBtn", "language", "level"].forEach((id) => ($(id).disabled = busy));
  document.querySelectorAll("button[onclick$='Question()'], #history button").forEach((b) => (b.disabled = busy));
  if (!busy) {
    const available = data.runner && data.languages[$("language").value];
    $("runBtn").disabled = $("submitBtn").disabled = !available;
    $("notice").textContent = !data.runner ? "Running code is switched off on this server."
      : !available ? $("language").value + " is not installed on this computer. See the README." : "";
  }
}

function render() {
  const item = current();
  $("questionTitle").textContent = "Question " + (index + 1) + ": " + item.title + (item.solved ? " ✔ Solved" : "");
  $("questionText").textContent = item.text;
  $("inputFormat").textContent = item.input_format;
  $("exampleIn").textContent = item.example.input;
  $("exampleOut").textContent = item.example.output;
  $("hint").textContent = item.hint;
  $("hintBox").open = false;
  $("custom").value = "";
  $("output").textContent = "Your output will appear here...";
  $("solvedCount").textContent = "Solved " + data.problems.filter((p) => p.solved).length + " of " + data.problems.length;
  loadDraft();
  setBusy(false);
}

function go(step) {
  const next = index + step;
  if (!data || next < 0 || next >= list().length) return;
  saveDraft();
  index = next;
  render();
}
function nextQuestion() { go(1); }
function previousQuestion() { go(-1); }

async function act(message, task) {
  if (!data) return;
  saveDraft();
  $("output").textContent = message;
  setBusy(true);
  try {
    $("output").textContent = await task({
      problem_id: current().id, language: $("language").value, code: $("code").value,
    });
  } catch (error) {
    $("output").textContent = error.message;
  } finally {
    setBusy(false);
  }
}

function runCode() {
  act("Running...", async (body) => {
    const r = await api("/run", { ...body, input: $("custom").value });
    return (r.status === "OK" ? "" : r.status + "\n") + (r.stdout || (r.stderr ? "" : "(no output)")) + r.stderr;
  });
}

function submitCode() {
  act("Checking your answer...", async (body) => {
    const r = await api("/submit", body);
    if (r.verdict === "Accepted") {
      data.problems.find((p) => p.id === body.problem_id).solved = true;
      $("questionTitle").textContent = "Question " + (index + 1) + ": " + current().title + " ✔ Solved";
      $("solvedCount").textContent = "Solved " + data.problems.filter((p) => p.solved).length + " of " + data.problems.length;
    }
    await loadHistory();
    return `${r.verdict}: ${r.passed} of ${r.total} tests passed.\n${r.detail}`;
  });
}

function reviewCode() {
  act("Asking Gemini...", async (body) => "AI review:\n" + (await api("/review", body)).review);
}

function resetCode() {
  if (!data || !confirm("Replace your code with the starter code?")) return;
  $("code").value = STARTERS[$("language").value];
  saveDraft();
}

async function loadHistory() {
  const rows = await api("/history");
  $("history").replaceChildren();
  if (!rows.length) $("history").textContent = "No submissions yet.";
  rows.forEach((row) => {
    const problem = data.problems.find((p) => p.id === row.problem_id);
    if (!problem) return;
    const line = document.createElement("div"), text = document.createElement("span"), load = document.createElement("button");
    line.className = "history-row";
    text.textContent = `${new Date(row.created_at * 1000).toLocaleString()} · ${problem.title} · ${row.language} · ${row.verdict} (${row.passed}/${row.total})`;
    load.textContent = "Open code";
    load.onclick = () => {
      saveDraft();
      $("level").value = problem.level;
      $("language").value = row.language;
      index = list().findIndex((p) => p.id === problem.id);
      render();
      if ($("code").value !== row.code && !confirm("Replace your current draft with this submission?")) return;
      $("code").value = row.code;
      saveDraft();
      window.scrollTo({ top: 0, behavior: "smooth" });
    };
    line.append(text, load);
    $("history").append(line);
  });
}

$("level").addEventListener("change", () => { if (data) { saveDraft(); index = 0; render(); } });
$("language").addEventListener("change", () => { if (data) { saveDraft(); loadDraft(); setBusy(false); } });
$("code").addEventListener("input", saveDraft);
/* Tab indents; press Esc first to move focus away with Tab. */
let escaped = false;
$("code").addEventListener("keydown", (e) => {
  if (e.key === "Escape") escaped = true;
  else if (e.key === "Tab" && !e.shiftKey && !escaped) {
    e.preventDefault();
    $("code").setRangeText("    ", $("code").selectionStart, $("code").selectionEnd, "end");
    saveDraft();
  } else escaped = false;
});

api("/problems")
  .then((result) => { data = result; render(); return loadHistory(); })
  .catch((error) => { $("notice").textContent = error.message; });
