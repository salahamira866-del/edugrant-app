import os
import sqlite3
from datetime import datetime
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "edugrant_pro.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _ensure_student_columns(cur):
    cols = {row["name"] for row in cur.execute("PRAGMA table_info(Student);").fetchall()}
    if "password_hash" not in cols:
        cur.execute("ALTER TABLE Student ADD COLUMN password_hash TEXT NOT NULL DEFAULT '';")
    if "role" not in cols:
        cur.execute("ALTER TABLE Student ADD COLUMN role TEXT NOT NULL DEFAULT 'student';")
    if "university" not in cols:
        cur.execute("ALTER TABLE Student ADD COLUMN university TEXT NOT NULL DEFAULT 'Sphinx University';")
    if "monthly_income" not in cols:
        cur.execute("ALTER TABLE Student ADD COLUMN monthly_income REAL NOT NULL DEFAULT 5000.0;")


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    # 1. Student
    cur.execute("""
        CREATE TABLE IF NOT EXISTS Student (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL DEFAULT '',
            role TEXT NOT NULL DEFAULT 'student',
            university TEXT NOT NULL DEFAULT 'Sphinx University',
            gpa REAL NOT NULL,
            department TEXT NOT NULL,
            monthly_income REAL NOT NULL DEFAULT 5000.0,
            created_at TEXT NOT NULL
        );
    """)
    _ensure_student_columns(cur)

    # 2. Scholarship
    cur.execute("""
        CREATE TABLE IF NOT EXISTS Scholarship (
            scholarship_id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            min_gpa REAL NOT NULL,
            max_income REAL NOT NULL DEFAULT 15000.0,
            amount_usd REAL NOT NULL DEFAULT 1000.0,
            available_seats INTEGER NOT NULL,
            deadline TEXT NOT NULL,
            required_conditions TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );
    """)
    sc_cols = {row["name"] for row in cur.execute("PRAGMA table_info(Scholarship);").fetchall()}
    if "max_income" not in sc_cols:
        cur.execute("ALTER TABLE Scholarship ADD COLUMN max_income REAL NOT NULL DEFAULT 15000.0;")
    if "amount_usd" not in sc_cols:
        cur.execute("ALTER TABLE Scholarship ADD COLUMN amount_usd REAL NOT NULL DEFAULT 1000.0;")

    # 3. Application
    cur.execute("""
        CREATE TABLE IF NOT EXISTS Application (
            application_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            scholarship_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            submitted_at TEXT NOT NULL,
            decision_at TEXT,
            FOREIGN KEY (student_id) REFERENCES Student (student_id) ON DELETE CASCADE,
            FOREIGN KEY (scholarship_id) REFERENCES Scholarship (scholarship_id) ON DELETE CASCADE
        );
    """)

    # 4. Document
    cur.execute("""
        CREATE TABLE IF NOT EXISTS Document (
            document_id INTEGER PRIMARY KEY AUTOINCREMENT,
            application_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            doc_type TEXT NOT NULL,
            file_url TEXT NOT NULL,
            uploaded_at TEXT NOT NULL,
            FOREIGN KEY (application_id) REFERENCES Application (application_id) ON DELETE CASCADE,
            FOREIGN KEY (student_id) REFERENCES Student (student_id) ON DELETE CASCADE
        );
    """)

    # 5. NotificationLog
    cur.execute("""
        CREATE TABLE IF NOT EXISTS NotificationLog (
            notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
            application_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            channel TEXT NOT NULL DEFAULT 'Email',
            delivery_status TEXT NOT NULL DEFAULT 'Sent',
            created_at TEXT NOT NULL,
            FOREIGN KEY (application_id) REFERENCES Application (application_id) ON DELETE CASCADE,
            FOREIGN KEY (student_id) REFERENCES Student (student_id) ON DELETE CASCADE
        );
    """)

    conn.commit()
    seed_initial_data(conn)
    conn.close()


