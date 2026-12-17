/* CareerGenie AI - Aptitude test logic */
const questions = [
  { q: "What is 15% of 240?", o: ["30", "36", "32", "40"], a: 1 },
  { q: "A train travels at 60 km/h. How long will it take to cover 150 km?", o: ["2 hours", "2.5 hours", "3 hours", "3.5 hours"], a: 1 },
  { q: "What is the average of 10, 20, 30, 40 and 50?", o: ["25", "30", "35", "40"], a: 1 },
  { q: "If 3x + 7 = 25, what is x?", o: ["5", "6", "7", "8"], a: 1 },
  { q: "An item bought for 200 is sold for 250. What is the profit percentage?", o: ["20%", "25%", "30%", "50%"], a: 1 },
  { q: "Find the next number: 2, 6, 12, 20, 30, ?", o: ["38", "40", "42", "44"], a: 2 },
  { q: "Pointing to a man, Ravi says, \"He is my mother's only brother.\" How is the man related to Ravi?", o: ["Father", "Uncle", "Cousin", "Brother"], a: 1 },
  { q: "Which one is the odd one out?", o: ["Apple", "Mango", "Potato", "Banana"], a: 2 },
  { q: "Choose the synonym of \"Rapid\".", o: ["Slow", "Quick", "Weak", "Late"], a: 1 },
  { q: "Choose the grammatically correct sentence.", o: ["She don't like tea.", "She doesn't like tea.", "She not like tea.", "She didn't likes tea."], a: 1 }
];

const TOTAL_SECONDS = 10 * 60;
let current = 0, answers = [], secondsLeft = TOTAL_SECONDS, timerId = null;

const $ = (id) => document.getElementById(id);

function startTest() {
  current = 0;
  answers = new Array(questions.length).fill(null);
  secondsLeft = TOTAL_SECONDS;
  $("homeSection").style.display = "none";
  $("resultSection").style.display = "none";
  $("testSection").style.display = "block";
  clearInterval(timerId);
  timerId = setInterval(tick, 1000);
  tick(true);
  showQuestion();
}

function tick(skip) {
  if (skip !== true) secondsLeft--;
  const m = String(Math.floor(secondsLeft / 60)).padStart(2, "0");
  const s = String(secondsLeft % 60).padStart(2, "0");
  $("timer").textContent = m + ":" + s;
  if (secondsLeft <= 0) finishTest();
}

function showQuestion() {
  const item = questions[current];
  $("questionNumber").textContent = "Question " + (current + 1) + " of " + questions.length;
  $("question").textContent = item.q;
  const box = $("options");
  box.innerHTML = "";
  item.o.forEach((text, i) => {
    const btn = document.createElement("button");
    btn.className = "option" + (answers[current] === i ? " selected" : "");
    btn.textContent = text;
    btn.onclick = () => { answers[current] = i; showQuestion(); };
    box.appendChild(btn);
  });
  $("prevBtn").style.visibility = current === 0 ? "hidden" : "visible";
  $("nextBtn").textContent = current === questions.length - 1 ? "Finish" : "Next";
}

function previousQuestion() { if (current > 0) { current--; showQuestion(); } }

function nextQuestion() {
  if (current < questions.length - 1) { current++; showQuestion(); }
  else finishTest();
}

function finishTest() {
  clearInterval(timerId);
  const score = answers.reduce((sum, a, i) => sum + (a === questions[i].a ? 1 : 0), 0);
  $("testSection").style.display = "none";
  $("resultSection").style.display = "block";
  $("score").textContent = score + " / " + questions.length;
  $("resultMessage").textContent =
    score >= 8 ? "Excellent! You are well prepared." :
    score >= 5 ? "Good effort! Keep practicing to improve." :
                 "Keep practicing - you will get better!";
}

function restartTest() {
  $("resultSection").style.display = "none";
  $("homeSection").style.display = "block";
}
