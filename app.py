from flask import Flask, render_template, request, redirect, url_for, session, flash
from database import get_db, init_db
import sqlite3
from datetime import date, datetime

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



@app.route("/admin/students")
def manage_students():
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    search = request.args.get("q", "").strip()
    db = get_db()

    students = db.execute("""
        SELECT u.id, u.name, u.email, u.department,
               u.status, COUNT(b.id) AS booking_count
        FROM users u
        LEFT JOIN bookings b ON b.student_id = u.id
        WHERE u.role = 'student'
          AND (? = '' OR u.name LIKE ?
               OR CAST(u.id AS TEXT) LIKE ?
               OR u.email LIKE ?)
        GROUP BY u.id, u.name, u.email,
                 u.department, u.status
        ORDER BY u.id DESC
    """, (search, f"%{search}%",
          f"%{search}%", f"%{search}%")).fetchall()

    db.close()
    return render_template(
        "admin/students.html",
        students=students,
        search=search
    )


# View all registered examiners
@app.route("/admin/examiners")
def manage_examiners():
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    examiners = db.execute("""
        SELECT * FROM users
        WHERE role = 'examiner'
        ORDER BY id DESC
    """).fetchall()

    db.close()

    return render_template("admin/examiners.html", examiners=examiners)


# Approve or deactivate an examiner
@app.route("/admin/examiner/<int:id>/<status>", methods=["POST"])
def update_examiner_status(id, status):
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    if status not in ["active", "inactive"]:
        flash("Invalid status")
        return redirect(url_for("manage_examiners"))

    db = get_db()

    db.execute("""
        UPDATE users
        SET status = ?
        WHERE id = ? AND role = 'examiner'
    """, (status, id))

    db.commit()
    db.close()

    flash("Examiner status updated successfully")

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



# View and assign examiners to an examination
@app.route("/admin/exams/<int:exam_id>/examiners", methods=["GET", "POST"])
def assign_examiners(exam_id):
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
        examiner_id = request.form.get("examiner_id")

        examiner = db.execute("""
            SELECT id FROM users
            WHERE id = ? AND role = 'examiner' AND status = 'active'
        """, (examiner_id,)).fetchone()

        if examiner is None:
            flash("Please select an approved examiner")
        else:
            try:
                db.execute("""
                    INSERT INTO exam_assignments (exam_id, examiner_id)
                    VALUES (?, ?)
                """, (exam_id, examiner_id))
                db.commit()
                flash("Examiner assigned successfully")
            except sqlite3.IntegrityError:
                flash("This examiner is already assigned to the examination")

        db.close()
        return redirect(url_for("assign_examiners", exam_id=exam_id))

    examiners = db.execute("""
        SELECT id, name, email, department
        FROM users
        WHERE role = 'examiner' AND status = 'active'
        ORDER BY name
    """).fetchall()

    assignments = db.execute("""
        SELECT exam_assignments.id, users.name, users.email
        FROM exam_assignments
        JOIN users ON exam_assignments.examiner_id = users.id
        WHERE exam_assignments.exam_id = ?
        ORDER BY users.name
    """, (exam_id,)).fetchall()

    db.close()

    return render_template(
        "admin/assign_examiners.html",
        exam=exam,
        examiners=examiners,
        assignments=assignments
    )


# Remove an examiner assignment
@app.route("/admin/assignments/<int:assignment_id>/delete", methods=["POST"])
def remove_examiner_assignment(assignment_id):
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    assignment = db.execute("""
        SELECT exam_id, examiner_id
        FROM exam_assignments
        WHERE id = ?
    """, (assignment_id,)).fetchone()

    if assignment is None:
        db.close()
        flash("Assignment not found")
        return redirect(url_for("manage_exams"))

    exam_id = assignment["exam_id"]

    # Keep assignments that already have examination slots
    existing_slot = db.execute("""
        SELECT id FROM slots
        WHERE exam_id = ? AND examiner_id = ?
        LIMIT 1
    """, (exam_id, assignment["examiner_id"])).fetchone()

    if existing_slot:
        flash("Cannot remove an examiner who has created slots for this examination")
    else:
        db.execute(
            "DELETE FROM exam_assignments WHERE id = ?",
            (assignment_id,)
        )
        db.commit()
        flash("Examiner assignment removed")

    db.close()

    return redirect(url_for("assign_examiners", exam_id=exam_id))




