/*
 * resume.js
 * Shows the analysis returned by Flask on the existing Resume Analysis page.
 * It re-uses your existing classes (.score-circle, .score, .progress, .insight,
 * .good / .warning / .bad, .insights-card ...). Nothing in your upload code is replaced:
 * Resume.html calls CareerGenieResume.render(result) after a successful upload.
 *
 * All text coming from the resume is inserted with textContent (never innerHTML),
 * so a resume can never inject HTML or scripts into the page.
 */
(function () {
    "use strict";

    var animationFrame = null;

    // ---------- tiny helper to build elements safely ----------
    function el(tag, className, text) {
        var node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined && text !== null) node.textContent = text;
        return node;
    }

    function byId(id) {
        return document.getElementById(id);
    }

    // ---------- circular ATS meter ----------
    function paintCircle(percent, color) {
        var circle = document.querySelector(".score-circle");
        if (!circle) return;
        circle.style.background =
            "conic-gradient(" + color + " " + percent + "%, #193c70 0)";
        circle.style.boxShadow = "0 0 " + (8 + percent / 6) + "px " + color + "55";
    }

    function animateScore(target, color) {
        var scoreText = document.querySelector(".score");
        var reduce = window.matchMedia &&
            window.matchMedia("(prefers-reduced-motion: reduce)").matches;

        if (animationFrame) cancelAnimationFrame(animationFrame);

        if (reduce) {
            scoreText.textContent = target;
            paintCircle(target, color);
            return;
        }

        var duration = 1400;
        var start = null;

        function step(timestamp) {
            if (start === null) start = timestamp;
            var progress = Math.min((timestamp - start) / duration, 1);
            var eased = 1 - Math.pow(1 - progress, 3);       // ease-out
            var value = Math.round(target * eased);
            scoreText.textContent = value;
            paintCircle(target * eased, color);
            if (progress < 1) {
                animationFrame = requestAnimationFrame(step);
            }
        }
        animationFrame = requestAnimationFrame(step);
    }

    function resetCircle() {
        if (animationFrame) cancelAnimationFrame(animationFrame);
        var scoreText = document.querySelector(".score");
        if (scoreText) scoreText.textContent = "--";
        paintCircle(0, "#13cfff");
        var circle = document.querySelector(".score-circle");
        if (circle) circle.style.boxShadow = "none";
    }

    // ---------- the five existing progress bars ----------
    function updateBars(breakdown, color) {
        var items = document.querySelectorAll(".score-item");
        items.forEach(function (item) {
            var label = item.querySelector("span").textContent.trim();
            if (!(label in breakdown)) return;
            var value = breakdown[label];
            item.querySelector("b").textContent = value + "%";
            var bar = item.nextElementSibling;            // .progress
            if (bar && bar.firstElementChild) {
                bar.firstElementChild.style.width = value + "%";
                bar.firstElementChild.style.background = color;
            }
        });
    }

    // ---------- strengths / missing (uses the .insights-card box) ----------
    function renderInsights(analysis) {
        var box = byId("insightsList");
        box.textContent = "";

        analysis.strengths.forEach(function (s) {
            box.appendChild(el("div", "insight good", "✔ " + s));
        });
        analysis.missing.forEach(function (m) {
            box.appendChild(el("div", "insight warning", "⚠ " + m));
        });
        byId("insightsCard").style.display = "block";
    }

    // ---------- corrections ----------
    function renderCorrections(list) {
        var box = byId("correctionsList");
        box.textContent = "";

        if (!list.length) {
            box.appendChild(el("div", "insight good",
                "✔ No corrections needed. Your resume covers all the key areas we check."));
            return;
        }

        list.forEach(function (c) {
            var card = el("div", "correction sev-" + c.severity);
            var head = el("div", "correction-head");
            head.appendChild(el("h4", null, c.title));
            head.appendChild(el("span", "sev-badge", c.severity + " priority"));
            card.appendChild(head);

            [["What is wrong", c.problem], ["Why it matters", c.why], ["How to fix it", c.fix]]
                .forEach(function (row) {
                    var p = el("p");
                    p.appendChild(el("b", null, row[0] + ": "));
                    p.appendChild(document.createTextNode(row[1]));
                    card.appendChild(p);
                });
            box.appendChild(card);
        });
    }

    // ---------- job recommendations ----------
    function tags(list, cls) {
        var wrap = el("div", "tag-row");
        list.forEach(function (t) { wrap.appendChild(el("span", "tag " + cls, t)); });
        return wrap;
    }

    function renderJobs(jobs) {
        var box = byId("jobsList");
        box.textContent = "";

        if (!jobs.length) {
            box.appendChild(el("div", "insight warning",
                "⚠ We could not match your resume to a role yet. Add your technical skills " +
                "and projects, then upload it again."));
            return;
        }

        jobs.forEach(function (job) {
            var card = el("div", "job-card");

            var top = el("div", "job-top");
            top.appendChild(el("h4", null, job.title));
            top.appendChild(el("span", "match-pill", job.match + "% match"));
            card.appendChild(top);

            var bar = el("div", "progress");
            var fill = el("div");
            fill.style.width = "0%";
            bar.appendChild(fill);
            card.appendChild(bar);
            // animate the bar after it is in the page
            setTimeout(function () { fill.style.width = job.match + "%"; }, 50);

            card.appendChild(el("p", "job-why", job.why));

            card.appendChild(el("div", "job-label", "Required skills"));
            card.appendChild(tags(job.required_skills, "tag-neutral"));

            if (job.matched_skills.length) {
                card.appendChild(el("div", "job-label", "Skills you have"));
                card.appendChild(tags(job.matched_skills, "tag-good"));
            }
            if (job.missing_skills.length) {
                card.appendChild(el("div", "job-label", "Missing skills"));
                card.appendChild(tags(job.missing_skills, "tag-bad"));
            }
            if (job.skills_to_learn.length) {
                card.appendChild(el("div", "job-label", "Recommended to learn"));
                card.appendChild(tags(job.skills_to_learn, "tag-learn"));
            }
            box.appendChild(card);
        });
    }

    // ---------- public: show everything ----------
    function render(result) {
        var a = result.analysis;

        byId("scoreRating").textContent = a.rating;
        byId("scoreRating").style.color = a.color;
        byId("scoreEval").textContent = a.evaluation;
        byId("scoreNote").textContent = a.disclaimer;

        animateScore(a.score, a.color);
        updateBars(a.breakdown, a.color);
        renderInsights(a);
        renderCorrections(a.corrections);
        renderJobs(result.jobs);

        byId("detailedResults").style.display = "block";
        byId("jobNote").textContent =
            "These are career recommendations based on your resume, not live job vacancies.";
    }

    // ---------- public: loading / reset ----------
    function setLoading(isLoading) {
        var status = byId("uploadStatus");
        if (isLoading) {
            status.textContent = "";
            status.appendChild(el("span", "spinner"));
            status.appendChild(document.createTextNode(" Analysing your resume..."));
            resetCircle();
            byId("scoreRating").textContent = "Analysing...";
            byId("scoreRating").style.color = "#8da6cb";
            byId("scoreEval").textContent = "";
        }
    }

    function clearResults() {
        resetCircle();
        byId("scoreRating").textContent = "";
        byId("scoreEval").textContent = "";
        byId("insightsCard").style.display = "none";
        byId("detailedResults").style.display = "none";
        document.querySelectorAll(".score-item").forEach(function (item) {
            item.querySelector("b").textContent = "0%";
            var bar = item.nextElementSibling;
            if (bar && bar.firstElementChild) bar.firstElementChild.style.width = "0%";
        });
    }

    window.CareerGenieResume = {
        render: render,
        setLoading: setLoading,
        clear: clearResults
    };

    // ---------- "View Detailed Analysis" button (was not defined before) ----------
    if (typeof window.viewAnalysis !== "function") {
        window.viewAnalysis = function () {
            var section = byId("detailedResults");
            if (section && section.style.display !== "none") {
                section.scrollIntoView({ behavior: "smooth", block: "start" });
            } else {
                byId("uploadStatus").textContent = "Upload a resume first to see the detailed analysis.";
            }
        };
    }

    // ---------- Job Preparation dropdown (only defined if your other JS has not) ----------
    if (typeof window.toggleJobPreparation !== "function") {
        window.toggleJobPreparation = function () {
            byId("jobSubmenu").classList.toggle("show");
            byId("jobArrow").classList.toggle("rotate");
        };
    }

    // ---------- drag & drop (the box already says "Drag and drop your file here") ----------
    document.addEventListener("DOMContentLoaded", function () {
        clearResults();

        var box = document.querySelector(".upload-box");
        var input = byId("resumeFile");
        if (!box || !input) return;

        ["dragenter", "dragover"].forEach(function (evt) {
            box.addEventListener(evt, function (e) {
                e.preventDefault();
                box.classList.add("drag-over");
            });
        });
        ["dragleave", "drop"].forEach(function (evt) {
            box.addEventListener(evt, function (e) {
                e.preventDefault();
                box.classList.remove("drag-over");
            });
        });
        box.addEventListener("drop", function (e) {
            if (e.dataTransfer && e.dataTransfer.files.length) {
                input.files = e.dataTransfer.files;
                input.dispatchEvent(new Event("change"));   // reuses your existing handler
            }
        });
    });
})();
