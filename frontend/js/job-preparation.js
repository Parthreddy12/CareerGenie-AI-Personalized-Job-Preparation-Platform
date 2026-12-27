/* CareerGenie AI - Job Preparation Frontend Logic
 * Integrates with the unified Flask backend (/api/jobprep/*) via window.CG_CONFIG.
 */
(() => {
    "use strict";

    const CFG = window.CG_CONFIG || {
        apiUrl: (p) => p,
        loginUrl: (next) => `/frontend/Login.html?next=${encodeURIComponent(next)}`,
    };
    const EXPLICIT_BASE = typeof window.JOBPREP_API === "string"
        ? window.JOBPREP_API.replace(/\/+$/, "")
        : "";
    const LOGIN_HREF = CFG.loginUrl("/frontend/Job-Preparation.html");

    const $ = (sel, root = document) => root.querySelector(sel);
    const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
    const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

    function safeExternalUrl(u) {
        return typeof u === "string" && /^https:\/\//.test(u.trim()) ? u.trim() : "";
    }

    function extLink(u, label, cls = "btn btn-primary btn-sm") {
        const clean = safeExternalUrl(u);
        if (!clean) return "";
        return `<a class="${cls}" href="${esc(clean)}" target="_blank" rel="noopener noreferrer">${label}</a>`;
    }

    function apiEndpoint(path) {
        const full = "/api/jobprep/" + String(path || "").replace(/^\/+/, "");
        return EXPLICIT_BASE ? EXPLICIT_BASE + full : CFG.apiUrl(full);
    }

    async function api(path, options = {}) {
        const headers = { Accept: "application/json", ...(options.headers || {}) };
        let response;
        try {
            response = await fetch(apiEndpoint(path), {
                ...options,
                credentials: "include",
                headers,
                cache: "no-store",
            });
        } catch {
            const err = new Error("Unable to reach the CareerGenie server. Ensure the backend is running.");
            err.status = 0;
            throw err;
        }
        const data = await response.json().catch(() => null);
        if (!response.ok || data === null) {
            const err = new Error((data && (data.error || data.message)) || `Request failed (${response.status}).`);
            err.status = response.status;
            throw err;
        }
        return data;
    }

    const state = {
        jobs: [],
        companies: [],
        savedMap: new Map(), // job_id -> saved job record
        history: [],
        shown: new Map(),    // job_id -> full rendered job object
        live: false,
        resume: null,
        userId: null,
        activeTab: "explore",
    };

    /* ---------- Banners & Auth UI ---------- */
    function showError(message, showLogin = false) {
        const box = $("#errorBanner");
        if (!box) return;
        if (!message) {
            box.hidden = true;
            box.replaceChildren();
            return;
        }
        const text = document.createElement("span");
        text.textContent = message;
        box.replaceChildren(text);
        if (showLogin) {
            const a = document.createElement("a");
            a.className = "btn btn-cyan btn-sm";
            a.href = LOGIN_HREF;
            a.textContent = "Log in";
            box.appendChild(a);
        }
        box.hidden = false;
    }

    function showNotice(message) {
        const box = $("#noticeBanner");
        if (!box) return;
        if (!message) {
            box.hidden = true;
            box.textContent = "";
            return;
        }
        box.textContent = message;
        box.hidden = false;
    }

    function updateStatus(message, kind = "") {
        const box = $("#status");
        if (!box) return;
        box.className = "jp-status" + (kind ? ` ${kind}` : "");
        const iconClass = kind === "live"
            ? "fa-solid fa-circle-check"
            : kind === "sample"
                ? "fa-solid fa-triangle-exclamation"
                : "fa-solid fa-circle-info";
        box.innerHTML = `<i class="${iconClass}" aria-hidden="true"></i><span>${esc(message)}</span>`;
    }

    function updateStats() {
        const savedList = [...state.savedMap.values()];
        const appliedCount = savedList.filter((j) => j.status === "applied").length;
        $("#statTotalJobs").textContent = String(state.jobs.length);
        $("#statCompanies").textContent = String(state.companies.length || 10);
        $("#statSaved").textContent = String(savedList.length);
        $("#statApplied").textContent = String(appliedCount);
        $("#savedTabBadge").textContent = String(savedList.length);
    }

    async function loadAuthHeader() {
        const area = $("#jpUserArea");
        if (!area) return;
        try {
            const res = await fetch(CFG.apiUrl("/api/auth/status"), {
                credentials: "include",
                cache: "no-store",
            });
            if (!res.ok) return;
            const data = await res.json();
            if (data.authenticated && data.user_id) {
                state.userId = data.user_id;
                const display = data.user
                    ? `${data.user.full_name} (@${data.user.username})`
                    : String(data.user_id);
                area.innerHTML = `
                    <span class="jp-user-chip" title="Signed-in user ID #${esc(data.user_id)}">
                        <i class="fa-solid fa-user-circle" aria-hidden="true"></i>
                        ${esc(display)}
                    </span>
                    <button type="button" class="jp-auth-btn" id="jpLogoutBtn">
                        <i class="fa-solid fa-right-from-bracket" aria-hidden="true"></i> Logout
                    </button>
                `;
                $("#jpLogoutBtn")?.addEventListener("click", () => {
                    if (CFG.logout) CFG.logout("/frontend/Login.html");
                });
            }
        } catch {
            // Keep default Login button when auth endpoint cannot be reached.
        }
    }

    /* ---------- Tabs ---------- */
    function switchTab(name) {
        state.activeTab = name;
        $$(".jp-tab").forEach((btn) => {
            const active = btn.dataset.tab === name;
            btn.classList.toggle("active", active);
            btn.setAttribute("aria-selected", String(active));
        });
        ["explore", "saved", "companies", "history"].forEach((id) => {
            const panel = $("#tab-" + id);
            if (panel) panel.hidden = id !== name;
        });
    }

    /* ---------- Rendering ---------- */
    function jobCardHtml(j, options = {}) {
        state.shown.set(j.id, j);
        const savedRec = state.savedMap.get(j.id);
        const isSaved = Boolean(savedRec);
        const isApplied = savedRec && savedRec.status === "applied";

        const badges = [];
        if (j.sample) badges.push('<span class="jp-tag jp-tag-sample">Sample listing</span>');
        if (isApplied) badges.push('<span class="jp-tag jp-tag-applied">Applied</span>');
        else if (isSaved) badges.push('<span class="jp-tag jp-tag-saved">Saved</span>');

        const matchBlock = j.match !== undefined
            ? `
                <div class="jp-match-score">${esc(j.match)}% match</div>
                <div class="jp-chips">
                    ${(j.matching || []).map((s) => `<span class="jp-chip jp-chip-have">${esc(s)}</span>`).join("")}
                    ${(j.missing || []).map((s) => `<span class="jp-chip jp-chip-miss">+ ${esc(s)}</span>`).join("")}
                </div>
                ${(j.tips || []).length ? `<ul class="jp-tips">${j.tips.map((t) => `<li>${esc(t)}</li>`).join("")}</ul>` : ""}
            `
            : `
                <div class="jp-chips">
                    ${(j.skills || []).slice(0, 6).map((s) => `<span class="jp-chip">${esc(s)}</span>`).join("")}
                </div>
            `;

        const notesHtml = options.showNotes && savedRec && savedRec.notes
            ? `<p class="jp-meta"><strong>Note:</strong> ${esc(savedRec.notes)}</p>`
            : "";

        return `
            <article class="glass jp-card">
                <div class="jp-card-top">
                    <h3>${esc(j.title)}</h3>
                </div>
                ${badges.length ? `<div class="jp-chips">${badges.join("")}</div>` : ""}
                <p class="jp-meta"><i class="fa-solid fa-building" aria-hidden="true"></i> ${esc(j.company)} &middot; ${esc(j.location)}</p>
                <p class="jp-meta">${esc(j.type)} &middot; ${esc(j.mode)} &middot; ${esc(j.experience)}</p>
                ${matchBlock}
                ${notesHtml}
                <div class="jp-card-actions">
                    <button type="button" class="btn btn-ghost btn-sm" data-action="detail" data-id="${esc(j.id)}">
                        <i class="fa-solid fa-eye" aria-hidden="true"></i> Details
                    </button>
                    <button type="button" class="btn ${isSaved ? "btn-cyan" : "btn-ghost"} btn-sm"
                        data-action="save" data-id="${esc(j.id)}">
                        <i class="fa-${isSaved ? "solid" : "regular"} fa-bookmark" aria-hidden="true"></i>
                        ${isSaved ? "Saved" : "Save"}
                    </button>
                    <button type="button" class="btn ${isApplied ? "btn-success" : "btn-ghost"} btn-sm"
                        data-action="apply-status" data-id="${esc(j.id)}">
                        <i class="fa-solid fa-check" aria-hidden="true"></i>
                        ${isApplied ? "Applied" : "Mark Applied"}
                    </button>
                    ${extLink(j.url, '<i class="fa-solid fa-arrow-up-right-from-square" aria-hidden="true"></i> Apply')}
                    ${options.showRemove ? `<button type="button" class="btn btn-danger btn-sm" data-action="remove" data-id="${esc(j.id)}"><i class="fa-solid fa-trash" aria-hidden="true"></i> Remove</button>` : ""}
                </div>
            </article>
        `;
    }

    function populateFilterOptions() {
        for (const key of ["company", "location"]) {
            const sel = $(`[data-k="${key}"]`);
            if (!sel) continue;
            const prev = sel.value;
            const label = sel.options[0] ? sel.options[0].textContent : `All ${key}`;
            sel.replaceChildren(new Option(label, ""));
            const values = [...new Set(state.jobs.map((j) => j[key]).filter(Boolean))].sort();
            values.forEach((v) => sel.add(new Option(v, v)));
            if (prev && values.includes(prev)) sel.value = prev;
        }
    }

    function drawJobs() {
        const q = ($("#q")?.value || "").trim().toLowerCase();
        const selects = $$("[data-k]");
        const filtered = state.jobs.filter((j) => {
            const hay = `${j.title} ${j.company} ${(j.skills || []).join(" ")}`.toLowerCase();
            if (q && !hay.includes(q)) return false;
            return selects.every((s) => !s.value || j[s.dataset.k] === s.value);
        });
        $("#count").textContent = `${filtered.length} ${state.live ? "live listings" : "sample listings"} shown`;
        $("#jobs").innerHTML = filtered.length
            ? filtered.map((j) => jobCardHtml(j)).join("")
            : '<div class="glass jp-empty">No jobs match your current filters. Clear filters to view all listings.</div>';
    }

    function drawCompanies() {
        $("#companies").innerHTML = state.companies.map((c) => {
            const matched = state.live ? state.jobs.filter((j) => j.company === c.name) : [];
            const freshers = matched.filter((j) => j.experience === "Fresher").length;
            const interns = matched.filter((j) => j.type === "Internship").length;
            const summary = matched.length
                ? `${matched.length} openings &middot; ${freshers} fresher &middot; ${interns} internship`
                : "No verified openings currently loaded.";
            return `
                <article class="glass jp-card">
                    <div class="jp-card-top">
                        <div class="jp-company-logo" aria-hidden="true">${esc(c.name.slice(0, 2).toUpperCase())}</div>
                        <div>
                            <h3>${esc(c.name)}</h3>
                            <p class="jp-meta">${esc(c.description)}</p>
                        </div>
                    </div>
                    <p class="jp-meta">${summary}</p>
                    <div class="jp-card-actions">
                        ${matched.length ? `<button type="button" class="btn btn-cyan btn-sm" data-action="firm" data-firm="${esc(c.name)}">See Openings</button>` : ""}
                        ${extLink(c.careers, 'Careers Site <i class="fa-solid fa-arrow-up-right-from-square" aria-hidden="true"></i>', "btn btn-ghost btn-sm")}
                    </div>
                </article>
            `;
        }).join("");
    }

    function drawSaved() {
        const filterStatus = $("#savedStatusFilter")?.value || "";
        const items = [...state.savedMap.values()].filter((j) => !filterStatus || j.status === filterStatus);
        const container = $("#savedJobs");
        if (!items.length) {
            container.innerHTML = `<div class="glass jp-empty">${filterStatus ? "No jobs match this status filter." : "No saved jobs yet. Save any role from Match & Explore to track it here."}</div>`;
            return;
        }
        container.innerHTML = items.map((j) => jobCardHtml(j, { showNotes: true, showRemove: true })).join("");
    }

    function drawHistory() {
        const box = $("#matchHistory");
        if (!state.history.length) {
            box.innerHTML = '<div class="glass jp-empty">No skill-match searches recorded yet. Run "Show My Matches" to build your history.</div>';
            return;
        }
        box.innerHTML = state.history.map((h) => {
            const when = h.created_at ? new Date(h.created_at * 1000).toLocaleString() : "";
            const skillsText = (h.skills || []).join(", ");
            const topText = h.top_match_title
                ? `Top match: ${esc(h.top_match_title)}`
                : "No matching roles";
            return `
                <article class="glass jp-history-item">
                    <div class="jp-history-info">
                        <h3>${esc(h.role || "General Role Search")}${h.location ? ` &middot; ${esc(h.location)}` : ""}</h3>
                        <p class="jp-meta">Skills: ${esc(skillsText)}</p>
                        <p class="jp-meta">${topText} &middot; ${esc(h.matches_count)} matches &middot; ${esc(when)}${h.sample ? " (sample feed)" : ""}</p>
                    </div>
                    <div class="jp-history-meta">
                        ${h.top_match_score !== null && h.top_match_score !== undefined ? `<span class="jp-score-pill">${esc(h.top_match_score)}% best</span>` : ""}
                        <button type="button" class="btn btn-cyan btn-sm" data-action="rerun-history" data-hid="${esc(h.id)}">
                            <i class="fa-solid fa-rotate-right" aria-hidden="true"></i> Re-run
                        </button>
                    </div>
                </article>
            `;
        }).join("");
    }

    function openDetailModal(jobId) {
        const j = state.shown.get(jobId) || state.savedMap.get(jobId);
        if (!j) return;
        const savedRec = state.savedMap.get(j.id);
        const notesVal = savedRec ? savedRec.notes || "" : "";
        const isApplied = savedRec && savedRec.status === "applied";

        const dialog = $("#detail");
        dialog.innerHTML = `
            <div class="jp-dialog-head">
                <div>
                    <h2 id="detailTitle">${esc(j.title)}</h2>
                    <p class="jp-meta">${esc(j.company)} &middot; ${esc(j.location)}</p>
                </div>
                <button type="button" class="jp-dialog-close" data-action="close-modal" aria-label="Close details">
                    <i class="fa-solid fa-xmark" aria-hidden="true"></i>
                </button>
            </div>
            ${j.sample ? '<p class="jp-tag jp-tag-sample">Sample listing, not a real vacancy</p>' : ""}
            <div class="jp-detail-grid">
                <div><strong>Salary:</strong> ${esc(j.salary || "Not published")}</div>
                <div><strong>Experience:</strong> ${esc(j.experience || "Not stated")}</div>
                <div><strong>Type:</strong> ${esc(j.type || "Not stated")}</div>
                <div><strong>Work mode:</strong> ${esc(j.mode || "Not stated")}</div>
                <div><strong>Deadline:</strong> ${esc(j.deadline || "Not published")}</div>
                <div><strong>Skills:</strong> ${esc((j.skills || []).join(", ") || "Not listed")}</div>
            </div>
            <div class="jp-detail-desc">${esc(j.description || "No description provided.")}</div>
            <label class="jp-notes-label">
                Personal notes (saved to your account)
                <textarea id="detailNotes" rows="3" maxlength="1000" placeholder="Add prep topics, referral name, or follow-up reminder...">${esc(notesVal)}</textarea>
            </label>
            <div class="jp-dialog-actions">
                <button type="button" class="btn btn-cyan btn-sm" data-action="modal-save" data-id="${esc(j.id)}" data-status="saved">
                    <i class="fa-solid fa-bookmark" aria-hidden="true"></i> Save with Note
                </button>
                <button type="button" class="btn btn-success btn-sm" data-action="modal-save" data-id="${esc(j.id)}" data-status="applied">
                    <i class="fa-solid fa-check-double" aria-hidden="true"></i> ${isApplied ? "Update Applied Note" : "Mark as Applied"}
                </button>
                ${extLink(j.url, '<i class="fa-solid fa-arrow-up-right-from-square" aria-hidden="true"></i> Apply on Site')}
                <button type="button" class="btn btn-ghost btn-sm" data-action="close-modal">Close</button>
            </div>
        `;
        dialog.showModal();
    }

    /* ---------- Form Helpers ---------- */
    function readFormProfile() {
        const skills = ($("#skillsInput").value || "")
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean);
        return {
            skills,
            education: ($("#educationInput").value || "").trim(),
            experience: $("#experienceInput").value === "" ? 0 : Number($("#experienceInput").value),
            role: ($("#roleInput").value || "").trim(),
            location: ($("#locationInput").value || "").trim(),
        };
    }

    function fillFormProfile(p) {
        if (!p) return;
        if (Array.isArray(p.skills) && p.skills.length) $("#skillsInput").value = p.skills.join(", ");
        if (typeof p.education === "string" && p.education) $("#educationInput").value = p.education;
        if (p.experience !== undefined && p.experience !== null) $("#experienceInput").value = String(p.experience);
        if (typeof p.role === "string" && p.role) $("#roleInput").value = p.role;
        if (typeof p.location === "string" && p.location) $("#locationInput").value = p.location;
    }

    function applyResumeToForm(autoNotice = true) {
        if (!state.resume || !(state.resume.skills || []).length) {
            showError("No saved resume skills found yet. Analyze your resume first.");
            return false;
        }
        $("#skillsInput").value = state.resume.skills.join(", ");
        if (!$("#educationInput").value && (state.resume.education || []).length) {
            $("#educationInput").value = state.resume.education[0];
        }
        if (!$("#roleInput").value && (state.resume.recommended_roles || []).length) {
            $("#roleInput").value = state.resume.recommended_roles[0];
        }
        if (autoNotice) {
            showNotice(`Loaded ${state.resume.skills.length} skills from ${state.resume.original_filename || "your saved resume"}.`);
        }
        return true;
    }

    /* ---------- Backend Actions ---------- */
    async function loadJobs(refresh = false) {
        updateStatus(refresh ? "Refreshing job listings…" : "Loading job listings…");
        const refreshBtn = $("#refreshJobsBtn");
        if (refreshBtn) refreshBtn.disabled = true;
        try {
            const data = await api(refresh ? "jobs?refresh=1" : "jobs");
            state.jobs = Array.isArray(data.jobs) ? data.jobs : [];
            state.live = Boolean(data.live);
            const suffix = data.cached ? " (cached)" : "";
            updateStatus((data.message || "Listings loaded.") + suffix, state.live ? "live" : "sample");
            populateFilterOptions();
            drawJobs();
            drawCompanies();
            updateStats();
            showError("");
        } catch (err) {
            updateStatus("Could not load job listings.", "sample");
            showError(err.message);
        } finally {
            if (refreshBtn) refreshBtn.disabled = false;
        }
    }

    async function loadUserData() {
        const params = new URLSearchParams(window.location.search);
        const fromResume = params.get("source") === "resume";

        try {
            const [profileData, savedData, histData] = await Promise.all([
                api("profile"),
                api("saved"),
                api("history"),
            ]);

            state.resume = profileData.resume || null;
            if (state.resume && (state.resume.skills || []).length) {
                const syncBox = $("#resumeSyncBox");
                const syncText = $("#resumeSyncText");
                syncText.textContent = `Resume ready: ${state.resume.skills.length} skills` +
                    (state.resume.ats_score !== null && state.resume.ats_score !== undefined
                        ? ` (ATS ${state.resume.ats_score}/100)`
                        : "");
                syncBox.hidden = false;
            }

            if (fromResume && state.resume && (state.resume.skills || []).length) {
                applyResumeToForm(true);
            } else if (profileData.profile) {
                fillFormProfile(profileData.profile);
            } else if (state.resume && (state.resume.skills || []).length) {
                applyResumeToForm(false);
            }

            state.savedMap.clear();
            (savedData.jobs || []).forEach((j) => state.savedMap.set(j.id, j));
            state.history = histData.history || [];

            drawJobs();
            drawSaved();
            drawHistory();
            updateStats();

            if (fromResume && ($("#skillsInput").value || "").trim()) {
                runMatch(false);
            }
        } catch (err) {
            if (err.status === 401) {
                showError("Please log in to access personalized skill matching, saved jobs, and match history.", true);
            } else {
                showError(err.message);
            }
        }
    }

    async function runMatch(savePrefs = false) {
        const box = $("#matches");
        const profile = readFormProfile();
        if (!profile.skills.length) {
            showError("Enter at least one skill before matching.");
            return;
        }
        showError("");
        box.innerHTML = '<div class="glass jp-empty">Calculating skill matches…</div>';
        try {
            const results = await api("recommend", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ ...profile, save_profile: savePrefs }),
            });
            box.innerHTML = results.length
                ? results.map((j) => jobCardHtml(j)).join("")
                : '<div class="glass jp-empty">No matching jobs yet. Try adding more skills or adjusting experience.</div>';
            try {
                const histData = await api("history");
                state.history = histData.history || [];
                drawHistory();
            } catch {
                // Non-fatal; matches already rendered.
            }
        } catch (err) {
            box.innerHTML = "";
            showError(err.message, err.status === 401);
        }
    }

    async function savePreferences() {
        const profile = readFormProfile();
        showError("");
        try {
            await api("profile", {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(profile),
            });
            showNotice("Job Preparation profile saved to your account.");
        } catch (err) {
            showError(err.message, err.status === 401);
        }
    }

    async function upsertSavedJob(job, status, notesOverride) {
        const existing = state.savedMap.get(job.id);
        const notes = notesOverride !== undefined ? notesOverride : (existing ? existing.notes || "" : "");
        showError("");
        try {
            const res = await api("saved", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    id: job.id,
                    title: job.title,
                    company: job.company,
                    location: job.location,
                    type: job.type,
                    mode: job.mode,
                    experience: job.experience,
                    salary: job.salary,
                    url: job.url,
                    skills: job.skills || [],
                    description: job.description || "",
                    sample: Boolean(job.sample),
                    status,
                    notes,
                }),
            });
            state.savedMap.set(res.job.id, res.job);
            drawJobs();
            drawSaved();
            updateStats();
            showNotice(status === "applied" ? `Marked "${job.title}" as applied.` : `Saved "${job.title}" to your list.`);
            return true;
        } catch (err) {
            showError(err.message, err.status === 401);
            return false;
        }
    }

    async function removeSavedJob(jobId) {
        showError("");
        try {
            await api(`saved/${encodeURIComponent(jobId)}`, { method: "DELETE" });
            state.savedMap.delete(jobId);
            drawJobs();
            drawSaved();
            updateStats();
            showNotice("Removed job from your saved list.");
        } catch (err) {
            showError(err.message, err.status === 401);
        }
    }

    /* ---------- Event Wiring ---------- */
    $("#jpNavToggle")?.addEventListener("click", () => {
        const menu = $("#jpNavMenu");
        const toggle = $("#jpNavToggle");
        const open = menu.classList.toggle("open");
        toggle.setAttribute("aria-expanded", String(open));
    });

    $$(".jp-tab").forEach((btn) => {
        btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    $("#jumpMatchBtn")?.addEventListener("click", () => {
        switchTab("explore");
        $("#matchSection").scrollIntoView({ behavior: "smooth" });
        $("#skillsInput")?.focus();
    });

    $("#refreshJobsBtn")?.addEventListener("click", () => loadJobs(true));
    $("#useResumeBtn")?.addEventListener("click", () => applyResumeToForm(true));
    $("#savePrefsBtn")?.addEventListener("click", savePreferences);
    $("#savedStatusFilter")?.addEventListener("change", drawSaved);
    $("#filters")?.addEventListener("input", drawJobs);

    $("#reset")?.addEventListener("click", () => {
        $("#q").value = "";
        $$("[data-k]").forEach((s) => { s.value = ""; });
        drawJobs();
    });

    $("#profile")?.addEventListener("submit", (e) => {
        e.preventDefault();
        runMatch(true);
    });

    $("#detail")?.addEventListener("click", (e) => {
        if (e.target === $("#detail")) $("#detail").close();
    });

    document.addEventListener("click", async (e) => {
        const btn = e.target.closest("button[data-action]");
        if (!btn) return;
        const action = btn.dataset.action;
        const id = btn.dataset.id;

        if (action === "detail") {
            openDetailModal(id);
        } else if (action === "close-modal") {
            $("#detail").close();
        } else if (action === "save") {
            const job = state.shown.get(id) || state.savedMap.get(id);
            if (!job) return;
            const existing = state.savedMap.get(id);
            if (existing && existing.status === "saved") {
                await removeSavedJob(id);
            } else {
                await upsertSavedJob(job, "saved");
            }
        } else if (action === "apply-status") {
            const job = state.shown.get(id) || state.savedMap.get(id);
            if (!job) return;
            const existing = state.savedMap.get(id);
            const nextStatus = existing && existing.status === "applied" ? "saved" : "applied";
            await upsertSavedJob(job, nextStatus);
        } else if (action === "remove") {
            await removeSavedJob(id);
        } else if (action === "modal-save") {
            const job = state.shown.get(id) || state.savedMap.get(id);
            if (!job) return;
            const notes = $("#detailNotes")?.value || "";
            const ok = await upsertSavedJob(job, btn.dataset.status || "saved", notes);
            if (ok) $("#detail").close();
        } else if (action === "firm") {
            switchTab("explore");
            $('[data-k="company"]').value = btn.dataset.firm;
            drawJobs();
            $("#jobsSection").scrollIntoView({ behavior: "smooth" });
        } else if (action === "rerun-history") {
            const rec = state.history.find((h) => h.id === btn.dataset.hid);
            if (!rec) return;
            fillFormProfile(rec);
            switchTab("explore");
            $("#matchSection").scrollIntoView({ behavior: "smooth" });
            runMatch(false);
        }
    });

    /* ---------- Initial Load ---------- */
    (async () => {
        loadAuthHeader();
        try {
            const companies = await api("companies");
            state.companies = Array.isArray(companies) ? companies : [];
            drawCompanies();
        } catch (err) {
            showError(err.message);
        }
        await loadJobs(false);
        await loadUserData();
    })();
})();