@app.route("/admin/exams/<int:exam_id>/publish",
           methods=["POST"])
def publish_exam(exam_id):

    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    exam = db.execute(
        "SELECT * FROM exams WHERE id = ?",
        (exam_id,)
    ).fetchone()

    if not exam:
        flash("Examination not found")

    else:
        action = request.form.get("action")
        current = exam["status"]

        if action == "slots" and current == "Draft":
            new_status = "Slot Creation"

        elif action == "booking" and current in (
            "Slot Creation", "Published"
        ):
            new_status = "Booking Open"

        elif action == "close" and current == "Booking Open":
            new_status = "Closed"

        else:
            new_status = None

        if new_status:
            db.execute(
                "UPDATE exams SET status = ? WHERE id = ?",
                (new_status, exam_id)
            )
            db.commit()
            flash("Examination status updated to " + new_status)
        else:
            flash("Invalid examination status change")

    db.close()
    return redirect(url_for("manage_exams"))



@app.route("/admin/exams/<int:exam_id>/publish-results",
           methods=["POST"])
def publish_results(exam_id):

    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    exam = db.execute("""
        SELECT * FROM exams WHERE id = ?
    """, (exam_id,)).fetchone()

    if not exam:
        db.close()
        flash("Examination not found")
        return redirect(url_for("manage_exams"))


    if exam["status"] != "Closed":
        db.close()
        flash("Close booking before publishing results")
        return redirect(url_for("manage_exams"))

    if exam["results_published"]:
        db.close()
        flash("Results already published")
        return redirect(url_for("manage_exams"))

    rubric_count = db.execute("""
        SELECT COUNT(*) AS total
        FROM rubrics
        WHERE exam_id = ?
    """, (exam_id,)).fetchone()["total"]

    booking_count = db.execute("""
        SELECT COUNT(*) AS total
        FROM bookings
        JOIN slots ON bookings.slot_id = slots.id
        WHERE slots.exam_id = ?
          AND bookings.status = 'Booked'
    """, (exam_id,)).fetchone()["total"]

    incomplete_count = db.execute("""
        SELECT COUNT(*) AS total
        FROM bookings
        JOIN slots ON bookings.slot_id = slots.id
        WHERE slots.exam_id = ?
          AND bookings.status = 'Booked'
          AND (
              SELECT COUNT(*)
              FROM evaluations
              JOIN rubrics
                ON evaluations.rubric_id = rubrics.id
              WHERE evaluations.booking_id = bookings.id
                AND rubrics.exam_id = ?
          ) < ?
    """, (exam_id, exam_id, rubric_count)).fetchone()["total"]

    if rubric_count == 0:
        flash("Add rubrics before publishing results")

    elif booking_count == 0:
        flash("No student bookings found")

    elif incomplete_count > 0:
        flash("All booked students must be evaluated first")

    else:
        db.execute("""
            UPDATE exams
            SET results_published = 1,
                status = 'Completed'
            WHERE id = ?
        """, (exam_id,))

        db.commit()
        flash("Results published successfully")

    db.close()

    return redirect(url_for("manage_exams"))



@app.route("/admin/bookings")
def admin_bookings():

    if session.get("role") != "admin":
        return redirect(url_for("login"))

    search = request.args.get("search", "").strip()

    db = get_db()

    bookings = db.execute("""
        SELECT
            bookings.id,
            bookings.slot_id,
            bookings.status,
            users.name AS student_name,
            users.email AS student_email,
            exams.name AS exam_name,
            courses.name AS course_name,
            slots.slot_date,
            slots.start_time,
            slots.end_time,
            examiner.name AS examiner_name
        FROM bookings
        JOIN users
            ON bookings.student_id = users.id
        JOIN slots
            ON bookings.slot_id = slots.id
        JOIN exams
            ON slots.exam_id = exams.id
        JOIN courses
            ON exams.course_id = courses.id
        JOIN users AS examiner
            ON slots.examiner_id = examiner.id
        WHERE users.name LIKE ?
           OR exams.name LIKE ?
           OR examiner.name LIKE ?
           OR CAST(bookings.id AS TEXT) LIKE ?
        ORDER BY slots.slot_date, slots.start_time
    """, tuple(["%" + search + "%"] * 4)).fetchall()

    db.close()

    return render_template(
        "admin/bookings.html",
        bookings=bookings,
        search=search
    )



