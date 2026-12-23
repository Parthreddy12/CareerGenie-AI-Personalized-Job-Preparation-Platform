"""The nine practice questions. Programs read standard input and print the answer.
The first test of each problem is the example shown to the user; the rest are hidden."""


def P(pid, level, title, text, fmt, hint, tests):
    return {"id": pid, "level": level, "title": title, "text": text, "input_format": fmt,
            "hint": hint, "tests": tests}


PROBLEMS = [
    P("even-odd", "Easy", "Even or Odd", "Check whether a given number is even or odd. Print Even or Odd.",
      "One integer.", "Look at the remainder after dividing by 2.",
      [("10", "Even"), ("7", "Odd"), ("0", "Even"), ("-3", "Odd")]),
    P("sum-two", "Easy", "Sum of Two Numbers", "Read two numbers and print their sum.",
      "Two integers separated by a space.", "Read both values as numbers, not text.",
      [("4 6", "10"), ("-5 2", "-3"), ("0 0", "0"), ("100000 250000", "350000")]),
    P("largest-three", "Easy", "Largest of Three", "Find the largest of three numbers.",
      "Three integers separated by spaces.", "Keep a variable for the largest value seen so far.",
      [("3 9 5", "9"), ("8 1 2", "8"), ("-4 -9 -2", "-2"), ("7 7 7", "7")]),
    P("palindrome", "Medium", "Palindrome String", "Check whether a word is a palindrome. Print Yes or No.",
      "One word in lowercase, without spaces.", "Compare characters from both ends.",
      [("madam", "Yes"), ("hello", "No"), ("a", "Yes"), ("abca", "No")]),
    P("factorial", "Medium", "Factorial", "Print the factorial of a number.",
      "One integer N (0 to 20).", "20! needs a 64-bit integer (long / long long).",
      [("5", "120"), ("0", "1"), ("1", "1"), ("20", "2432902008176640000")]),
    P("prime", "Medium", "Prime Number", "Check whether a number is prime. Print Prime or Not Prime.",
      "One positive integer.", "Test divisors only up to the square root. 1 is not prime.",
      [("13", "Prime"), ("1", "Not Prime"), ("2", "Prime"), ("49", "Not Prime"), ("999983", "Prime")]),
    P("fibonacci", "Hard", "Fibonacci Series", "Print the first N Fibonacci numbers, starting from 0, separated by spaces.",
      "One integer N (1 to 40).", "Keep only the previous two numbers.",
      [("6", "0 1 1 2 3 5"), ("1", "0"), ("2", "0 1"), ("10", "0 1 1 2 3 5 8 13 21 34")]),
    P("reverse-list", "Hard", "Reverse a Linked List", "Build a singly linked list, reverse it and print the values.",
      "Line 1: N. Line 2: N integers.", "Keep previous, current and next pointers.",
      [("3\n1 2 3", "3 2 1"), ("1\n5", "5"), ("5\n9 8 7 6 5", "5 6 7 8 9"), ("4\n2 2 1 1", "1 1 2 2")]),
    P("two-sum", "Hard", "Two Sum", "Print the indices (from 0, smaller first) of the two numbers that add up to the target. Exactly one pair exists.",
      "Line 1: N and the target. Line 2: N integers.", "Remember each value's index in a hash map.",
      [("4 9\n2 7 11 15", "0 1"), ("3 6\n3 2 4", "1 2"), ("2 6\n3 3", "0 1"), ("5 0\n-4 1 9 4 7", "0 3")]),
]
BY_ID = {p["id"]: p for p in PROBLEMS}
