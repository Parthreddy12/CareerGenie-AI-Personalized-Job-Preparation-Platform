const bank = {
    Easy: [
        {
            t: "Even or Odd",
            d: "Write a program to check whether a given number is even or odd.<br><br>Example:<br>Input: 10<br>Output: Even"
        },
        {
            t: "Sum of Two Numbers",
            d: "Write a program that reads two numbers and prints their sum.<br><br>Example:<br>Input: 4 6<br>Output: 10"
        },
        {
            t: "Largest of Three",
            d: "Write a program to find the largest of three numbers.<br><br>Example:<br>Input: 3 9 5<br>Output: 9"
        }
    ],

    Medium: [
        {
            t: "Palindrome String",
            d: "Check whether a given string is a palindrome.<br><br>Example:<br>Input: madam<br>Output: Yes"
        },
        {
            t: "Factorial",
            d: "Print the factorial of a given number.<br><br>Example:<br>Input: 5<br>Output: 120"
        },
        {
            t: "Prime Number",
            d: "Check whether a number is prime.<br><br>Example:<br>Input: 13<br>Output: Prime"
        }
    ],

    Hard: [
        {
            t: "Fibonacci Series",
            d: "Print the first N Fibonacci numbers.<br><br>Example:<br>Input: 6<br>Output: 0 1 1 2 3 5"
        },
        {
            t: "Reverse a Linked List",
            d: "Reverse a singly linked list and print the result.<br><br>Example:<br>Input: 1 2 3<br>Output: 3 2 1"
        },
        {
            t: "Two Sum",
            d: "Given an array and a target, print the indices of two numbers that add up to the target.<br><br>Example:<br>Input: [2,7,11,15], 9<br>Output: 0 1"
        }
    ]
};

let index = 0;

const $ = (id) => document.getElementById(id);

function currentList() {
    return bank[$("level").value] || bank.Easy;
}

function render() {
    const list = currentList();
    const item = list[index];

    if (!item) return;

    $("questionTitle").textContent =
        "Question " + (index + 1) + ": " + item.t;

    $("questionText").innerHTML = item.d;

    $("code").value = "";

    $("output").textContent =
        "Your output will appear here...";
}

function nextQuestion() {
    if (index < currentList().length - 1) {
        index++;
        render();
    }
}

function previousQuestion() {
    if (index > 0) {
        index--;
        render();
    }
}

function runCode() {
    const code = $("code").value.trim();

    $("output").textContent = code
        ? "Code is ready. Actual execution requires a compiler API, which is not connected yet."
        : "Please write your code first.";
}

function submitCode() {
    const code = $("code").value.trim();

    $("output").textContent = code
        ? "Answer saved locally. Backend and AI evaluation are not connected yet."
        : "Please write your code before submitting.";
}

document.addEventListener("DOMContentLoaded", function () {
    $("level").addEventListener("change", function () {
        index = 0;
        render();
    });

    render();
});

// Functions used by existing HTML buttons
window.nextQuestion = nextQuestion;
window.previousQuestion = previousQuestion;
window.runCode = runCode;
window.submitCode = submitCode;
