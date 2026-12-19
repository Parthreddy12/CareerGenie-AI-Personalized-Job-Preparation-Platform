
document.addEventListener("DOMContentLoaded", function () {

    const fileInput = document.getElementById("resumeFile");
    const uploadBtn = document.getElementById("uploadBtn");
    const fileName = document.getElementById("fileName");
    const uploadStatus = document.getElementById("uploadStatus");

    if (!fileInput || !uploadBtn || !uploadStatus) {
        console.error("Resume elements not found in HTML.");
        return;
    }

    // File selection and validation
    fileInput.addEventListener("change", function () {

        const file = this.files[0];

        if (!file) {
            if (fileName) fileName.textContent = "";
            return;
        }

        const allowedExtensions = ["pdf", "doc", "docx"];
        const extension = file.name.split(".").pop().toLowerCase();

        if (!allowedExtensions.includes(extension)) {
            alert("Please upload PDF, DOC or DOCX file.");

            this.value = "";

            if (fileName) fileName.textContent = "";

            uploadStatus.textContent = "Invalid file format.";
            uploadStatus.className = "error";

            return;
        }

        if (fileName) {
            fileName.textContent = file.name;
        }

        uploadStatus.textContent = "File selected successfully.";
        uploadStatus.className = "ok";

    });

    // Upload button validation
    uploadBtn.addEventListener("click", function (event) {

        event.preventDefault();

        const file = fileInput.files[0];

        if (!file) {
            alert("Please choose your resume first!");
            return;
        }

        uploadStatus.textContent =
            "Resume selected successfully. Backend upload is not connected yet.";

        uploadStatus.className = "ok";

    });

});

