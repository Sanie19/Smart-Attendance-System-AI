import sqlite3

from datetime import datetime
from schedule import (
    init_schedule,
    get_current_lecture,
    is_enrolled,
    TIMEZONE,
    CLASSROOM_ID
)

conn = sqlite3.connect(":memory:")
conn.row_factory = sqlite3.Row

init_schedule(conn)

tests = [
    ("student1", 9, 35),
    ("student1", 10, 7),
    ("student2", 10, 7),
    ("student3", 12, 10),
    ("student1", 12, 25),
    ("student1", 16, 0)
]

for student, hour, minute in tests:

    test_time = datetime(
        2026, 12, 16,
        hour, minute,
        tzinfo=TIMEZONE
    )

    lecture = get_current_lecture(
        conn,
        CLASSROOM_ID,
        test_time
    )

    print("\n---------------------------")
    print("Student:", student)
    print("Time:", test_time.strftime("%H:%M"))

    if lecture is None:
        print("Rejected: No active lecture")
        continue

    print("Lecture:", lecture["course_name"])

    if not is_enrolled(
        conn, student, lecture["course_id"]
    ):
        print("Rejected: Student not enrolled")

    elif not lecture["within_allowed_time"]:
        print("Rejected: More than 15 minutes late")

    else:
        print("Eligible for GPS verification")

conn.close()
