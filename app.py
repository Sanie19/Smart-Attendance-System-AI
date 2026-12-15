
import os
import math
import sqlite3
from flask import Flask, request, jsonify, send_from_directory
from aimodel import check_attendance
from gpsmodel import distance_m, check_gps
from riskmodel import predict_risk
from schedule import (
    init_schedule,
    get_current_lecture,
    is_enrolled
    
)
from datetime import datetime
from schedule import TIMEZONE
import hmac
from flask import Response


app = Flask(__name__, static_folder=None)
@app.before_request
def protect_online_demo():

    if os.getenv("RENDER") != "true":
        return

    password = os.getenv("DEMO_PASSWORD")

    if not password:
        return "Demo password not configured.", 503

    auth = request.authorization

    if (
        auth
        and auth.username == "demo"
        and hmac.compare_digest(
            auth.password or "", password
        )
    ):
        return

    return Response(
        "Login required",
        401,
        {"WWW-Authenticate": 'Basic realm="Attendance Demo"'}
    )

DB_PATH = os.path.join(os.path.dirname(__file__), "attendance.db")

CLASS_LAT = float(os.getenv("CLASS_LAT", "41.999256"))
CLASS_LON = float(os.getenv("CLASS_LON", "21.435079"))

REQUIRED_PERCENT = 70
MAX_MINUTES_LATE = 15
MAX_DISTANCE = 100
MAX_GPS_ACCURACY = 50
DEMO_REMAINING = 6
CLASSROOM_ID = "SEEU-SKOPJE-01"


