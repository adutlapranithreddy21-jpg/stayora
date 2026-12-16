import json
import re
import requests
from config import Config

EMERGENCY_KEYWORDS = [
    "chest pain",
    "chest tightness",
    "heart attack",
    "difficulty breathing",
    "shortness of breath",
    "can't breathe",
    "cannot breathe",
    "unconscious",
    "fainted",
    "severe bleeding",
    "heavy bleeding",
    "stroke",
    "facial drooping",
    "slurred speech",
    "suicidal",
    "suicide",
    "kill myself",
    "overdose",
    "seizure",
    "anaphylaxis",
    "throat swelling",
]

MEDICAL_DISCLAIMER = (
    "Disclaimer: Care Connect AI provides general health information only and is NOT a medical diagnosis. "
    "Always consult a qualified healthcare professional for personal medical advice."
)


def detect_emergency(text: str) -> bool:
    """Return True if the user message contains emergency red-flag symptoms."""
    lowered = (text or "").lower()
    return any(keyword in lowered for keyword in EMERGENCY_KEYWORDS)


def _call_gemini(system_instruction: str, user_prompt: str, temperature: float = 0.4) -> str | None:
    """Call the Google Gemini REST API and return the generated text, or None if unavailable."""
    api_key = Config.GEMINI_API_KEY.strip()
    if not api_key:
        return None

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{Config.GEMINI_MODEL}:generateContent?key={api_key}"
    )
    payload = {
        "system_instruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": 900,
        },
    }

    try:
        resp = requests.post(url, json=payload, timeout=20)
        if resp.status_code != 200:
            return None
        data = resp.json()
        candidates = data.get("candidates", [])
        if not candidates:
            return None
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts).strip()
        return text or None
    except requests.RequestException:
        return None


def get_chatbot_response(user_message: str, history: list[dict] | None = None) -> dict:
    """Generate a safe, empathetic AI healthcare chatbot response."""
    is_emergency = detect_emergency(user_message)

    if is_emergency:
        emergency_reply = (
            "URGENT WARNING: Your message mentions symptoms that may require immediate emergency medical attention.\n\n"
            "• Please call your local emergency number (e.g., 911 / 112 / 108) or go to the nearest emergency room right away.\n"
            "• If you are experiencing a mental health crisis, call or text 988 (US/Canada) or your local crisis helpline.\n"
            "• Do not wait for online advice if symptoms are severe or worsening.\n\n"
            "You can also use the red Emergency Assistance button at the top of Care Connect AI to locate nearby hospitals."
        )
        return {
            "reply": emergency_reply,
            "is_emergency": True,
            "disclaimer": MEDICAL_DISCLAIMER,
            "source": "safety-guard",
        }

    history_snippet = ""
    if history:
        recent = history[-6:]
        lines = [f"{item['role'].capitalize()}: {item['message']}" for item in recent]
        history_snippet = "\nRecent conversation:\n" + "\n".join(lines)

    system_prompt = (
        "You are Care Connect AI, a helpful, empathetic, and safety-focused virtual healthcare assistant. "
        "Provide clear, accurate, easy-to-understand general health information. "
        "Suggest appropriate Care Connect AI services when relevant (e.g., Symptom Checker, Find a Doctor, "
        "Appointment Booking, or Medicine Information). "
        "NEVER diagnose a condition, NEVER prescribe medication, and NEVER recommend prescription dosages. "
        "If symptoms could be serious, advise prompt consultation with a qualified doctor or emergency care. "
        "Keep responses concise, structured with bullet points when helpful, and end with a brief reminder "
        "that this is not a medical diagnosis."
    )
    prompt = f"{history_snippet}\nUser: {user_message}".strip()

    ai_text = _call_gemini(system_prompt, prompt, temperature=0.4)
    if ai_text:
        return {
            "reply": ai_text,
            "is_emergency": False,
            "disclaimer": MEDICAL_DISCLAIMER,
            "source": "gemini",
        }

    # Intelligent structured fallback when GEMINI_API_KEY is not configured
    lower = user_message.lower()
    if any(w in lower for w in ["fever", "cold", "cough", "flu", "headache"]):
        fallback = (
            "General Wellness Guidance:\n"
            "• Rest well and stay hydrated with water, clear broths, or oral rehydration fluids.\n"
            "• Monitor your temperature and watch for warning signs like high persistent fever, confusion, or shortness of breath.\n"
            "• You can use our Symptom Checker for a structured assessment or book a visit with a General Physician on Care Connect AI.\n\n"
            "(Tip: Set GEMINI_API_KEY in your .env file to enable live Gemini AI responses.)"
        )
    elif any(w in lower for w in ["book", "appointment", "doctor", "specialist"]):
        fallback = (
            "You can browse specialists on our 'Find a Doctor' page and book an available slot directly from 'Appointment Booking'. "
            "If you are unsure which specialist to pick, try our Symptom Checker first for a specialty suggestion."
        )
    elif any(w in lower for w in ["medicine", "tablet", "pill", "drug", "dosage"]):
        fallback = (
            "You can look up general uses, precautions, and side effects on our 'Medicine Information' page. "
            "For personal dosage or prescription advice, please consult a qualified doctor or pharmacist."
        )
    else:
        fallback = (
            "Thank you for reaching out to Care Connect AI. I can help answer general health questions, "
            "guide you to our Symptom Checker, help you find a doctor, or look up general medicine information.\n\n"
            "For personalized medical advice, please book an appointment with a qualified healthcare professional.\n\n"
            "(Note: Add your GEMINI_API_KEY in .env to enable full Gemini AI conversational responses.)"
        )

    return {
        "reply": fallback,
        "is_emergency": False,
        "disclaimer": MEDICAL_DISCLAIMER,
        "source": "fallback",
    }


