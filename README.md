# Care Connect AI – Smart Healthcare Assistance System

Care Connect AI is a full-stack, responsive healthcare assistance web application built with **Python Flask**, **SQLite**, **Bootstrap 5**, and **Google Gemini AI**. It connects patients with general health guidance, structured symptom triage, doctor appointment booking, medicine reference information, a personal health dashboard, and emergency assistance.

> **Medical Disclaimer:** Care Connect AI provides educational health information only and is not a substitute for professional medical diagnosis, advice, or treatment.

---

## Key Features

1. **Patient Registration, Login & Profile Management**
   - Secure password hashing (`Werkzeug`), session authentication, and editable patient profile & emergency contacts.
2. **AI Healthcare Chatbot**
   - Powered by Google Gemini (`gemini-2.5-flash`) with automatic emergency red-flag detection, non-diagnostic disclaimers, and persistent chat history.
3. **Smart Symptom Checker**
   - Structured triage form (symptoms, duration, severity, age group, existing conditions) returning urgency level, possible explanations, next steps, and specialist recommendations.
4. **Find a Doctor & Appointment Booking**
   - Searchable specialist directory, real-time slot selection, double-booking prevention, and appointment cancellation.
5. **Medicine Information**
   - Curated SQLite medicine database with optional Gemini AI lookup, clearly displaying uses, precautions, side effects, and OTC/Rx status without prescribing dosages.
6. **Patient Health Dashboard**
   - Displays patient profile, appointment history, past symptom-checker results, and daily health awareness tips.
7. **Emergency Assistance**
   - Accessible from every page via the navbar Emergency button, featuring emergency helplines and a browser Geolocation + OpenStreetMap nearby hospital finder.

---

## Project Folder Structure

```text
care-connect-ai/
├── app.py                  # Flask routes, auth, API endpoints, and error handlers
├── config.py               # Environment configuration
├── database.py             # SQLite schema initialization & seed data
├── ai_service.py           # Gemini API integration, safety guardrails, & fallbacks
├── requirements.txt        # Python dependencies
├── Procfile                # Gunicorn startup command for Render
├── render.yaml             # Render Blueprint deployment config
├── .env.example            # Environment variable template
├── .gitignore
├── static/
│   ├── css/style.css       # White, medical-blue, and light-green responsive theme
│   └── js/main.js          # Validation, chatbot, symptom checker, & geolocation logic
└── templates/
    ├── base.html           # Navbar, Emergency modal, flash messages, footer
    ├── index.html          # Home Page
    ├── about.html          # About Us
    ├── login.html          # Patient Login
    ├── register.html       # Patient Registration
    ├── chatbot.html        # AI Health Chatbot
    ├── symptom_checker.html# Symptom Checker
    ├── doctors.html        # Find a Doctor
    ├── appointments.html   # Appointment Booking
    ├── medicines.html      # Medicine Information
    ├── dashboard.html      # Patient Dashboard
    ├── contact.html        # Contact Us
    └── 404.html            # 404 Error Page
```

---

## Local Installation & Setup

1. **Install Python 3.10+** (ensure `python` and `pip` are on your PATH).
2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # macOS/Linux:
   source venv/bin/activate
   ```
3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
4. **Configure environment variables:**
   Copy `.env.example` to `.env` and add your Gemini API key:
   ```env
   SECRET_KEY=your-secret-key
   GEMINI_API_KEY=your-google-gemini-api-key
   GEMINI_MODEL=gemini-2.5-flash
   ```
   *(If `GEMINI_API_KEY` is omitted, the app still runs cleanly using built-in safety fallbacks.)*
5. **Run the application:**
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser. The SQLite database (`care_connect.db`) is automatically created and seeded on first startup.

---

## Deploying to Render (Public Website Link)

1. Push this project folder to a **GitHub** repository.
2. Sign in to [Render](https://render.com) and click **New +** → **Web Service** (or **Blueprint** to use `render.yaml`).
3. Connect your GitHub repository and configure:
   - **Environment:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT`
4. Add Environment Variables in Render:
   - `SECRET_KEY`: Any strong random string
   - `GEMINI_API_KEY`: Your Google Gemini API key
   - `GEMINI_MODEL`: `gemini-2.5-flash`
5. Click **Deploy Web Service**. Once live, Render provides a public `https://*.onrender.com` URL accessible from any laptop or mobile device.
