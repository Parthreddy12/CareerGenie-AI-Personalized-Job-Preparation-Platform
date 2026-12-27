/* Centralized URL, Auth & CSRF configuration for the unified CareerGenie AI app.
 *
 * When served from the unified Flask server (http://127.0.0.1:5000), all API
 * calls use same-origin relative URLs (""), avoiding CORS and port mismatches.
 * Automatically attaches `X-CSRF-Token` (from `cg_csrf` cookie or /api/auth/csrf)
 * to state-changing requests targeting `/api/*`.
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

    var frontendBase = "/frontend";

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

    function readCookie(name) {
        var parts = (document.cookie || "").split(";");
        for (var i = 0; i < parts.length; i++) {
            var p = parts[i].trim();
            if (p.indexOf(name + "=") === 0) {
                return decodeURIComponent(p.slice(name.length + 1));
            }
        }
        return "";
    }

    var cachedCsrf = "";
    function getCsrfToken() {
        return readCookie("cg_csrf") || cachedCsrf || "";
    }

    var origFetch = typeof window.fetch === "function" ? window.fetch.bind(window) : null;

    async function ensureCsrfToken() {
        var tok = getCsrfToken();
        if (tok) return tok;
        if (!origFetch) return "";
        try {
            var res = await origFetch(apiUrl("/api/auth/csrf"), {
                credentials: "include",
                cache: "no-store",
            });
            if (res.ok) {
                var data = await res.json().catch(function () { return {}; });
                if (data && data.csrf_token) {
                    cachedCsrf = data.csrf_token;
                    return cachedCsrf;
                }
            }
        } catch (err) {
            console.warn("Could not fetch CSRF token.", err);
        }
        return getCsrfToken();
    }

    function isMutatingMethod(method) {
        var m = String(method || "GET").toUpperCase();
        return m === "POST" || m === "PUT" || m === "PATCH" || m === "DELETE";
    }

    function isApiTarget(url) {
        var s = String(url || "");
        if (s.indexOf("/api/") === 0) return true;
        if (apiBase && s.indexOf(apiBase + "/api/") === 0) return true;
        if (isHttp && s.indexOf(loc.origin + "/api/") === 0) return true;
        return false;
    }

    var CSRF_EXEMPT = {
        "/api/auth/login": true,
        "/api/admin/login": true,
        "/api/auth/register": true,
    };

    function isExempt(url) {
        var s = String(url || "");
        try {
            var u = new URL(s, loc.href);
            return Boolean(CSRF_EXEMPT[u.pathname]);
        } catch (e) {
            return false;
        }
    }

    if (origFetch) {
        window.fetch = async function (input, init) {
            var url = typeof input === "string" ? input : (input && input.url) || "";
            var opts = init ? Object.assign({}, init) : {};
            var method = (opts.method || (input && input.method) || "GET").toUpperCase();

            if (isMutatingMethod(method) && isApiTarget(url) && !isExempt(url)) {
                var headers = new Headers(opts.headers || (input instanceof Request ? input.headers : undefined) || {});
                if (!headers.has("X-CSRF-Token")) {
                    var tok = await ensureCsrfToken();
                    if (tok) headers.set("X-CSRF-Token", tok);
                }
                opts.headers = headers;
                if (!opts.credentials) opts.credentials = "include";
            }
            return origFetch(input, opts);
        };
    }

    async function logout(redirectTo) {
        try {
            var tok = await ensureCsrfToken();
            await fetch(apiUrl("/api/auth/logout"), {
                method: "POST",
                credentials: "include",
                headers: tok ? { "X-CSRF-Token": tok } : {},
            });
        } finally {
            try { localStorage.removeItem("userName"); } catch (e) { }
            window.location.href = redirectTo || (frontendBase + "/Login.html");
        }
    }

    window.CG_CONFIG = {
        apiBase: apiBase,
        frontendBase: frontendBase,
        apiUrl: apiUrl,
        safeNext: safeNext,
        loginUrl: loginUrl,
        getCsrfToken: getCsrfToken,
        ensureCsrfToken: ensureCsrfToken,
        logout: logout,
    };
})();
