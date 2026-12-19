import sqlite3
from datetime import datetime
from schedule import (
    init_schedule,
    get_current_lecture,
    TIMEZONE,
    CLASSROOM_ID
)

conn = sqlite3.connect(":memory:")
conn.row_factory = sqlite3.Row

init_schedule(conn)

tests = [
    (21, 8, 5, "English Language"),
    (22, 10, 5, "Introduction to AI"),
    (23, 9, 35, "English Language"),
    (24, 8, 5, "Computer Architecture"),
    (25, 10, 5, "Introduction to AI"),
    (26, 10, 5, "No active lecture"),
    (27, 10, 5, "No active lecture")
]

passed = 0

for day, hour, minute, expected in tests:

    now = datetime(
        2026, 12, day, hour, minute,
        tzinfo=TIMEZONE
    )

    lecture = get_current_lecture(
        conn, CLASSROOM_ID, now
    )

    actual = (
        lecture["course_name"]
        if lecture else "No active lecture"
    )

    success = actual == expected

    if success:
        passed += 1

    print("---------------------------")
    print("Day:", now.strftime("%A"))
    print("Time:", now.strftime("%H:%M"))
    print("Expected:", expected)
    print("Actual:", actual)
    print("Result:", "PASS" if success else "FAIL")

print("---------------------------")
print(f"Tests passed: {passed}/{len(tests)}")

conn.close()