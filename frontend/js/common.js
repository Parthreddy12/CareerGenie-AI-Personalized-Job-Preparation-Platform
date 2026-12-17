/*
 * common.js - shared back button + shared footer for every inner page.
 *
 *  - The back button shows only a left arrow (no text). It uses the browser
 *    history when the visitor came from another page of this site, and falls
 *    back to home.html when there is no history to go back to.
 *  - The footer is written once, here, so every page gets the same footer.
 *  - Nothing is added inside the login popup (page opened in an iframe).
 *  - Add data-no-back to <body> on pages that must not show a back button (home).
 */
(function () {
    "use strict";

    var HOME_PAGE = "home.html";

    // Login popup (iframe) and ?embed=1 pages stay clean
    var embedded = window.self !== window.top ||
        new URLSearchParams(window.location.search).get("embed") === "1";
    if (embedded) return;

    function goBack() {
        var cameFromThisSite = false;
        try {
            cameFromThisSite = !!document.referrer &&
                new URL(document.referrer).origin === window.location.origin;
        } catch (e) { /* bad referrer: use the fallback */ }

        if (cameFromThisSite && window.history.length > 1) {
            window.history.back();
        } else {
            window.location.href = HOME_PAGE;
        }
    }

    function addBackButton() {
        var button = document.createElement("button");
        button.type = "button";
        button.className = "cg-back";
        button.setAttribute("aria-label", "Go back");
        button.title = "Go back";
        button.innerHTML =
            '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12H5M11 6l-6 6 6 6"/></svg>';
        button.addEventListener("click", goBack);

        // Sit inside the page header when there is one, otherwise top-left of the page
        var header = document.querySelector("header, nav.navbar, .navbar, .nav");
        if (header) {
            var style = window.getComputedStyle(header);
            if (style.position === "static") header.style.position = "relative";
            if (parseFloat(style.paddingLeft) < 72) header.style.paddingLeft = "72px";
            header.classList.add("cg-has-back");
            header.appendChild(button);
        } else {
            document.body.appendChild(button);
        }
    }

    function addFooter() {
        var footer = document.createElement("footer");
        footer.className = "cg-footer";
        footer.setAttribute("role", "contentinfo");
        footer.innerHTML =
            '<div class="cg-footer__inner">' +
                '<div class="cg-footer__brand">' +
                    '<a href="home.html" class="cg-footer__logo">CareerGenie AI</a>' +
                    '<p>Personalized job preparation platform for students and job seekers.</p>' +
                '</div>' +
                '<nav class="cg-footer__nav" aria-label="Footer">' +
                    '<a href="home.html">Home</a>' +
                    '<a href="About.html">About Us</a>' +
                    '<a href="contact.html">Contact Us</a>' +
                '</nav>' +
            '</div>' +
            '<p class="cg-footer__copy">&copy; ' + new Date().getFullYear() +
            ' CareerGenie AI. All rights reserved.</p>';

        // Pages with a .page wrapper (About, Contact) keep the footer inside it
        (document.querySelector(".page") || document.body).appendChild(footer);
        document.body.classList.add("cg-has-footer");
    }

    function start() {
        if (!document.body.hasAttribute("data-no-back")) addBackButton();
        addFooter();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();
