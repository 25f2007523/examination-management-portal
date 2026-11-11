
from flask import Flask, render_template, request, redirect, url_for, session, flash
from database import get_db, init_db
import sqlite3

app = Flask(__name__)
app.secret_key = "mad1-local-demo-secret"


@app.route("/")
def home():
    return redirect(url_for("login"))


# Registration for students and examiners
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]
        role = request.form["role"]
        department = request.form.get("department", "")

        if role not in ["student", "examiner"]:
            flash("Invalid role")
            return redirect(url_for("register"))

        status = "pending" if role == "examiner" else "active"

        db = get_db()

        try:
            db.execute(
                """INSERT INTO users
                (name, email, password, role, department, status)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (name, email, password, role, department, status)
            )
            db.commit()
            flash("Registration successful! Please login.")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("Email already registered")

        finally:
            db.close()

    return render_template("register.html")


# Login for all three roles
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE email = ? AND password = ?",
            (email, password)
        ).fetchone()
        db.close()

        if user is None:
            flash("Invalid email or password")
            return redirect(url_for("login"))

        if user["status"] != "active":
            flash("Your account is pending approval or inactive")
            return redirect(url_for("login"))

        session.clear()
        session["user_id"] = user["id"]
        session["role"] = user["role"]
        session["name"] = user["name"]

        if user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        elif user["role"] == "examiner":
            return redirect(url_for("examiner_dashboard"))
        else:
            return redirect(url_for("student_dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# Temporary dashboards for testing login

@app.route("/admin/dashboard")
def admin_dashboard():
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    # Counts for the admin dashboard
    courses = db.execute("SELECT COUNT(*) FROM courses").fetchone()[0]
    exams = db.execute("SELECT COUNT(*) FROM exams").fetchone()[0]
    examiners = db.execute(
        "SELECT COUNT(*) FROM users WHERE role = 'examiner'"
    ).fetchone()[0]
    students = db.execute(
        "SELECT COUNT(*) FROM users WHERE role = 'student'"
    ).fetchone()[0]
    slots = db.execute("SELECT COUNT(*) FROM slots").fetchone()[0]
    bookings = db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]

    db.close()

    return render_template(
        "admin/dashboard.html",
        courses=courses,
        exams=exams,
        examiners=examiners,
        students=students,
        slots=slots,
        bookings=bookings
    )




# Admin can view all registered examiners
@app.route("/admin/examiners")
def manage_examiners():
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()
    examiners = db.execute(
        "SELECT * FROM users WHERE role = 'examiner'"
    ).fetchall()
    db.close()

    return render_template("admin/examiners.html", examiners=examiners)


# Approve or deactivate an examiner
@app.route("/admin/examiner/<int:id>/<status>", methods=["POST"])
def update_examiner(id, status):
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    if status not in ["active", "inactive"]:
        flash("Invalid status")
        return redirect(url_for("manage_examiners"))

    db = get_db()
    db.execute(
        "UPDATE users SET status = ? WHERE id = ? AND role = 'examiner'",
        (status, id)
    )
    db.commit()
    db.close()

    flash("Examiner status updated")
    return redirect(url_for("manage_examiners"))



# View all courses and add new courses
@app.route("/admin/courses", methods=["GET", "POST"])
def manage_courses():
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    if request.method == "POST":
        code = request.form["code"]
        name = request.form["name"]
        description = request.form["description"]

        try:
            db.execute(
                "INSERT INTO courses (code, name, description) VALUES (?, ?, ?)",
                (code, name, description)
            )
            db.commit()
            flash("Course added successfully")
        except sqlite3.IntegrityError:
            flash("Course code already exists")

        db.close()
        return redirect(url_for("manage_courses"))

    courses = db.execute("SELECT * FROM courses").fetchall()
    db.close()

    return render_template("admin/courses.html", courses=courses)


# Edit or delete a course
@app.route("/admin/courses/<int:id>/<action>", methods=["POST"])
def update_course(id, action):
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    if action == "edit":
        code = request.form["code"]
        name = request.form["name"]
        description = request.form["description"]

        try:
            db.execute(
                """UPDATE courses SET code=?, name=?, description=?
                   WHERE id=?""",
                (code, name, description, id)
            )
            db.commit()
            flash("Course updated successfully")
        except sqlite3.IntegrityError:
            flash("Course code already exists")

    elif action == "delete":
        try:
            db.execute("DELETE FROM courses WHERE id=?", (id,))
            db.commit()
            flash("Course deleted successfully")
        except sqlite3.IntegrityError:
            flash("Cannot delete a course linked to an examination")

    else:
        flash("Invalid action")

    db.close()
    return redirect(url_for("manage_courses"))



# View examinations and create new ones
@app.route("/admin/exams", methods=["GET", "POST"])
def manage_exams():
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    if request.method == "POST":
        course_id = request.form["course_id"]
        name = request.form["name"]
        exam_type = request.form["exam_type"]
        duration = int(request.form["duration"])
        max_marks = int(request.form["max_marks"])
        slot_start = request.form["slot_start"]
        slot_end = request.form["slot_end"]
        booking_start = request.form["booking_start"]
        booking_end = request.form["booking_end"]

        if (slot_start > slot_end or booking_start > booking_end
                or duration <= 0 or max_marks <= 0):
            flash("Please enter valid dates, duration and marks")
        else:
            db.execute("""
                INSERT INTO exams
                (course_id, name, exam_type, duration, max_marks,
                 slot_start, slot_end, booking_start, booking_end)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (course_id, name, exam_type, duration, max_marks,
                  slot_start, slot_end, booking_start, booking_end))
            db.commit()
            flash("Examination added successfully")

        db.close()
        return redirect(url_for("manage_exams"))

    courses = db.execute("SELECT * FROM courses").fetchall()

    exams = db.execute("""
        SELECT exams.*, courses.name AS course_name
        FROM exams
        JOIN courses ON exams.course_id = courses.id
        ORDER BY exams.id DESC
    """).fetchall()

    db.close()

    return render_template(
        "admin/exams.html", courses=courses, exams=exams
    )


