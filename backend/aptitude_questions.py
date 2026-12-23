"""Aptitude question bank. Server side only: answers are never sent before submission.

Each row: (question, correct answer, wrong 1, wrong 2, wrong 3, explanation)
Option order is shuffled per attempt by the backend.
"""

CATEGORIES = {
    "quant": "Quantitative Aptitude",
    "logical": "Logical Reasoning",
    "verbal": "Verbal Ability",
    "di": "Data Interpretation",
    "problem": "General Problem Solving",
}
DIFFICULTIES = ("easy", "medium", "hard")

_SALES = "Sales (units): Jan 120, Feb 150, Mar 180, Apr 150. "
_MARKS = "Marks: Asha 72, Bina 85, Chetan 64, Dev 91, Esha 88. "
_BUDGET = "Monthly budget of Rs 40,000: Rent 30%, Food 25%, Travel 15%, Study 10%, Savings the rest. "
_TABLE = "Students (Boys/Girls): CS 60/40, IT 45/55, Mech 80/20. "
_REV = "Revenue and cost (Rs lakh): 2023: 50 and 40; 2024: 66 and 55; 2025: 90 and 72. "

_BANK = {
    ("quant", "easy"): [
        ("What is 15% of 240?", "36", "30", "32", "40", "15/100 x 240 = 36."),
        ("A train travels at 60 km/h. How long will it take to cover 150 km?", "2.5 hours", "2 hours", "3 hours", "3.5 hours", "Time = distance / speed = 150 / 60 = 2.5 hours."),
        ("What is the average of 10, 20, 30, 40 and 50?", "30", "25", "35", "40", "Sum is 150; 150 / 5 = 30."),
        ("If 3x + 7 = 25, what is x?", "6", "5", "7", "8", "3x = 18, so x = 6."),
        ("An item bought for 200 is sold for 250. What is the profit percentage?", "25%", "20%", "30%", "50%", "Profit 50 on cost 200 = 25%."),
    ],
    ("quant", "medium"): [
        ("The ratio of two numbers is 3:5 and their sum is 96. What is the larger number?", "60", "36", "56", "64", "8 parts = 96, so 1 part = 12 and 5 parts = 60."),
        ("A can finish a job in 12 days and B in 24 days. Working together, how many days do they need?", "8", "9", "16", "18", "Combined rate = 1/12 + 1/24 = 1/8, so 8 days."),
        ("Simple interest on Rs 5000 at 8% per year for 3 years is:", "Rs 1200", "Rs 400", "Rs 1000", "Rs 1500", "SI = 5000 x 8 x 3 / 100 = 1200."),
        ("A price rises by 20% and then falls by 20%. What is the net change?", "4% decrease", "No change", "4% increase", "2% decrease", "1.2 x 0.8 = 0.96, a 4% decrease."),
        ("The average of 5 numbers is 18. One number, 30, is removed. What is the new average?", "15", "12", "14", "16", "Sum 90 - 30 = 60; 60 / 4 = 15."),
    ],
    ("quant", "hard"): [
        ("What is the compound interest on Rs 10,000 at 10% per year for 3 years?", "Rs 3310", "Rs 3000", "Rs 3100", "Rs 3641", "10000 x 1.1^3 = 13310; interest = 3310."),
        ("Two trains 120 m and 180 m long move in opposite directions at 40 km/h and 68 km/h. Time to cross each other?", "10 seconds", "12 seconds", "15 seconds", "18 seconds", "Relative speed 108 km/h = 30 m/s; 300 m / 30 = 10 s."),
        ("How many ways can the letters of the word LEVEL be arranged?", "30", "20", "60", "120", "5! / (2! x 2!) = 30."),
        ("Two fair dice are rolled. What is the probability that the sum is 8?", "5/36", "1/6", "1/9", "7/36", "(2,6), (3,5), (4,4), (5,3), (6,2): 5 of 36."),
        ("A mixture of 60 L has milk and water in ratio 2:1. How much water must be added to make it 1:2?", "60 L", "20 L", "40 L", "80 L", "Milk 40 L, water 20 L. For 1:2 water must be 80 L, so add 60 L."),
    ],
    ("logical", "easy"): [
        ("Find the next number: 2, 6, 12, 20, 30, ?", "42", "38", "40", "44", "Differences are 4, 6, 8, 10, 12; 30 + 12 = 42."),
        ("Pointing to a man, Ravi says, \"He is my mother's only brother.\" How is the man related to Ravi?", "Uncle", "Father", "Cousin", "Brother", "A mother's brother is one's uncle."),
        ("Which one is the odd one out?", "Potato", "Apple", "Mango", "Banana", "Potato is a vegetable; the others are fruits."),
        ("Book is to Reading as Fork is to:", "Eating", "Cooking", "Writing", "Kitchen", "A book is used for reading; a fork is used for eating."),
        ("Find the next letter: A, C, E, G, ?", "I", "H", "J", "K", "Each step skips one letter."),
    ],
    ("logical", "medium"): [
        ("If CAT is coded as DBU, how is DOG coded?", "EPH", "CNF", "EPI", "FQI", "Each letter moves one step forward."),
        ("All roses are flowers. Some flowers fade quickly. Which conclusion definitely follows?", "All roses are flowers", "Some roses fade quickly", "All flowers are roses", "No rose fades quickly", "The quickly fading flowers need not include any roses."),
        ("A man walks 3 km north, then 4 km east. How far is he from the start?", "5 km", "7 km", "1 km", "6 km", "Right triangle: sqrt(9 + 16) = 5."),
        ("Find the next number: 3, 9, 27, 81, ?", "243", "162", "216", "324", "Each term is multiplied by 3."),
        ("If today is Wednesday, what day will it be 100 days from today?", "Friday", "Thursday", "Saturday", "Monday", "100 mod 7 = 2; two days after Wednesday is Friday."),
    ],
    ("logical", "hard"): [
        ("Five friends sit in a row. P is left of Q, R is right of Q, S is left of P, and T is right of R. Who is in the middle?", "Q", "P", "R", "S", "The order is S, P, Q, R, T."),
        ("Find the next number: 1, 2, 6, 24, 120, ?", "720", "240", "600", "840", "Factorials: 120 x 6 = 720."),
        ("At 3:30, what is the angle between the hour and minute hands?", "75 degrees", "90 degrees", "60 degrees", "105 degrees", "Hour hand is at 105 degrees, minute hand at 180 degrees."),
        ("A is B's sister. C is B's mother. D is C's father. How is A related to D?", "Granddaughter", "Daughter", "Grandmother", "Niece", "D is the father of A's mother."),
        ("Find the next term: AZ, BY, CX, ?", "DW", "DV", "EW", "DX", "First letter moves forward, second moves backward."),
    ],
    ("verbal", "easy"): [
        ("Choose the synonym of \"Rapid\".", "Quick", "Slow", "Weak", "Late", "Rapid means fast or quick."),
        ("Choose the grammatically correct sentence.", "She doesn't like tea.", "She don't like tea.", "She not like tea.", "She didn't likes tea.", "A third-person singular subject takes \"doesn't\" + base verb."),
        ("Choose the antonym of \"Ancient\".", "Modern", "Old", "Historic", "Aged", "Ancient means very old; its opposite is modern."),
        ("Fill in the blank: He is ___ honest man.", "an", "a", "the", "no article", "\"Honest\" starts with a vowel sound."),
        ("Choose the correctly spelled word.", "Necessary", "Neccessary", "Necesary", "Neccesary", "One c and two s: necessary."),
    ],
    ("verbal", "medium"): [
        ("Fill in the blank: She has been working here ___ 2022.", "since", "for", "from", "by", "\"Since\" marks a starting point in time."),
        ("Choose the meaning of the idiom \"to break the ice\".", "To start a conversation", "To damage something", "To stop working", "To reveal a secret", "It means easing initial awkwardness."),
        ("Choose the synonym of \"Diligent\".", "Hard-working", "Careless", "Clever", "Proud", "Diligent means showing steady effort."),
        ("Change to passive voice: \"The team completed the project.\"", "The project was completed by the team.", "The project is completed by the team.", "The project has completed the team.", "The team was completed by the project.", "Simple past passive: was + past participle."),
        ("Choose the correct sentence.", "Neither of the answers is correct.", "Neither of the answers are being correct.", "Neither of the answer is correct.", "Neither answers is correct.", "\"Neither of\" + plural noun takes a singular verb in formal English."),
    ],
    ("verbal", "hard"): [
        ("Choose the antonym of \"Ephemeral\".", "Permanent", "Brief", "Fragile", "Invisible", "Ephemeral means short-lived."),
        ("Choose the synonym of \"Meticulous\".", "Thorough", "Hasty", "Generous", "Timid", "Meticulous means very careful about detail."),
        ("Fill in the blank: Had I known, I ___ earlier.", "would have come", "will come", "would come", "had come", "Third conditional: would have + past participle."),
        ("One word for \"a person who can use both hands equally well\".", "Ambidextrous", "Ambivalent", "Amphibious", "Versatile", "Ambidextrous refers to using both hands."),
        ("Find the part with an error: \"One of my friends / have gone / to Pune / yesterday.\"", "have gone", "One of my friends", "to Pune", "yesterday", "With \"yesterday\" it should be \"went\"; \"one of\" also takes a singular verb."),
    ],
    ("di", "easy"): [
        (_SALES + "Which month had the highest sales?", "Mar", "Jan", "Feb", "Apr", "March sold 180 units."),
        (_SALES + "What were the total sales?", "600", "550", "580", "620", "120 + 150 + 180 + 150 = 600."),
        (_MARKS + "Who scored the lowest?", "Chetan", "Asha", "Bina", "Esha", "Chetan scored 64."),
        (_MARKS + "What is the average mark?", "80", "78", "82", "84", "Total 400 / 5 = 80."),
        (_BUDGET + "How much is spent on rent?", "Rs 12,000", "Rs 10,000", "Rs 14,000", "Rs 8,000", "30% of 40,000 = 12,000."),
    ],
    ("di", "medium"): [
        (_SALES + "By what percentage did sales rise from Jan to Feb?", "25%", "20%", "30%", "15%", "(150 - 120) / 120 = 25%."),
        (_BUDGET + "How much is saved each month?", "Rs 8,000", "Rs 6,000", "Rs 10,000", "Rs 4,000", "Savings = 100 - 80 = 20% = 8,000."),
        (_TABLE + "What percentage of all students are girls?", "38.3%", "35%", "40%", "61.7%", "Girls 115 of 300 = 38.3%."),
        (_TABLE + "Which branch has the highest share of girls?", "IT", "CS", "Mech", "All are equal", "IT has 55 of 100."),
        (_BUDGET + "In a pie chart, what angle represents Food?", "90 degrees", "25 degrees", "75 degrees", "108 degrees", "25% of 360 = 90 degrees."),
    ],
    ("di", "hard"): [
        (_REV + "In which year was profit as a percentage of cost the highest?", "2023 and 2025 are equal", "2023", "2024", "2025", "2023: 10/40 = 25%; 2024: 11/55 = 20%; 2025: 18/72 = 25%."),
        (_REV + "What was the percentage growth in revenue from 2024 to 2025?", "36.4%", "24%", "26.7%", "32%", "(90 - 66) / 66 = 36.4%."),
        (_REV + "What is the average yearly profit (Rs lakh)?", "13", "11", "12", "18", "Profits 10, 11, 18: total 39 / 3 = 13."),
        (_TABLE + "If CS girls increase by 50% and nothing else changes, what is the new overall share of girls?", "42.2%", "45%", "38.3%", "43.8%", "Girls 135 of 320 = 42.2%."),
        (_SALES + "May sales are needed to make the 5-month average 160. What must May be?", "200", "160", "180", "210", "160 x 5 = 800; 800 - 600 = 200."),
    ],
    ("problem", "easy"): [
        ("A shop sells pens at 3 for Rs 20. What do 12 pens cost?", "Rs 80", "Rs 60", "Rs 72", "Rs 90", "12 pens = 4 groups x Rs 20."),
        ("A meeting starts at 10:45 and lasts 90 minutes. When does it end?", "12:15", "11:45", "12:05", "12:30", "10:45 + 1 h 30 min = 12:15."),
        ("You have Rs 500 and buy items costing Rs 135 and Rs 240. What is left?", "Rs 125", "Rs 115", "Rs 135", "Rs 150", "500 - 375 = 125."),
        ("How many handshakes occur if 4 people each shake hands once with every other person?", "6", "4", "8", "12", "4 x 3 / 2 = 6."),
        ("A tap fills a 200 L tank at 10 L per minute. How long to fill it?", "20 minutes", "10 minutes", "15 minutes", "25 minutes", "200 / 10 = 20."),
    ],
    ("problem", "medium"): [
        ("A farm has hens and goats: 20 heads and 56 legs. How many goats?", "8", "6", "10", "12", "2 x 20 = 40 legs; extra 16 / 2 = 8 goats."),
        ("A snail climbs 3 m by day and slips 2 m by night. On which day does it first reach the top of a 10 m pole?", "Day 8", "Day 7", "Day 10", "Day 9", "After 7 nights it is at 7 m; on day 8 it climbs to 10 m."),
        ("In a class of 40, 25 play cricket, 20 play football and 10 play both. How many play neither?", "5", "0", "10", "15", "25 + 20 - 10 = 35 play at least one; 40 - 35 = 5."),
        ("5 machines make 5 parts in 5 minutes. How long for 100 machines to make 100 parts?", "5 minutes", "100 minutes", "20 minutes", "1 minute", "Each machine makes one part in 5 minutes."),
        ("A father is 3 times as old as his son. In 12 years he will be twice as old. Son's age now?", "12", "10", "14", "16", "3s + 12 = 2(s + 12), so s = 12."),
    ],
    ("problem", "hard"): [
        ("Among 9 identical-looking coins one is heavier. Minimum balance weighings that always find it?", "2", "3", "4", "1", "Split into 3 groups of 3, then weigh within the heavy group."),
        ("A knockout tournament has 64 players. How many matches decide the winner?", "63", "32", "64", "127", "Each match eliminates one player; 63 must be eliminated."),
        ("A lily patch doubles daily and covers a lake in 30 days. When was it half covered?", "Day 29", "Day 15", "Day 20", "Day 28", "It doubles from half to full on the last day."),
        ("A clock gains 5 minutes every hour. Set right at 8 am, what does it show at true 8 pm?", "9 pm", "8:30 pm", "8:45 pm", "9:15 pm", "12 hours x 5 minutes = 60 minutes gained."),
        ("Three boxes are all wrongly labelled Apples, Oranges and Mixed. Minimum fruits to draw to fix all labels?", "1", "2", "3", "4", "Draw one from the box labelled Mixed; it reveals the other two too."),
    ],
}

QUESTIONS = {}
for (_cat, _level), _rows in _BANK.items():
    for _i, _row in enumerate(_rows, 1):
        _qid = f"{_cat}-{_level}-{_i}"
        QUESTIONS[_qid] = {
            "id": _qid, "category": _cat, "difficulty": _level, "text": _row[0],
            "options": list(_row[1:5]), "answer": _row[1], "explanation": _row[5],
        }
