"""
Seed problems for the SAGE self-evolution loop.

These seed questions bootstrap the Challenger agent. Each has a verifiable
numeric answer so the Solver's output can be automatically checked.
"""

SEED_PROBLEMS = [
    {
        "question": "A store sells notebooks for $4 each and pens for $1.50 each. If Maria buys 3 notebooks and 5 pens, how much does she spend in total?",
        "answer": 19.5,
        "domain": "arithmetic",
    },
    {
        "question": "A train travels at 80 km/h for 2.5 hours, then at 60 km/h for 1.5 hours. What is the total distance traveled in km?",
        "answer": 290,
        "domain": "arithmetic",
    },
    {
        "question": "In how many ways can you choose 3 books from a shelf of 7 different books? (combinations)",
        "answer": 35,
        "domain": "combinatorics",
    },
    {
        "question": "A rectangle has a perimeter of 40 cm. If its length is 3 times its width, what is its area in square cm?",
        "answer": 75,
        "domain": "geometry",
    },
    {
        "question": "If f(x) = 2x^2 - 3x + 1, what is f(4)?",
        "answer": 21,
        "domain": "algebra",
    },
]
