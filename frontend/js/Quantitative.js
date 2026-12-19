
// ==========================================
// CareerGenie AI - Quantitative Aptitude Test
// ==========================================

// Questions

const question1 = [

    {
        category: "Quantitative Aptitude",
        q: "What is 25% of 240?",
        options: ["40", "50", "60", "70"],
        answer: 2
    },

    {
        category: "Quantitative Aptitude",
        q: "A person buys a book for Rs. 500 and sells it for Rs. 600. Find the profit percentage.",
        options: ["10%", "15%", "20%", "25%"],
        answer: 2
    },

    {
        category: "Quantitative Aptitude",
        q: "The average of 12, 18, 24, 30 and 36 is:",
        options: ["20", "22", "24", "26"],
        answer: 2
    },

    {
        category: "Quantitative Aptitude",
        q: "A train travels 120 km in 2 hours. Find its speed.",
        options: ["40 km/hr", "50 km/hr", "60 km/hr", "70 km/hr"],
        answer: 2
    },

    {
        category: "Quantitative Aptitude",
        q: "Find the simple interest on Rs. 2000 at 5% per annum for 2 years.",
        options: ["Rs. 100", "Rs. 150", "Rs. 200", "Rs. 250"],
        answer: 2
    },

    {
        category: "Quantitative Aptitude",
        q: "If 5 pens cost Rs. 100, what is the cost of 8 pens?",
        options: ["Rs. 120", "Rs. 140", "Rs. 160", "Rs. 180"],
        answer: 2
    },

    {
        category: "Quantitative Aptitude",
        q: "A number is increased from 80 to 100. Find the percentage increase.",
        options: ["15%", "20%", "25%", "30%"],
        answer: 2
    },

    {
        category: "Quantitative Aptitude",
        q: "What is the LCM of 12 and 18?",
        options: ["24", "30", "36", "48"],
        answer: 2
    },

    {
        category: "Quantitative Aptitude",
        q: "A man completes a task in 10 days. What part of the task does he complete in one day?",
        options: ["1/5", "1/10", "1/15", "1/20"],
        answer: 1
    },

    {
        category: "Quantitative Aptitude",
        q: "If 3x = 45, find the value of x.",
        options: ["10", "12", "15", "18"],
        answer: 2
    }

];


// ==========================================
// VARIABLES
// ==========================================

let currentQuestion = 0;

let userAnswers = Array(question1.length).fill(null);

let time = 600;

let timerInterval;

let testSubmitted = false;


// ==========================================
// START TEST
// ==========================================

function startTest() {

    currentQuestion = 0;

    userAnswers = Array(question1.length).fill(null);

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

    let q = question1[currentQuestion];

    document.getElementById("questionNumber").innerText =
        "Question " + (currentQuestion + 1) +
        " of " + question1.length +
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
        currentQuestion === question1.length - 1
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

    if (currentQuestion < question1.length - 1) {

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

    question1.forEach(function(q, index) {

        if (userAnswers[index] === q.answer) {

            score++;

        }

    });

    let percentage = (score / question1.length) * 100;

    document.getElementById("testSection").style.display = "none";

    document.getElementById("resultSection").style.display = "block";

    document.getElementById("score").innerText =
        score + " / " + question1.length;

    document.getElementById("resultMessage").innerText =
        "Your Percentage: " + percentage.toFixed(2) + "%";

}


// ==========================================
// RESTART TEST
// ==========================================

function restartTest() {

    startTest();

}