@app.route("/admin/bookings/<int:booking_id>/reschedule",
           methods=["GET", "POST"])
def reschedule_booking(booking_id):

    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    booking = db.execute("""
        SELECT bookings.id, bookings.slot_id,
               slots.exam_id, bookings.status
        FROM bookings
        JOIN slots ON bookings.slot_id = slots.id
        WHERE bookings.id = ?
    """, (booking_id,)).fetchone()

    if not booking or booking["status"] != "Booked":
        db.close()
        flash("Active booking not found")
        return redirect(url_for("admin_bookings"))

    slots = db.execute("""
        SELECT slots.id, slots.slot_date,
               slots.start_time, slots.end_time,
               users.name AS examiner_name,
               slots.capacity,
               (SELECT COUNT(*)
                FROM bookings
                WHERE bookings.slot_id = slots.id
                  AND bookings.status = 'Booked') AS booked_count
        FROM slots
        JOIN users ON slots.examiner_id = users.id
        WHERE slots.exam_id = ?
          AND slots.status = 'Available'
          AND slots.slot_date >= ?
          AND slots.id != ?
        ORDER BY slots.slot_date, slots.start_time
    """, (booking["exam_id"], date.today().isoformat(),
          booking["slot_id"])).fetchall()

    if request.method == "POST":
        new_slot_id = request.form.get("slot_id", type=int)

        selected_slot = next(
            (slot for slot in slots
             if slot["id"] == new_slot_id
             and slot["booked_count"] < slot["capacity"]),
            None
        )

        if not selected_slot:
            flash("Please select an available slot")
        else:
            db.execute("""
                UPDATE bookings
                SET slot_id = ?
                WHERE id = ?
            """, (new_slot_id, booking_id))

            db.commit()
            db.close()

            flash("Booking rescheduled successfully")
            return redirect(url_for("admin_bookings"))

    db.close()

    return render_template(
        "admin/reschedule.html",
        booking=booking,
        slots=slots
    )


@app.route("/admin/slots/<int:slot_id>/change-examiner",
           methods=["GET", "POST"])
def change_slot_examiner(slot_id):

    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    slot = db.execute("""
        SELECT slots.*, exams.name AS exam_name
        FROM slots
        JOIN exams ON slots.exam_id = exams.id
        WHERE slots.id = ?
    """, (slot_id,)).fetchone()

    if not slot:
        db.close()
        flash("Slot not found")
        return redirect(url_for("admin_bookings"))

    examiners = db.execute("""
        SELECT users.id, users.name
        FROM users
        JOIN exam_assignments
            ON users.id = exam_assignments.examiner_id
        WHERE exam_assignments.exam_id = ?
          AND users.role = 'examiner'
          AND users.status = 'active'
        ORDER BY users.name
    """, (slot["exam_id"],)).fetchall()

    if request.method == "POST":

        examiner_id = request.form.get("examiner_id", type=int)

        valid_examiner = any(
            examiner["id"] == examiner_id
            for examiner in examiners
        )

        if not valid_examiner:
            flash("Please select a valid examiner")

        elif examiner_id == slot["examiner_id"]:
            flash("This examiner is already assigned to the slot")

        else:
            overlap = db.execute("""
                SELECT id
                FROM slots
                WHERE examiner_id = ?
                  AND slot_date = ?
                  AND start_time < ?
                  AND end_time > ?
                  AND id != ?
                  AND status != 'Cancelled'
            """, (
                examiner_id,
                slot["slot_date"],
                slot["end_time"],
                slot["start_time"],
                slot_id
            )).fetchone()

            if overlap:
                flash("Examiner already has a slot at this time")

            else:
                db.execute("""
                    UPDATE slots
                    SET examiner_id = ?
                    WHERE id = ?
                """, (examiner_id, slot_id))

                db.commit()
                db.close()

                flash("Examiner changed successfully")
                return redirect(url_for("admin_bookings"))

    db.close()

    return render_template(
        "admin/change_examiner.html",
        slot=slot,
        examiners=examiners
    )