def seed_initial_data(conn):
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # إضافة حساب أدمن افتراضي إن لم يكن موجودًا
    admin_exists = cur.execute(
        "SELECT student_id FROM Student WHERE email = ?;",
        ("admin@edugrant.edu",),
    ).fetchone()
    if not admin_exists:
        cur.execute(
            """
            INSERT INTO Student
                (full_name, email, password_hash, role, university, gpa, department, monthly_income, created_at)
            VALUES (?, ?, ?, 'admin', 'EduGrant System', 4.00, 'Administration', 0.0, ?);
            """,
            (
                "System Admin",
                "admin@edugrant.edu",
                generate_password_hash("Admin@123"),
                now,
            ),
        )

    count = cur.execute("SELECT COUNT(*) FROM Scholarship;").fetchone()[0]
    if count > 0:
        conn.commit()
        return

    scholarships = [
        (
            "Merit Excellence Scholarship",
            3.50,
            25000.0,
            1500.0,
            10,
            "2026-12-30",
            "Full-time enrollment, GPA >= 3.50, clean academic record",
            1,
            now,
        ),
        (
            "STEM Innovation & Research Grant",
            3.60,
            20000.0,
            2000.0,
            8,
            "2027-01-15",
            "Computer Science or Engineering major, GPA >= 3.60, active research/project",
            1,
            now,
        ),
        (
            "Need-Based Access & Opportunity Fund",
            2.80,
            8000.0,
            1200.0,
            20,
            "2027-01-25",
            "Demonstrated financial need, GPA >= 2.80, verified income document",
            1,
            now,
        ),
        (
            "Women in Tech Leadership Scholarship",
            3.40,
            18000.0,
            1800.0,
            12,
            "2027-02-05",
            "Female undergraduate student in computing/technology, GPA >= 3.40",
            1,
            now,
        ),
        (
            "Community Impact & Volunteerism Award",
            3.00,
            12000.0,
            900.0,
            15,
            "2027-02-20",
            "GPA >= 3.00, minimum 40 documented community service hours",
            1,
            now,
        ),
    ]
    cur.executemany(
        """
        INSERT INTO Scholarship
            (title, min_gpa, max_income, amount_usd, available_seats, deadline, required_conditions, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        scholarships,
    )

    default_pw = generate_password_hash("Student@123")
    students = [
        ("Salma Hassan", "salma.hassan@example.edu", default_pw, "student", "Sphinx University", 3.82, "Computer Science", 6000.0, now),
        ("Youssef Mahmoud", "youssef.mahmoud@example.edu", default_pw, "student", "Cairo University", 3.45, "Information Systems", 7500.0, now),
        ("Nourhan Tarek", "nourhan.tarek@example.edu", default_pw, "student", "Ain Shams University", 3.68, "Data Science", 9000.0, now),
    ]
    cur.executemany(
        """
        INSERT INTO Student
            (full_name, email, password_hash, role, university, gpa, department, monthly_income, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        students,
    )

    apps = [
        (2, 1, "Pending", now, None),
        (3, 3, "Pending", now, None),
        (4, 2, "Pending", now, None),
    ]
    cur.executemany(
        """
        INSERT INTO Application (student_id, scholarship_id, status, submitted_at, decision_at)
        VALUES (?, ?, ?, ?, ?);
        """,
        apps,
    )

    docs = [
        (1, 2, "transcript", "https://res.cloudinary.com/demo/image/upload/sample_transcript_1.pdf", now),
        (2, 3, "transcript", "https://res.cloudinary.com/demo/image/upload/sample_transcript_2.pdf", now),
        (2, 3, "income_proof", "https://res.cloudinary.com/demo/image/upload/sample_income_2.pdf", now),
        (3, 4, "transcript", "https://res.cloudinary.com/demo/image/upload/sample_transcript_3.pdf", now),
    ]
    cur.executemany(
        """
        INSERT INTO Document (application_id, student_id, doc_type, file_url, uploaded_at)
        VALUES (?, ?, ?, ?, ?);
        """,
        docs,
    )

    conn.commit()


def register_student(full_name, email, password, university, gpa, department, monthly_income):
    conn = get_connection()
    existing = conn.execute(
        "SELECT student_id FROM Student WHERE lower(email) = lower(?);",
        (email.strip(),),
    ).fetchone()
    if existing:
        conn.close()
        return False, "This email is already registered.", None

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    pw_hash = generate_password_hash(password)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO Student
            (full_name, email, password_hash, role, university, gpa, department, monthly_income, created_at)
        VALUES (?, ?, ?, 'student', ?, ?, ?, ?, ?);
        """,
        (
            full_name.strip(),
            email.strip(),
            pw_hash,
            university.strip() or "Sphinx University",
            float(gpa),
            department.strip(),
            float(monthly_income),
            now,
        ),
    )
    student_id = cur.lastrowid
    conn.commit()
    conn.close()
    return True, "Account created successfully!", student_id


def authenticate_user(email, password):
    conn = get_connection()
    row = conn.execute(
        """
        SELECT student_id, full_name, email, password_hash, role, university, gpa, department, monthly_income
        FROM Student
        WHERE lower(email) = lower(?);
        """,
        (email.strip(),),
    ).fetchone()
    conn.close()

    if not row:
        return None

    user = dict(row)
    if user.get("password_hash") and check_password_hash(user["password_hash"], password):
        return user
    return None


def get_student_by_id(student_id):
    conn = get_connection()
    row = conn.execute(
        """
        SELECT student_id, full_name, email, role, university, gpa, department, monthly_income, created_at
        FROM Student
        WHERE student_id = ?;
        """,
        (int(student_id),),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_scholarships():
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT scholarship_id, title, min_gpa, max_income, amount_usd, available_seats, deadline, required_conditions, is_active
        FROM Scholarship
        ORDER BY scholarship_id DESC;
        """
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_scholarship(title, min_gpa, available_seats, deadline, required_conditions, max_income=15000.0, amount_usd=1000.0):
    conn = get_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """
        INSERT INTO Scholarship
            (title, min_gpa, max_income, amount_usd, available_seats, deadline, required_conditions, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?);
        """,
        (
            title,
            float(min_gpa),
            float(max_income),
            float(amount_usd),
            int(available_seats),
            deadline,
            required_conditions,
            now,
        ),
    )
    conn.commit()
    conn.close()


