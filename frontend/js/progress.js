/* CareerGenie AI - Fully Dynamic Progress Dashboard (Zero Dummy Data)
 * Hydrates directly from authenticated GET /api/dashboard/summary and renders
 * offline-capable HTML5 Canvas charts with XSS-safe DOM updates.
 */
(() => {
    "use strict";

    const CFG = window.CG_CONFIG || {
        apiUrl: (p) => p,
        loginUrl: (next) => `/frontend/Login.html?next=${encodeURIComponent(next)}`,
        logout: () => { window.location.href = "/frontend/Login.html"; },
    };

    const $ = (id) => document.getElementById(id);

    function fmtDate(val) {
        if (!val) return "—";
        const d = new Date(val);
        if (isNaN(d.getTime())) return String(val).slice(0, 16);
        return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
    }

    function fmtDateTime(val) {
        if (!val) return "—";
        const d = new Date(val);
        if (isNaN(d.getTime())) return String(val).slice(0, 16);
        return d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
    }

    function setText(id, val) {
        const el = $(id);
        if (el) el.textContent = String(val);
    }

    function setBar(fillId, pctId, value, labelOverride) {
        const fill = $(fillId);
        const pct = Math.max(0, Math.min(100, Number(value) || 0));
        if (fill) fill.style.width = `${pct}%`;
        if (pctId) setText(pctId, labelOverride !== undefined ? labelOverride : `${pct}%`);
    }

    function makeEl(tag, cls, text) {
        const node = document.createElement(tag);
        if (cls) node.className = cls;
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
    }

    function emptyNote(container, text, linkLabel, linkHref) {
        container.replaceChildren();
        const p = makeEl("p", "empty-note", text + " ");
        if (linkLabel && linkHref) {
            const a = makeEl("a", "", linkLabel);
            a.href = linkHref;
            p.appendChild(a);
        }
        container.appendChild(p);
    }

    /* ---------- Pure HTML5 Canvas Charts (works offline, zero CDN dependency) ---------- */
    function drawLineChart(canvas, labels, values, color = "#22d3ee") {
        if (!canvas || !canvas.getContext) return;
        const ctx = canvas.getContext("2d");
        const w = canvas.width;
        const h = canvas.height;
        ctx.clearRect(0, 0, w, h);

        const padL = 42, padR = 18, padT = 18, padB = 34;
        const pw = w - padL - padR;
        const ph = h - padT - padB;

        // Grid lines (0, 25, 50, 75, 100)
        ctx.strokeStyle = "rgba(148, 163, 184, 0.18)";
        ctx.lineWidth = 1;
        ctx.fillStyle = "#94a3b8";
        ctx.font = "11px Segoe UI, sans-serif";
        ctx.textAlign = "right";
        for (let g = 0; g <= 100; g += 25) {
            const y = padT + ph - (g / 100) * ph;
            ctx.beginPath();
            ctx.moveTo(padL, y);
            ctx.lineTo(w - padR, y);
            ctx.stroke();
            ctx.fillText(`${g}%`, padL - 6, y + 4);
        }

        if (!values.length) return;

        const stepX = values.length > 1 ? pw / (values.length - 1) : 0;
        const pts = values.map((v, i) => ({
            x: values.length > 1 ? padL + i * stepX : padL + pw / 2,
            y: padT + ph - (Math.max(0, Math.min(100, v)) / 100) * ph,
            v,
            label: labels[i] || `#${i + 1}`,
        }));

        // Area fill
        if (pts.length > 1) {
            const grad = ctx.createLinearGradient(0, padT, 0, padT + ph);
            grad.addColorStop(0, "rgba(34, 211, 238, 0.28)");
            grad.addColorStop(1, "rgba(34, 211, 238, 0.0)");
            ctx.beginPath();
            ctx.moveTo(pts[0].x, padT + ph);
            pts.forEach((p) => ctx.lineTo(p.x, p.y));
            ctx.lineTo(pts[pts.length - 1].x, padT + ph);
            ctx.closePath();
            ctx.fillStyle = grad;
            ctx.fill();
        }

        // Line
        ctx.beginPath();
        pts.forEach((p, i) => (i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
        ctx.strokeStyle = color;
        ctx.lineWidth = 2.5;
        ctx.stroke();

        // Points + X labels
        ctx.textAlign = "center";
        pts.forEach((p, i) => {
            ctx.beginPath();
            ctx.arc(p.x, p.y, 4.5, 0, Math.PI * 2);
            ctx.fillStyle = "#020b20";
            ctx.fill();
            ctx.strokeStyle = color;
            ctx.lineWidth = 2;
            ctx.stroke();

            ctx.fillStyle = "#e2e8f0";
            ctx.fillText(`${Math.round(p.v)}%`, p.x, Math.max(12, p.y - 9));

            if (pts.length <= 8 || i === 0 || i === pts.length - 1 || i % Math.ceil(pts.length / 6) === 0) {
                ctx.fillStyle = "#94a3b8";
                ctx.fillText(p.label, p.x, h - 10);
            }
        });
    }

    function drawBarChart(canvas, labels, values, colors) {
        if (!canvas || !canvas.getContext) return;
        const ctx = canvas.getContext("2d");
        const w = canvas.width;
        const h = canvas.height;
        ctx.clearRect(0, 0, w, h);

        const padL = 42, padR = 18, padT = 18, padB = 34;
        const pw = w - padL - padR;
        const ph = h - padT - padB;

        ctx.strokeStyle = "rgba(148, 163, 184, 0.18)";
        ctx.lineWidth = 1;
        ctx.fillStyle = "#94a3b8";
        ctx.font = "11px Segoe UI, sans-serif";
        ctx.textAlign = "right";
        for (let g = 0; g <= 100; g += 25) {
            const y = padT + ph - (g / 100) * ph;
            ctx.beginPath();
            ctx.moveTo(padL, y);
            ctx.lineTo(w - padR, y);
            ctx.stroke();
            ctx.fillText(`${g}`, padL - 6, y + 4);
        }

        const count = values.length;
        if (!count) return;
        const slot = pw / count;
        const barW = Math.min(64, slot * 0.56);

        ctx.textAlign = "center";
        values.forEach((v, i) => {
            const clamped = Math.max(0, Math.min(100, Number(v) || 0));
            const bh = (clamped / 100) * ph;
            const x = padL + i * slot + (slot - barW) / 2;
            const y = padT + ph - bh;
            ctx.fillStyle = colors[i % colors.length];
            ctx.fillRect(x, y, barW, bh);

            ctx.fillStyle = "#e2e8f0";
            ctx.fillText(`${Math.round(clamped)}`, x + barW / 2, Math.max(12, y - 6));

            ctx.fillStyle = "#94a3b8";
            ctx.fillText(labels[i], x + barW / 2, h - 10);
        });
    }

    /* ---------- Renderers ---------- */
    function renderActivity(items) {
        const box = $("recentActivityList");
        if (!box) return;
        if (!items || !items.length) {
            emptyNote(box, "No activity yet. Start with Resume Analysis or Aptitude!", "Analyze Resume →", "Resume.html");
            return;
        }
        const iconMap = {
            resume: "fa-solid fa-file-lines",
            aptitude: "fa-solid fa-brain",
            coding: "fa-solid fa-code",
            interview: "fa-solid fa-microphone",
            job: "fa-solid fa-briefcase",
        };
        box.replaceChildren(...items.map((item) => {
            const row = makeEl("div", "activity-item");
            row.appendChild(makeEl("i", iconMap[item.type] || "fa-solid fa-circle-check"));
            const body = makeEl("div");
            body.appendChild(makeEl("h4", "", item.title));
            body.appendChild(makeEl("p", "", `${item.detail} · ${fmtDateTime(item.timestamp)}`));
            row.appendChild(body);
            return row;
        }));
    }

    function renderResumeHistory(history) {
        const wrap = $("resumeHistoryWrap");
        if (!wrap) return;
        if (!history || !history.length) {
            emptyNote(wrap, "No resume analyses recorded yet.", "Upload your first resume →", "Resume.html");
            return;
        }
        const table = makeEl("table", "data-table");
        table.innerHTML = "<thead><tr><th>File</th><th>ATS Score</th><th>Rating</th><th>Uploaded</th></tr></thead>";
        const tbody = makeEl("tbody");
        history.forEach((r) => {
            const tr = makeEl("tr");
            tr.append(
                makeEl("td", "", r.filename),
                makeEl("td", "", `${r.ats_score}%`),
                makeEl("td", "", r.rating || "—"),
                makeEl("td", "", fmtDateTime(r.uploaded_at)),
            );
            tbody.appendChild(tr);
        });
        table.appendChild(tbody);
        wrap.replaceChildren(table);
    }

    function renderInterviewHistory(history) {
        const wrap = $("interviewHistoryWrap");
        if (!wrap) return;
        if (!history || !history.length) {
            emptyNote(wrap, "No completed interviews yet.", "Start a mock interview →", "Ai-interview.html");
            return;
        }
        const table = makeEl("table", "data-table");
        table.innerHTML = "<thead><tr><th>Role</th><th>Type</th><th>Overall</th><th>Tech / Comm / Conf</th><th>Date</th></tr></thead>";
        const tbody = makeEl("tbody");
        history.forEach((iv) => {
            const tr = makeEl("tr");
            tr.append(
                makeEl("td", "", iv.role || "General"),
                makeEl("td", "", iv.interview_type),
                makeEl("td", "", `${Math.round(iv.overall_score)}/100`),
                makeEl("td", "", `${Math.round(iv.technical_score)} / ${Math.round(iv.communication_score)} / ${Math.round(iv.confidence_score)}`),
                makeEl("td", "", fmtDateTime(iv.interview_date)),
            );
            tbody.appendChild(tr);
        });
        table.appendChild(tbody);
        wrap.replaceChildren(table);
    }

    function renderJobApps(apps) {
        const wrap = $("jobAppsWrap");
        if (!wrap) return;
        if (!apps || !apps.length) {
            emptyNote(wrap, "No saved jobs or applications yet.", "Browse jobs →", "Job-Preparation.html");
            return;
        }
        const table = makeEl("table", "data-table");
        table.innerHTML = "<thead><tr><th>Role</th><th>Company</th><th>Location</th><th>Status</th><th>Updated</th><th>Link</th></tr></thead>";
        const tbody = makeEl("tbody");
        apps.forEach((ja) => {
            const tr = makeEl("tr");
            const statusTd = makeEl("td");
            const badge = makeEl(
                "span",
                "status-badge " + (ja.status === "applied" ? "status-applied" : "status-saved"),
                ja.status
            );
            statusTd.appendChild(badge);

            const linkTd = makeEl("td");
            if (typeof ja.url === "string" && /^https:\/\//.test(ja.url)) {
                const a = makeEl("a", "", "Apply ↗");
                a.href = ja.url;
                a.target = "_blank";
                a.rel = "noopener noreferrer";
                linkTd.appendChild(a);
            } else {
                linkTd.textContent = "—";
            }

            tr.append(
                makeEl("td", "", ja.title),
                makeEl("td", "", ja.company),
                makeEl("td", "", ja.location || "India"),
                statusTd,
                makeEl("td", "", fmtDateTime(ja.updated_at || ja.applied_at)),
                linkTd,
            );
            tbody.appendChild(tr);
        });
        table.appendChild(tbody);
        wrap.replaceChildren(table);
    }

    /* ---------- Hydrate Dashboard ---------- */
    async function loadDashboard() {
        const errBox = $("dashError");
        try {
            const res = await fetch(CFG.apiUrl("/api/dashboard/summary"), {
                credentials: "include",
                cache: "no-store",
            });
            if (res.status === 401) {
                window.location.href = CFG.loginUrl("/frontend/Progress-Dashboard.html");
                return;
            }
            const data = await res.json().catch(() => null);
            if (!res.ok || !data || data.status !== "success") {
                throw new Error((data && data.message) || `Failed to load dashboard (HTTP ${res.status}).`);
            }

            // User Account Info
            const u = data.user || {};
            setText("dashProfileName", u.full_name || u.username || `User #${data.user_id}`);
            setText("userFullName", u.full_name || u.username || "Student");
            setText("userHandle", u.username ? `@${u.username}` : "—");
            setText("userIdBadge", `#${data.user_id}`);
            setText("userJoined", fmtDate(u.created_at));

            // Overall KPI
            const overall = Math.round(Number(data.overall_progress) || 0);
            setText("dashOverallPct", `${overall}%`);
            setBar("dashOverallBar", null, overall);
            const mods = data.active_modules_count || 0;
            setText(
                "dashOverallMeta",
                mods > 0 ? `Averaged across ${mods} active module${mods === 1 ? "" : "s"}.` : "Complete modules to build your score."
            );

            // Resume
            const resume = data.resume || {};
            if (resume.uploaded && resume.ats_score != null) {
                setText("dashAtsScore", `${resume.ats_score}%`);
                setText("dashAtsMeta", `Latest uploaded: ${fmtDateTime(resume.updated_at)}`);
                setText("dashResumeRating", resume.rating || "Analyzed");
                setText("dashResumeFile", resume.original_filename || "Uploaded resume");
                setText("dashResumeSkills", String(resume.skills_count || 0));
                setBar("barResumeFill", "barResumePct", resume.ats_score, `${resume.ats_score}%`);
            } else {
                setText("dashAtsScore", "—");
                setText("dashResumeRating", "—");
                setText("dashResumeSkills", "0");
                setBar("barResumeFill", "barResumePct", 0, "Not uploaded");
            }
            renderResumeHistory(resume.history || []);

            // Aptitude
            const apt = data.aptitude || {};
            setText("dashAptitudeCount", String(apt.attempts || 0));
            if ((apt.attempts || 0) > 0) {
                const avg = Math.round(apt.average || 0);
                const latest = apt.latest ? `${apt.latest.correct_answers}/${apt.latest.total_questions}` : "—";
                setText("dashAptitudeMeta", `Latest: ${latest} · Avg: ${avg}% · Best: ${Math.round(apt.best || 0)}%`);
                setBar("barAptFill", "barAptPct", avg, `${avg}%`);
                const chronological = [...(apt.history || [])].reverse();
                $("aptitudeChart").hidden = false;
                $("aptitudeChartEmpty").hidden = true;
                drawLineChart(
                    $("aptitudeChart"),
                    chronological.map((_, i) => `#${i + 1}`),
                    chronological.map((a) => Number(a.percentage) || 0),
                    "#22d3ee"
                );
            } else {
                setText("dashAptitudeMeta", "No tests attempted yet.");
                setBar("barAptFill", "barAptPct", 0, "0%");
                $("aptitudeChart").hidden = true;
                $("aptitudeChartEmpty").hidden = false;
            }

            // Coding
            const coding = data.coding || {};
            setText("dashCodingCount", String(coding.solved || 0));
            setText("dashCodingMeta", `${coding.attempted || 0} problems attempted`);
            setText("codeAttempted", String(coding.attempted || 0));
            setText("codeSubmissions", `${coding.submissions || 0} total submissions`);
            setText("codeSolved", String(coding.solved || 0));
            const dc = coding.difficulty_counts || {};
            setText("codeDiffMeta", `Accepted — Easy: ${dc.Easy || 0} · Medium: ${dc.Medium || 0} · Hard: ${dc.Hard || 0}`);
            if ((coding.history || []).length > 0) {
                const avgCode = Math.round(
                    coding.history.reduce((acc, c) => acc + (Number(c.percentage) || 0), 0) / coding.history.length
                );
                setBar("barCodingFill", "barCodingPct", avgCode, `${avgCode}%`);
                setText("codeLatestScore", String(coding.latest_score ?? "—"));
                setText("codeLatestPct", `${Math.round(coding.latest_percentage || 0)}% tests passed`);
                const chron = [...coding.history].reverse();
                $("codingChart").hidden = false;
                $("codingChartEmpty").hidden = true;
                drawLineChart(
                    $("codingChart"),
                    chron.map((_, i) => `#${i + 1}`),
                    chron.map((c) => Number(c.percentage) || 0),
                    "#38bdf8"
                );
            } else {
                setBar("barCodingFill", "barCodingPct", 0, "0%");
                setText("codeLatestScore", "—");
                setText("codeLatestPct", "No submissions yet.");
                $("codingChart").hidden = true;
                $("codingChartEmpty").hidden = false;
            }

            // AI Interviews
            const iv = data.interviews || {};
            setText("dashInterviewCount", String(iv.completed || 0));
            if (iv.latest) {
                const avgIv = Math.round(iv.average_score || 0);
                setText("dashInterviewMeta", `Latest: ${Math.round(iv.latest.overall_score)}/100 · Avg: ${avgIv}/100`);
                setBar("barInterviewFill", "barInterviewPct", avgIv, `${avgIv}%`);
                setText("ivOverall", Math.round(iv.latest.overall_score));
                setText("ivTechnical", Math.round(iv.latest.technical_score));
                setText("ivComm", Math.round(iv.latest.communication_score));
                setText("ivConf", Math.round(iv.latest.confidence_score));
                $("interviewChart").hidden = false;
                $("interviewChartEmpty").hidden = true;
                drawBarChart(
                    $("interviewChart"),
                    ["Overall", "Technical", "Comm.", "Confidence"],
                    [
                        iv.latest.overall_score,
                        iv.latest.technical_score,
                        iv.latest.communication_score,
                        iv.latest.confidence_score,
                    ],
                    ["#168cff", "#22d3ee", "#34d399", "#a78bfa"]
                );
            } else {
                setText("dashInterviewMeta", "No interviews completed yet.");
                setBar("barInterviewFill", "barInterviewPct", 0, "0%");
                $("interviewChart").hidden = true;
                $("interviewChartEmpty").hidden = false;
            }
            renderInterviewHistory(iv.history || []);

            // Job Preparation
            const jp = data.job_preparation || {};
            setText("dashJpSaved", String(jp.saved_jobs || 0));
            setText("dashJpApplied", String(jp.applied_jobs || 0));
            setText("dashJpBestMatch", jp.best_match_score != null ? `${jp.best_match_score}%` : "—");
            const runs = jp.match_runs || 0;
            setText(
                "dashJpMatchMeta",
                runs > 0 ? `${runs} skill-match ${runs === 1 ? "search" : "searches"} recorded.` : "Run a skill match to track progress."
            );
            renderJobApps(jp.applications || []);

            // Recent Activity
            renderActivity(data.recent_activity || []);
        } catch (err) {
            if (errBox) {
                errBox.textContent = err.message || "Could not load dashboard data.";
                errBox.hidden = false;
            }
        }
    }

    document.addEventListener("DOMContentLoaded", () => {
        $("dashLogoutBtn")?.addEventListener("click", () => {
            if (CFG.logout) CFG.logout("/frontend/Login.html");
        });
        loadDashboard();
    });
})();
