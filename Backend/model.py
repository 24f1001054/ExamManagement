from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timezone, time, date

db = SQLAlchemy()



class User(db.Model):
    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    email = db.Column(db.String(200), nullable=False, unique=True)
    password = db.Column(db.String(200), nullable=False)
    username = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")
    phone_no = db.Column(db.String(15), nullable=False, default="0000000000")
    approved = db.Column(db.Boolean, nullable=False, default=False)

    slots = db.relationship("ExaminationSlot", back_populates="examiner")
    bookings = db.relationship("Booking", back_populates="user")
    profile = db.relationship(
        "ExaminerProfile", back_populates="examiner", uselist=False
    )


class Course(db.Model):
    __tablename__ = "course"

    id = db.Column(db.Integer, primary_key=True)
    c_code = db.Column(db.String(100), unique=True, nullable=False)
    c_name = db.Column(db.String(200), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(100), nullable=False, default="Active")

    examination = db.relationship("Examination", back_populates="course", cascade="all, delete-orphan")


class Examination(db.Model):
    __tablename__ = "examination"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(
        db.Integer, db.ForeignKey("course.id"), nullable=False
    )
    ex_name = db.Column(db.String(100), nullable=False)
    type = db.Column(db.String(50), nullable=False, default="Assessment")
    duration = db.Column(db.Integer, nullable=False)
    max_mark = db.Column(db.Integer, nullable=False, default=100)

    slot_start = db.Column(db.Date)
    slot_end = db.Column(db.Date)
    booking_start = db.Column(db.Date)
    booking_end = db.Column(db.Date)

    status = db.Column(db.String(100), default="Draft", nullable=False)
    slot_booking_open = db.Column(db.Boolean, default=False, nullable=True)

    rubrics = db.relationship(
        "ExaminationRubric", uselist=False, back_populates="examination", cascade="all, delete-orphan"
    )
    slots = db.relationship("ExaminationSlot", back_populates="examination", cascade="all, delete-orphan")
    course = db.relationship("Course", back_populates="examination")


class ExaminationRubric(db.Model):
    __tablename__ = "examin_rubric"

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(
        db.Integer, db.ForeignKey("examination.id"), nullable=False, unique=True
    )
    criterion_name = db.Column(db.String(100), nullable=False)
    max_mark = db.Column(db.Integer, nullable=False, default=100)
    weightage = db.Column(db.Float, nullable=False, default=100.0)
    description = db.Column(db.Text, nullable=True)

    examination = db.relationship("Examination", back_populates="rubrics")


class ExaminationSlot(db.Model):
    __tablename__ = "slots"

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(
        db.Integer, db.ForeignKey("examination.id"), nullable=False
    )
    examiner_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=False
    )

    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)

    max_capacity = db.Column(db.Integer, nullable=False)
    available_seat = db.Column(db.Integer, nullable=False)

    status = db.Column(db.String(100), nullable=False, default="Available")
    booking_status = db.Column(db.Boolean, default=False, nullable=False)

    examination = db.relationship("Examination", back_populates="slots")
    examiner = db.relationship("User", back_populates="slots")
    bookings = db.relationship("Booking", back_populates="slot", cascade="all, delete-orphan")


class Booking(db.Model):
    __tablename__ = "booking"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=False
    )
    slot_id = db.Column(
        db.Integer, db.ForeignKey("slots.id"), nullable=False
    )
    booking_date = db.Column(db.Date, nullable=False)

    # Statuses: Booked, Cancelled, Completed
    evalution_status = db.Column(db.String(50), default="Pending", nullable=False)
    marks = db.Column(db.Integer, nullable=True)
    remarks = db.Column(db.Text, nullable=True)

    slot = db.relationship("ExaminationSlot", back_populates="bookings")
    user = db.relationship("User", back_populates="bookings")


class ExaminerProfile(db.Model):
    __tablename__ = "examiner_profile"

    id = db.Column(
        db.Integer, db.ForeignKey("user.id"), primary_key=True
    )
    department = db.Column(db.Text, default="General")
    status = db.Column(db.String(100), default="Pending")

    examiner = db.relationship("User", back_populates="profile")
