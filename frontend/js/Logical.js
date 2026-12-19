
// ==========================================
// CareerGenie AI - Logical Reasoning Test
// ==========================================

// QUESTIONS

const question2 = [

    {
        category: "Logical Reasoning",
        q: "Find the next number: 3, 6, 12, 24, __",
        options: ["36", "42", "48", "52"],
        answer: 2
    },

    {
        category: "Logical Reasoning",
        q: "Find the missing letter: B, D, G, K, __",
        options: ["M", "N", "O", "P"],
        answer: 3
    },

    {
        category: "Logical Reasoning",
        q: "Doctor is related to Hospital in the same way Teacher is related to:",
        options: ["Office", "School", "Market", "Bank"],
        answer: 1
    },

    {
        category: "Logical Reasoning",
        q: "Choose the odd one out.",
        options: ["Square", "Circle", "Triangle", "Cube"],
        answer: 3
    },

    {
        category: "Logical Reasoning",
        q: "If A = 1, B = 2, C = 3, what is the value of CAT?",
        options: ["21", "22", "24", "25"],
        answer: 2
    },

    {
        category: "Logical Reasoning",
        q: "Rohan walks 5 km North and then 3 km East. In which direction is he from the starting point?",
        options: ["North-West", "South-East", "North-East", "South-West"],
        answer: 2
    },

    {
        category: "Logical Reasoning",
        q: "All roses are flowers. Which statement is definitely true?",
        options: [
            "All flowers are roses",
            "All roses are flowers",
            "No roses are flowers",
            "Some flowers are not plants"
        ],
        answer: 1
    },

    {
        category: "Logical Reasoning",
        q: "Find the next number: 5, 10, 20, 40, __",
        options: ["50", "60", "70", "80"],
        answer: 3
    },

    {
        category: "Logical Reasoning",
        q: "If MONDAY is coded as NPOEBZ, how is FRIDAY coded?",
        options: ["GSJEBZ", "GQJEBZ", "GSIEBZ", "HSJEBZ"],
        answer: 0
    },

    {
        category: "Logical Reasoning",
        q: "A is taller than B. B is taller than C. C is taller than D. Who is the shortest?",
        options: ["A", "B", "C", "D"],
        answer: 3
    }

];


// ==========================================
// VARIABLES
// ==========================================

let currentQuestion = 0;
let userAnswers = Array(question2.length).fill(null);
let time = 600;
let timerInterval;
let testSubmitted = false;


// ==========================================
// START TEST
// ==========================================

function startTest() {

    currentQuestion = 0;
    userAnswers = Array(question2.length).fill(null);
    time = 600;
    testSubmitted = false;

    clearInterval(timerInterval);

    document.getElementById("homeSection").style.display = "none";
    document.getElementById("resultSection").style.display = "none";
    document.getElementById("testSection").style.display = "block";

    showQuestion();
    updateTimer();

    timerInterval = setInterval(function() {

        time--;
        updateTimer();

        if (time <= 0) {
            submitTest();
        }

    }, 1000);

}


// ==========================================
// TIMER
// ==========================================

function updateTimer() {

    let minutes = Math.floor(time / 60);
    let seconds = time % 60;

    document.getElementById("timer").innerText =
        minutes + ":" + String(seconds).padStart(2, "0");

}


// ==========================================
// DISPLAY QUESTION
// ==========================================

function showQuestion() {

    let q = question2[currentQuestion];

    document.getElementById("questionNumber").innerText =
        "Question " + (currentQuestion + 1) +
        " of " + question2.length +
        " | " + q.category;

    document.getElementById("question").innerText = q.q;

    let optionsHTML = "";

    q.options.forEach(function(option, index) {

        let selected =
            userAnswers[currentQuestion] === index ? "selected" : "";

        optionsHTML += `
            <button class="option ${selected}"
            onclick="selectAnswer(${index})">

                ${String.fromCharCode(65 + index)}.
                ${option}

            </button>
        `;

    });

    document.getElementById("options").innerHTML = optionsHTML;

    document.getElementById("prevBtn").disabled =
        currentQuestion === 0;

    document.getElementById("nextBtn").innerText =
        currentQuestion === question2.length - 1
            ? "Submit Test"
            : "Next";

}


// ==========================================
// SELECT ANSWER
// ==========================================

function selectAnswer(index) {

    if (testSubmitted) return;

    userAnswers[currentQuestion] = index;

    showQuestion();

}


// ==========================================
// NEXT QUESTION
// ==========================================

function nextQuestion() {

    if (testSubmitted) return;

    if (currentQuestion < question2.length - 1) {

        currentQuestion++;
        showQuestion();

    } else {

        submitTest();

    }

}


// ==========================================
// PREVIOUS QUESTION
// ==========================================

function previousQuestion() {

    if (currentQuestion > 0 && !testSubmitted) {

        currentQuestion--;
        showQuestion();

    }

}


// ==========================================
// SUBMIT TEST
// ==========================================

function submitTest() {

    if (testSubmitted) return;

    testSubmitted = true;

    clearInterval(timerInterval);

    let score = 0;

    question2.forEach(function(q, index) {

        if (userAnswers[index] === q.answer) {
            score++;
        }

    });

    let percentage = (score / question2.length) * 100;

    document.getElementById("testSection").style.display = "none";
    document.getElementById("resultSection").style.display = "block";

    document.getElementById("score").innerText =
        score + " / " + question2.length;

    document.getElementById("resultMessage").innerText =
        "Your Percentage: " + percentage.toFixed(2) + "%";

    // Return to Aptitude.html after 5 seconds

    setTimeout(function() {

        window.location.href = "../Aptitude.html";

    }, 5000);

}


// ==========================================
// RESTART TEST
// ==========================================

function restartTest() {

    startTest();

}
