from model import *
from flask import Flask, flash, request, jsonify, redirect, url_for, render_template
from datetime import datetime, date

app = Flask(
    __name__,
    template_folder="../frontend/templates",
    static_folder="../frontend/static"
)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///exam.db"
app.config["SECRET_KEY"] = "simple_secret_key"

db.init_app(app)


@app.route("/")
def home():
    return redirect(url_for("login"))


# ________________________ Authentication ________________________ #

@app.route("/api/register", methods=["POST", "GET"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        role = request.form.get("role", "student")
        phone_no = request.form.get("phone_no", "0000000000")
        department = request.form.get("department", "General")

        if not username or not email or not password:
            flash("Missing required fields")
            return redirect(url_for("register"))

        if role == "admin":
            flash("Admin registration is not allowed")
            return redirect(url_for("register"))

        existing = User.query.filter((User.username == username) | (User.email == email)).first()
        if existing:
            flash("Username or Email already exists")
            return redirect(url_for("register"))

        approved = True if role == "student" else False
        new_user = User(
            username=username,
            role=role,
            email=email,
            password=password,
            phone_no=phone_no,
            approved=approved
        )
        db.session.add(new_user)
        db.session.commit()

        if role == "examiner":
            profile = ExaminerProfile(id=new_user.id, department=department, status="Pending")
            db.session.add(profile)
            db.session.commit()

        flash("Registered successfully! Please login.")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/api/login", methods=["POST", "GET"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        user = User.query.filter_by(email=email).first()

        if user and user.password == password:
            if user.role == "admin":
                return redirect(url_for("admin_dash"))

            if user.role == "examiner":
                if not user.approved:
                    flash("Examiner account is waiting for Admin approval!")
                    return redirect(url_for("login"))
                return redirect(url_for("examiner_dash", examiner_id=user.id))

            if user.role == "student":
                return redirect(url_for("student_dash", id=user.id))

        flash("Invalid email or password")
        return redirect(url_for("login"))

    return render_template("login.html")


# ________________________ Admin Features ________________________ #

@app.route("/admin/dash", methods=["GET"])
def admin_dash():
    q = request.args.get("q", "").strip()

    examiners = User.query.filter_by(role="examiner").all()
    students = User.query.filter_by(role="student").all()
    examinations = Examination.query.all()
    bookings = Booking.query.all()
    courses = Course.query.all()
    slots = ExaminationSlot.query.all()

    search_results = None
    if q:
        s_users = User.query.filter(
            (User.username.ilike(f"%{q}%")) | (User.id == (int(q) if q.isdigit() else -1))
        ).all()
        s_exams = Examination.query.filter(
            (Examination.ex_name.ilike(f"%{q}%")) | (Examination.id == (int(q) if q.isdigit() else -1))
        ).all()
        s_bookings = Booking.query.filter(
            Booking.id == (int(q) if q.isdigit() else -1)
        ).all()
        search_results = {"users": s_users, "exams": s_exams, "bookings": s_bookings, "q": q}

    return render_template(
        "admin_dash.html",
        examinations=examinations,
        slots=slots,
        courses=courses,
        bookings=bookings,
        students=students,
        examiners=examiners,
        search_results=search_results
    )


@app.route("/api/admin/add_course", methods=["POST"])
def add_course():
    c_code = request.form.get("code")
    c_name = request.form.get("name")
    description = request.form.get("description")
    status = request.form.get("status", "Active")

    course = Course.query.filter_by(c_code=c_code).first()
    if course:
        flash("Course already exists")
        return redirect(url_for("admin_dash"))

    new_course = Course(c_code=c_code, c_name=c_name, description=description, status=status)
    db.session.add(new_course)
    db.session.commit()
    flash("Course created by Admin")
    return redirect(url_for("admin_dash"))


@app.route("/api/admin/edit_course/<int:course_id>", methods=["POST"])
def edit_course(course_id):
    course = db.session.get(Course, course_id)
    if course:
        course.c_code = request.form.get("code", course.c_code)
        course.c_name = request.form.get("name", course.c_name)
        course.description = request.form.get("description", course.description)
        course.status = request.form.get("status", course.status)
        db.session.commit()
        flash("Course updated")
    return redirect(url_for("admin_dash"))


@app.route("/api/admin/delete_course", methods=["POST"])
def delete_course():
    c_code = request.form.get("code")
    course = Course.query.filter_by(c_code=c_code).first()
    if course:
        db.session.delete(course)
        db.session.commit()
        flash("Course deleted")
    else:
        flash("Course not found")
    return redirect(url_for("admin_dash"))


@app.route("/api/admin/approve_examiner/<int:user_id>", methods=["POST"])
def approve_examiner(user_id):
    examiner = db.session.get(User, user_id)
    if examiner and examiner.role == "examiner":
        examiner.approved = not examiner.approved
        if examiner.profile:
            examiner.profile.status = "Approved" if examiner.approved else "Deactivated"
        db.session.commit()
        flash("Examiner status updated!")
    return redirect(url_for("admin_dash"))


@app.route("/api/admin/examinations")
def manage_examination():
    exams = Examination.query.all()
    courses = Course.query.all()
    slots = ExaminationSlot.query.all()
    examiners = User.query.filter_by(role="examiner", approved=True).all()
    bookings = Booking.query.all()
    return render_template(
        "admin_examtion.html",
        exams=exams,
        courses=courses,
        slots=slots,
        examiners=examiners,
        bookings=bookings
    )


@app.route("/api/admin/create_exam", methods=["POST"])
def create_examination():
    course_id = request.form.get("course_id", type=int)
    exam_name = request.form.get("exam_name")
    exam_type = request.form.get("exam_type", "Assessment")
    duration = request.form.get("duration", type=int)
    max_marks = request.form.get("max_marks", type=int)

    slot_start = datetime.strptime(request.form.get("slot_start"), "%Y-%m-%d").date()
    slot_end = datetime.strptime(request.form.get("slot_end"), "%Y-%m-%d").date()
    booking_start = datetime.strptime(request.form.get("booking_start"), "%Y-%m-%d").date()
    booking_end = datetime.strptime(request.form.get("booking_end"), "%Y-%m-%d").date()
    status = request.form.get("status", "Slot Creation")

    if slot_end < slot_start or booking_end < booking_start:
        flash("Invalid start and end dates")
        return redirect(url_for("manage_examination"))

    exam = Examination(
        course_id=course_id,
        ex_name=exam_name,
        type=exam_type,
        duration=duration,
        max_mark=max_marks,
        slot_start=slot_start,
        slot_end=slot_end,
        booking_start=booking_start,
        booking_end=booking_end,
        status=status,
        slot_booking_open=True
    )
    db.session.add(exam)
    db.session.commit()
    flash("Examination created successfully!")
    return redirect(url_for("manage_examination"))


@app.route("/api/admin/examinations/<int:exam_id>/update", methods=["POST"])
def update_examination(exam_id):
    exam = db.session.get(Examination, exam_id)
    if exam:
        exam.ex_name = request.form.get("exam_name", exam.ex_name)
        exam.duration = request.form.get("duration", type=int)
        exam.max_mark = request.form.get("max_marks", type=int)
        exam.status = request.form.get("status", exam.status)
        db.session.commit()
        flash("Examination updated")
    return redirect(url_for("manage_examination"))


@app.route("/api/admin/examinations/<int:exam_id>/delete", methods=["POST"])
def delete_examination(exam_id):
    exam = db.session.get(Examination, exam_id)
    if exam:
        db.session.delete(exam)
        db.session.commit()
        flash("Examination removed")
    return redirect(url_for("manage_examination"))


@app.route("/api/admin/examinations/<int:exam_id>/toggle", methods=["POST"])
def toogle_exam_slot(exam_id):
    exam = db.session.get(Examination, exam_id)
    if exam:
        exam.slot_booking_open = not exam.slot_booking_open
        db.session.commit()
        flash("Examiner Slot Creation toggled!")
    return redirect(url_for("manage_examination"))


@app.route("/api/admin/slots/<int:slot_id>/toggle-booking", methods=["POST"])
def toogle_slot_booking(slot_id):
    slot = db.session.get(ExaminationSlot, slot_id)
    if slot:
        slot.booking_status = not slot.booking_status
        db.session.commit()
        flash("Student Slot Booking toggled!")
    return redirect(url_for("manage_examination"))


@app.route("/api/admin/slots/<int:slot_id>/change", methods=["POST"])
def change_examiner(slot_id):
    slot = db.session.get(ExaminationSlot, slot_id)
    examiner_id = request.form.get("examiner_id", type=int)
    if slot and examiner_id:
        slot.examiner_id = examiner_id
        db.session.commit()
        flash("Examiner reassigned for slot")
    return redirect(url_for("manage_examination"))


@app.route("/api/admin/bookings/<int:booking_id>/reschedule", methods=["POST"])
def reschedule_booking(booking_id):
    booking = db.session.get(Booking, booking_id)
    new_slot_id = request.form.get("new_slot_id", type=int)
    new_slot = db.session.get(ExaminationSlot, new_slot_id)

    if booking and new_slot and new_slot.available_seat > 0:
        old_slot = booking.slot
        old_slot.available_seat += 1
        if old_slot.status == "Closed":
            old_slot.status = "Available"

        booking.slot_id = new_slot.id
        new_slot.available_seat -= 1
        if new_slot.available_seat == 0:
            new_slot.status = "Closed"

        db.session.commit()
        flash("Booking rescheduled!")
    else:
        flash("Cannot reschedule to selected slot")
    return redirect(url_for("manage_examination"))


@app.route("/api/admin/create_rubric", methods=["POST"])
def create_rubric():
    exam_id = request.form.get("exam_id", type=int)
    criterion_name = request.form.get("criterion_name")
    max_mark = request.form.get("max_mark", type=int)
    weightage = request.form.get("weightage", type=float)
    description = request.form.get("description")

    existing = ExaminationRubric.query.filter_by(exam_id=exam_id).first()
    if existing:
        existing.criterion_name = criterion_name
        existing.max_mark = max_mark
        existing.weightage = weightage
        existing.description = description
        flash("Rubric updated!")
    else:
        exam_rubric = ExaminationRubric(
            exam_id=exam_id,
            criterion_name=criterion_name,
            max_mark=max_mark,
            description=description,
            weightage=weightage
        )
        db.session.add(exam_rubric)
        flash("Rubric created!")

    db.session.commit()
    return redirect(url_for("manage_examination"))


# ________________________ Examiner Features ________________________ #

@app.route("/api/examiner/<int:examiner_id>/dashboard")
def examiner_dash(examiner_id):
    examiner = db.session.get(User, examiner_id)
    if not examiner or examiner.role != "examiner":
        return redirect(url_for("login"))

    if not examiner.approved:
        flash("Examiner is not approved yet.")
        return redirect(url_for("login"))

    all_open_exams = Examination.query.filter_by(slot_booking_open=True).all()
    created_slots = ExaminationSlot.query.filter_by(examiner_id=examiner_id).all()

    bookings = Booking.query.join(
        ExaminationSlot, Booking.slot_id == ExaminationSlot.id
    ).filter(
        ExaminationSlot.examiner_id == examiner_id,
        Booking.evalution_status != "Cancelled"
    ).all()

    pending_evaluations = [b for b in bookings if b.evalution_status == "Pending"]

    return render_template(
        "examiner_dashboard.html",
        examiner=examiner,
        all_open_exams=all_open_exams,
        created_slots=created_slots,
        bookings=bookings,
        total_booking=len(bookings),
        pending_count=len(pending_evaluations)
    )


@app.route("/api/examiner/<int:examiner_id>/create_slot", methods=["POST"])
def create_slot(examiner_id):
    exam_id = request.form.get("exam_id", type=int)
    slot_date = datetime.strptime(request.form.get("date"), "%Y-%m-%d").date()
    start_time = datetime.strptime(request.form.get("start_time"), "%H:%M").time()
    end_time = datetime.strptime(request.form.get("end_time"), "%H:%M").time()
    max_capacity = request.form.get("max_capacity", type=int)

    exam = db.session.get(Examination, exam_id)
    today = date.today()

    if not exam or not exam.slot_booking_open:
        flash("Slot creation is closed for this exam.")
        return redirect(url_for("examiner_dash", examiner_id=examiner_id))

    if exam.slot_start and exam.slot_end:
        if not (exam.slot_start <= today <= exam.slot_end):
            flash(f"Slots can only be created between {exam.slot_start} and {exam.slot_end}")
            return redirect(url_for("examiner_dash", examiner_id=examiner_id))

    slot = ExaminationSlot(
        exam_id=exam_id,
        examiner_id=examiner_id,
        date=slot_date,
        start_time=start_time,
        end_time=end_time,
        max_capacity=max_capacity,
        available_seat=max_capacity,
        status="Available",
        booking_status=True
    )
    db.session.add(slot)
    db.session.commit()
    flash("Examination slot created!")
    return redirect(url_for("examiner_dash", examiner_id=examiner_id))


@app.route("/api/examiner/<int:examiner_id>/update_slot/<int:slot_id>", methods=["POST"])
def update_slot(examiner_id, slot_id):
    slot = db.session.get(ExaminationSlot, slot_id)
    if slot and slot.examiner_id == examiner_id:
        if len(slot.bookings) > 0:
            flash("Cannot update slot after students have booked.")
        else:
            slot.date = datetime.strptime(request.form.get("date"), "%Y-%m-%d").date()
            slot.start_time = datetime.strptime(request.form.get("start_time"), "%H:%M").time()
            slot.end_time = datetime.strptime(request.form.get("end_time"), "%H:%M").time()
            new_cap = request.form.get("max_capacity", type=int)
            slot.max_capacity = new_cap
            slot.available_seat = new_cap
            db.session.commit()
            flash("Slot updated!")
    return redirect(url_for("examiner_dash", examiner_id=examiner_id))


@app.route("/api/examiner/<int:examiner_id>/evaluate/<int:booking_id>", methods=["POST"])
def evaluate_student(examiner_id, booking_id):
    booking = db.session.get(Booking, booking_id)
    if booking and booking.slot.examiner_id == examiner_id:
        booking.marks = request.form.get("marks", type=int)
        booking.remarks = request.form.get("remarks", "")
        booking.evalution_status = "Completed"
        db.session.commit()
        flash("Evaluation submitted!")
    return redirect(url_for("examiner_dash", examiner_id=examiner_id))


# ________________________ Student Features ________________________ #

@app.route("/students/<int:id>", methods=["GET"])
def student_dash(id):
    student = db.session.get(User, id)
    if not student or student.role != "student":
        return redirect(url_for("login"))

    q = request.args.get("q", "").strip()
    if q:
        available_exams = Examination.query.filter(Examination.ex_name.ilike(f"%{q}%")).all()
    else:
        available_exams = Examination.query.all()

    available_slots = ExaminationSlot.query.filter_by(booking_status=True).all()
    student_bookings = Booking.query.filter_by(student_id=id).all()

    return render_template(
        "student_dashboard.html",
        student=student,
        available_exams=available_exams,
        available_slots=available_slots,
        student_bookings=student_bookings,
        today=date.today(),
        q=q
    )


@app.route("/students/<int:id>/edit_profile", methods=["POST"])
def edit_student_profile(id):
    student = db.session.get(User, id)
    if student and student.role == "student":
        student.username = request.form.get("username", student.username)
        student.phone_no = request.form.get("phone_no", student.phone_no)
        new_password = request.form.get("password")
        if new_password:
            student.password = new_password
        db.session.commit()
        flash("Profile updated successfully!")
    return redirect(url_for("student_dash", id=id))

@app.route("/students/<int:id>/book/<int:slot_id>", methods=["POST"])
def book_slot(id, slot_id):
    slot = db.session.get(ExaminationSlot, slot_id)
    today = date.today()

    if not slot or not slot.booking_status or slot.available_seat <= 0:
        flash("Slot is closed or full.")
        return redirect(url_for("student_dash", id=id))

    exam = slot.examination
    if exam.booking_start and exam.booking_end:
        if not (exam.booking_start <= today <= exam.booking_end):
            flash(f"Booking is only open from {exam.booking_start} to {exam.booking_end}")
            return redirect(url_for("student_dash", id=id))

    existing_bookings = Booking.query.join(
        ExaminationSlot, Booking.slot_id == ExaminationSlot.id
    ).filter(
        Booking.student_id == id,
        ExaminationSlot.exam_id == exam.id,
        Booking.evalution_status != "Cancelled"
    ).first()

    if existing_bookings:
        flash("You already have an active booking for this examination!")
        return redirect(url_for("student_dash", id=id))

    booking = Booking(
        student_id=id,
        slot_id=slot_id,
        booking_date=today,
        evalution_status="Pending"
    )
    slot.available_seat -= 1
    if slot.available_seat == 0:
        slot.status = "Closed"
        slot.booking_status = False

    db.session.add(booking)
    db.session.commit()
    flash("Slot booked successfully!")
    return redirect(url_for("student_dash", id=id))


@app.route("/students/<int:id>/cancel/<int:booking_id>", methods=["POST"])
def cancel_booking(id, booking_id):
    booking = db.session.get(Booking, booking_id)
    today = date.today()

    if booking and booking.student_id == id and booking.evalution_status == "Pending":
        exam = booking.slot.examination
        if exam.booking_end and today > exam.booking_end:
            flash("Cannot cancel booking after the booking deadline.")
            return redirect(url_for("student_dash", id=id))

        booking.evalution_status = "Cancelled"
        booking.slot.available_seat += 1
        booking.slot.status = "Available"
        booking.slot.booking_status = True
        db.session.commit()
        flash("Booking cancelled.")

    return redirect(url_for("student_dash", id=id))


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        admin = User.query.filter_by(role="admin").first()
        if not admin:
            user = User(
                email="admin1@gmail.com",
                password="123",
                username="admin1",
                role="admin",
                approved=True
            )
            db.session.add(user)
            db.session.commit()
            print("Default Admin created: admin1@gmail.com / 123")
        else:
            print("Admin already exists, please Login!")

    app.run(debug=True)