# ---------- Database ----------

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS lectures (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            cancelled INTEGER NOT NULL DEFAULT 0,
            is_today INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS attendance (
            student_id TEXT NOT NULL,
            lecture_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'registered',
            UNIQUE (student_id, lecture_id)
        );
    """)

    if conn.execute("SELECT COUNT(*) FROM lectures").fetchone()[0] == 0:

        cancelled = {4, 8, 12}

        for i in range(1, 13):
            conn.execute(
                """INSERT INTO lectures
                   (id, title, cancelled, is_today)
                   VALUES (?, ?, ?, ?)""",
                (
                    i,
                    f"Lecture {i}",
                    1 if i in cancelled else 0,
                    1 if i >= 11 else 0
                )
            )

        seed = [
            ("student1", (1, 2, 3, 5, 6, 7)),
            ("student2", (1, 2, 5, 9)),
            ("31606", (1, 2, 3, 5, 6, 7))
        ]

        for student, lectures_attended in seed:
            for lec in lectures_attended:
                conn.execute(
                    """INSERT OR IGNORE INTO attendance
                       (student_id, lecture_id)
                       VALUES (?, ?)""",
                    (student, lec)
                )

    init_schedule(conn)

    conn.commit()
    conn.close()


# ---------- Mathematical attendance recovery ----------

def calculate_recovery(attended, held, remaining):

    total = held + remaining

    required = math.ceil(
        total * REQUIRED_PERCENT / 100
    )

    needed = max(0, required - attended)

    maximum = round(
        (attended + remaining) / total * 100, 1
    ) if total else 0.0

    possible = total > 0 and needed <= remaining

    can_miss = remaining - needed if possible else None

    if total == 0:

        message = "No lectures are available for calculation."

    elif not possible:

        message = (
            "It is no longer possible to reach 70% "
            "with the remaining lectures."
        )

    elif needed == 0:

        message = (
            "You have already secured the required attendance."
        )

    else:

        message = (
            f"You need to attend at least {needed} "
            f"of the remaining {remaining} lectures. "
            f"You can miss a maximum of {can_miss} lectures."
        )

    return {
        "total_lectures": total,
        "required_lectures": required,
        "remaining_lectures": remaining,
        "lectures_needed": needed,
        "can_miss": can_miss,
        "maximum_percentage": maximum,
        "possible": possible,
        "message": message
    }


# ---------- Attendance percentage ----------

def calculate_percentage(student_id):

    conn = get_db()

    held = conn.execute(
        "SELECT COUNT(*) FROM lectures WHERE cancelled = 0"
    ).fetchone()[0]

    attended = conn.execute(
        """SELECT COUNT(*) FROM attendance a
           JOIN lectures l ON l.id = a.lecture_id
           WHERE a.student_id = ?
           AND a.status = 'registered'
           AND l.cancelled = 0""",
        (student_id,)
    ).fetchone()[0]

    flagged = conn.execute(
        """SELECT COUNT(*) FROM attendance a
           JOIN lectures l ON l.id = a.lecture_id
           WHERE a.student_id = ?
           AND a.status = 'flagged'
           AND l.cancelled = 0""",
        (student_id,)
    ).fetchone()[0]

    conn.close()

    percentage = round(
        attended / held * 100, 1
    ) if held else 0.0

    # Mathematical recovery calculation

    recovery = calculate_recovery(
        attended,
        held,
        DEMO_REMAINING
    )

    # AI risk prediction using Logistic Regression

    risk = predict_risk(
        attended,
        held,
        DEMO_REMAINING
    )

    return {
        "student_id": student_id,
        "attended": attended,
        "flagged": flagged,
        "held_lectures": held,
        "percentage": percentage,
        "required": REQUIRED_PERCENT,
        "risk": risk,
        "remaining_demo": DEMO_REMAINING,
        "recovery": recovery,
        "meets_requirement": (
            held > 0
            and attended * 100 >= REQUIRED_PERCENT * held
        )
    }


# ---------- Routes ----------

@app.route("/")
def home():

    return send_from_directory(
        os.path.dirname(__file__), "index.html"
    )
    
@app.route("/current-lecture")
def current_lecture():

    classroom_id = request.args.get("classroom", "")
    student_id = request.args.get("student_id", "").strip()

    if classroom_id != CLASSROOM_ID:

        return jsonify({
            "status": "rejected",
            "message": "Invalid classroom QR code."
        })

    conn = get_db()

    lecture = get_current_lecture(
        conn,
        classroom_id
    )

    if lecture is None:

        conn.close()

        return jsonify({
            "status": "rejected",
            "message": "No active lecture in this classroom."
        })

    if not student_id:

        conn.close()

        return jsonify({
            "status": "lecture_found",
            "lecture": lecture,
            "message": "Please enter your Student ID."
        })

    enrolled = is_enrolled(
        conn,
        student_id,
        lecture["course_id"]
    )

    conn.close()

    if not enrolled:

        return jsonify({
            "status": "rejected",
            "lecture": lecture,
            "message": "You are not registered for this subject."
        })

    if not lecture["within_allowed_time"]:

        return jsonify({
            "status": "rejected",
            "lecture": lecture,
            "message": "The 15-minute registration period has expired."
        })

    return jsonify({
        "status": "eligible",
        "lecture": lecture,
        "message": "Enrollment verified. Continue with GPS verification."
    })    


@app.route("/lectures")
def lectures():

    conn = get_db()

    rows = conn.execute(
        """SELECT id, title, cancelled
           FROM lectures
           WHERE is_today = 1
           ORDER BY id"""
    ).fetchall()

    conn.close()

    return jsonify([dict(r) for r in rows])


@app.route("/attendance-percentage/<student_id>")
def attendance_percentage(student_id):

    return jsonify(
        calculate_percentage(student_id.strip())
    )


# ---------- Attendance verification ----------

@app.route("/check-attendance", methods=["POST"])
def check():

    data = request.get_json() or {}

    student_id = str(
        data.get("student_id", "")
    ).strip()

    lecture_id = data.get("lecture_id")
    mode = data.get("mode", "demo")
    classroom_id = data.get("classroom_id")

    # QR classroom verification
    if mode == "gps":
        if classroom_id != CLASSROOM_ID:
            return jsonify({
                "status": "rejected",
                "message": "Please scan the classroom QR code."
            })
    
    

    if not student_id:

        return jsonify({
            "error": "Student ID is required"
        }), 400

    if mode not in ("demo", "gps"):

        return jsonify({
            "error": "Invalid location mode."
        }), 400

    # Collect and validate location information

    try:

        accuracy = None
        minutes = float(data.get("minutes"))

        if mode == "gps":

            latitude = float(data.get("latitude"))
            longitude = float(data.get("longitude"))
            accuracy = float(data.get("accuracy"))

            if not all(map(math.isfinite, (
                latitude, longitude, accuracy
            ))):

                raise ValueError("Invalid GPS values")

            if not -90 <= latitude <= 90:

                raise ValueError("Invalid latitude")

            if not -180 <= longitude <= 180:

                raise ValueError("Invalid longitude")

            if accuracy < 0:

                raise ValueError("Invalid GPS accuracy")

            # Calculate actual distance from SEEU Skopje

            distance = distance_m(
                latitude,
                longitude,
                CLASS_LAT,
                CLASS_LON
            )

        else:

            distance = float(data.get("distance"))

    except (TypeError, ValueError):

        return jsonify({
            "error": "Invalid location or registration time."
        }), 400

    if (
        not math.isfinite(distance)
        or not math.isfinite(minutes)
        or distance < 0
        or minutes < 0
    ):

        return jsonify({
            "error": "Invalid distance or time."
        }), 400

    location_details = {
        "distance": round(distance, 1),
        "accuracy": accuracy
    }

    conn = get_db()

    lecture = conn.execute(
        """SELECT id, title, cancelled, is_today
           FROM lectures WHERE id = ?""",
        (lecture_id,)
    ).fetchone()

    # Rule 1: Lecture must exist

    if lecture is None:

        conn.close()

        return jsonify({
            "error": "Lecture not found"
        }), 400

    # Rule 2: Lecture must not be cancelled

    if lecture["cancelled"]:

        conn.close()

        return jsonify({
            "status": "rejected",
            "message": "Attendance rejected: Lecture is cancelled.",
            **location_details
        })

    # Lecture must be scheduled for today

    if not lecture["is_today"]:

        conn.close()

        return jsonify({
            "status": "rejected",
            "message": "Attendance rejected: Lecture is not scheduled for today.",
            **location_details
        })

    # Rule 3: Registration within 15 minutes

    if minutes > MAX_MINUTES_LATE:

        conn.close()

        return jsonify({
            "status": "rejected",
            "message": "Attendance rejected: More than 15 minutes late.",
            **location_details
        })

    # Rule 4: Clearly outside the allowed area

    if accuracy is not None:

        if distance - accuracy > MAX_DISTANCE:

            conn.close()

            return jsonify({
                "status": "rejected",
                "message": "Attendance rejected: Outside allowed area.",
                **location_details
            })

        # Rule 5: Uncertain or unreliable GPS location

        if (
            accuracy > MAX_GPS_ACCURACY
            or distance + accuracy > MAX_DISTANCE
        ):

            conn.close()

            return jsonify({
                "status": "rejected",
                "message": "Location uncertain. Retry GPS or request alternative verification.",
                **location_details
            })

    # Normal distance rule

    if distance > MAX_DISTANCE:

        conn.close()

        return jsonify({
            "status": "rejected",
            "message": "Attendance rejected: Outside allowed area.",
            **location_details
        })

    # ---------- AI: Local Outlier Factor ----------

    if accuracy is not None:

        # Improved LOF model:
        # Distance + time + GPS accuracy

        ai_result = check_gps(
            distance,
            minutes,
            accuracy
        )

    else:

        # Original LOF model:
        # Distance + time

        ai_result = check_attendance(
            distance,
            minutes
        )

    flagged = "Suspicious" in ai_result

    status = "flagged" if flagged else "registered"

    # Save attendance without creating duplicates

    conn.execute(
        """INSERT INTO attendance
           (student_id, lecture_id, status)
           VALUES (?, ?, ?)

           ON CONFLICT(student_id, lecture_id)
           DO UPDATE SET status =
           CASE
               WHEN attendance.status = 'registered'
               THEN 'registered'
               ELSE excluded.status
           END""",
        (student_id, lecture_id, status)
    )

    status = conn.execute(
        """SELECT status FROM attendance
           WHERE student_id = ? AND lecture_id = ?""",
        (student_id, lecture_id)
    ).fetchone()[0]

    conn.commit()
    conn.close()

    if status == "flagged":

        message = "Attendance flagged for professor review."

    else:

        message = "Attendance registered!"

    return jsonify({
        "status": status,
        "message": message,
        "ai_result": ai_result,
        **location_details,
        "summary": calculate_percentage(student_id)
    })




@app.route("/register-qr", methods=["POST"])
def register_qr():

    data = request.get_json() or {}

    student_id = str(
        data.get("student_id", "")
    ).strip()

    classroom_id = data.get("classroom_id")

    def reject(message, **details):
        return jsonify({
            "status": "rejected",
            "message": message,
            **details
        })

    # 1. Verify classroom QR

    if classroom_id != CLASSROOM_ID:
        return reject("Invalid classroom QR code.")

    if not student_id:
        return reject("Please enter your Student ID.")

    # 2. Validate GPS coordinates

    try:
        latitude = float(data.get("latitude"))
        longitude = float(data.get("longitude"))
        accuracy = float(data.get("accuracy"))

        if not all(map(math.isfinite, (
            latitude, longitude, accuracy
        ))):
            raise ValueError()

        if not -90 <= latitude <= 90:
            raise ValueError()

        if not -180 <= longitude <= 180:
            raise ValueError()

        if accuracy < 0:
            raise ValueError()

    except (TypeError, ValueError):
        return reject("Invalid GPS location.")

    # 3. Calculate actual distance

    distance = distance_m(
        latitude,
        longitude,
        CLASS_LAT,
        CLASS_LON
    )

    location_details = {
        "distance": round(distance, 1),
        "accuracy": accuracy
    }

    # 4. Detect lecture using server time

    now = datetime.now(TIMEZONE)

    conn = get_db()

    try:

        lecture = get_current_lecture(
            conn, classroom_id, now
        )

        if lecture is None:
            return reject(
                "No active lecture.",
                **location_details
            )

        # 5. Verify student enrollment

        if not is_enrolled(
            conn,
            student_id,
            lecture["course_id"]
        ):
            return reject(
                "You are not enrolled in this subject.",
                **location_details
            )

        # 6. Verify registration time

        minutes = lecture["minutes_late"]

        if not lecture["within_allowed_time"]:
            return reject(
                "More than 15 minutes late.",
                **location_details
            )

        # 7. Verify GPS distance and accuracy

        if distance - accuracy > MAX_DISTANCE:
            return reject(
                "Outside the allowed university area.",
                **location_details
            )

        if (
            accuracy > MAX_GPS_ACCURACY
            or distance + accuracy > MAX_DISTANCE
        ):
            return reject(
                "GPS location uncertain. Please retry.",
                **location_details
            )

        if distance > MAX_DISTANCE:
            return reject(
                "Outside the allowed area.",
                **location_details
            )

        # 8. AI verification using LOF

        ai_result = check_gps(
            distance,
            minutes,
            accuracy
        )

        status = (
            "flagged"
            if "Suspicious" in ai_result
            else "registered"
        )

        session_date = now.date().isoformat()

        # 9. Save attendance without duplicates

        conn.execute("""
            INSERT INTO scheduled_attendance (
                student_id,
                timetable_id,
                session_date,
                status,
                distance,
                accuracy,
                minutes_late
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT (
                student_id,
                timetable_id,
                session_date
            )
            DO UPDATE SET
                status = excluded.status,
                distance = excluded.distance,
                accuracy = excluded.accuracy,
                minutes_late = excluded.minutes_late
            WHERE scheduled_attendance.status
                != 'registered'
        """, (
            student_id,
            lecture["id"],
            session_date,
            status,
            distance,
            accuracy,
            minutes
        ))

        status = conn.execute("""
            SELECT status
            FROM scheduled_attendance
            WHERE student_id = ?
            AND timetable_id = ?
            AND session_date = ?
        """, (
            student_id,
            lecture["id"],
            session_date
        )).fetchone()[0]

        conn.commit()

        if status == "flagged":
            message = "Attendance flagged for review."
        else:
            message = "Attendance registered successfully!"

        return jsonify({
            "status": status,
            "message": message,
            "course": lecture["course_name"],
            "date": session_date,
            "minutes_late": minutes,
            "ai_result": ai_result,
            **location_details
        })

    finally:
        conn.close()


# ---------- Start application ----------

init_db()

if __name__ == "__main__":
    app.run(debug=False, port=8080)
