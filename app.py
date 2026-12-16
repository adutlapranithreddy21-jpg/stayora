import json
import re
import secrets
import uuid
from datetime import date, datetime
from functools import wraps

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from ai_service import analyze_symptoms, get_chatbot_response, get_medicine_ai_info
from config import Config
from database import close_db, get_db, init_db

app = Flask(__name__)
app.config.from_object(Config)
app.teardown_appcontext(close_db)

# Ensure database tables and seed data exist on startup
init_db()

HEALTH_TIPS = [
    {
        "title": "Stay Hydrated Daily",
        "detail": "Aim for 7-8 glasses of water a day to support digestion, circulation, and energy levels.",
        "icon": "bi-droplet-half",
    },
    {
        "title": "Prioritize 7-9 Hours of Sleep",
        "detail": "Consistent sleep strengthens immune function, memory, and cardiovascular health.",
        "icon": "bi-moon-stars",
    },
    {
        "title": "30 Minutes of Daily Movement",
        "detail": "Brisk walking, stretching, or cycling improves heart health and reduces stress.",
        "icon": "bi-heart-pulse",
    },
    {
        "title": "Schedule Preventive Checkups",
        "detail": "Annual blood pressure, glucose, and wellness screenings help catch issues early.",
        "icon": "bi-calendar2-check",
    },
]


def login_required(view):
    """Redirect unauthenticated users to the login page."""
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access your patient dashboard and appointments.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped_view


def get_current_user():
    """Return the logged-in user row or None."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    db = get_db()
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


@app.context_processor
def inject_globals():
    """Inject current user and year into all templates."""
    return {
        "current_user": get_current_user(),
        "current_year": datetime.now().year,
    }


# ---------------------------------------------------------------------------
# 1. Home Page
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    db = get_db()
    doctors = db.execute("SELECT * FROM doctors LIMIT 3").fetchall()
    return render_template("index.html", doctors=doctors, health_tips=HEALTH_TIPS)


# ---------------------------------------------------------------------------
# 2. About Us
# ---------------------------------------------------------------------------
@app.route("/about")
def about():
    return render_template("about.html")


# ---------------------------------------------------------------------------
# 3. Patient Registration, Login, Logout & Profile Update
# ---------------------------------------------------------------------------
def generate_unique_patient_id(db) -> str:
    """Generate a unique human-readable Patient ID (e.g., CC-2026-48291)."""
    year = datetime.now().year
    for _ in range(20):
        suffix = f"{secrets.randbelow(90000) + 10000}"
        candidate = f"CC-{year}-{suffix}"
        exists = db.execute(
            "SELECT id FROM users WHERE patient_id = ?", (candidate,)
        ).fetchone()
        if not exists:
            return candidate
    return f"CC-{year}-{uuid.uuid4().hex[:6].upper()}"


@app.route("/register", methods=["GET", "POST"])
@app.route("/patient-register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        full_name = f"{first_name} {last_name}".strip() or request.form.get("full_name", "").strip()
        date_of_birth = request.form.get("date_of_birth", "").strip()
        gender = request.form.get("gender", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip().lower()
        address = request.form.get("address", "").strip()
        blood_group = request.form.get("blood_group", "").strip()
        emergency_contact_name = request.form.get("emergency_contact_name", "").strip()
        emergency_contact_phone = request.form.get("emergency_contact_phone", "").strip()
        medical_history = request.form.get("medical_history", "").strip() or "None reported"
        allergies = request.form.get("allergies", "").strip() or "None reported"
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        form_data = request.form.to_dict()

        if len(first_name) < 1 or len(last_name) < 1:
            flash("Please enter both your first name and last name.", "danger")
            return render_template("register.html", form_data=form_data)

        if not date_of_birth:
            flash("Please provide your date of birth.", "danger")
            return render_template("register.html", form_data=form_data)

        if not gender:
            flash("Please select your gender.", "danger")
            return render_template("register.html", form_data=form_data)

        if len(re.sub(r"[^0-9]", "", phone)) < 7:
            flash("Please enter a valid mobile number (at least 7 digits).", "danger")
            return render_template("register.html", form_data=form_data)

        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html", form_data=form_data)

        if len(address) < 5:
            flash("Please enter your full address.", "danger")
            return render_template("register.html", form_data=form_data)

        if not blood_group:
            flash("Please select your blood group.", "danger")
            return render_template("register.html", form_data=form_data)

        if len(re.sub(r"[^0-9]", "", emergency_contact_phone)) < 7:
            flash("Please provide a valid emergency contact number.", "danger")
            return render_template("register.html", form_data=form_data)

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html", form_data=form_data)

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html", form_data=form_data)

        db = get_db()
        existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            flash("An account with this email already exists. Please log in.", "warning")
            return redirect(url_for("login"))

        patient_id = generate_unique_patient_id(db)
        password_hash = generate_password_hash(password)
        cursor = db.execute(
            """
            INSERT INTO users (
                patient_id, first_name, last_name, full_name, email, password_hash,
                phone, date_of_birth, gender, blood_group,
                emergency_contact_name, emergency_contact_phone,
                address, medical_history, allergies
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_id,
                first_name,
                last_name,
                full_name,
                email,
                password_hash,
                phone,
                date_of_birth,
                gender,
                blood_group,
                emergency_contact_name,
                emergency_contact_phone,
                address,
                medical_history,
                allergies,
            ),
        )
        db.commit()

        session["user_id"] = cursor.lastrowid
        flash(
            f"Registration successful! Welcome, {full_name}. Your Patient ID is {patient_id}.",
            "success",
        )
        return redirect(url_for("dashboard"))

    return render_template("register.html", form_data={})


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter both email and password.", "danger")
            return render_template("login.html")

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template("login.html")

        if not user["patient_id"]:
            new_pid = generate_unique_patient_id(db)
            db.execute("UPDATE users SET patient_id = ? WHERE id = ?", (new_pid, user["id"]))
            db.commit()

        session["user_id"] = user["id"]
        flash(f"Welcome back, {user['full_name']}!", "success")
        next_url = request.args.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("index"))