def get_all_applications_with_details():
    conn = get_connection()
    apps = conn.execute(
        """
        SELECT
            a.application_id,
            a.student_id,
            a.scholarship_id,
            a.status,
            a.submitted_at,
            a.decision_at,
            s.full_name AS student_name,
            s.email AS student_email,
            s.gpa AS student_gpa,
            s.university AS student_university,
            sc.title AS scholarship_title
        FROM Application a
        JOIN Student s ON a.student_id = s.student_id
        JOIN Scholarship sc ON a.scholarship_id = sc.scholarship_id
        ORDER BY a.application_id DESC;
        """
    ).fetchall()

    docs = conn.execute(
        """
        SELECT document_id, application_id, doc_type, file_url
        FROM Document
        ORDER BY document_id ASC;
        """
    ).fetchall()
    conn.close()

    docs_by_app = {}
    for d in docs:
        docs_by_app.setdefault(d["application_id"], []).append(dict(d))

    result = []
    for row in apps:
        item = dict(row)
        item["documents"] = docs_by_app.get(item["application_id"], [])
        result.append(item)
    return result


def decide_application(app_id, action):
    if action not in ("approve", "reject"):
        return False, "Invalid action."

    new_status = "Approved" if action == "approve" else "Rejected"
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = get_connection()
    row = conn.execute(
        """
        SELECT
            a.application_id,
            a.student_id,
            a.scholarship_id,
            s.full_name AS student_name,
            s.email AS student_email,
            sc.title AS scholarship_title
        FROM Application a
        JOIN Student s ON a.student_id = s.student_id
        JOIN Scholarship sc ON a.scholarship_id = sc.scholarship_id
        WHERE a.application_id = ?;
        """,
        (int(app_id),),
    ).fetchone()

    if not row:
        conn.close()
        return False, "Application not found."

    app_data = dict(row)

    conn.execute(
        """
        UPDATE Application
        SET status = ?, decision_at = ?
        WHERE application_id = ?;
        """,
        (new_status, now, int(app_id)),
    )

    if action == "approve":
        conn.execute(
            """
            UPDATE Scholarship
            SET available_seats = CASE WHEN available_seats > 0 THEN available_seats - 1 ELSE 0 END
            WHERE scholarship_id = ?;
            """,
            (app_data["scholarship_id"],),
        )

    msg = (
        f"Application #{app_id} for {app_data['student_name']} "
        f"({app_data['scholarship_title']}) was {new_status}."
    )
    conn.execute(
        """
        INSERT INTO NotificationLog
            (application_id, student_id, message, channel, delivery_status, created_at)
        VALUES (?, ?, ?, 'Email', 'Sent', ?);
        """,
        (int(app_id), app_data["student_id"], msg, now),
    )

    conn.commit()
    conn.close()
    return True, f"Application #{app_id} marked as {new_status} and notification logged."


