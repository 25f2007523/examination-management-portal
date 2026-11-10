
import sqlite3

DATABASE = "exam_portal.db"


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            department TEXT,
            status TEXT DEFAULT 'active'
        );

        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            status TEXT DEFAULT 'active'
        );

        CREATE TABLE IF NOT EXISTS exams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            exam_type TEXT NOT NULL,
            duration INTEGER NOT NULL,
            max_marks INTEGER NOT NULL,
            slot_start TEXT,
            slot_end TEXT,
            booking_start TEXT,
            booking_end TEXT,
            status TEXT DEFAULT 'Draft',
            results_published INTEGER DEFAULT 0,
            FOREIGN KEY (course_id) REFERENCES courses(id)
        );

        CREATE TABLE IF NOT EXISTS rubrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL,
            criterion TEXT NOT NULL,
            max_marks INTEGER NOT NULL,
            weightage REAL,
            description TEXT,
            FOREIGN KEY (exam_id) REFERENCES exams(id)
        );

        CREATE TABLE IF NOT EXISTS exam_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL,
            examiner_id INTEGER NOT NULL,
            UNIQUE(exam_id, examiner_id),
            FOREIGN KEY (exam_id) REFERENCES exams(id),
            FOREIGN KEY (examiner_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL,
            examiner_id INTEGER NOT NULL,
            slot_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            capacity INTEGER NOT NULL,
            status TEXT DEFAULT 'Available',
            FOREIGN KEY (exam_id) REFERENCES exams(id),
            FOREIGN KEY (examiner_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            slot_id INTEGER NOT NULL,
            booking_date TEXT NOT NULL,
            status TEXT DEFAULT 'Booked',
            FOREIGN KEY (student_id) REFERENCES users(id),
            FOREIGN KEY (slot_id) REFERENCES slots(id)
        );

        CREATE TABLE IF NOT EXISTS evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INTEGER NOT NULL,
            rubric_id INTEGER NOT NULL,
            marks REAL NOT NULL,
            remarks TEXT,
            UNIQUE(booking_id, rubric_id),
            FOREIGN KEY (booking_id) REFERENCES bookings(id),
            FOREIGN KEY (rubric_id) REFERENCES rubrics(id)
        );
    """)

    admin = conn.execute(
        "SELECT id FROM users WHERE role = 'admin'"
    ).fetchone()

    if admin is None:
        conn.execute(
            """INSERT INTO users
               (name, email, password, role, status)
               VALUES (?, ?, ?, ?, ?)""",
            (
                "Admin",
                "admin@emp.com",
                "admin123",
                "admin",
                "active"
            )
        )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Database initialized!")