def analyze_symptoms(symptoms_text: str, duration: str, severity: str, age_group: str, conditions: str = "") -> dict:
    """Analyze user symptoms via Gemini API (or structured fallback) and return triage guidance."""
    is_emergency = detect_emergency(symptoms_text) or severity.lower() == "severe"

    if detect_emergency(symptoms_text):
        return {
            "urgency_level": "Emergency",
            "possible_explanations": [
                "Your described symptoms include potential emergency warning signs that require immediate in-person evaluation."
            ],
            "recommended_next_steps": [
                "Call your local emergency number (911 / 112 / 108) or go to the nearest emergency department immediately.",
                "Do not drive yourself if you feel faint, dizzy, or have chest pain or breathing difficulty.",
                "Use the Emergency Assistance button to view nearby hospitals.",
            ],
            "recommended_specialty": "Emergency Medicine / General Physician",
            "disclaimer": MEDICAL_DISCLAIMER,
        }

    system_prompt = (
        "You are a clinical triage assistant for Care Connect AI. Analyze the patient's reported symptoms "
        "and respond ONLY with valid JSON (no markdown fences) containing these exact keys:\n"
        '- "urgency_level": one of "Routine", "Prompt Care", "Urgent"\n'
        '- "possible_explanations": list of 2-4 concise, non-diagnostic possibilities in plain language\n'
        '- "recommended_next_steps": list of 3-4 practical, safe next steps (including consulting a doctor)\n'
        '- "recommended_specialty": best matching doctor specialty from '
        '["General Physician", "Cardiologist", "Pediatrician", "Dermatologist", "Neurologist", "Orthopedic Specialist"]\n'
        "Never claim a definitive diagnosis and never prescribe medication."
    )
    user_prompt = (
        f"Symptoms: {symptoms_text}\n"
        f"Duration: {duration}\n"
        f"Severity: {severity}\n"
        f"Age Group: {age_group}\n"
        f"Existing Conditions: {conditions or 'None reported'}"
    )

    ai_text = _call_gemini(system_prompt, user_prompt, temperature=0.2)
    if ai_text:
        cleaned = re.sub(r"^```(?:json)?|```$", "", ai_text.strip(), flags=re.MULTILINE).strip()
        try:
            parsed = json.loads(cleaned)
            return {
                "urgency_level": parsed.get("urgency_level", "Prompt Care"),
                "possible_explanations": parsed.get("possible_explanations", []),
                "recommended_next_steps": parsed.get("recommended_next_steps", []),
                "recommended_specialty": parsed.get("recommended_specialty", "General Physician"),
                "disclaimer": MEDICAL_DISCLAIMER,
            }
        except json.JSONDecodeError:
            pass

    # Structured rule-based fallback
    lower = symptoms_text.lower()
    specialty = "General Physician"
    if any(w in lower for w in ["rash", "skin", "itch", "acne", "eczema", "hives"]):
        specialty = "Dermatologist"
    elif any(w in lower for w in ["migraine", "headache", "dizzy", "numbness", "tingling"]):
        specialty = "Neurologist"
    elif any(w in lower for w in ["joint", "knee", "back pain", "sprain", "fracture", "shoulder"]):
        specialty = "Orthopedic Specialist"
    elif any(w in lower for w in ["palpitation", "blood pressure", "heart"]):
        specialty = "Cardiologist"
    elif age_group.lower() in ["child", "infant", "pediatric"]:
        specialty = "Pediatrician"

    urgency = "Urgent" if is_emergency else ("Prompt Care" if severity.lower() == "moderate" else "Routine")

    return {
        "urgency_level": urgency,
        "possible_explanations": [
            "Mild viral or seasonal illness, environmental irritation, or lifestyle-related strain (non-diagnostic).",
            "Localized inflammation or underlying condition that a clinician can evaluate through an exam.",
        ],
        "recommended_next_steps": [
            f"Schedule a consultation with a {specialty} for an accurate medical evaluation.",
            "Keep track of symptom changes, temperature, and any triggers to share with your doctor.",
            "Stay hydrated, rest, and seek immediate care if symptoms worsen rapidly.",
        ],
        "recommended_specialty": specialty,
        "disclaimer": MEDICAL_DISCLAIMER,
    }


def get_medicine_ai_info(query: str) -> dict | None:
    """Fetch general educational medicine info via Gemini if not found in local SQLite DB."""
    system_prompt = (
        "You are a pharmacology reference assistant for Care Connect AI. "
        "Provide general educational information about the requested medicine. "
        "NEVER recommend prescription medicines or specific dosages. "
        "Respond ONLY with valid JSON (no markdown fences) with keys:\n"
        '- "name": string\n'
        '- "generic_name": string\n'
        '- "category": string\n'
        '- "uses": string\n'
        '- "precautions": string\n'
        '- "side_effects": string\n'
        '- "otc_or_rx": string'
    )
    ai_text = _call_gemini(system_prompt, f"Medicine query: {query}", temperature=0.2)
    if not ai_text:
        return None
    cleaned = re.sub(r"^```(?:json)?|```$", "", ai_text.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return None
