import sqlite3
from flask import g
from config import Config


def get_db():
    """Return a per-request SQLite connection with Row factory."""
    if "db" not in g:
        g.db = sqlite3.connect(Config.DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    """Close the per-request SQLite connection if it exists."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create database tables if they do not exist and seed initial data."""
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    cursor = conn.cursor()

    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT UNIQUE,
            first_name TEXT DEFAULT '',
            last_name TEXT DEFAULT '',
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            phone TEXT DEFAULT '',
            date_of_birth TEXT DEFAULT '',
            gender TEXT DEFAULT '',
            blood_group TEXT DEFAULT '',
            emergency_contact_name TEXT DEFAULT '',
            emergency_contact_phone TEXT DEFAULT '',
            address TEXT DEFAULT '',
            medical_history TEXT DEFAULT '',
            allergies TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            specialty TEXT NOT NULL,
            qualification TEXT NOT NULL,
            experience_years INTEGER NOT NULL,
            hospital TEXT NOT NULL,
            consultation_fee REAL NOT NULL,
            rating REAL DEFAULT 4.8,
            available_days TEXT NOT NULL,
            available_slots TEXT NOT NULL,
            bio TEXT NOT NULL,
            avatar_color TEXT DEFAULT '#0284c7'
        );

        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            doctor_id INTEGER NOT NULL,
            appointment_date TEXT NOT NULL,
            appointment_time TEXT NOT NULL,
            reason TEXT NOT NULL,
            status TEXT DEFAULT 'Confirmed',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (doctor_id) REFERENCES doctors (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS symptom_checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            symptoms_text TEXT NOT NULL,
            duration TEXT NOT NULL,
            severity TEXT NOT NULL,
            age_group TEXT NOT NULL,
            analysis_summary TEXT NOT NULL,
            urgency_level TEXT NOT NULL,
            recommended_specialty TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            session_key TEXT NOT NULL,
            role TEXT NOT NULL,
            message TEXT NOT NULL,
            is_emergency INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            generic_name TEXT NOT NULL,
            category TEXT NOT NULL,
            uses TEXT NOT NULL,
            precautions TEXT NOT NULL,
            side_effects TEXT NOT NULL,
            otc_or_rx TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS contact_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            subject TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    # Safely migrate existing users table if created before patient registration upgrade
    existing_cols = {
        row["name"] for row in cursor.execute("PRAGMA table_info(users)").fetchall()
    }
    migrations = {
        "patient_id": "ALTER TABLE users ADD COLUMN patient_id TEXT",
        "first_name": "ALTER TABLE users ADD COLUMN first_name TEXT DEFAULT ''",
        "last_name": "ALTER TABLE users ADD COLUMN last_name TEXT DEFAULT ''",
        "medical_history": "ALTER TABLE users ADD COLUMN medical_history TEXT DEFAULT ''",
        "allergies": "ALTER TABLE users ADD COLUMN allergies TEXT DEFAULT ''",
    }
    for col, stmt in migrations.items():
        if col not in existing_cols:
            cursor.execute(stmt)

    # Seed doctors if empty
    if cursor.execute("SELECT COUNT(*) FROM doctors").fetchone()[0] == 0:
        doctors_seed = [
            (
                "Dr. Aarav Sharma",
                "General Physician",
                "MBBS, MD (Internal Medicine)",
                12,
                "Care Connect Central Hospital",
                50.0,
                4.9,
                "Mon - Sat",
                "09:00 AM,10:30 AM,12:00 PM,03:00 PM,05:00 PM",
                "Experienced primary care physician specializing in preventive health, chronic disease management, and acute fever/infection care.",
                "#0284c7",
            ),
            (
                "Dr. Elena Vance",
                "Cardiologist",
                "MD, DM (Cardiology), FACC",
                15,
                "Heart & Vascular Institute",
                95.0,
                4.9,
                "Mon - Fri",
                "09:30 AM,11:00 AM,02:00 PM,04:00 PM",
                "Board-certified cardiologist focused on hypertension, arrhythmia evaluation, lipid management, and preventive heart care.",
                "#0369a1",
            ),
            (
                "Dr. Priya Nair",
                "Pediatrician",
                "MBBS, MD (Pediatrics)",
                10,
                "Sunrise Children's Clinic",
                60.0,
                4.8,
                "Mon - Sat",
                "09:00 AM,10:00 AM,11:30 AM,04:00 PM,05:30 PM",
                "Compassionate pediatrician dedicated to infant wellness, childhood immunizations, nutrition, and pediatric respiratory care.",
                "#059669",
            ),
            (
                "Dr. Marcus Chen",
                "Dermatologist",
                "MD (Dermatology), FAAD",
                9,
                "ClearSkin Medical Center",
                75.0,
                4.7,
                "Tue - Sat",
                "10:00 AM,11:30 AM,02:30 PM,04:30 PM",
                "Specialist in clinical dermatology, eczema, acne, skin allergies, and early skin cancer screening.",
                "#0d9488",
            ),
            (
                "Dr. Sophia Alverez",
                "Neurologist",
                "MD, DM (Neurology)",
                14,
                "Metro Neuro Care",
                100.0,
                4.9,
                "Mon, Wed, Fri",
                "10:00 AM,12:00 PM,03:00 PM,04:30 PM",
                "Neurologist treating migraines, dizziness, sleep disorders, and peripheral neuropathy with evidence-based care.",
                "#0284c7",
            ),
            (
                "Dr. Liam O'Connor",
                "Orthopedic Specialist",
                "MBBS, MS (Orthopedics)",
                11,
                "ActiveLife Orthopedic Hospital",
                85.0,
                4.8,
                "Mon - Fri",
                "09:00 AM,11:00 AM,02:00 PM,05:00 PM",
                "Focuses on sports injuries, joint pain, back and neck care, and non-surgical rehabilitation.",
                "#10b981",
            ),
        ]
        cursor.executemany(
            """
            INSERT INTO doctors (
                name, specialty, qualification, experience_years, hospital,
                consultation_fee, rating, available_days, available_slots, bio, avatar_color
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            doctors_seed,
        )

    # Seed medicines if empty
    if cursor.execute("SELECT COUNT(*) FROM medicines").fetchone()[0] == 0:
        medicines_seed = [
            (
                "Paracetamol (Acetaminophen)",
                "Acetaminophen",
                "Analgesic & Antipyretic",
                "Commonly used to relieve mild to moderate pain (headaches, muscle aches, toothaches) and reduce fever.",
                "Avoid exceeding the maximum daily limit stated on the label. Use caution if you have liver disease or consume alcohol regularly. Consult a doctor before combining with other cold/flu products.",
                "Generally well-tolerated; rare side effects include nausea, allergic rash, or liver strain if taken in excess.",
                "OTC (Over-the-Counter)",
            ),
            (
                "Ibuprofen",
                "Ibuprofen",
                "NSAID (Non-Steroidal Anti-Inflammatory)",
                "Used to reduce fever, inflammation, and mild-to-moderate pain such as joint pain, menstrual cramps, or sprains.",
                "Take with food or milk to reduce stomach irritation. Avoid if you have stomach ulcers, severe kidney disease, or are in the third trimester of pregnancy unless directed by a doctor.",
                "Stomach upset, heartburn, nausea, dizziness, or mild fluid retention.",
                "OTC / Prescription (higher strengths)",
            ),
            (
                "Cetirizine",
                "Cetirizine Hydrochloride",
                "Second-Generation Antihistamine",
                "Relieves allergy symptoms such as sneezing, runny nose, itchy eyes, and mild skin hives.",
                "May cause mild drowsiness in some individuals; use caution when driving. Consult a physician if you have kidney impairment.",
                "Mild drowsiness, dry mouth, fatigue, or headache.",
                "OTC (Over-the-Counter)",
            ),
            (
                "Amoxicillin",
                "Amoxicillin",
                "Penicillin Antibiotic",
                "A prescription antibiotic used to treat bacterial infections such as ear infections, strep throat, and certain respiratory or urinary tract infections.",
                "Only take when prescribed by a qualified doctor. Complete the full prescribed course. Inform your doctor of any penicillin or beta-lactam allergy.",
                "Nausea, diarrhea, mild stomach upset, or allergic skin rash.",
                "Prescription Only (Rx)",
            ),
            (
                "Omeprazole",
                "Omeprazole",
                "Proton Pump Inhibitor (PPI)",
                "Reduces stomach acid to help manage acid reflux (GERD), heartburn, and stomach ulcers.",
                "Consult a doctor if symptoms persist beyond 14 days, or if you experience difficulty swallowing or unexplained weight loss.",
                "Headache, abdominal pain, nausea, or mild constipation/diarrhea.",
                "OTC / Prescription",
            ),
            (
                "Metformin",
                "Metformin Hydrochloride",
                "Antidiabetic (Biguanide)",
                "Prescription medication commonly used alongside diet and exercise to help manage blood sugar levels in Type 2 diabetes.",
                "Strictly requires medical supervision and periodic kidney function monitoring. Never start or adjust without a qualified physician.",
                "Temporary gastrointestinal upset (nausea, bloating, diarrhea), metallic taste.",
                "Prescription Only (Rx)",
            ),
            (
                "Oral Rehydration Salts (ORS)",
                "Sodium Chloride, Potassium Chloride, Glucose, Citrate",
                "Electrolyte Replenisher",
                "Used to prevent and treat dehydration caused by diarrhea, vomiting, or heavy sweating.",
                "Mix strictly according to package instructions using clean drinking water. Seek urgent medical care if unable to keep fluids down.",
                "Rare when prepared properly; excessive intake may cause mild bloating.",
                "OTC (Over-the-Counter)",
            ),
            (
                "Azithromycin",
                "Azithromycin",
                "Macrolide Antibiotic",
                "Prescription antibiotic used for specific bacterial respiratory, skin, or ear infections when clinically indicated.",
                "Requires a doctor's prescription. Inform your healthcare provider about heart rhythm conditions or liver issues before use.",
                "Nausea, abdominal cramping, loose stools, or mild headache.",
                "Prescription Only (Rx)",
            ),
        ]
        cursor.executemany(
            """
            INSERT INTO medicines (
                name, generic_name, category, uses, precautions, side_effects, otc_or_rx
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            medicines_seed,
        )

    conn.commit()
    conn.close()
