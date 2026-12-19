
document.addEventListener("DOMContentLoaded", function () {

    const email = document.getElementById("email");
    const otp = document.getElementById("otp");

    const newPassword = document.getElementById("newPassword");
    const confirmPassword = document.getElementById("confirmPassword");

    const emailSection = document.getElementById("emailSection");
    const otpSection = document.getElementById("otpSection");
    const passwordSection = document.getElementById("passwordSection");

    const sendOtpBtn = document.getElementById("sendOtpBtn");
    const verifyOtpBtn = document.getElementById("verifyOtpBtn");
    const resetPasswordBtn = document.getElementById("resetPasswordBtn");

    const message = document.getElementById("forgotMessage");

    const DEMO_OTP = "123456";

    let verified = false;

    // STEP 1: Send OTP
    sendOtpBtn.addEventListener("click", function () {

        const emailValue = email.value.trim();

        if (emailValue === "") {
            message.textContent = "Please enter your email address.";
            return;
        }

        const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

        if (!emailPattern.test(emailValue)) {
            message.textContent = "Please enter a valid email address.";
            return;
        }

        emailSection.style.display = "none";
        otpSection.style.display = "block";

        message.textContent =
            "Demo OTP sent! Use 123456 to verify.";

    });


    // STEP 2: Verify OTP
    verifyOtpBtn.addEventListener("click", function () {

        const enteredOTP = otp.value.trim();

        if (enteredOTP === "") {
            message.textContent = "Please enter OTP.";
            return;
        }

        if (enteredOTP === DEMO_OTP) {

            verified = true;

            otpSection.style.display = "none";
            passwordSection.style.display = "block";

            message.textContent = "OTP verified successfully!";

        } else {

            message.textContent = "Invalid OTP. Please try again.";

        }

    });


    // STEP 3: Reset Password
    resetPasswordBtn.addEventListener("click", function () {

        if (!verified) {
            message.textContent = "Please verify OTP first.";
            return;
        }

        const password = newPassword.value;
        const confirm = confirmPassword.value;

        if (password === "" || confirm === "") {
            message.textContent = "Please enter both passwords.";
            return;
        }

        if (password.length < 8) {
            message.textContent =
                "Password must contain at least 8 characters.";
            return;
        }

        if (password !== confirm) {
            message.textContent = "Passwords do not match.";
            return;
        }

        message.textContent =
            "Demo: Password validation successful!";

        passwordSection.style.display = "none";

    });

});
