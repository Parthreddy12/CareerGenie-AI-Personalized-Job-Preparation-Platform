/* Centralized URL & API configuration for the unified CareerGenie AI app.
 *
 * When served from the unified Flask server (http://127.0.0.1:5000), all API
 * calls use same-origin relative URLs (""), avoiding CORS and port mismatches.
 * If an HTML file is opened directly from disk (file://) or a separate static
 * dev port, requests fall back to window.CG_API_BASE or http://127.0.0.1:5000.
 */
(function () {
    "use strict";

    var loc = window.location;
    var isHttp = loc.protocol === "http:" || loc.protocol === "https:";
    var isDevStaticPort = ["5500", "5501", "5502", "8000"].indexOf(loc.port) !== -1;

    var apiBase = "";
    if (typeof window.CG_API_BASE === "string") {
        apiBase = window.CG_API_BASE.replace(/\/+$/, "");
    } else if (!isHttp || isDevStaticPort) {
        apiBase = "http://127.0.0.1:5000";
    }

    var frontendBase = isHttp && loc.pathname.indexOf("/frontend/") === 0
        ? "/frontend"
        : "/frontend";

    function apiUrl(path) {
        var clean = String(path || "");
        if (clean.charAt(0) !== "/") clean = "/" + clean;
        return apiBase + clean;
    }

    function safeNext(target, fallback) {
        var fb = fallback || (frontendBase + "/Progress-Dashboard.html");
        if (!target || typeof target !== "string") return fb;
        if (target.indexOf("//") === 0 || /^[a-z]+:/i.test(target)) return fb;
        if (target.charAt(0) !== "/") {
            return frontendBase + "/" + target.replace(/^\/+/, "");
        }
        return target;
    }

    function loginUrl(nextPath) {
        var dest = safeNext(nextPath, frontendBase + "/Progress-Dashboard.html");
        return frontendBase + "/Login.html?next=" + encodeURIComponent(dest);
    }

    window.CG_CONFIG = {
        apiBase: apiBase,
        frontendBase: frontendBase,
        apiUrl: apiUrl,
        safeNext: safeNext,
        loginUrl: loginUrl
    };
})();