@app.route("/admin/slots")
def admin_slots():

    if session.get("role") != "admin":
        return redirect(url_for("login"))

    db = get_db()

    slots = db.execute("""
        SELECT
        slots.id,
        exams.name AS exam_name,
        courses.name AS subject_name,
        users.name AS examiner_name,
        slots.slot_date,
        slots.start_time,
        slots.end_time,
        slots.capacity,
        slots.status,
        COUNT(bookings.id) AS booked_count
        FROM slots
        JOIN exams ON slots.exam_id = exams.id
        JOIN courses ON exams.course_id = courses.id
        JOIN users ON slots.examiner_id = users.id
        LEFT JOIN bookings
            ON slots.id = bookings.slot_id
            AND bookings.status = 'Booked'
        GROUP BY slots.id
        ORDER BY slots.slot_date, slots.start_time
    """).fetchall()

    db.close()

    return render_template(
        "admin/slots.html",
        slots=slots
    )


# Examiner dashboard
@app.route("/examiner/dashboard")
def examiner_dashboard():
    if session.get("role") != "examiner":
        return redirect(url_for("login"))

    db = get_db()
    examiner = db.execute(
        "SELECT status FROM users WHERE id = ? AND role = 'examiner'",
        (session["user_id"],)
    ).fetchone()
    db.close()

    if examiner is None or examiner["status"] != "active":
        session.clear()
        flash("Your examiner account is not active")
        return redirect(url_for("login"))

    return render_template("examiner/dashboard.html")


# Examiner views assigned examinations
@app.route("/examiner/exams")
def examiner_exams():
    if session.get("role") != "examiner":
        return redirect(url_for("login"))

    db = get_db()

    exams = db.execute("""
        SELECT exams.*, courses.name AS course_name
        FROM exams
        JOIN courses ON exams.course_id = courses.id
        JOIN exam_assignments
            ON exams.id = exam_assignments.exam_id
        WHERE exam_assignments.examiner_id = ?
        ORDER BY exams.id DESC
    """, (session["user_id"],)).fetchall()

    db.close()

    return render_template("examiner/exams.html", exams=exams)


