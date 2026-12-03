import os
import random
from flask import Flask, flash, redirect, render_template, request, session, url_for

from external_apis import convert_usd_to_egp, send_email_smtp, verify_university_hipolabs
from models import (
    apply_for_scholarship,
    authenticate_user,
    create_scholarship,
    decide_application,
    get_all_applications_with_details,
    get_all_notifications,
    get_all_scholarships,
    get_matching_scholarships,
    get_student_applications,
    get_student_by_id,
    init_db,
    register_student,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "edugrant_admin_secret")

init_db()


@app.route("/")
def home():
    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))
    if session.get("user_id"):
        return redirect(url_for("scholarships_list"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        print(">>> HIT POST /register <<<", flush=True)

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        university = request.form.get("university", "").strip()
        department = request.form.get("department", "").strip()
        gpa = request.form.get("gpa", "").strip()
        monthly_income = request.form.get("monthly_income", "5000").strip()

        if not full_name or not email or not password or not university or not department or not gpa:
            flash("Please complete all required fields.", "danger")
            return redirect(url_for("register"))

        uni_check = verify_university_hipolabs(university)
        if not uni_check.get("valid"):
            flash(uni_check.get("message", "Invalid university name."), "danger")
            return redirect(url_for("register"))

        verified_university = uni_check.get("university") or university

        try:
            gpa_val = float(gpa)
            income_val = float(monthly_income)
        except ValueError:
            flash("Invalid GPA or monthly income value.", "danger")
            return redirect(url_for("register"))

        otp_code = str(random.randint(100000, 999999))
        print(f">>> GENERATED OTP: {otp_code} FOR {email} <<<", flush=True)

        session["pending_otp"] = otp_code
        session["pending_registration"] = {
            "full_name": full_name,
            "email": email,
            "password": password,
            "university": verified_university,
            "gpa": gpa_val,
            "department": department,
            "monthly_income": income_val,
            "otp": otp_code,
        }

        send_email_smtp(
            to_email=email,
            subject="EduGrant Account Verification Code",
            body=f"Hello {full_name},\nYour EduGrant verification code is: {otp_code}",
        )
        flash(f"Verification code (for testing): {otp_code}", "info")
        return redirect(url_for("verify_otp"))

    return render_template("register.html")


@app.route("/verify", methods=["GET", "POST"])
def verify_otp():
    pending = session.get("pending_registration")
    if not pending:
        flash("No pending registration found. Please register first.", "warning")
        return redirect(url_for("register"))

    if request.method == "POST":
        entered_otp = request.form.get("otp", "").strip()
        if entered_otp != pending.get("otp"):
            flash("Invalid verification code. Please try again.", "danger")
            return redirect(url_for("verify_otp"))

        ok, msg, _ = register_student(
            full_name=pending["full_name"],
            email=pending["email"],
            password=pending["password"],
            university=pending["university"],
            gpa=pending["gpa"],
            department=pending["department"],
            monthly_income=pending["monthly_income"],
        )

        if not ok:
            session.pop("pending_registration", None)
            session.pop("pending_otp", None)
            flash(msg, "danger")
            return redirect(url_for("register"))

        session.pop("pending_registration", None)
        session.pop("pending_otp", None)
        flash(f"{msg} Your account is now verified.", "success")
        return redirect(url_for("login"))

    return render_template("verify.html", pending_email=pending["email"])


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()

        user = authenticate_user(email, password)
        if not user:
            flash("Invalid email or password.", "danger")
            return redirect(url_for("login"))

        session["user_id"] = user["student_id"]
        session["user_name"] = user["full_name"]
        session["role"] = user["role"]

        flash(f"Welcome back, {user['full_name']}!", "success")
        if user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("scholarships_list"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/scholarships")
def scholarships_list():
    if not session.get("user_id"):
        flash("Please login first to view matched scholarships.", "warning")
        return redirect(url_for("login"))

    student = get_student_by_id(session["user_id"])
    if not student:
        session.clear()
        return redirect(url_for("login"))

    default_gpa = student["gpa"] if student["role"] == "student" else 4.0
    default_income = student["monthly_income"] if student["role"] == "student" else 50000.0

    try:
        filter_gpa = float(request.args.get("gpa", default_gpa))
        filter_income = float(request.args.get("income", default_income))
    except ValueError:
        filter_gpa = float(default_gpa)
        filter_income = float(default_income)

    matched = get_matching_scholarships(filter_gpa, filter_income)
    for item in matched:
        conv = convert_usd_to_egp(item.get("amount_usd", 1000.0))
        item["amount_egp"] = conv.get("egp", item.get("amount_usd", 1000.0) * 50)

    return render_template(
        "scholarships.html",
        student=student,
        matched_scholarships=matched,
        filter_gpa=filter_gpa,
        filter_income=filter_income,
    )


@app.route("/scholarships/<int:scholarship_id>/apply", methods=["POST"])
def apply_scholarship(scholarship_id):
    if not session.get("user_id"):
        flash("Please login first to apply for a scholarship.", "warning")
        return redirect(url_for("login"))

    ok, msg = apply_for_scholarship(session["user_id"], scholarship_id)
    flash(msg, "success" if ok else "danger")
    if ok:
        return redirect(url_for("my_applications"))
    return redirect(url_for("scholarships_list"))


@app.route("/my-applications")
def my_applications():
    if not session.get("user_id"):
        flash("Please login first to view your applications.", "warning")
        return redirect(url_for("login"))

    student = get_student_by_id(session["user_id"])
    if not student:
        session.clear()
        return redirect(url_for("login"))

    apps = get_student_applications(session["user_id"])
    return render_template(
        "my_applications.html",
        student=student,
        applications=apps,
    )


@app.route("/admin")
def admin_dashboard():
    scholarships = get_all_scholarships()
    applications = get_all_applications_with_details()
    notifications = get_all_notifications()
    return render_template(
        "admin_dashboard.html",
        scholarships=scholarships,
        applications=applications,
        notifications=notifications,
    )


@app.route("/admin/scholarships/add", methods=["POST"])
def add_scholarship():
    title = request.form.get("title", "").strip()
    min_gpa = request.form.get("min_gpa", "").strip()
    available_seats = request.form.get("availableSeats", "").strip()
    deadline = request.form.get("deadline", "").strip()
    required_conditions = request.form.get("requiredConditions", "").strip()

    if not title or not min_gpa or not available_seats or not deadline or not required_conditions:
        flash("Please fill in all scholarship fields.", "danger")
        return redirect(url_for("admin_dashboard"))

    try:
        create_scholarship(title, min_gpa, available_seats, deadline, required_conditions)
        flash(f"Scholarship '{title}' saved to database.", "success")
    except ValueError:
        flash("Invalid GPA or available seats value.", "danger")

    return redirect(url_for("admin_dashboard"))


@app.route("/admin/applications/<int:app_id>/<action>", methods=["POST"])
def handle_application(app_id, action):
    ok, msg = decide_application(app_id, action)
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("admin_dashboard"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)