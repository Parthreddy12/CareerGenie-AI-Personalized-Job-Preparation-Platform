/* CareerGenie AI - homepage behaviour
   Put this file at js/home.js */

(() => {
    "use strict";
    const CFG = window.CG_CONFIG || {
        apiUrl: (p) => p,
        frontendBase: "/frontend",
        safeNext: (t, fb) => t || fb,
        loginUrl: (next) => `/frontend/Login.html?next=${encodeURIComponent(next)}`
    };
    const FRONTEND_ORIGIN = window.location.origin;

    /* ---------- CONFIG ---------- */
    const AUTH_STATUS_URL = CFG.apiUrl("/api/auth/status");
    const DEFAULT_AFTER_LOGIN = "/frontend/Progress-Dashboard.html";

    const $ = (sel, root = document) => root.querySelector(sel);
    const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

    const nav = $("#site-nav");
    const navMenu = $("#nav-menu");
    const navToggle = $("#nav-toggle");
    const servicesBtn = $("#services-btn");
    const servicesPanel = $("#services-panel");
    const modal = $("#login-modal");
    const frame = $("#login-frame");

    let lastFocus = null;


    /* ---------- Real authentication check (Flask session) ---------- */
    async function isAuthenticated() {
        try {
      //      const res = await fetch(`${BACKEND_URL}/api/auth/status`, {
        
      const res = await fetch(AUTH_STATUS_URL, {
        credentials: "include",
                headers: { Accept: "application/json" },
                cache: "no-store"
            });
            if (!res.ok) return false;
            const data = await res.json();
            return data.authenticated === true;
        } catch (err) {
            // If the server cannot confirm a session, treat the visitor as logged out.
            console.warn("Auth status could not be checked.", err);
            return false;
        }
    }


    async function launchInterview() {
        window.location.href = "/frontend/Ai-interview.html";
    }

    /* ---------- Mobile menu ---------- */
    function setMenu(open) {
        navMenu.classList.toggle("open", open);
        navToggle.setAttribute("aria-expanded", String(open));
        navToggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    }

    navToggle.addEventListener("click", () => {
        const open = navToggle.getAttribute("aria-expanded") !== "true";
        if (!open) closeServices();
        setMenu(open);
    });


    /* ---------- Services dropdown ---------- */
    function openServices() {
        servicesPanel.hidden = false;
        // Next frame, so the opening transition runs
        requestAnimationFrame(() => servicesPanel.classList.add("open"));
        servicesBtn.setAttribute("aria-expanded", "true");
    }

    function closeServices() {
        if (!servicesPanel || servicesPanel.hidden) return;
        servicesPanel.classList.remove("open");
        servicesBtn.setAttribute("aria-expanded", "false");
        const done = () => { if (!servicesPanel.classList.contains("open")) servicesPanel.hidden = true; };
        const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        reduce ? done() : setTimeout(done, 320);
    }

    function toggleServices() {
        servicesPanel.classList.contains("open") ? closeServices() : openServices();
    }

    servicesBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        toggleServices();
    });

    $("#explore-services")?.addEventListener("click", (e) => {
        e.stopPropagation();
        window.scrollTo({ top: 0, behavior: "smooth" });
        openServices();
    });

    $("[data-footer-services]")?.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        window.scrollTo({ top: 0, behavior: "smooth" });
        openServices();
    });

    // Close when clicking outside
    document.addEventListener("click", (e) => {
        if (!servicesPanel.hidden && !servicesPanel.contains(e.target) && !servicesBtn.contains(e.target)) {
            closeServices();
        }
    });

    // Normal nav links close menus
    $$('a.nav-link, .logo').forEach((a) => a.addEventListener("click", () => {
        closeServices();
        setMenu(false);
    }));


    /* ---------- Service cards: open directly without authentication ---------- */
    $$("[data-service]").forEach((link) => {
        link.addEventListener("click", async (e) => {
            e.preventDefault();
            const target = link.dataset.service;

            closeServices();
            setMenu(false);

            window.location.href = target;
        });
    });


    $$('a[href$="Ai-interview.html"]').forEach((link) => {
        link.addEventListener("click", () => {
            closeServices();
            setMenu(false);
        });
    });

    /* ---------- Login popup (reuses the existing login page) ---------- */

    function openLogin(next) {
        // No popup markup on this page: go to the login page instead
        if (!modal || !frame) {
            window.location.href = `Login.html?next=${encodeURIComponent(next || DEFAULT_AFTER_LOGIN)}`;
            return;
        }
        lastFocus = document.activeElement;

        const dest = CFG.safeNext(next, DEFAULT_AFTER_LOGIN);

        try {
            sessionStorage.setItem("cg_pending_service", dest);
        } catch (e) { }

        frame.src = `/frontend/Login.html?embed=1&next=${encodeURIComponent(dest)}`;

        modal.hidden = false;
        modal.style.display = "grid";

        requestAnimationFrame(() => {
            modal.classList.add("open");

            const box = $(".modal-box", modal);
            box.style.opacity = "1";
            box.style.visibility = "visible";
            box.style.transform = "none";
        });

        document.body.classList.add("no-scroll");

        $(".modal-close", modal).focus();
    }


    function closeLogin() {
        if (!modal || modal.hidden) return;
        modal.classList.remove("open");
        document.body.classList.remove("no-scroll");
        const done = () => { modal.hidden = true; frame.src = "about:blank"; };
        const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        reduce ? done() : setTimeout(done, 350);
        if (lastFocus) lastFocus.focus();
    }

    // "Get Started" buttons: skip the popup if already signed in
    $$("[data-open-login]").forEach((btn) => btn.addEventListener("click", async () => {
        closeServices();
        setMenu(false);
        // if (await isAuthenticated()) {
        //     window.location.href = DEFAULT_AFTER_LOGIN;
        // } else {
        //     openLogin(DEFAULT_AFTER_LOGIN);
        // }
        if (await isAuthenticated()) {
            window.location.href = DEFAULT_AFTER_LOGIN;
} else {
    openLogin(DEFAULT_AFTER_LOGIN);
}
    }));

    $$("[data-close-login]").forEach((el) => el.addEventListener("click", closeLogin));

    const exitApp = $("#exit-app");
    exitApp?.addEventListener("click", async () => {
        if (!confirm("Stop the CareerGenie AI servers?")) return;
        exitApp.disabled = true;
        exitApp.textContent = "Stopping Application...";
        try {
            const response = await fetch(CFG.apiUrl("/api/application/shutdown"), {
                method: "POST",
                credentials: "include",
                headers: { Accept: "application/json" }
            });
            if (!response.ok) throw new Error("Shutdown request failed.");
            exitApp.textContent = "Application Stopped — Close This Tab";
        } catch (error) {
            exitApp.disabled = false;
            exitApp.textContent = "Exit Application";
            console.error("Application shutdown failed", error);
        }
    });

    document.addEventListener("keydown", (e) => {
        if (e.key !== "Escape") return;
        closeLogin();
        closeServices();
        setMenu(false);
    });

    // Optional: the login page can tell this page that login worked
    window.addEventListener("message", (e) => {
        if (e.origin !== FRONTEND_ORIGIN) return;
        if (!frame || e.source !== frame.contentWindow) return;

        if (e.data && e.data.type === "cg-login-success") {
            const next = CFG.safeNext(e.data.next, DEFAULT_AFTER_LOGIN);
            window.location.href = next;
        }
    });


    /* ---------- Active nav link while scrolling ---------- */
    const spyLinks = $$(".nav-link[data-section]");
    // Home = the hero section, the others use their own ids
    const spyTargets = {
        home: $(".hero"),
        about: $("#about"),
        contact: $("#contact")
    };

    if ("IntersectionObserver" in window) {
        const spy = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (!entry.isIntersecting) return;
                const key = Object.keys(spyTargets).find((k) => spyTargets[k] === entry.target);
                spyLinks.forEach((l) => l.classList.toggle("active", l.dataset.section === key));
            });
        }, { rootMargin: "-45% 0px -50% 0px" });

        Object.values(spyTargets).filter(Boolean).forEach((el) => spy.observe(el));
    }


    /* ---------- Scroll reveal ---------- */
    const revealEls = $$(".reveal");
    if ("IntersectionObserver" in window) {
        const io = new IntersectionObserver((entries, obs) => {
            entries.forEach((en) => {
                if (en.isIntersecting) {
                    en.target.classList.add("in-view");
                    obs.unobserve(en.target);
                }
            });
        }, { threshold: 0.12 });

        revealEls.forEach((el, i) => {
            el.style.transitionDelay = `${(i % 3) * 80}ms`;
            io.observe(el);
        });
    } else {
        revealEls.forEach((el) => el.classList.add("in-view"));
    }


    /* ---------- Glowing particles ---------- */
    const particles = $("#particles");
    if (particles && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        for (let i = 0; i < 24; i++) {
            const p = document.createElement("span");
            p.style.setProperty("--x", `${Math.random() * 100}%`);
            p.style.setProperty("--y", `${20 + Math.random() * 75}%`);
            p.style.setProperty("--s", `${2 + Math.random() * 4}px`);
            p.style.setProperty("--d", `${4 + Math.random() * 5}s`);
            p.style.setProperty("--delay", `${Math.random() * 6}s`);
            particles.appendChild(p);
        }
    }


    /* ---------- Direct URL to a protected page: Flask sends ?login=1&next=/page ---------- */
    const params = new URLSearchParams(window.location.search);
    if (params.get("login") === "1") {
        const next = params.get("next");
        // Only same-site relative paths are accepted
        openLogin(next && next.startsWith("/") && !next.startsWith("//") ? next : null);
    }


    /* ---------- Misc ---------- */
    const year = $("#year");
    if (year) year.textContent = new Date().getFullYear();

    /* ---------- Reflect logged-in user in navbar ---------- */
    (async () => {
        const authBox = $(".nav-auth");
        if (!authBox) return;
        try {
            const res = await fetch(AUTH_STATUS_URL, {
                credentials: "include",
                headers: { Accept: "application/json" },
                cache: "no-store",
            });
            if (!res.ok) return;
            const data = await res.json();
            if (!data.authenticated || !data.user) return;
            authBox.replaceChildren();
            const dash = document.createElement("a");
            dash.href = "Progress-Dashboard.html";
            dash.className = "btn btn-outline nav-cta";
            dash.style.whiteSpace = "nowrap";
            dash.title = `${data.user.full_name} (@${data.user.username})`;
            dash.textContent = `@${data.user.username}`;
            const out = document.createElement("button");
            out.type = "button";
            out.className = "btn btn-primary nav-cta";
            out.style.whiteSpace = "nowrap";
            out.textContent = "Logout";
            out.addEventListener("click", () => {
                if (CFG.logout) CFG.logout("/frontend/home.html");
            });
            authBox.append(dash, out);
        } catch {
            // Keep default Login / Sign Up buttons if server is unreachable.
        }
    })();
})();