def get_all_notifications():
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT notification_id, application_id, student_id, message, channel, delivery_status, created_at
        FROM NotificationLog
        ORDER BY notification_id DESC;
        """
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_matching_scholarships(gpa, monthly_income):
    student_gpa = float(gpa)
    student_income = float(monthly_income)
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            scholarship_id,
            title,
            min_gpa,
            max_income,
            amount_usd,
            available_seats,
            deadline,
            required_conditions,
            is_active
        FROM Scholarship
        WHERE is_active = 1
          AND available_seats > 0
          AND min_gpa <= ?
          AND max_income >= ?
        ORDER BY min_gpa DESC, scholarship_id ASC;
        """,
        (student_gpa, student_income),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def apply_for_scholarship(student_id, scholarship_id):
    sid = int(student_id)
    sch_id = int(scholarship_id)

    conn = get_connection()
    student = conn.execute(
        "SELECT student_id, full_name, email, gpa, monthly_income FROM Student WHERE student_id = ?;",
        (sid,),
    ).fetchone()
    if not student:
        conn.close()
        return False, "Student account not found."

    scholarship = conn.execute(
        """
        SELECT scholarship_id, title, min_gpa, max_income, available_seats, is_active
        FROM Scholarship
        WHERE scholarship_id = ?;
        """,
        (sch_id,),
    ).fetchone()
    if not scholarship or not scholarship["is_active"]:
        conn.close()
        return False, "Scholarship is not active or does not exist."

    if int(scholarship["available_seats"]) <= 0:
        conn.close()
        return False, "No available seats left for this scholarship."

    if float(student["gpa"]) < float(scholarship["min_gpa"]):
        conn.close()
        return False, f"Your GPA ({student['gpa']}) is below the minimum required ({scholarship['min_gpa']})."

    if float(student["monthly_income"]) > float(scholarship["max_income"]):
        conn.close()
        return False, f"Your monthly income ({student['monthly_income']} EGP) exceeds the maximum allowed ({scholarship['max_income']} EGP)."

    existing = conn.execute(
        "SELECT app_id FROM Application WHERE student_id = ? AND scholarship_id = ?;",
        (sid, sch_id),
    ).fetchone()
    if existing:
        conn.close()
        return False, "You have already applied for this scholarship."

    conn.execute(
        """
        INSERT INTO Application (student_id, scholarship_id, status)
        VALUES (?, ?, 'Pending');
        """,
        (sid, sch_id),
    )
    conn.execute(
        """
        UPDATE Scholarship
        SET available_seats = available_seats - 1
        WHERE scholarship_id = ? AND available_seats > 0;
        """,
        (sch_id,),
    )
    conn.execute(
        """
        INSERT INTO NotificationLog (recipient_email, subject, status)
        VALUES (?, ?, 'Sent');
        """,
        (student["email"], f"Application Submitted: {scholarship['title']}"),
    )
    conn.commit()
    conn.close()
    return True, f"Application submitted for '{scholarship['title']}' (Status: Pending)."


def apply_for_scholarship(student_id, scholarship_id):
    sid = int(student_id)
    sch_id = int(scholarship_id)

    conn = get_connection()
    student = conn.execute(
        "SELECT student_id, full_name, email, gpa, monthly_income FROM Student WHERE student_id = ?;",
        (sid,),
    ).fetchone()
    if not student:
        conn.close()
        return False, "Student account not found."

    scholarship = conn.execute(
        """
        SELECT scholarship_id, title, min_gpa, max_income, available_seats, is_active
        FROM Scholarship
        WHERE scholarship_id = ?;
        """,
        (sch_id,),
    ).fetchone()
    if not scholarship or not scholarship["is_active"]:
        conn.close()
        return False, "Scholarship is not active or does not exist."

    if int(scholarship["available_seats"]) <= 0:
        conn.close()
        return False, "No available seats left for this scholarship."

    if float(student["gpa"]) < float(scholarship["min_gpa"]):
        conn.close()
        return False, f"Your GPA ({student['gpa']}) is below the minimum required ({scholarship['min_gpa']})."

    if float(student["monthly_income"]) > float(scholarship["max_income"]):
        conn.close()
        return False, f"Your monthly income ({student['monthly_income']} EGP) exceeds the maximum allowed ({scholarship['max_income']} EGP)."

    existing = conn.execute(
        "SELECT application_id FROM Application WHERE student_id = ? AND scholarship_id = ?;",
        (sid, sch_id),
    ).fetchone()
    if existing:
        conn.close()
        return False, "You have already applied for this scholarship."

    conn.execute(
        """
        INSERT INTO Application (student_id, scholarship_id, status, submitted_at)
        VALUES (?, ?, 'Pending', datetime('now'));
        """,
        (sid, sch_id),
    )
    conn.execute(
        """
        UPDATE Scholarship
        SET available_seats = available_seats - 1
        WHERE scholarship_id = ? AND available_seats > 0;
        """,
        (sch_id,),
    )
    conn.commit()
    conn.close()
    return True, f"Application submitted for '{scholarship['title']}' (Status: Pending)."


def get_student_applications(student_id):
    sid = int(student_id)
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            a.application_id,
            a.scholarship_id,
            a.status,
            a.submitted_at,
            s.title AS scholarship_title,
            s.amount_usd,
            s.deadline
        FROM Application a
        JOIN Scholarship s ON a.scholarship_id = s.scholarship_id
        WHERE a.student_id = ?
        ORDER BY a.application_id DESC;
        """,
        (sid,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]