@app.route("/profile/update", methods=["POST"])
@login_required
def update_profile():
    first_name = request.form.get("first_name", "").strip()
    last_name = request.form.get("last_name", "").strip()
    full_name = f"{first_name} {last_name}".strip() or request.form.get("full_name", "").strip()
    phone = request.form.get("phone", "").strip()
    date_of_birth = request.form.get("date_of_birth", "").strip()
    gender = request.form.get("gender", "").strip()
    blood_group = request.form.get("blood_group", "").strip()
    emergency_contact_name = request.form.get("emergency_contact_name", "").strip()
    emergency_contact_phone = request.form.get("emergency_contact_phone", "").strip()
    address = request.form.get("address", "").strip()
    medical_history = request.form.get("medical_history", "").strip()
    allergies = request.form.get("allergies", "").strip()

    if len(full_name) < 2:
        flash("Full name must be at least 2 characters.", "danger")
        return redirect(url_for("dashboard"))

    db = get_db()
    db.execute(
        """
        UPDATE users
        SET first_name = ?, last_name = ?, full_name = ?, phone = ?, date_of_birth = ?, gender = ?,
            blood_group = ?, emergency_contact_name = ?, emergency_contact_phone = ?,
            address = ?, medical_history = ?, allergies = ?
        WHERE id = ?
        """,
        (
            first_name,
            last_name,
            full_name,
            phone,
            date_of_birth,
            gender,
            blood_group,
            emergency_contact_name,
            emergency_contact_phone,
            address,
            medical_history,
            allergies,
            session["user_id"],
        ),
    )
    db.commit()
    flash("Your patient profile has been updated.", "success")
    return redirect(url_for("dashboard"))


# ---------------------------------------------------------------------------
# 4. AI Health Chatbot
# ---------------------------------------------------------------------------
@app.route("/chatbot")
def chatbot():
    if "chat_session_key" not in session:
        session["chat_session_key"] = str(uuid.uuid4())

    db = get_db()
    if "user_id" in session:
        rows = db.execute(
            "SELECT role, message, is_emergency, created_at FROM chat_history WHERE user_id = ? ORDER BY id ASC LIMIT 40",
            (session["user_id"],),
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT role, message, is_emergency, created_at FROM chat_history WHERE session_key = ? ORDER BY id ASC LIMIT 40",
            (session["chat_session_key"],),
        ).fetchall()

    return render_template("chatbot.html", chat_history=rows)