# Edit or delete an examination
@app.route("/admin/exams/<int:id>/<action>", methods=["POST"])
def update_exam(id, action):
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    if action == "edit":
        name = request.form["name"]
        exam_type = request.form["exam_type"]
        duration = int(request.form["duration"])
        max_marks = int(request.form["max_marks"])
        slot_start = request.form["slot_start"]
        slot_end = request.form["slot_end"]
        booking_start = request.form["booking_start"]
        booking_end = request.form["booking_end"]

        if (slot_start > slot_end or booking_start > booking_end
                or duration <= 0 or max_marks <= 0):
            flash("Please enter valid examination details")
        else:
            db.execute("""
                UPDATE exams
                SET name=?, exam_type=?, duration=?, max_marks=?,
                    slot_start=?, slot_end=?,
                    booking_start=?, booking_end=?
                WHERE id=?
            """, (name, exam_type, duration, max_marks,
                  slot_start, slot_end, booking_start, booking_end, id))
            db.commit()
            flash("Examination updated successfully")

    elif action == "delete":
        try:
            db.execute("DELETE FROM exams WHERE id=?", (id,))
            db.commit()
            flash("Examination deleted successfully")
        except sqlite3.IntegrityError:
            flash("Cannot delete an examination with related records")

    db.close()
    return redirect(url_for("manage_exams"))




# View and add rubrics for an examination
@app.route("/admin/exams/<int:exam_id>/rubrics", methods=["GET", "POST"])
def manage_rubrics(exam_id):
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    exam = db.execute(
        "SELECT * FROM exams WHERE id = ?", (exam_id,)
    ).fetchone()

    if exam is None:
        db.close()
        flash("Examination not found")
        return redirect(url_for("manage_exams"))

    if request.method == "POST":
        criterion = request.form["criterion"].strip()
        max_marks = int(request.form["max_marks"])
        weightage = float(request.form["weightage"])
        description = request.form.get("description", "").strip()

        if not criterion or max_marks <= 0 or weightage < 0 or weightage > 100:
            flash("Please enter valid rubric details")
        else:
            db.execute("""
                INSERT INTO rubrics
                (exam_id, criterion, max_marks, weightage, description)
                VALUES (?, ?, ?, ?, ?)
            """, (exam_id, criterion, max_marks, weightage, description))
            db.commit()
            flash("Rubric added successfully")

        db.close()
        return redirect(url_for("manage_rubrics", exam_id=exam_id))

    rubrics = db.execute(
        "SELECT * FROM rubrics WHERE exam_id = ?", (exam_id,)
    ).fetchall()

    db.close()

    return render_template(
        "admin/rubrics.html", exam=exam, rubrics=rubrics
    )


# Edit or delete an examination rubric
@app.route("/admin/rubrics/<int:id>/<action>", methods=["POST"])
def update_rubric(id, action):
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    rubric = db.execute(
        "SELECT * FROM rubrics WHERE id = ?", (id,)
    ).fetchone()

    if rubric is None:
        db.close()
        flash("Rubric not found")
        return redirect(url_for("manage_exams"))

    exam_id = rubric["exam_id"]

    if action == "edit":
        criterion = request.form["criterion"].strip()
        max_marks = int(request.form["max_marks"])
        weightage = float(request.form["weightage"])
        description = request.form.get("description", "").strip()

        if not criterion or max_marks <= 0 or weightage < 0 or weightage > 100:
            flash("Please enter valid rubric details")
        else:
            db.execute("""
                UPDATE rubrics
                SET criterion = ?, max_marks = ?,
                    weightage = ?, description = ?
                WHERE id = ?
            """, (criterion, max_marks, weightage, description, id))
            db.commit()
            flash("Rubric updated successfully")

    elif action == "delete":
        try:
            db.execute("DELETE FROM rubrics WHERE id = ?", (id,))
            db.commit()
            flash("Rubric deleted successfully")
        except sqlite3.IntegrityError:
            flash("Cannot delete a rubric that has evaluations")

    else:
        flash("Invalid action")

    db.close()

    return redirect(url_for("manage_rubrics", exam_id=exam_id))




@app.route("/student/dashboard")
def student_dashboard():
    if session.get("role") != "student":
        return redirect(url_for("login"))
    return render_template("student/dashboard.html")


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
