/*
 * resume.js
 * Complete CareerGenie AI Resume Analyzer frontend logic.
 * - Client-side file validation (PDF, DOC, DOCX; max 5 MB)
 * - Drag & drop + Browse Files + Remove File
 * - Real upload progress via XMLHttpRequest
 * - Renders ATS score, 6-category breakdown, extracted overview, categorized skills,
 *   up to 5 job roles, improvements (incl. original -> improved), AI recommendations
 * - Downloads PDF report from POST /api/resume/report-pdf
 * - Safe DOM construction with textContent only (zero XSS risk)
 */
(function () {
    "use strict";

    var MAX_BYTES = 5 * 1024 * 1024;
    var ALLOWED_EXT = ["pdf", "doc", "docx"];

    var CFG = window.CG_CONFIG || {
        apiUrl: function (p) { return p; }
    };

    var selectedFile = null;
    var lastResult = null;
    var animFrame = null;

    function byId(id) { return document.getElementById(id); }

    function el(tag, cls, text) {
        var node = document.createElement(tag);
        if (cls) node.className = cls;
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
    }

    function formatSize(bytes) {
        if (bytes < 1024) return bytes + " B";
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
        return (bytes / (1024 * 1024)).toFixed(2) + " MB";
    }

    function fileExt(name) {
        var parts = String(name || "").split(".");
        return parts.length > 1 ? parts.pop().toLowerCase() : "";
    }

    function scoreColor(score) {
        if (score >= 80) return "#36dc91";
        if (score >= 60) return "#2563eb";
        if (score >= 40) return "#ffd23f";
        return "#ff5252";
    }

    function setStatus(message, type) {
        var box = byId("uploadStatus");
        if (!box) return;
        if (!message) {
            box.hidden = true;
            box.textContent = "";
            box.className = "status-banner";
            return;
        }
        box.textContent = message;
        box.className = "status-banner " + (type || "");
        box.hidden = false;
    }

    /* ---------- File selection & validation ---------- */
    function handleFileSelection(file) {
        setStatus("", "");
        if (!file) {
            clearSelectedFile();
            return;
        }
        var ext = fileExt(file.name);
        if (ALLOWED_EXT.indexOf(ext) === -1) {
            clearSelectedFile();
            setStatus("Invalid file type (." + (ext || "unknown") + "). Please upload a PDF, DOC, or DOCX resume.", "error");
            return;
        }
        if (file.size === 0) {
            clearSelectedFile();
            setStatus("The selected file is empty. Please choose a valid resume file.", "error");
            return;
        }
        if (file.size > MAX_BYTES) {
            clearSelectedFile();
            setStatus("File is too large (" + formatSize(file.size) + "). Maximum allowed size is 5 MB.", "error");
            return;
        }

        selectedFile = file;
        byId("fileNameText").textContent = file.name;
        byId("fileMetaText").textContent = formatSize(file.size) + " · " + ext.toUpperCase();
        var iconEl = byId("fileFormatIcon");
        iconEl.textContent = "";
        iconEl.appendChild(el("i", ext === "pdf" ? "fa-solid fa-file-pdf" : "fa-solid fa-file-word"));
        byId("selectedFileCard").hidden = false;
        byId("analyzeBtn").disabled = false;
    }

    function clearSelectedFile() {
        selectedFile = null;
        var input = byId("resumeFile");
        if (input) input.value = "";
        byId("selectedFileCard").hidden = true;
        byId("analyzeBtn").disabled = true;
    }

    /* ---------- Circular ATS meter ---------- */
    function paintCircle(pct, color) {
        var circle = byId("scoreCircle");
        if (!circle) return;
        circle.style.background = "conic-gradient(" + color + " " + pct + "%, #172a4f 0)";
        circle.style.boxShadow = pct > 0 ? "0 0 " + (10 + pct / 5) + "px " + color + "66" : "none";
    }

    function animateScore(target, color) {
        var scoreText = byId("scoreValue");
        if (animFrame) cancelAnimationFrame(animFrame);
        var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        if (reduce) {
            scoreText.textContent = target;
            paintCircle(target, color);
            return;
        }
        var start = null, duration = 1200;
        function step(ts) {
            if (start === null) start = ts;
            var p = Math.min((ts - start) / duration, 1);
            var eased = 1 - Math.pow(1 - p, 3);
            scoreText.textContent = Math.round(target * eased);
            paintCircle(target * eased, color);
            if (p < 1) animFrame = requestAnimationFrame(step);
        }
        animFrame = requestAnimationFrame(step);
    }

    function resetCircle() {
        if (animFrame) cancelAnimationFrame(animFrame);
        byId("scoreValue").textContent = "--";
        paintCircle(0, "#2563eb");
        byId("scoreRating").textContent = "Upload a resume";
        byId("scoreRating").style.color = "#f8fafc";
        byId("scoreEval").textContent = "Your estimated ATS score, tier rating, and explanation will appear here.";
        byId("aiSourcePill").hidden = true;
        byId("viewDetailedBtn").hidden = true;
    }

    /* ---------- Render sections ---------- */
    function renderTags(list, cls) {
        var wrap = el("div", "tag-row");
        list.forEach(function (item) {
            wrap.appendChild(el("span", "tag " + cls, item));
        });
        return wrap;
    }

    function renderBreakdown(breakdown) {
        var grid = byId("breakdownGrid");
        grid.textContent = "";
        Object.keys(breakdown || {}).forEach(function (label) {
            var val = Math.max(0, Math.min(100, Math.round(Number(breakdown[label]) || 0)));
            var item = el("div", "bd-item");
            var top = el("div", "bd-item-top");
            top.appendChild(el("span", "", label));
            top.appendChild(el("strong", "", val + "%"));
            var track = el("div", "progress-track");
            var fill = el("div", "progress-fill");
            fill.style.width = "0%";
            fill.style.background = scoreColor(val);
            track.appendChild(fill);
            item.appendChild(top);
            item.appendChild(track);
            grid.appendChild(item);
            setTimeout(function () { fill.style.width = val + "%"; }, 60);
        });
    }

    function renderOverview(c) {
        var meta = byId("overviewMeta");
        meta.textContent = "";
        [
            ["Candidate Name", c.name],
            ["Email", c.email],
            ["Phone Number", c.phone],
            ["LinkedIn", c.linkedin],
            ["GitHub", c.github],
            ["Word Count", c.word_count ? c.word_count + " words" : ""],
        ].forEach(function (pair) {
            var box = el("div", "meta-box");
            box.appendChild(el("small", "", pair[0]));
            box.appendChild(el("strong", "", pair[1] || "Not found in resume"));
            meta.appendChild(box);
        });

        var lists = byId("overviewLists");
        lists.textContent = "";
        [
            ["Education", c.education],
            ["Skills", c.skills && c.skills.length ? [c.skills.join(", ")] : []],
            ["Work Experience", c.experience],
            ["Projects", c.projects],
            ["Certifications", c.certifications],
        ].forEach(function (pair) {
            var items = pair[1] || [];
            var grp = el("div", "ov-group");
            grp.appendChild(el("h4", "", pair[0]));
            if (!items.length) {
                grp.appendChild(el("p", "muted-small", "Not found in resume."));
            } else {
                var ul = el("ul", "ov-list");
                items.forEach(function (t) { ul.appendChild(el("li", "", t)); });
                grp.appendChild(ul);
            }
            lists.appendChild(grp);
        });
    }

    function renderInsights(analysis) {
        var box = byId("insightsList");
        box.textContent = "";
        (analysis.strengths || []).forEach(function (s) {
            box.appendChild(el("div", "insight good", "✔ " + s));
        });
        (analysis.missing || []).forEach(function (m) {
            box.appendChild(el("div", "insight warning", "⚠ " + m));
        });
        if (!(analysis.strengths || []).length && !(analysis.missing || []).length) {
            box.appendChild(el("p", "muted-small", "No notable issues detected."));
        }
    }

    function renderSkills(skillsA) {
        var grid = byId("skillsGrid");
        grid.textContent = "";
        var groups = [
            ["Technical Skills", "technical_skills", "tag-neutral"],
            ["Programming Languages", "programming_languages", "tag-neutral"],
            ["Frameworks & Libraries", "frameworks_libraries", "tag-learn"],
            ["Database Skills", "database_skills", "tag-good"],
            ["Soft Skills", "soft_skills", "tag-neutral"],
            ["Missing / Recommended Skills", "missing_recommended", "tag-bad"],
        ];
        groups.forEach(function (g) {
            var card = el("div", "skill-group" + (g[1] === "missing_recommended" ? " highlight-missing" : ""));
            card.appendChild(el("h4", "", g[0]));
            var vals = (skillsA && skillsA[g[1]]) || [];
            if (!vals.length) {
                card.appendChild(el("p", "muted-small", g[1] === "missing_recommended" ? "No critical gaps identified." : "None detected in resume."));
            } else {
                card.appendChild(renderTags(vals, g[2]));
            }
            grid.appendChild(card);
        });
    }

    function renderJobs(jobs) {
        var box = byId("jobsList");
        box.textContent = "";
        if (!jobs || !jobs.length) {
            box.appendChild(el("div", "insight warning", "No strong role match found yet. Add relevant technical skills and project details, then analyze again."));
            return;
        }
        jobs.slice(0, 5).forEach(function (job) {
            var card = el("div", "job-card");
            var top = el("div", "job-top");
            top.appendChild(el("h4", "", job.title));
            top.appendChild(el("span", "match-pill", job.match + "% match"));
            card.appendChild(top);

            var track = el("div", "progress-track");
            var fill = el("div", "progress-fill");
            fill.style.width = "0%";
            fill.style.background = "linear-gradient(90deg, #2563eb, #22d3ee)";
            track.appendChild(fill);
            card.appendChild(track);
            setTimeout(function () { fill.style.width = Math.max(0, Math.min(100, job.match)) + "%"; }, 80);

            if (job.why) card.appendChild(el("p", "job-why", job.why));

            if (job.required_skills && job.required_skills.length) {
                card.appendChild(el("div", "job-label", "Skills Required"));
                card.appendChild(renderTags(job.required_skills, "tag-neutral"));
            }
            if (job.matched_skills && job.matched_skills.length) {
                card.appendChild(el("div", "job-label", "Matched Skills"));
                card.appendChild(renderTags(job.matched_skills, "tag-good"));
            }
            if (job.missing_skills && job.missing_skills.length) {
                card.appendChild(el("div", "job-label", "Missing Skills"));
                card.appendChild(renderTags(job.missing_skills, "tag-bad"));
            }
            box.appendChild(card);
        });
    }

    function buildBulletCard(title, iconCls, items, emptyText) {
        var card = el("div", "imp-card");
        var h4 = el("h4");
        h4.appendChild(el("i", iconCls));
        h4.appendChild(document.createTextNode(" " + title));
        card.appendChild(h4);
        if (!items || !items.length) {
            card.appendChild(el("p", "muted-small", emptyText));
        } else {
            var ul = el("ul", "imp-list");
            items.forEach(function (t) { ul.appendChild(el("li", "", t)); });
            card.appendChild(ul);
        }
        return card;
    }

    function buildRewriteCard(title, iconCls, items, emptyText) {
        var card = el("div", "imp-card full-span");
        var h4 = el("h4");
        h4.appendChild(el("i", iconCls));
        h4.appendChild(document.createTextNode(" " + title));
        card.appendChild(h4);
        if (!items || !items.length) {
            card.appendChild(el("p", "muted-small", emptyText));
            return card;
        }
        items.forEach(function (it) {
            var row = el("div", "rewrite-item");
            var pOrig = el("p", "rewrite-orig");
            pOrig.appendChild(el("strong", "", "Original: "));
            pOrig.appendChild(document.createTextNode(it.original || ""));
            var pImpr = el("p", "rewrite-impr");
            pImpr.appendChild(el("strong", "", "Suggested Improved: "));
            pImpr.appendChild(document.createTextNode(it.improved || ""));
            row.appendChild(pOrig);
            row.appendChild(pImpr);
            if (it.reason) row.appendChild(el("p", "rewrite-reason", "Why: " + it.reason));
            card.appendChild(row);
        });
        return card;
    }

    function renderImprovements(imp) {
        var grid = byId("improvementsGrid");
        grid.textContent = "";
        imp = imp || {};

        grid.appendChild(buildBulletCard("Missing Information", "fa-solid fa-circle-exclamation", imp.missing_information, "All key resume sections appear to be present."));
        grid.appendChild(buildBulletCard("Formatting Problems", "fa-solid fa-align-left", imp.formatting_problems, "No major formatting problems detected."));

        var kwCard = el("div", "imp-card");
        var kwH = el("h4");
        kwH.appendChild(el("i", "fa-solid fa-key"));
        kwH.appendChild(document.createTextNode(" Missing Keywords"));
        kwCard.appendChild(kwH);
        if (imp.missing_keywords && imp.missing_keywords.length) {
            kwCard.appendChild(renderTags(imp.missing_keywords, "tag-bad"));
        } else {
            kwCard.appendChild(el("p", "muted-small", "Good keyword coverage detected."));
        }
        grid.appendChild(kwCard);

        grid.appendChild(buildBulletCard("Actionable Improvements", "fa-solid fa-list-check", imp.actionable_improvements, "No critical changes needed."));
        grid.appendChild(buildRewriteCard("Weak Sentences (Original → Improved)", "fa-solid fa-pen-nib", imp.weak_sentences, "No weak sentences flagged (or AI enhancement unavailable)."));
        grid.appendChild(buildRewriteCard("Grammar Suggestions (Original → Improved)", "fa-solid fa-spell-check", imp.grammar_suggestions, "No grammar issues flagged (or AI enhancement unavailable)."));
    }

    function renderRecommendations(recs) {
        var ul = byId("recommendationsList");
        ul.textContent = "";
        if (!recs || !recs.length) {
            ul.appendChild(el("li", "", "Tailor your resume keywords to each specific job posting before applying."));
            return;
        }
        recs.forEach(function (r) { ul.appendChild(el("li", "", r)); });
    }

    function renderAll(result) {
        lastResult = result;
        var a = result.analysis;
        var ai = result.ai || {};

        var color = a.color || scoreColor(a.score);
        animateScore(a.score, color);
        byId("scoreRating").textContent = a.rating;
        byId("scoreRating").style.color = color;
        byId("scoreEval").textContent = a.evaluation;
        byId("scoreNote").textContent = a.disclaimer || "";

        var pill = byId("aiSourcePill");
        pill.hidden = false;
        if (ai.powered) {
            pill.textContent = "Gemini AI";
            pill.className = "source-pill";
        } else {
            pill.textContent = "Rule-Based";
            pill.className = "source-pill rule";
        }

        var warn = byId("aiWarningBanner");
        if (ai.warning) {
            warn.textContent = "Note: " + ai.warning;
            warn.hidden = false;
        } else {
            warn.hidden = true;
        }

        byId("analyzedFileMeta").textContent =
            (result.original_filename || "Resume") +
            (result.file_size ? " · " + formatSize(result.file_size) : "") +
            (result.file_format ? " · " + result.file_format : "") +
            (result.saved_to_profile ? " · Saved to your CareerGenie profile" : "");

        renderBreakdown(a.breakdown);
        renderOverview(result.candidate || {});
        renderInsights(a);
        renderSkills(result.skills_analysis || {});
        renderJobs(result.jobs || []);
        renderImprovements(result.improvements || {});
        renderRecommendations(result.recommendations || []);

        byId("viewDetailedBtn").hidden = false;
        byId("resultsSection").hidden = false;
        byId("resultsSection").scrollIntoView({ behavior: "smooth", block: "start" });
    }

    /* ---------- Reset ---------- */
    function resetAll(clearFile) {
        lastResult = null;
        resetCircle();
        byId("resultsSection").hidden = true;
        byId("aiWarningBanner").hidden = true;
        byId("uploadProgressWrap").hidden = true;
        byId("aiLoadingBox").hidden = true;
        setStatus("", "");
        if (clearFile) clearSelectedFile();
    }

    /* ---------- Upload & Analyze via XMLHttpRequest (real progress) ---------- */
    function analyzeResume() {
        if (!selectedFile) {
            setStatus("Please select a PDF, DOC, or DOCX resume before analyzing.", "error");
            return;
        }

        setStatus("", "");
        var btn = byId("analyzeBtn");
        btn.disabled = true;
        byId("removeFileBtn").disabled = true;
        byId("uploadProgressWrap").hidden = false;
        byId("uploadProgressFill").style.width = "0%";
        byId("uploadProgressPct").textContent = "0%";
        byId("uploadProgressText").textContent = "Uploading resume...";
        byId("aiLoadingBox").hidden = true;
        byId("resultsSection").hidden = true;
        byId("aiWarningBanner").hidden = true;

        var formData = new FormData();
        formData.append("resume", selectedFile);

        var xhr = new XMLHttpRequest();
        xhr.open("POST", CFG.apiUrl("/api/upload-resume"), true);
        xhr.withCredentials = true;
        var csrfTok = (CFG.getCsrfToken && CFG.getCsrfToken()) || "";
        if (csrfTok) {
            xhr.setRequestHeader("X-CSRF-Token", csrfTok);
        }

        xhr.upload.onprogress = function (e) {
            if (!e.lengthComputable) return;
            var pct = Math.min(100, Math.round((e.loaded / e.total) * 100));
            byId("uploadProgressFill").style.width = pct + "%";
            byId("uploadProgressPct").textContent = pct + "%";
            if (pct >= 100) {
                byId("uploadProgressText").textContent = "Upload complete — running AI analysis...";
                byId("aiLoadingBox").hidden = false;
            }
        };

        xhr.upload.onload = function () {
            byId("uploadProgressFill").style.width = "100%";
            byId("uploadProgressPct").textContent = "100%";
            byId("uploadProgressText").textContent = "Upload complete — running AI analysis...";
            byId("aiLoadingBox").hidden = false;
        };

        xhr.onload = function () {
            btn.disabled = false;
            byId("removeFileBtn").disabled = false;
            byId("aiLoadingBox").hidden = true;

            var data = null;
            try { data = JSON.parse(xhr.responseText); } catch (e) { data = null; }

            if (xhr.status >= 200 && xhr.status < 300 && data && data.status === "success") {
                setStatus(data.message || "Resume analyzed successfully!", "ok");
                renderAll(data);
            } else if (xhr.status === 401) {
                resetCircle();
                setStatus("Session expired. Redirecting to login...", "error");
                window.location.href = CFG.loginUrl("/frontend/Resume.html");
            } else {
                resetCircle();
                var errMsg = (data && data.message) || ("Server error (HTTP " + xhr.status + "). Please try again.");
                setStatus("Analysis failed: " + errMsg, "error");
            }
        };

        xhr.onerror = function () {
            btn.disabled = false;
            byId("removeFileBtn").disabled = false;
            byId("aiLoadingBox").hidden = true;
            byId("uploadProgressWrap").hidden = true;
            resetCircle();
            setStatus("Cannot reach the server. Please make sure CareerGenie AI is running (start_careergenie.bat).", "error");
        };

        xhr.send(formData);
    }

    /* ---------- Download PDF report ---------- */
    async function downloadPdf() {
        if (!lastResult) {
            setStatus("Analyze a resume first before downloading the report.", "error");
            return;
        }
        var btn = byId("downloadPdfBtn");
        btn.disabled = true;
        var origHtml = btn.textContent;
        btn.textContent = "Generating PDF...";
        try {
            var res = await fetch(CFG.apiUrl("/api/resume/report-pdf"), {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(lastResult),
            });
            if (!res.ok) {
                var errData = await res.json().catch(function () { return {}; });
                throw new Error(errData.message || "HTTP " + res.status);
            }
            var blob = await res.blob();
            var url = URL.createObjectURL(blob);
            var a = document.createElement("a");
            var base = String(lastResult.original_filename || "resume").replace(/\.[^.]+$/, "");
            a.href = url;
            a.download = "CareerGenie_Analysis_" + base + ".pdf";
            document.body.appendChild(a);
            a.click();
            a.remove();
            setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
        } catch (err) {
            setStatus("Could not download PDF report: " + err.message, "error");
        } finally {
            btn.disabled = false;
            btn.textContent = "";
            btn.appendChild(el("i", "fa-solid fa-file-arrow-down"));
            btn.appendChild(document.createTextNode(" " + (origHtml.trim() || "Download PDF Report")));
        }
    }

    /* ---------- Check AI config badge ---------- */
    function checkAiConfig() {
        fetch(CFG.apiUrl("/api/check-config"), { credentials: "include" })
            .then(function (r) { return r.ok ? r.json() : null; })
            .then(function (d) {
                var badge = byId("aiEngineBadge");
                if (!badge || !d) return;
                badge.textContent = "";
                if (d.gemini_configured) {
                    badge.appendChild(el("i", "fa-solid fa-wand-magic-sparkles"));
                    badge.appendChild(document.createTextNode(" Gemini AI Ready"));
                } else {
                    badge.appendChild(el("i", "fa-solid fa-sliders"));
                    badge.appendChild(document.createTextNode(" Rule-Based Mode"));
                    badge.style.color = "#fde68a";
                    badge.style.borderColor = "rgba(255,210,63,0.4)";
                    badge.style.background = "rgba(255,210,63,0.12)";
                }
            })
            .catch(function () { /* keep default */ });
    }

    /* ---------- Init ---------- */
    document.addEventListener("DOMContentLoaded", function () {
        resetCircle();
        checkAiConfig();
        if (CFG.ensureCsrfToken) CFG.ensureCsrfToken();

        var input = byId("resumeFile");
        var dropZone = byId("dropZone");

        input.addEventListener("change", function () {
            if (this.files && this.files.length) handleFileSelection(this.files[0]);
        });

        ["dragenter", "dragover"].forEach(function (evt) {
            dropZone.addEventListener(evt, function (e) {
                e.preventDefault();
                dropZone.classList.add("drag-over");
            });
        });
        ["dragleave", "drop"].forEach(function (evt) {
            dropZone.addEventListener(evt, function (e) {
                e.preventDefault();
                dropZone.classList.remove("drag-over");
            });
        });
        dropZone.addEventListener("drop", function (e) {
            if (e.dataTransfer && e.dataTransfer.files.length) {
                handleFileSelection(e.dataTransfer.files[0]);
            }
        });

        byId("removeFileBtn").addEventListener("click", function () {
            clearSelectedFile();
            byId("uploadProgressWrap").hidden = true;
            setStatus("", "");
        });

        byId("analyzeBtn").addEventListener("click", analyzeResume);
        byId("downloadPdfBtn").addEventListener("click", downloadPdf);
        byId("analyzeAnotherBtn").addEventListener("click", function () {
            resetAll(true);
            window.scrollTo({ top: 0, behavior: "smooth" });
        });
        byId("resetAnalysisBtn").addEventListener("click", function () {
            resetAll(true);
            window.scrollTo({ top: 0, behavior: "smooth" });
        });
        byId("viewDetailedBtn").addEventListener("click", function () {
            byId("resultsSection").scrollIntoView({ behavior: "smooth", block: "start" });
        });

        // Sidebar dropdown
        var toggle = byId("jobPrepToggle");
        if (toggle) {
            var toggleFn = function () {
                var open = byId("jobSubmenu").classList.toggle("show");
                byId("jobArrow").classList.toggle("rotate", open);
                toggle.setAttribute("aria-expanded", String(open));
            };
            toggle.addEventListener("click", toggleFn);
            toggle.addEventListener("keydown", function (e) {
                if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggleFn(); }
            });
        }

        // Mobile sidebar drawer
        var st = byId("sidebarToggle");
        var sidebar = byId("sidebar");
        if (st && sidebar) {
            st.addEventListener("click", function () {
                var open = sidebar.classList.toggle("open");
                st.setAttribute("aria-expanded", String(open));
            });
        }
    });
})();