@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json(silent=True) or {}
    user_message = (data.get("message") or "").strip()
    if not user_message:
        return jsonify({"error": "Please enter a health question."}), 400
    if len(user_message) > 1000:
        return jsonify({"error": "Message is too long (max 1000 characters)."}), 400

    if "chat_session_key" not in session:
        session["chat_session_key"] = str(uuid.uuid4())

    session_key = session["chat_session_key"]
    user_id = session.get("user_id")
    db = get_db()

    if user_id:
        history_rows = db.execute(
            "SELECT role, message FROM chat_history WHERE user_id = ? ORDER BY id DESC LIMIT 6",
            (user_id,),
        ).fetchall()
    else:
        history_rows = db.execute(
            "SELECT role, message FROM chat_history WHERE session_key = ? ORDER BY id DESC LIMIT 6",
            (session_key,),
        ).fetchall()

    history = [{"role": r["role"], "message": r["message"]} for r in reversed(history_rows)]
    result = get_chatbot_response(user_message, history=history)

    db.execute(
        "INSERT INTO chat_history (user_id, session_key, role, message, is_emergency) VALUES (?, ?, ?, ?, ?)",
        (user_id, session_key, "user", user_message, 1 if result["is_emergency"] else 0),
    )
    db.execute(
        "INSERT INTO chat_history (user_id, session_key, role, message, is_emergency) VALUES (?, ?, ?, ?, ?)",
        (user_id, session_key, "assistant", result["reply"], 1 if result["is_emergency"] else 0),
    )
    db.commit()

    return jsonify(result)


@app.route("/api/chat/clear", methods=["POST"])
def api_chat_clear():
    db = get_db()
    if "user_id" in session:
        db.execute("DELETE FROM chat_history WHERE user_id = ?", (session["user_id"],))
    elif "chat_session_key" in session:
        db.execute("DELETE FROM chat_history WHERE session_key = ?", (session["chat_session_key"],))
    db.commit()
    return jsonify({"status": "cleared"})


# ---------------------------------------------------------------------------
# 5. Symptom Checker
# ---------------------------------------------------------------------------
@app.route("/symptom-checker")
def symptom_checker():
    return render_template("symptom_checker.html")


