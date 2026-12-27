/* CareerGenie AI - Aptitude test logic. Questions are scored on the server. */
(() => {
  "use strict";

  // Links to other CareerGenie AI pages shown in the top navigation bar.
  const NAV = {
    "Resume Analysis": "Resume.html",
    "Coding Practice": "Coding.html",
    "AI Interview": "Ai-interview.html",
<<<<<<< HEAD
    "Job Preparation": "Job-Preparation.html",
=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
    "Progress Dashboard": "Progress-Dashboard.html",
  };
  const LOGIN_PAGE = "Login.html?next=/frontend/Aptitude.html";
  const API = window.CG_CONFIG ? window.CG_CONFIG.apiUrl("/api/aptitude") : "/api/aptitude";

  const ICONS = { mixed: "🎯", quant: "🔢", logical: "🧩", verbal: "📖", di: "📊", problem: "💡" };
  const HINTS = {
    mixed: "Questions from all five areas.",
    quant: "Numbers, percentages and arithmetic.",
    logical: "Patterns, relations and deduction.",
    verbal: "Grammar and vocabulary.",
    di: "Read tables and figures.",
    problem: "Everyday reasoning puzzles.",
  };

  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  let info = null, attempt = null, current = 0;
  let category = "mixed", difficulty = "easy";
  let timerId = null, deadline = 0, busy = false, saveChain = Promise.resolve();

  async function api(path, method = "GET", body) {
    let response;
    try {
      response = await fetch(API + path, {
        method, credentials: "include",
        headers: body ? { "Content-Type": "application/json" } : {},
        body: body ? JSON.stringify(body) : undefined,
      });
    } catch {
      throw new Error("Cannot reach the server. Check that the backend is running.");
    }
    const data = await response.json().catch(() => null);
    if (!response.ok || !data) {
      const error = new Error((data && data.error) || `Request failed (${response.status}).`);
      error.status = response.status;
      throw error;
    }
    return data;
  }

  function loading(text) {
    $("loading").hidden = !text;
    if (text) $("loadingText").textContent = text;
  }

  function showError(error, retry) {
    const box = $("alert");
    box.replaceChildren(el("span", "", error.message));
    if (error.status === 401 && LOGIN_PAGE) {
      const link = el("a", "btn", "Log in");
      link.href = LOGIN_PAGE;
      box.append(link);
    } else if (retry) {
      const button = el("button", "btn", "Retry");
      button.type = "button";
      button.onclick = () => { box.hidden = true; retry(); };
      box.append(button);
    }
    box.hidden = false;
  }

  function show(id) {
    for (const name of ["homeSection", "testSection", "resultSection"]) $(name).hidden = name !== id;
    window.scrollTo(0, 0);
  }

  const clock = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
  const categoryName = (key) => key === "mixed" ? "Mixed Test" : info.categories[key] || key;
  const statTiles = (box, pairs) => box.replaceChildren(...pairs.map(([label, value]) => {
    const tile = el("div", "stat");
    tile.append(el("strong", "", String(value)), el("span", "", label));
    return tile;
  }));

  /* ---------- dashboard ---------- */

  async function loadDashboard() {
    loading("Loading your dashboard...");
    $("alert").hidden = true;
    try {
      info = await api("/dashboard");
      renderDashboard();
      show("homeSection");
    } catch (error) {
      show(null);
      showError(error, loadDashboard);
    } finally {
      loading("");
    }
  }

  function choice(box, items, selected, cls, pick) {
    box.replaceChildren(...items.map(([key, build]) => {
      const button = el("button", cls + (key === selected ? " selected" : ""));
      button.type = "button";
      button.dataset.key = key;
      button.setAttribute("aria-pressed", key === selected);
      build(button);
      button.onclick = () => { pick(key); renderChoices(); };
      return button;
    }));
  }

  function renderChoices() {
    const keys = Object.keys(HINTS).filter((k) => k === "mixed" || k in info.categories);
    choice($("categoryCards"), keys.map((key) => [key, (b) => {
      b.append(el("span", "icon", ICONS[key]), el("strong", "", categoryName(key)), el("span", "muted", HINTS[key]));
    }]), category, "card", (k) => { category = k; });
    choice($("levels"), info.difficulties.map((d) => [d, (b) => { b.textContent = d[0].toUpperCase() + d.slice(1); }]),
      difficulty, "level", (k) => { difficulty = k; });
    const count = category === "mixed" ? info.counts.mixed : info.counts.single;
    const minutes = count * info.secondsPerQuestion / 60;
    $("testMeta").textContent = `📝 ${count} Questions  |  ⏱️ ${minutes} Minutes  |  🎯 1 Mark Each, no negative marking`;
  }

  function renderDashboard() {
    renderChoices();
    $("startBtn").textContent = info.activeId ? "Resume Test →" : "Start Test →";
    const has = info.history.length > 0;
    $("emptyHistory").hidden = has;
    $("historyBody").hidden = !has;
    if (!has) return;
    statTiles($("summaryStats"), [["Attempts", info.attempts], ["Average", info.average + "%"], ["Best", info.best + "%"]]);
    $("chart").replaceChildren(...[...info.history].reverse().map((row) => {
      const column = el("div", "column");
      const bar = el("i");
      bar.style.height = Math.max(row.percentage, 2) + "%";
      column.append(el("span", "", Math.round(row.percentage) + "%"), bar);
      return column;
    }));
    $("historyList").replaceChildren(...info.history.map((row) => {
      const item = el("li");
      const when = new Date(row.submitted_at * 1000).toLocaleString();
      const button = el("button", "btn ghost", "View");
      button.type = "button";
      button.onclick = () => openAttempt(row.id);
      item.append(el("span", "", `${categoryName(row.category)} · ${row.difficulty} · ${row.correct}/${row.total} · ${when}`), button);
      return item;
    }));
  }

  /* ---------- test ---------- */

  async function startTest() {
    if (busy) return;
    busy = true;
    $("startBtn").disabled = true;
    $("alert").hidden = true;
    loading("Preparing your test...");
    try {
      const data = info.activeId
        ? await api("/attempts/" + info.activeId)
        : await api("/attempts", "POST", { category, difficulty });
      data.result ? renderResult(data.result) : beginTest(data);
    } catch (error) {
      showError(error);
    } finally {
      busy = false;
      $("startBtn").disabled = false;
      loading("");
    }
  }

  async function openAttempt(id) {
    loading("Loading result...");
    try {
      const data = await api("/attempts/" + id);
      data.result ? renderResult(data.result) : beginTest(data);
    } catch (error) {
      showError(error);
    } finally {
      loading("");
    }
  }

  function beginTest(data) {
    attempt = data;
    current = 0;
    deadline = Date.now() + data.remaining * 1000;
    $("saveState").textContent = "";
    show("testSection");
    showQuestion();
    clearInterval(timerId);
    timerId = setInterval(tick, 250);
    tick();
  }

  function tick() {
    const left = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
    $("timer").textContent = clock(left);
    $("timer").classList.toggle("low", left <= 30);
    if (left === 0) submitTest(true);
  }

  function showQuestion(animate = true) {
    const q = attempt.questions[current];
    $("questionNumber").textContent = `Question ${current + 1} of ${attempt.questions.length} · ${q.category}`;
    $("question").textContent = q.text;
    $("options").replaceChildren(...q.options.map((text, i) => {
      const on = attempt.answers[q.id] === i;
      const button = el("button", "option" + (on ? " selected" : ""), text);
      button.type = "button";
      button.setAttribute("role", "radio");
      button.setAttribute("aria-checked", on);
      button.onclick = () => {
        // clicking the chosen option again clears it
        if (attempt.answers[q.id] === i) delete attempt.answers[q.id];
        else attempt.answers[q.id] = i;
        showQuestion(false);
        saveProgress();
      };
      return button;
    }));
    const box = $("questionBox");
    box.classList.remove("enter");
    if (animate) { void box.offsetWidth; box.classList.add("enter"); }
    $("prevBtn").disabled = current === 0;
    $("nextBtn").disabled = current === attempt.questions.length - 1;
    $("markBtn").textContent = attempt.marked.includes(q.id) ? "Unmark Review" : "Mark for Review";
    renderPalette();
  }

  function renderPalette() {
    $("palette").replaceChildren(...attempt.questions.map((q, i) => {
      const answered = q.id in attempt.answers, marked = attempt.marked.includes(q.id);
      const button = el("button", [answered && "answered", marked && "marked", i === current && "current"].filter(Boolean).join(" "), String(i + 1));
      button.type = "button";
      button.setAttribute("aria-label", `Question ${i + 1}, ${answered ? "answered" : "unanswered"}${marked ? ", marked" : ""}`);
      button.onclick = () => { current = i; showQuestion(); };
      return button;
    }));
    $("progressBar").style.width = Object.keys(attempt.answers).length / attempt.questions.length * 100 + "%";
  }

  const snapshot = () => ({ answers: { ...attempt.answers }, marked: [...attempt.marked] });

  // Saved in order, so a slow older request cannot overwrite a newer one.
  function saveProgress() {
    const id = attempt.id, body = snapshot();
    saveChain = saveChain.then(() => api("/attempts/" + id, "PUT", body))
      .then(() => { $("saveState").textContent = "Progress saved"; })
      .catch(() => { $("saveState").textContent = "Not saved yet. It will be sent again on your next change."; });
  }

  function askSubmit() {
    const total = attempt.questions.length;
    const left = total - Object.keys(attempt.answers).length;
    $("confirmText").textContent = `Answered: ${total - left}. Unanswered: ${left}. Marked for review: ${attempt.marked.length}.`;
    $("confirmBox").showModal();
  }

  async function submitTest(timedOut) {
    if (busy || !attempt) return;
    busy = true;
    clearInterval(timerId);
    if ($("confirmBox").open) $("confirmBox").close();
    $("submitBtn").disabled = true;
    $("alert").hidden = true;
    loading(timedOut ? "Time is up. Submitting..." : "Checking your answers...");
    const id = attempt.id, body = snapshot();
    try {
      await saveChain;
      const data = await api(`/attempts/${id}/submit`, "POST", body);
      attempt = null;
      renderResult(data.result);
    } catch (error) {
      showError(error, () => submitTest(timedOut));
      if (deadline > Date.now()) timerId = setInterval(tick, 250);
    } finally {
      busy = false;
      $("submitBtn").disabled = false;
      loading("");
    }
  }

  /* ---------- result ---------- */

  function renderResult(r) {
    clearInterval(timerId);
    attempt = null;
    $("percent").textContent = r.percentage + "%";
    $("score").textContent = `${r.score} / ${r.total}`;
    $("ring").style.setProperty("--value", r.percentage);
    $("resultMessage").textContent = `Performance level: ${r.level}`;
    statTiles($("resultStats"), [
      ["Total", r.total], ["Correct", r.correct], ["Incorrect", r.incorrect],
      ["Unattempted", r.unattempted], ["Accuracy", r.accuracy + "%"], ["Time taken", clock(r.timeTaken)],
    ]);
    $("categoryBars").replaceChildren(...r.categories.map((c) => {
      const row = el("div", "cat");
      const track = el("div", "progress"), fill = el("div");
      fill.style.width = c.correct / c.total * 100 + "%";
      track.append(fill);
      row.append(el("span", "", `${c.name}: ${c.correct}/${c.total}`), track);
      return row;
    }));
    $("suggestions").replaceChildren(...r.suggestions.map((s) => el("li", "", s)));
    $("review").replaceChildren(...r.review.map((q, i) => {
      const state = q.chosen === null ? "Unattempted" : q.isCorrect ? "Correct" : "Incorrect";
      const item = el("article", "review " + state.toLowerCase());
      item.append(
        el("h3", "", `${i + 1}. ${q.text}`),
        el("p", "state", state),
        el("p", "", `Your answer: ${q.chosen === null ? "Not answered" : q.chosen}`),
        el("p", "", `Correct answer: ${q.correct}`),
        el("p", "muted", q.explanation));
      return item;
    }));
    show("resultSection");
  }

  /* ---------- wiring ---------- */

  for (const [label, href] of Object.entries(NAV)) {
    if (!href) continue;
    const link = el("a", "", label);
    link.href = href;
    $("nav").append(link);
  }
  $("startBtn").onclick = startTest;
  $("prevBtn").onclick = () => { current--; showQuestion(); };
  $("nextBtn").onclick = () => { current++; showQuestion(); };
  $("markBtn").onclick = () => {
    const id = attempt.questions[current].id;
    attempt.marked = attempt.marked.includes(id) ? attempt.marked.filter((m) => m !== id) : [...attempt.marked, id];
    showQuestion(false);
    saveProgress();
  };
  $("submitBtn").onclick = askSubmit;
  $("cancelBtn").onclick = () => $("confirmBox").close();
  $("confirmBtn").onclick = () => submitTest(false);
  $("againBtn").onclick = loadDashboard;
  loadDashboard();
})();