# Examiner creates and views slots
@app.route("/examiner/exams/<int:exam_id>/slots", methods=["GET", "POST"])
def examiner_slots(exam_id):
    if session.get("role") != "examiner":
        return redirect(url_for("login"))

    db = get_db()
    examiner_id = session["user_id"]

    exam = db.execute("""
        SELECT exams.*
        FROM exams
        JOIN exam_assignments
            ON exams.id = exam_assignments.exam_id
        WHERE exams.id = ?
          AND exam_assignments.examiner_id = ?
    """, (exam_id, examiner_id)).fetchone()

    if exam is None:
        db.close()
        flash("You are not assigned to this examination")
        return redirect(url_for("examiner_exams"))

    today = date.today().isoformat()

    if request.method == "POST":
        slot_date = request.form["slot_date"]
        start_time = request.form["start_time"]
        end_time = request.form["end_time"]
        capacity = int(request.form["capacity"])

        
        if exam["status"] != "Slot Creation":
            flash("Slot creation is not open")

        elif not (exam["slot_start"] <= today <= exam["slot_end"]):
            flash("Slot creation is currently closed")

        elif today >= exam["booking_start"]:
            flash("Cannot create slots after booking starts")

        elif slot_date < today:
            flash("Cannot create slots in the past")

        elif start_time >= end_time or capacity <= 0:
            flash("Invalid slot time or capacity")

        else:
            start = datetime.strptime(start_time, "%H:%M")
            end = datetime.strptime(end_time, "%H:%M")

            duration = (end - start).total_seconds() / 60

            if duration != exam["duration"]:
                flash("Slot duration must match examination duration")

            else:
                overlapping_slot = db.execute("""
                    SELECT id FROM slots
                    WHERE examiner_id = ?
                      AND slot_date = ?
                      AND status = 'Available'
                      AND start_time < ?
                      AND end_time > ?
                    LIMIT 1
                """, (
                    examiner_id,
                    slot_date,
                    end_time,
                    start_time
                )).fetchone()

                if overlapping_slot:
                    flash("You already have a slot during this time")

                else:
                    db.execute("""
                        INSERT INTO slots
                        (exam_id, examiner_id, slot_date,
                         start_time, end_time, capacity)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        exam_id, examiner_id, slot_date,
                        start_time, end_time, capacity
                    ))

                    db.commit()
                    flash("Slot created successfully")


        db.close()
        return redirect(url_for("examiner_slots", exam_id=exam_id))

    slots = db.execute("""
        SELECT *
        FROM slots
        WHERE exam_id = ? AND examiner_id = ?
        ORDER BY slot_date, start_time
    """, (exam_id, examiner_id)).fetchall()

    db.close()

    return render_template(
        "examiner/slots.html",
        exam=exam,
        slots=slots,
        today=today
    )




# Examiner edits or deletes a slot

@app.route("/examiner/slots/<int:slot_id>/<action>", methods=["POST"])
def update_examiner_slot(slot_id, action):

    if session.get("role") != "examiner":
        return redirect(url_for("login"))

    db = get_db()

    slot = db.execute("""
        SELECT slots.*, exams.booking_start,
               exams.slot_start, exams.slot_end,
               exams.status AS exam_status,
               exams.duration
        FROM slots
        JOIN exams ON slots.exam_id = exams.id
        WHERE slots.id = ?
          AND slots.examiner_id = ?
    """, (slot_id, session["user_id"])).fetchone()

    if not slot:
        db.close()
        flash("Slot not found")
        return redirect(url_for("examiner_exams"))

    exam_id = slot["exam_id"]
    today = date.today().isoformat()

    if slot["exam_status"] != "Slot Creation":
        flash("Slot modification is not open")

    elif today >= slot["booking_start"]:
        flash("Slots cannot be modified after booking starts")

    elif not (slot["slot_start"] <= today <= slot["slot_end"]):
        flash("Slot modification period is closed")

    elif action == "edit":

        slot_date = request.form["slot_date"]
        start_time = request.form["start_time"]
        end_time = request.form["end_time"]
        capacity = int(request.form["capacity"])

        if slot_date < today or start_time >= end_time or capacity <= 0:
            flash("Invalid slot details")

        else:
            start = datetime.strptime(start_time, "%H:%M")
            end = datetime.strptime(end_time, "%H:%M")

            duration = (end - start).total_seconds() / 60

            if duration != slot["duration"]:
                flash("Slot duration must match examination duration")

            else:
                overlap = db.execute("""
                    SELECT id
                    FROM slots
                    WHERE examiner_id = ?
                      AND slot_date = ?
                      AND id != ?
                      AND status = 'Available'
                      AND start_time < ?
                      AND end_time > ?
                    LIMIT 1
                """, (
                    session["user_id"],
                    slot_date,
                    slot_id,
                    end_time,
                    start_time
                )).fetchone()

                if overlap:
                    flash("You already have a slot during this time")

                else:
                    db.execute("""
                        UPDATE slots
                        SET slot_date = ?,
                            start_time = ?,
                            end_time = ?,
                            capacity = ?
                        WHERE id = ?
                    """, (
                        slot_date,
                        start_time,
                        end_time,
                        capacity,
                        slot_id
                    ))

                    db.commit()
                    flash("Slot updated successfully")

    elif action == "delete":

        db.execute(
            "DELETE FROM slots WHERE id = ?",
            (slot_id,)
        )
        db.commit()
        flash("Slot deleted successfully")

    else:
        flash("Invalid action")

    db.close()

    return redirect(url_for("examiner_slots", exam_id=exam_id))


@app.route("/examiner/exams/<int:exam_id>/students")
def examiner_students(exam_id):

    if session.get("role") != "examiner":
        return redirect(url_for("login"))

    db = get_db()
    examiner_id = session["user_id"]

    exam = db.execute("""
        SELECT exams.*
        FROM exams
        JOIN exam_assignments
            ON exams.id = exam_assignments.exam_id
        WHERE exams.id = ?
          AND exam_assignments.examiner_id = ?
    """, (exam_id, examiner_id)).fetchone()

    if not exam:
        db.close()
        flash("Examination not assigned to you")
        return redirect(url_for("examiner_exams"))

    students = db.execute("""
        SELECT
            bookings.id AS booking_id,
            users.name AS student_name,
            users.email,
            slots.slot_date,
            slots.start_time,
            slots.end_time
        FROM bookings
        JOIN users
            ON bookings.student_id = users.id
        JOIN slots
            ON bookings.slot_id = slots.id
        WHERE slots.exam_id = ?
          AND slots.examiner_id = ?
          AND bookings.status = 'Booked'
        ORDER BY slots.slot_date, slots.start_time
    """, (exam_id, examiner_id)).fetchall()

    db.close()

    return render_template(
        "examiner/students.html",
        exam=exam,
        students=students
    )


@app.route("/examiner/bookings/<int:booking_id>/evaluate", methods=["GET", "POST"])
def evaluate_student(booking_id):

    if session.get("role") != "examiner":
        return redirect(url_for("login"))

    db = get_db()
    examiner_id = session["user_id"]

    booking = db.execute("""
        SELECT bookings.id, users.name AS student_name,
               exams.id AS exam_id, exams.name AS exam_name,
               exams.max_marks, exams.results_published
        FROM bookings
        JOIN users ON bookings.student_id = users.id
        JOIN slots ON bookings.slot_id = slots.id
        JOIN exams ON slots.exam_id = exams.id
        WHERE bookings.id = ?
          AND slots.examiner_id = ?
          AND bookings.status = 'Booked'
    """, (booking_id, examiner_id)).fetchone()

    if not booking:
        db.close()
        flash("Booking not found or access denied")
        return redirect(url_for("examiner_exams"))

    
    if booking["results_published"]:
        db.close()
        flash("Results are published. Evaluation is locked.")
        return redirect(url_for(
            "examiner_students",
            exam_id=booking["exam_id"]
        ))


    rubrics = db.execute("""
        SELECT * FROM rubrics
        WHERE exam_id = ?
        ORDER BY id
    """, (booking["exam_id"],)).fetchall()

    existing = db.execute("""
        SELECT * FROM evaluations
        WHERE booking_id = ?
    """, (booking_id,)).fetchall()

    existing_marks = {
        row["rubric_id"]: row for row in existing
    }

    if request.method == "POST":

        if not rubrics:
            flash("No rubrics configured for this examination")

        else:
            entries = []
            total = 0

            try:
                for rubric in rubrics:
                    marks = float(
                        request.form.get(
                            "marks_" + str(rubric["id"]), ""
                        )
                    )

                    if marks < 0 or marks > rubric["max_marks"]:
                        raise ValueError("Marks outside allowed range")

                    remarks = request.form.get(
                        "remarks_" + str(rubric["id"]), ""
                    ).strip()

                    entries.append((rubric["id"], marks, remarks))
                    total += marks

                if total > booking["max_marks"]:
                    raise ValueError("Total exceeds exam maximum marks")

                for rubric_id, marks, remarks in entries:
                    db.execute("""
                        INSERT INTO evaluations
                            (booking_id, rubric_id, marks, remarks)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(booking_id, rubric_id)
                        DO UPDATE SET
                            marks = excluded.marks,
                            remarks = excluded.remarks
                    """, (booking_id, rubric_id, marks, remarks))

                db.commit()
                db.close()

                flash("Evaluation saved successfully")
                return redirect(url_for(
                    "examiner_students",
                    exam_id=booking["exam_id"]
                ))

            except (ValueError, TypeError):
                flash("Enter valid marks for every criterion")

    db.close()

    return render_template(
        "examiner/evaluate.html",
        booking=booking,
        rubrics=rubrics,
        existing_marks=existing_marks
    )



@app.route("/student/dashboard")
def student_dashboard():
    if session.get("role") != "student":
        return redirect(url_for("login"))
    return render_template("student/dashboard.html")


@app.route("/student/profile", methods=["GET", "POST"])
def student_profile():

    if session.get("role") != "student":
        return redirect(url_for("login"))

    db = get_db()
    student_id = session["user_id"]

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        department = request.form.get("department", "").strip()

        if not name:
            flash("Name cannot be empty")

        else:
            db.execute("""
                UPDATE users
                SET name = ?, department = ?
                WHERE id = ? AND role = 'student'
            """, (name, department, student_id))

            db.commit()
            flash("Profile updated successfully")

        db.close()
        return redirect(url_for("student_profile"))

    student = db.execute("""
        SELECT id, name, email, department
        FROM users
        WHERE id = ? AND role = 'student'
    """, (student_id,)).fetchone()

    db.close()

    if not student:
        flash("Student profile not found")
        return redirect(url_for("student_dashboard"))

    return render_template(
        "student/profile.html",
        student=student
    )




@app.route("/student/exams")
def student_exams():

    if session.get("role") != "student":
        return redirect(url_for("login"))

    db = get_db()
    today = date.today().isoformat()
    search = request.args.get("search", "").strip()

    exams = db.execute("""
        SELECT exams.*, courses.name AS course_name
        FROM exams
        JOIN courses ON exams.course_id = courses.id
        WHERE exams.booking_start <= ?
          AND exams.booking_end >= ?
          AND exams.status = 'Booking Open'
          AND (
              exams.name LIKE ?
              OR courses.name LIKE ?
              OR exams.exam_type LIKE ?
          )
        ORDER BY exams.name
    """, (
        today,
        today,
        "%" + search + "%",
        "%" + search + "%",
        "%" + search + "%"
    )).fetchall()

    db.close()

    return render_template(
        "student/exams.html",
        exams=exams,
        search=search
    )



@app.route("/student/exams/<int:exam_id>/slots")
def student_slots(exam_id):

    if session.get("role") != "student":
        return redirect(url_for("login"))

    db = get_db()
    today = date.today().isoformat()

    exam = db.execute("""
        SELECT * FROM exams
        WHERE id = ?
          AND exams.status = 'Booking Open'
          AND booking_start <= ?
          AND booking_end >= ?
    """, (exam_id, today, today)).fetchone()

    if not exam:
        db.close()
        flash("Examination is not available for booking")
        return redirect(url_for("student_exams"))

    slots = db.execute("""
        SELECT slots.*, users.name AS examiner_name,
               slots.capacity - COUNT(bookings.id) AS available_seats
        FROM slots
        JOIN users ON slots.examiner_id = users.id
        LEFT JOIN bookings
            ON slots.id = bookings.slot_id
            AND bookings.status = 'Booked'
        WHERE slots.exam_id = ?
          AND slots.status = 'Available'
          AND slots.slot_date >= ?
        GROUP BY slots.id
        HAVING available_seats > 0
        ORDER BY slots.slot_date, slots.start_time
    """, (exam_id, today)).fetchall()

    db.close()

    return render_template(
        "student/slots.html",
        exam=exam,
        slots=slots
    )


@app.route("/student/slots/<int:slot_id>/book", methods=["POST"])
def book_slot(slot_id):

    if session.get("role") != "student":
        return redirect(url_for("login"))

    student_id = session["user_id"]
    today = date.today().isoformat()

    db = get_db()

    try:
        db.execute("BEGIN IMMEDIATE")

        slot = db.execute("""
            SELECT slots.*, exams.booking_start,
                   exams.booking_end, exams.status AS exam_status
            FROM slots
            JOIN exams ON slots.exam_id = exams.id
            WHERE slots.id = ?
        """, (slot_id,)).fetchone()

        if not slot:
            flash("Slot not found")

        elif slot["exam_status"] != "Booking Open":
            flash("Examination is not open for booking")

        elif not (slot["booking_start"] <= today <= slot["booking_end"]):
            flash("Booking period is closed")

        elif slot["slot_date"] < today:
            flash("Cannot book a past slot")

        elif slot["status"] != "Available":
            flash("Slot is not available")

        else:
            existing = db.execute("""
                SELECT bookings.id
                FROM bookings
                JOIN slots ON bookings.slot_id = slots.id
                WHERE bookings.student_id = ?
                  AND slots.exam_id = ?
                  AND bookings.status = 'Booked'
            """, (student_id, slot["exam_id"])).fetchone()

            booked_count = db.execute("""
                SELECT COUNT(*) AS total
                FROM bookings
                WHERE slot_id = ?
                  AND status = 'Booked'
            """, (slot_id,)).fetchone()["total"]

            if existing:
                flash("You have already booked this examination")

            elif booked_count >= slot["capacity"]:
                flash("Slot is full")

            else:
                db.execute("""
                    INSERT INTO bookings
                    (student_id, slot_id, booking_date, status)
                    VALUES (?, ?, ?, 'Booked')
                """, (student_id, slot_id, today))

                flash("Slot booked successfully")

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

    return redirect(url_for("student_exams"))



@app.route("/student/bookings")
def student_bookings():

    if session.get("role") != "student":
        return redirect(url_for("login"))

    db = get_db()

    bookings = db.execute("""
        SELECT
            bookings.id,
            bookings.booking_date,
            bookings.status,
            exams.name AS exam_name,
            courses.name AS course_name,
            slots.slot_date,
            slots.start_time,
            slots.end_time,
            users.name AS examiner_name
        FROM bookings
        JOIN slots ON bookings.slot_id = slots.id
        JOIN exams ON slots.exam_id = exams.id
        JOIN courses ON exams.course_id = courses.id
        JOIN users ON slots.examiner_id = users.id
        WHERE bookings.student_id = ?
        ORDER BY slots.slot_date DESC, slots.start_time
    """, (session["user_id"],)).fetchall()

    db.close()

    return render_template(
        "student/bookings.html",
        bookings=bookings,
        today=date.today().isoformat()
    )



@app.route("/student/bookings/<int:booking_id>/cancel",
           methods=["POST"])
def cancel_booking(booking_id):

    if session.get("role") != "student":
        return redirect(url_for("login"))

    db = get_db()
    today = date.today().isoformat()

    booking = db.execute("""
        SELECT bookings.id, bookings.status,
               slots.slot_date, exams.booking_end,
               exams.status AS exam_status
        FROM bookings
        JOIN slots ON bookings.slot_id = slots.id
        JOIN exams ON slots.exam_id = exams.id
        WHERE bookings.id = ?
          AND bookings.student_id = ?
    """, (booking_id, session["user_id"])).fetchone()

    if not booking:
        flash("Booking not found")

    elif booking["status"] != "Booked":
        flash("This booking is already cancelled or inactive")

    elif today > booking["booking_end"]:
        flash("Booking cancellation period has ended")

    elif booking["slot_date"] < today:
        flash("Cannot cancel a past examination slot")

    elif booking["exam_status"] != "Booking Open":
        flash("Cancellation is not available for this examination")

    else:
        db.execute("""
            UPDATE bookings
            SET status = 'Cancelled'
            WHERE id = ?
        """, (booking_id,))

        db.commit()
        flash("Booking cancelled successfully")

    db.close()

    return redirect(url_for("student_bookings"))



@app.route("/student/results")
def student_results():

    if session.get("role") != "student":
        return redirect(url_for("login"))

    db = get_db()

    results = db.execute("""
        SELECT
            exams.name AS exam_name,
            courses.name AS course_name,
            exams.max_marks,
            bookings.id AS booking_id,
            COALESCE(SUM(evaluations.marks), 0) AS total_marks
        FROM bookings
        JOIN slots ON bookings.slot_id = slots.id
        JOIN exams ON slots.exam_id = exams.id
        JOIN courses ON exams.course_id = courses.id
        LEFT JOIN evaluations
            ON bookings.id = evaluations.booking_id
        WHERE bookings.student_id = ?
          AND bookings.status = 'Booked'
          AND exams.results_published = 1
        GROUP BY bookings.id
        ORDER BY exams.name
    """, (session["user_id"],)).fetchall()

    db.close()

    return render_template(
        "student/results.html",
        results=results
    )



@app.route("/student/results/<int:booking_id>")
def student_result_details(booking_id):

    if session.get("role") != "student":
        return redirect(url_for("login"))

    db = get_db()

    booking = db.execute("""
        SELECT exams.name AS exam_name
        FROM bookings
        JOIN slots ON bookings.slot_id = slots.id
        JOIN exams ON slots.exam_id = exams.id
        WHERE bookings.id = ?
          AND bookings.student_id = ?
          AND bookings.status = 'Booked'
          AND exams.results_published = 1
    """, (booking_id, session["user_id"])).fetchone()

    if not booking:
        db.close()
        flash("Result not available")
        return redirect(url_for("student_results"))

    feedback = db.execute("""
        SELECT rubrics.criterion,
               rubrics.max_marks,
               rubrics.weightage,
               evaluations.marks,
               evaluations.remarks
        FROM evaluations
        JOIN rubrics ON evaluations.rubric_id = rubrics.id
        WHERE evaluations.booking_id = ?
        ORDER BY rubrics.id
    """, (booking_id,)).fetchall()

    db.close()

    return render_template(
        "student/result_details.html",
        booking=booking,
        feedback=feedback
    )




if __name__ == "__main__":
    init_db()
    app.run(debug=True , port=5001)
