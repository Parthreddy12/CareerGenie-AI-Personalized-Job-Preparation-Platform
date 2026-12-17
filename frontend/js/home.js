/* CareerGenie AI - homepage behaviour
   Put this file at js/home.js */

(() => {
    "use strict";
    // Address of the existing backend (same host name as this page, port 5000)
    const BACKEND_URL = `http://${window.location.hostname || "127.0.0.1"}:5000`;

    const LOGIN_PAGE = "Login.html";                         // the existing login page (shown in the popup)
    const AUTH_STATUS_URL = `${BACKEND_URL}/api/auth/status`; // tells us if the visitor is logged in
    const DEFAULT_AFTER_LOGIN = "Progress-Dashboard.html";   // where "Get Started" lands after login

    const $ = (sel, root = document) => root.querySelector(sel);
    const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

    const nav = $("#site-nav");
    const navMenu = $("#nav-menu");
    const navToggle = $("#nav-toggle");
    const servicesBtn = $("#services-btn");
    const servicesPanel = $("#services-panel");


    /* ---------- Authentication check (is the visitor logged in?) ---------- */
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


    /* ---------- Login popup (JavaScript only, reuses the existing Login.html) ---------- */
    let loginOverlay = null;
    let loginFrame = null;
    let lastFocus = null;

    function pageUrl(target) {
        return new URL(target, window.location.href);
    }

    // Go to one of our own pages (anything else falls back to the default page)
    function goTo(target) {
        let url = pageUrl(target || DEFAULT_AFTER_LOGIN);
        if (url.origin !== window.location.origin) url = pageUrl(DEFAULT_AFTER_LOGIN);
        window.location.href = url.href;
    }

    function buildLoginPopup() {
        if (loginOverlay) return;

        const style = document.createElement("style");
        style.textContent = `
            .cg-login-overlay{position:fixed;inset:0;z-index:100000;display:grid;place-items:center;
                padding:16px;background:rgba(2,6,18,.78);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);
                opacity:0;transition:opacity .25s ease}
            .cg-login-overlay[hidden]{display:none}
            .cg-login-overlay.open{opacity:1}
            .cg-login-box{position:relative;width:min(100%,490px);height:420px;max-height:92vh;border-radius:18px;overflow:hidden;
                border:1px solid rgba(37,99,235,.6);box-shadow:0 24px 70px rgba(0,0,0,.7),0 0 40px rgba(37,99,235,.45);
                background:radial-gradient(circle at 0% 30%,rgba(37,99,235,.55),transparent 55%),
                           radial-gradient(circle at 100% 80%,rgba(37,99,235,.45),transparent 55%),#000;
                transform:translateY(16px) scale(.97);transition:transform .25s ease,height .2s ease}
            .cg-login-overlay.open .cg-login-box{transform:none}
            .cg-login-box iframe{width:100%;height:calc(100% - 34px);margin-top:34px;border:0;background:transparent;display:block;color-scheme:light}
            .cg-login-close{position:absolute;top:6px;right:8px;z-index:2;width:28px;height:28px;border-radius:50%;
                border:1px solid rgba(255,255,255,.25);background:rgba(2,11,32,.85);color:#fff;font-size:18px;line-height:1;
                cursor:pointer;transition:background .2s ease,border-color .2s ease}
            .cg-login-close:hover{background:#2563eb;border-color:#06b6d4}
            body.cg-no-scroll{overflow:hidden}
            @media (prefers-reduced-motion:reduce){.cg-login-overlay,.cg-login-box{transition:none}}
        `;
        document.head.appendChild(style);

        loginOverlay = document.createElement("div");
        loginOverlay.className = "cg-login-overlay";
        loginOverlay.hidden = true;
        loginOverlay.setAttribute("role", "dialog");
        loginOverlay.setAttribute("aria-modal", "true");
        loginOverlay.setAttribute("aria-label", "Login");

        const box = document.createElement("div");
        box.className = "cg-login-box";

        const close = document.createElement("button");
        close.type = "button";
        close.className = "cg-login-close";
        close.setAttribute("aria-label", "Close login");
        close.innerHTML = "&times;";
        close.addEventListener("click", closeLogin);

        loginFrame = document.createElement("iframe");
        loginFrame.title = "CareerGenie AI Login";

        // Make the popup exactly as tall as the login form (same-origin page, so we can measure it)
        const fitToForm = () => {
            try {
                const card = loginFrame.contentDocument.querySelector(".login");
                if (!card) return;
                const wanted = Math.ceil(card.getBoundingClientRect().height) + 40 + 34; // + page padding + close-button strip
                box.style.height = Math.min(wanted, window.innerHeight * 0.92) + "px";
            } catch (err) { /* keep the default height */ }
        };
        loginFrame.addEventListener("load", fitToForm);
        window.addEventListener("resize", fitToForm);

        box.append(close, loginFrame);
        loginOverlay.appendChild(box);
        loginOverlay.addEventListener("click", (e) => {
            if (e.target === loginOverlay) closeLogin();
        });
        document.body.appendChild(loginOverlay);
    }

    function openLogin(next) {
        buildLoginPopup();
        lastFocus = document.activeElement;

        // Login.html only accepts a "next" path that starts with "/"
        const dest = pageUrl(next || DEFAULT_AFTER_LOGIN).pathname;
        loginFrame.src = pageUrl(`${LOGIN_PAGE}?embed=1&next=${encodeURIComponent(dest)}`).href;

        loginOverlay.hidden = false;
        document.body.classList.add("cg-no-scroll");
        requestAnimationFrame(() => loginOverlay.classList.add("open"));
        loginOverlay.querySelector(".cg-login-close").focus();
    }

    function closeLogin() {
        if (!loginOverlay || loginOverlay.hidden) return;
        loginOverlay.classList.remove("open");
        document.body.classList.remove("cg-no-scroll");
        const done = () => { loginOverlay.hidden = true; loginFrame.src = "about:blank"; };
        const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        reduce ? done() : setTimeout(done, 260);
        if (lastFocus && lastFocus.focus) lastFocus.focus();
    }

    /* ---------- Service cards: log in first, then open the chosen page ---------- */
    $$("[data-service]").forEach((link) => {
        link.addEventListener("click", async (e) => {
            e.preventDefault();
            const target = link.dataset.service;

            closeServices();
            setMenu(false);

            if (await isAuthenticated()) {
                goTo(target);
            } else {
                openLogin(target);
            }
        });
    });

    /* ---------- "Get Started" / "Login" buttons ---------- */
    $$("[data-open-login]").forEach((btn) => btn.addEventListener("click", async (e) => {
        e.preventDefault();
        closeServices();
        setMenu(false);

        if (await isAuthenticated()) {
            goTo(DEFAULT_AFTER_LOGIN);
        } else {
            openLogin(DEFAULT_AFTER_LOGIN);
        }
    }));

    document.addEventListener("keydown", (e) => {
        if (e.key !== "Escape") return;
        closeLogin();
        closeServices();
        setMenu(false);
    });

    // Login.html (inside the popup) tells this page when the login worked
    window.addEventListener("message", (e) => {
        if (e.origin !== window.location.origin) return;
        if (!loginFrame || e.source !== loginFrame.contentWindow) return;

        if (e.data && e.data.type === "cg-login-success") {
            goTo(e.data.next || DEFAULT_AFTER_LOGIN);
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
})();

