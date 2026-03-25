"""
Hotel booking database schema and evaluation dataset.

The schema simulates a hotel management system. Questions are designed to trigger
common SQL generation mistakes that an agent can learn to avoid through the
Mistake Notebook pattern.
"""

SCHEMA = """
CREATE TABLE hotels (
    hotel_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    country TEXT NOT NULL,
    stars INTEGER CHECK(stars BETWEEN 1 AND 5),
    price_per_night REAL NOT NULL
);

CREATE TABLE guests (
    guest_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE,
    country TEXT NOT NULL,
    loyalty_tier TEXT CHECK(loyalty_tier IN ('bronze', 'silver', 'gold', 'platinum'))
);

CREATE TABLE bookings (
    booking_id INTEGER PRIMARY KEY,
    guest_id INTEGER REFERENCES guests(guest_id),
    hotel_id INTEGER REFERENCES hotels(hotel_id),
    check_in DATE NOT NULL,
    check_out DATE NOT NULL,
    num_guests INTEGER DEFAULT 1,
    total_price REAL NOT NULL,
    status TEXT CHECK(status IN ('confirmed', 'cancelled', 'completed'))
);

CREATE TABLE reviews (
    review_id INTEGER PRIMARY KEY,
    booking_id INTEGER REFERENCES bookings(booking_id),
    guest_id INTEGER REFERENCES guests(guest_id),
    hotel_id INTEGER REFERENCES hotels(hotel_id),
    rating INTEGER CHECK(rating BETWEEN 1 AND 5),
    comment TEXT,
    created_at DATE NOT NULL
);
"""

SEED_DATA = """
INSERT INTO hotels VALUES
(1, 'Grand Palace', 'Paris', 'France', 5, 450.0),
(2, 'Ocean View', 'Miami', 'USA', 4, 280.0),
(3, 'Mountain Lodge', 'Zurich', 'Switzerland', 3, 180.0),
(4, 'City Center Inn', 'London', 'UK', 3, 150.0),
(5, 'Sakura Hotel', 'Tokyo', 'Japan', 4, 320.0),
(6, 'Desert Oasis', 'Dubai', 'UAE', 5, 500.0),
(7, 'Garden Retreat', 'Paris', 'France', 4, 350.0),
(8, 'Riverside Hotel', 'London', 'UK', 4, 220.0);

INSERT INTO guests VALUES
(1, 'Alice Martin', 'alice@email.com', 'France', 'gold'),
(2, 'Bob Chen', 'bob@email.com', 'USA', 'silver'),
(3, 'Carmen Lopez', 'carmen@email.com', 'Spain', 'platinum'),
(4, 'David Kim', 'david@email.com', 'Japan', 'bronze'),
(5, 'Elena Rossi', 'elena@email.com', 'Italy', 'gold'),
(6, 'Frank Mueller', 'frank@email.com', 'Germany', NULL),
(7, 'Grace Wang', 'grace@email.com', 'China', 'silver');

INSERT INTO bookings VALUES
(1, 1, 1, '2025-06-01', '2025-06-05', 2, 1800.0, 'completed'),
(2, 2, 2, '2025-06-10', '2025-06-13', 1, 840.0, 'completed'),
(3, 3, 5, '2025-07-01', '2025-07-07', 2, 1920.0, 'completed'),
(4, 1, 7, '2025-08-15', '2025-08-18', 1, 1050.0, 'completed'),
(5, 4, 5, '2025-09-01', '2025-09-03', 3, 640.0, 'completed'),
(6, 5, 6, '2025-09-10', '2025-09-15', 2, 2500.0, 'completed'),
(7, 3, 1, '2025-10-01', '2025-10-04', 1, 1350.0, 'completed'),
(8, 6, 3, '2025-10-10', '2025-10-12', 2, 360.0, 'cancelled'),
(9, 7, 4, '2025-11-01', '2025-11-05', 1, 600.0, 'completed'),
(10, 2, 8, '2025-11-15', '2025-11-18', 2, 660.0, 'completed'),
(11, 1, 6, '2025-12-01', '2025-12-05', 2, 2000.0, 'confirmed'),
(12, 5, 1, '2025-12-20', '2025-12-25', 1, 2250.0, 'confirmed'),
(13, 3, 3, '2026-01-05', '2026-01-08', 2, 540.0, 'confirmed'),
(14, 4, 2, '2026-01-15', '2026-01-18', 1, 840.0, 'cancelled'),
(15, 7, 7, '2026-02-01', '2026-02-04', 1, 1050.0, 'completed');

INSERT INTO reviews VALUES
(1, 1, 1, 1, 5, 'Exceptional stay, perfect location', '2025-06-06'),
(2, 2, 2, 2, 3, 'Nice view but noisy at night', '2025-06-14'),
(3, 3, 3, 5, 5, 'Best hotel in Tokyo, will return', '2025-07-08'),
(4, 4, 1, 7, 4, 'Lovely garden, good breakfast', '2025-08-19'),
(5, 5, 4, 5, 2, 'Too small for the price', '2025-09-04'),
(6, 6, 5, 6, 5, 'Luxurious, worth every penny', '2025-09-16'),
(7, 7, 3, 1, 4, 'Great as always, minor issues with AC', '2025-10-05'),
(8, 9, 7, 4, 3, 'Average, nothing special', '2025-11-06'),
(9, 10, 2, 8, 4, 'Good location near the Thames', '2025-11-19'),
(10, 15, 7, 7, 5, 'Charming hotel, excellent staff', '2026-02-05');
"""

