from datetime import datetime
from zoneinfo import ZoneInfo

TIMEZONE = ZoneInfo("Europe/Skopje")

CLASSROOM_ID = "SEEU-SKOPJE-01"


def init_schedule(conn):

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS students (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS classrooms (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS enrollments (
            student_id TEXT NOT NULL,
            course_id INTEGER NOT NULL,
            PRIMARY KEY (student_id, course_id),
            FOREIGN KEY (student_id) REFERENCES students(id),
            FOREIGN KEY (course_id) REFERENCES courses(id)
        );

        CREATE TABLE IF NOT EXISTS timetable (
            id INTEGER PRIMARY KEY,
            classroom_id TEXT NOT NULL,
            course_id INTEGER NOT NULL,
            weekday INTEGER NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            FOREIGN KEY (classroom_id) REFERENCES classrooms(id),
            FOREIGN KEY (course_id) REFERENCES courses(id)
        );
        CREATE TABLE IF NOT EXISTS scheduled_attendance (
        student_id TEXT NOT NULL,
       timetable_id INTEGER NOT NULL,
       session_date TEXT NOT NULL,
       status TEXT NOT NULL,
       distance REAL,
       accuracy REAL,
       minutes_late REAL,
      PRIMARY KEY (
        student_id,
        timetable_id,
        session_date
    )
);
    """)

    conn.executemany("""
        INSERT OR IGNORE INTO students
        (id, name) VALUES (?, ?)
    """, [
        ("student1", "Student One"),
        ("student2", "Student Two"),
        ("student3", "Student Three")
    ])

    conn.execute("""
        INSERT OR IGNORE INTO classrooms
        (id, name) VALUES (?, ?)
    """, (CLASSROOM_ID, "Classroom 101"))

    conn.executemany("""
        INSERT OR IGNORE INTO courses
        (id, name) VALUES (?, ?)
    """, [
        (1, "English Language"),
        (2, "Computer Architecture"),
        (3, "Introduction to AI")
    ])

    conn.executemany("""
        INSERT OR IGNORE INTO enrollments
        (student_id, course_id) VALUES (?, ?)
    """, [
        ("student1", 1),
        ("student1", 2),
        ("student1", 3),
        ("student2", 1),
        ("student2", 3),
        ("student3", 2),
        ("student3", 3)
    ])

    conn.executemany("""
        INSERT OR REPLACE INTO timetable
        (id, classroom_id, course_id,
         weekday, start_time, end_time)
        VALUES (?, ?, ?, ?, ?, ?)
    """, [
        # Monday
        (4, CLASSROOM_ID, 1, 0, "08:00", "10:00"),
        (5, CLASSROOM_ID, 2, 0, "10:00", "12:00"),

        # Tuesday
        (6, CLASSROOM_ID, 3, 1, "10:00", "12:00"),

        # Wednesday
        (1, CLASSROOM_ID, 1, 2, "09:30", "10:00"),
        (2, CLASSROOM_ID, 2, 2, "10:00", "12:00"),
        (3, CLASSROOM_ID, 3, 2, "12:00", "15:00"),

        # Thursday
        (7, CLASSROOM_ID, 2, 3, "08:00", "10:00"),
        (8, CLASSROOM_ID, 1, 3, "10:00", "12:00"),

        # Friday
        (9, CLASSROOM_ID, 3, 4, "10:00", "12:00")
    ])

    conn.commit()
    


def get_current_lecture(conn, classroom_id, now=None):

    if now is None:
        now = datetime.now(TIMEZONE)

    weekday = now.weekday()
    current_time = now.strftime("%H:%M")

    lecture = conn.execute("""
        SELECT
            t.id,
            t.course_id,
            c.name AS course_name,
            t.start_time,
            t.end_time,
            t.classroom_id
        FROM timetable t
        JOIN courses c ON c.id = t.course_id
        WHERE t.classroom_id = ?
        AND t.weekday = ?
        AND t.start_time <= ?
        AND t.end_time > ?
    """, (
        classroom_id,
        weekday,
        current_time,
        current_time
    )).fetchone()

    if lecture is None:
        return None

    lecture = dict(lecture)

    start = datetime.strptime(
        lecture["start_time"], "%H:%M"
    ).time()

    start_datetime = datetime.combine(
        now.date(), start, tzinfo=TIMEZONE
    )

    minutes_late = (
        now - start_datetime
    ).total_seconds() / 60

    lecture["minutes_late"] = round(minutes_late, 2)
    lecture["within_allowed_time"] = minutes_late <= 15

    return lecture


def is_enrolled(conn, student_id, course_id):

    enrollment = conn.execute("""
        SELECT 1
        FROM enrollments
        WHERE student_id = ?
        AND course_id = ?
    """, (student_id, course_id)).fetchone()

    return enrollment is not None