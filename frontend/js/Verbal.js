
// ==========================================
// CareerGenie AI - Verbal Ability Test
// ==========================================

// QUESTIONS

const question3 = [

    {
        category: "Verbal Ability",
        q: "Choose the synonym of Intelligent.",
        options: ["Foolish", "Clever", "Lazy", "Weak"],
        answer: 1
    },

    {
        category: "Verbal Ability",
        q: "Choose the antonym of Expand.",
        options: ["Increase", "Extend", "Contract", "Develop"],
        answer: 2
    },

    {
        category: "Verbal Ability",
        q: "Fill in the blank: She _____ to the office every day.",
        options: ["go", "going", "goes", "gone"],
        answer: 2
    },

    {
        category: "Verbal Ability",
        q: "Choose the correctly spelled word.",
        options: ["Recieve", "Receive", "Receeve", "Receve"],
        answer: 1
    },

    {
        category: "Verbal Ability",
        q: "Choose the correct passive voice: They completed the project.",
        options: [
            "The project completed them.",
            "The project was completed by them.",
            "The project is completing.",
            "The project has complete."
        ],
        answer: 1
    },

    {
        category: "Verbal Ability",
        q: "Choose the antonym of Ancient.",
        options: ["Old", "Historic", "Modern", "Traditional"],
        answer: 2
    },

    {
        category: "Verbal Ability",
        q: "Fill in the blank: He is interested _____ learning programming.",
        options: ["on", "at", "in", "for"],
        answer: 2
    },

    {
        category: "Verbal Ability",
        q: "Choose the synonym of Abundant.",
        options: ["Rare", "Plentiful", "Limited", "Empty"],
        answer: 1
    },

    {
        category: "Verbal Ability",
        q: "Choose the grammatically correct sentence.",
        options: [
            "He don't like coffee.",
            "He doesn't likes coffee.",
            "He doesn't like coffee.",
            "He not like coffee."
        ],
        answer: 2
    },

    {
        category: "Verbal Ability",
        q: "What is the plural form of Child?",
        options: ["Childs", "Childes", "Children", "Childrens"],
        answer: 2
    }

];


// ==========================================
// VARIABLES
// ==========================================

let currentQuestion = 0;

let userAnswers = Array(question3.length).fill(null);

let time = 600;

let timerInterval;

let testSubmitted = false;


// ==========================================
// START TEST
// ==========================================

function startTest() {

    currentQuestion = 0;

    userAnswers = Array(question3.length).fill(null);

    time = 600;

    testSubmitted = false;

    document.getElementById("homeSection").style.display = "none";

    document.getElementById("resultSection").style.display = "none";

    document.getElementById("testSection").style.display = "block";

    clearInterval(timerInterval);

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

    let q = question3[currentQuestion];

    document.getElementById("questionNumber").innerText =
        "Question " + (currentQuestion + 1) +
        " of " + question3.length +
        " | " + q.category;

    document.getElementById("question").innerText = q.q;

    let optionsHTML = "";

    q.options.forEach(function(option, index) {

        let selected = userAnswers[currentQuestion] === index
            ? "selected"
            : "";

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
        currentQuestion === question3.length - 1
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

    if (currentQuestion < question3.length - 1) {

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

    question3.forEach(function(q, index) {

        if (userAnswers[index] === q.answer) {

            score++;

        }

    });

    let percentage = (score / question3.length) * 100;

    document.getElementById("testSection").style.display = "none";

    document.getElementById("resultSection").style.display = "block";

    document.getElementById("score").innerText =
        score + " / " + question3.length;

    document.getElementById("resultMessage").innerText =
        "Your Percentage: " + percentage.toFixed(2) + "%";

}


// ==========================================
// RESTART TEST
// ==========================================

function restartTest() {

    startTest();

}
