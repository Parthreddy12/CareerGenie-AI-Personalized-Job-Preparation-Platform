
async function doLogin() {
    const userId = document.getElementById("user_id").value.trim();
    const password = document.getElementById("password").value;
    const message = document.getElementById("loginMessage");

    if (!userId || !password) {
        message.textContent = "Please enter username and password.";
        return;
    }

    const BACKEND_URL = `http://${window.location.hostname || "127.0.0.1"}:5000`;
    const FRONTEND_URL = window.location.origin;

    const params = new URLSearchParams(window.location.search);
    const rawNext = params.get("next");

    const next = rawNext && rawNext.startsWith("/") && !rawNext.startsWith("//")
        ? rawNext
        : "Progress-Dashboard.html";

    try {
        const response = await fetch(`${BACKEND_URL}/api/admin/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "include",
            body: JSON.stringify({
                user_id: userId,
                password: password
            })
        });

        const data = await response.json();

        if (response.ok && data.status === "success") {
            message.textContent = "Login successful!";

            if (window.parent !== window && params.get("embed") === "1") {
                window.parent.postMessage({
                    type: "cg-login-success",
                    next: next
                }, FRONTEND_URL);
            } else {
                window.location.href = next;
            }
        } else {
            message.textContent = data.message || "Login failed.";
        }

    } catch (error) {
        message.textContent = "Unable to connect to the server.";
        console.error(error);
    }
}
document.addEventListener("DOMContentLoaded", function () {
    const loginBtn = document.getElementById("loginBtn");

    if (loginBtn) {
        loginBtn.addEventListener("click", doLogin);
    }

    document.addEventListener("keydown", function (e) {
        if (e.key === "Enter") {
            doLogin();
        }
    });
});

