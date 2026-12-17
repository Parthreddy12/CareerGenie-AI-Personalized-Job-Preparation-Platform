const questions = [
    "Tell me about yourself.",
    "What are your strengths and weaknesses?",
    "Why should we hire you?",
    "Explain your final year project.",
    "Where do you see yourself in five years?"
];

let currentQuestion = 0;

function submitAnswer() {

    let answer = document.getElementById("answer").value.trim();

    if(answer === "") {
        alert("Please enter your answer!");
        return;
    }

    let feedback = document.getElementById("feedback");

    feedback.style.display = "block";

    if(answer.split(/\s+/).length < 5) {
        feedback.innerHTML =
        "<h3>Keep Practicing!</h3>" +
        "<p>Your answer is quite short. Try explaining your points with examples.</p>";
    } else {
        feedback.innerHTML =
        "<h3>Answer Submitted!</h3>" +
        "<p>Good attempt! Your answer has been recorded for practice. " +
        "Try to give clear and structured answers.</p>";
    }

    document.getElementById("nextBtn").style.display = "inline-block";
}

function nextQuestion() {

    currentQuestion++;

    if(currentQuestion >= questions.length) {
        document.getElementById("question").innerText =
        "Congratulations! You have completed the mock interview.";

        document.getElementById("answer").style.display = "none";
        document.getElementById("nextBtn").style.display = "none";
        document.getElementById("feedback").innerHTML =
        "<h3>Interview Completed!</h3><p>Keep practicing to improve your interview skills.</p>";

        document.getElementById("progressText").innerText =
        "5 of 5 Questions Completed";

        document.getElementById("progressBar").style.width = "100%";
        return;
    }

    document.getElementById("question").innerText =
    questions[currentQuestion];

    document.getElementById("progressText").innerText =
    "Question " + (currentQuestion + 1) + " of 5";

    document.getElementById("progressBar").style.width =
    (currentQuestion / questions.length * 100) + "%";

    document.getElementById("answer").value = "";
    document.getElementById("feedback").style.display = "none";
    document.getElementById("nextBtn").style.display = "none";
}