
document.addEventListener("DOMContentLoaded", function () {

    const signupForm = document.querySelector(".signup .form");

    if (!signupForm) return;

    const nameInput = document.getElementById("name");
    const emailInput = document.getElementById("email");
    const passwordInput = document.getElementById("password");
    const confirmPassword = document.getElementById("confirmPassword");
    const signupBtn = signupForm.querySelector("button");

    signupBtn.addEventListener("click", function () {

        const name = nameInput.value.trim();
        const email = emailInput.value.trim();
        const password = passwordInput.value.trim();
        const confirm = confirmPassword.value.trim();

        if (!name || !email || !password || !confirm) {
            alert("Please fill all fields.");
            return;
        }

        const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

        if (!emailPattern.test(email)) {
            alert("Please enter a valid email address.");
            return;
        }

        if (password.length < 6) {
            alert("Password must contain at least 6 characters.");
            return;
        }

        if (password !== confirm) {
            alert("Passwords do not match.");
            return;
        }

        alert("Signup form validation successful!");

    });

});