@app.route("/api/symptom-check", methods=["POST"])
def api_symptom_check():
    data = request.get_json(silent=True) or {}
    symptoms_text = (data.get("symptoms") or "").strip()
    duration = (data.get("duration") or "1-3 days").strip()
    severity = (data.get("severity") or "Mild").strip()
    age_group = (data.get("age_group") or "Adult (18-64)").strip()
    conditions = (data.get("conditions") or "").strip()

    if len(symptoms_text) < 3:
        return jsonify({"error": "Please describe your symptoms in a bit more detail."}), 400

    analysis = analyze_symptoms(symptoms_text, duration, severity, age_group, conditions)

    db = get_db()
    db.execute(
        """
        INSERT INTO symptom_checks (
            user_id, symptoms_text, duration, severity, age_group,
            analysis_summary, urgency_level, recommended_specialty
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            session.get("user_id"),
            symptoms_text,
            duration,
            severity,
            age_group,
            json.dumps(analysis),
            analysis["urgency_level"],
            analysis["recommended_specialty"],
        ),
    )
    db.commit()

    return jsonify(analysis)


# ---------------------------------------------------------------------------
# 6. Find a Doctor
# ---------------------------------------------------------------------------
@app.route("/doctors")
def doctors():
    search = request.args.get("search", "").strip()
    specialty = request.args.get("specialty", "").strip()

    db = get_db()
    query = "SELECT * FROM doctors WHERE 1=1"
    params = []

    if search:
        query += " AND (name LIKE ? OR specialty LIKE ? OR hospital LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like, like])
    if specialty:
        query += " AND specialty = ?"
        params.append(specialty)

    query += " ORDER BY rating DESC, experience_years DESC"
    doctor_list = db.execute(query, params).fetchall()
    specialties = [
        row["specialty"]
        for row in db.execute("SELECT DISTINCT specialty FROM doctors ORDER BY specialty").fetchall()
    ]

    return render_template(
        "doctors.html",
        doctors=doctor_list,
        specialties=specialties,
        selected_specialty=specialty,
        search_query=search,
    )


# ---------------------------------------------------------------------------
# 7. Appointment Booking
# ---------------------------------------------------------------------------
@app.route("/appointments", methods=["GET", "POST"])
def appointments():
    db = get_db()
    doctor_list = db.execute("SELECT * FROM doctors ORDER BY name").fetchall()
    preselected_doctor_id = request.args.get("doctor_id", type=int)

    if request.method == "POST":
        if "user_id" not in session:
            flash("Please log in to book an appointment.", "warning")
            return redirect(url_for("login", next=url_for("appointments")))

        doctor_id = request.form.get("doctor_id", type=int)
        appointment_date = request.form.get("appointment_date", "").strip()
        appointment_time = request.form.get("appointment_time", "").strip()
        reason = request.form.get("reason", "").strip()

        if not doctor_id or not appointment_date or not appointment_time or len(reason) < 3:
            flash("Please fill in all appointment fields (doctor, date, time, and reason).", "danger")
            return redirect(url_for("appointments"))

        try:
            chosen_date = datetime.strptime(appointment_date, "%Y-%m-%d").date()
            if chosen_date < date.today():
                flash("Appointment date cannot be in the past.", "danger")
                return redirect(url_for("appointments"))
        except ValueError:
            flash("Invalid date format.", "danger")
            return redirect(url_for("appointments"))

        doctor = db.execute("SELECT * FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
        if not doctor:
            flash("Selected doctor was not found.", "danger")
            return redirect(url_for("appointments"))

        conflict = db.execute(
            """
            SELECT id FROM appointments
            WHERE doctor_id = ? AND appointment_date = ? AND appointment_time = ? AND status != 'Cancelled'
            """,
            (doctor_id, appointment_date, appointment_time),
        ).fetchone()
        if conflict:
            flash(
                f"{doctor['name']} is already booked on {appointment_date} at {appointment_time}. Please choose another slot.",
                "warning",
            )
            return redirect(url_for("appointments", doctor_id=doctor_id))

        db.execute(
            """
            INSERT INTO appointments (user_id, doctor_id, appointment_date, appointment_time, reason, status)
            VALUES (?, ?, ?, ?, ?, 'Confirmed')
            """,
            (session["user_id"], doctor_id, appointment_date, appointment_time, reason),
        )
        db.commit()
        flash(
            f"Appointment confirmed with {doctor['name']} on {appointment_date} at {appointment_time}.",
            "success",
        )
        return redirect(url_for("dashboard"))

    user_appointments = []
    if "user_id" in session:
        user_appointments = db.execute(
            """
            SELECT a.*, d.name AS doctor_name, d.specialty, d.hospital
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.id
            WHERE a.user_id = ?
            ORDER BY a.appointment_date DESC, a.id DESC
            """,
            (session["user_id"],),
        ).fetchall()

    return render_template(
        "appointments.html",
        doctors=doctor_list,
        preselected_doctor_id=preselected_doctor_id,
        user_appointments=user_appointments,
        min_date=date.today().isoformat(),
    )


@app.route("/appointments/<int:appointment_id>/cancel", methods=["POST"])
@login_required
def cancel_appointment(appointment_id):
    db = get_db()
    appt = db.execute(
        "SELECT * FROM appointments WHERE id = ? AND user_id = ?",
        (appointment_id, session["user_id"]),
    ).fetchone()
    if not appt:
        flash("Appointment not found.", "danger")
        return redirect(url_for("dashboard"))

    db.execute("UPDATE appointments SET status = 'Cancelled' WHERE id = ?", (appointment_id,))
    db.commit()
    flash("Appointment has been cancelled.", "info")
    return redirect(request.referrer or url_for("dashboard"))


# ---------------------------------------------------------------------------
# 8. Medicine Information
# ---------------------------------------------------------------------------
@app.route("/medicines")
def medicines():
    query = request.args.get("q", "").strip()
    db = get_db()
    if query:
        like = f"%{query}%"
        meds = db.execute(
            "SELECT * FROM medicines WHERE name LIKE ? OR generic_name LIKE ? OR category LIKE ? OR uses LIKE ?",
            (like, like, like, like),
        ).fetchall()
    else:
        meds = db.execute("SELECT * FROM medicines ORDER BY name").fetchall()

    return render_template("medicines.html", medicines=meds, search_query=query)


@app.route("/api/medicines/search")
def api_medicine_search():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"results": [], "ai_result": None})

    db = get_db()
    like = f"%{query}%"
    rows = db.execute(
        "SELECT * FROM medicines WHERE name LIKE ? OR generic_name LIKE ? OR category LIKE ?",
        (like, like, like),
    ).fetchall()
    results = [dict(r) for r in rows]
    ai_result = None
    if not results:
        ai_result = get_medicine_ai_info(query)

    return jsonify({"results": results, "ai_result": ai_result})


# ---------------------------------------------------------------------------
# 9. Patient Dashboard
# ---------------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    user = get_current_user()

    appointments_list = db.execute(
        """
        SELECT a.*, d.name AS doctor_name, d.specialty, d.hospital, d.consultation_fee
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        WHERE a.user_id = ?
        ORDER BY a.appointment_date DESC, a.id DESC
        """,
        (user["id"],),
    ).fetchall()

    raw_checks = db.execute(
        "SELECT * FROM symptom_checks WHERE user_id = ? ORDER BY created_at DESC LIMIT 10",
        (user["id"],),
    ).fetchall()

    symptom_history = []
    for row in raw_checks:
        parsed = {}
        try:
            parsed = json.loads(row["analysis_summary"])
        except (json.JSONDecodeError, TypeError):
            pass
        symptom_history.append(
            {
                "id": row["id"],
                "symptoms_text": row["symptoms_text"],
                "duration": row["duration"],
                "severity": row["severity"],
                "urgency_level": row["urgency_level"],
                "recommended_specialty": row["recommended_specialty"],
                "created_at": row["created_at"],
                "details": parsed,
            }
        )

    confirmed_count = sum(1 for a in appointments_list if a["status"] == "Confirmed")

    return render_template(
        "dashboard.html",
        user=user,
        appointments=appointments_list,
        symptom_history=symptom_history,
        confirmed_count=confirmed_count,
        health_tips=HEALTH_TIPS,
    )


# ---------------------------------------------------------------------------
# 9b. Doctor Dashboard & Admin Dashboard
# ---------------------------------------------------------------------------
@app.route("/doctor-dashboard")
def doctor_dashboard():
    db = get_db()
    doctors_list = db.execute("SELECT * FROM doctors ORDER BY rating DESC").fetchall()
    upcoming_appointments = db.execute(
        """
        SELECT a.id, a.appointment_date, a.appointment_time, a.reason, a.status,
               d.name AS doctor_name, d.specialty, d.hospital
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        ORDER BY a.appointment_date DESC, a.id DESC
        LIMIT 15
        """
    ).fetchall()
    confirmed_count = sum(1 for a in upcoming_appointments if a["status"] == "Confirmed")
    return render_template(
        "doctor_dashboard.html",
        doctors=doctors_list,
        appointments=upcoming_appointments,
        confirmed_count=confirmed_count,
    )


@app.route("/admin-dashboard")
def admin_dashboard():
    db = get_db()
    total_patients = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_doctors = db.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
    total_appointments = db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
    total_symptom_checks = db.execute("SELECT COUNT(*) FROM symptom_checks").fetchone()[0]
    recent_appointments = db.execute(
        """
        SELECT a.id, a.appointment_date, a.appointment_time, a.status,
               d.name AS doctor_name, d.specialty
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        ORDER BY a.id DESC
        LIMIT 10
        """
    ).fetchall()
    recent_messages = db.execute(
        "SELECT name, subject, created_at FROM contact_messages ORDER BY id DESC LIMIT 6"
    ).fetchall()
    return render_template(
        "admin_dashboard.html",
        total_patients=total_patients,
        total_doctors=total_doctors,
        total_appointments=total_appointments,
        total_symptom_checks=total_symptom_checks,
        recent_appointments=recent_appointments,
        recent_messages=recent_messages,
    )


# ---------------------------------------------------------------------------
# 10. Contact Us
# ---------------------------------------------------------------------------
@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        subject = request.form.get("subject", "").strip()
        message = request.form.get("message", "").strip()

        if len(name) < 2 or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email) or len(message) < 5:
            flash("Please provide a valid name, email address, and message.", "danger")
            return render_template("contact.html")

        db = get_db()
        db.execute(
            "INSERT INTO contact_messages (name, email, subject, message) VALUES (?, ?, ?, ?)",
            (name, email, subject or "General Inquiry", message),
        )
        db.commit()
        flash("Thank you for contacting Care Connect AI! Our support team will respond shortly.", "success")
        return redirect(url_for("contact"))

    return render_template("contact.html")


@app.errorhandler(404)
def page_not_found(e):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