# Questions designed to trigger specific SQL mistakes
# These are intentionally tricky — targeting patterns that LLMs commonly get wrong
EVAL_QUESTIONS = [
    {
        "id": "q01",
        "question": "Show the price per night for each completed booking (total_price divided by number of nights). Include hotel name, guest name, and price per night. Only completed bookings.",
        "ground_truth": """SELECT h.name, g.full_name,
ROUND(b.total_price / (julianday(b.check_out) - julianday(b.check_in)), 2) as price_per_night
FROM bookings b
JOIN hotels h ON b.hotel_id = h.hotel_id
JOIN guests g ON b.guest_id = g.guest_id
WHERE b.status = 'completed'""",
        "expected_rows": 10,
        "error_pattern": "date_arithmetic_division",
    },
    {
        "id": "q02",
        "question": "For each hotel, show the hotel name and the difference between the hotel's listed price_per_night and the actual average price per night from completed bookings. Call the column 'price_difference'.",
        "ground_truth": """SELECT h.name,
ROUND(h.price_per_night - AVG(b.total_price / (julianday(b.check_out) - julianday(b.check_in))), 2) as price_difference
FROM hotels h
JOIN bookings b ON h.hotel_id = b.hotel_id
WHERE b.status = 'completed'
GROUP BY h.hotel_id, h.name""",
        "expected_rows": 7,
        "error_pattern": "complex_aggregation_with_arithmetic",
    },
    {
        "id": "q03",
        "question": "Which guests have booked hotels in more than one country? Show guest name and number of distinct countries.",
        "ground_truth": """SELECT g.full_name, COUNT(DISTINCT h.country) as num_countries
FROM guests g
JOIN bookings b ON g.guest_id = b.guest_id
JOIN hotels h ON b.hotel_id = h.hotel_id
GROUP BY g.guest_id, g.full_name
HAVING COUNT(DISTINCT h.country) > 1""",
        "expected_rows": 4,
        "error_pattern": "count_distinct_with_having",
    },
    {
        "id": "q04",
        "question": "Find the guest who has the highest average review rating (minimum 2 reviews). Show their name and average rating.",
        "ground_truth": """SELECT g.full_name, AVG(r.rating) as avg_rating
FROM guests g
JOIN reviews r ON g.guest_id = r.guest_id
GROUP BY g.guest_id, g.full_name
HAVING COUNT(r.review_id) >= 2
ORDER BY avg_rating DESC
LIMIT 1""",
        "expected_rows": 1,
        "error_pattern": "having_count_with_avg",
    },
    {
        "id": "q05",
        "question": "For each month in 2025, show the number of check-ins and the total revenue from those bookings. Include months with zero bookings. Format month as YYYY-MM.",
        "ground_truth": """SELECT strftime('%Y-%m', b.check_in) as month,
COUNT(*) as checkins,
SUM(b.total_price) as revenue
FROM bookings b
WHERE b.check_in >= '2025-01-01' AND b.check_in < '2026-01-01'
GROUP BY strftime('%Y-%m', b.check_in)
ORDER BY month""",
        "expected_rows": 6,
        "error_pattern": "date_formatting_grouping",
    },
    {
        "id": "q06",
        "question": "Show all hotels along with their review count and average rating. Hotels with NO reviews should show 0 reviews and NULL for average rating. Order by review count descending.",
        "ground_truth": """SELECT h.name,
COUNT(r.review_id) as review_count,
AVG(r.rating) as avg_rating
FROM hotels h
LEFT JOIN reviews r ON h.hotel_id = r.hotel_id
GROUP BY h.hotel_id, h.name
ORDER BY review_count DESC""",
        "expected_rows": 8,
        "error_pattern": "left_join_with_count",
    },
    {
        "id": "q07",
        "question": "What is the cancellation rate by hotel star rating? Show stars, total bookings, cancelled bookings, and cancellation percentage rounded to 1 decimal.",
        "ground_truth": """SELECT h.stars,
COUNT(*) as total_bookings,
SUM(CASE WHEN b.status = 'cancelled' THEN 1 ELSE 0 END) as cancelled,
ROUND(100.0 * SUM(CASE WHEN b.status = 'cancelled' THEN 1 ELSE 0 END) / COUNT(*), 1) as cancel_pct
FROM bookings b
JOIN hotels h ON b.hotel_id = h.hotel_id
GROUP BY h.stars""",
        "expected_rows": 3,
        "error_pattern": "case_when_percentage",
    },
    {
        "id": "q08",
        "question": "Find pairs of guests who have reviewed the same hotel. Show guest1_name, guest2_name, and hotel_name. Avoid duplicate pairs (show each pair once).",
        "ground_truth": """SELECT g1.full_name as guest1, g2.full_name as guest2, h.name as hotel
FROM reviews r1
JOIN reviews r2 ON r1.hotel_id = r2.hotel_id AND r1.guest_id < r2.guest_id
JOIN guests g1 ON r1.guest_id = g1.guest_id
JOIN guests g2 ON r2.guest_id = g2.guest_id
JOIN hotels h ON r1.hotel_id = h.hotel_id""",
        "expected_rows": 3,
        "error_pattern": "self_join_dedup",
    },
    {
        "id": "q09",
        "question": "Rank hotels by total revenue from completed bookings. Show hotel name, total revenue, and rank (1 = highest revenue). Use DENSE_RANK.",
        "ground_truth": """SELECT h.name, SUM(b.total_price) as total_revenue,
DENSE_RANK() OVER (ORDER BY SUM(b.total_price) DESC) as rank
FROM hotels h
JOIN bookings b ON h.hotel_id = b.hotel_id
WHERE b.status = 'completed'
GROUP BY h.hotel_id, h.name""",
        "expected_rows": 7,
        "error_pattern": "window_function",
    },
    {
        "id": "q10",
        "question": "For each guest, show their name, total amount spent on completed bookings, and what percentage of the overall completed booking revenue their spending represents. Round to 1 decimal.",
        "ground_truth": """SELECT g.full_name,
SUM(b.total_price) as total_spent,
ROUND(100.0 * SUM(b.total_price) / (SELECT SUM(total_price) FROM bookings WHERE status = 'completed'), 1) as pct_of_total
FROM guests g
JOIN bookings b ON g.guest_id = b.guest_id
WHERE b.status = 'completed'
GROUP BY g.guest_id, g.full_name""",
        "expected_rows": 6,
        "error_pattern": "subquery_in_select",
    },
    {
        "id": "q11",
        "question": "Show the running total of bookings by check-in date. Include check_in date, guest name, hotel name, total_price, and the cumulative sum of total_price ordered by check_in.",
        "ground_truth": """SELECT b.check_in, g.full_name, h.name, b.total_price,
SUM(b.total_price) OVER (ORDER BY b.check_in) as running_total
FROM bookings b
JOIN guests g ON b.guest_id = g.guest_id
JOIN hotels h ON b.hotel_id = h.hotel_id
ORDER BY b.check_in""",
        "expected_rows": 15,
        "error_pattern": "window_running_total",
    },
    {
        "id": "q12",
        "question": "Which loyalty tier has the best average review rating? Show tier, number of reviews, and average rating. Exclude guests with no loyalty tier.",
        "ground_truth": """SELECT g.loyalty_tier,
COUNT(r.review_id) as num_reviews,
AVG(r.rating) as avg_rating
FROM guests g
JOIN reviews r ON g.guest_id = r.guest_id
WHERE g.loyalty_tier IS NOT NULL
GROUP BY g.loyalty_tier
ORDER BY avg_rating DESC""",
        "expected_rows": 4,
        "error_pattern": "null_exclusion_with_aggregation",
    },
]

# Split: first 8 for learning, last 4 for testing
TRAIN_QUESTIONS = EVAL_QUESTIONS[:8]
TEST_QUESTIONS = EVAL_QUESTIONS[8:]
