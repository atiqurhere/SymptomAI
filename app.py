"""
AI Healthcare Symptom Checker
PLP22106 - Ravensbourne University London
Team: Md. Atiqur Rahman · Abu Taher · Moajjem Bhuiyan
"""

import os
import json
import time
import re
import requests
from flask import Flask, render_template, request, jsonify, Response, stream_with_context
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# ── OpenRouter config ─────────────────────────────────────────────────────────
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_OPENROUTER_MODEL = "anthropic/claude-sonnet-4"

# ── ICD-10 keyword → entity map (NLP simulation) ──────────────────────────────
ICD10_MAP = {
    "fever": {"code": "R50.9", "entity": "Pyrexia"},
    "temperature": {"code": "R50.9", "entity": "Pyrexia"},
    "cough": {"code": "R05", "entity": "Cough"},
    "dry cough": {"code": "R05.9", "entity": "Dry cough"},
    "fatigue": {"code": "R53.83", "entity": "Fatigue"},
    "tired": {"code": "R53.83", "entity": "Fatigue"},
    "loss of taste": {"code": "R43.8", "entity": "Ageusia"},
    "loss of smell": {"code": "R43.0", "entity": "Anosmia"},
    "chest pain": {"code": "R07.9", "entity": "Chest pain"},
    "shortness of breath": {"code": "R06.00", "entity": "Dyspnoea"},
    "breathless": {"code": "R06.00", "entity": "Dyspnoea"},
    "sweating": {"code": "R61", "entity": "Hyperhidrosis"},
    "headache": {"code": "R51", "entity": "Headache"},
    "stiff neck": {"code": "M43.6", "entity": "Torticollis"},
    "light sensitivity": {"code": "H53.1", "entity": "Photophobia"},
    "photophobia": {"code": "H53.1", "entity": "Photophobia"},
    "nausea": {"code": "R11.0", "entity": "Nausea"},
    "vomiting": {"code": "R11.1", "entity": "Vomiting"},
    "diarrhoea": {"code": "R19.7", "entity": "Diarrhoea"},
    "diarrhea": {"code": "R19.7", "entity": "Diarrhoea"},
    "abdominal pain": {"code": "R10.9", "entity": "Abdominal pain"},
    "stomach pain": {"code": "R10.9", "entity": "Abdominal pain"},
    "runny nose": {"code": "J00", "entity": "Rhinorrhoea"},
    "sneezing": {"code": "R06.7", "entity": "Sneezing"},
    "sore throat": {"code": "J02.9", "entity": "Pharyngitis"},
    "rash": {"code": "R21", "entity": "Skin rash"},
    "joint pain": {"code": "M25.50", "entity": "Arthralgia"},
    "muscle ache": {"code": "M79.1", "entity": "Myalgia"},
    "dizziness": {"code": "R42", "entity": "Dizziness"},
    "confusion": {"code": "R41.3", "entity": "Confusion"},
    "palpitations": {"code": "R00.2", "entity": "Palpitations"},
    "back pain": {"code": "M54.5", "entity": "Low back pain"},
}

def extract_nlp_entities(symptom_text: str) -> list:
    """Simulate spaCy NLP entity extraction."""
    text_lower = symptom_text.lower()
    entities = []
    seen = set()

    # Multi-word first
    for phrase, info in sorted(ICD10_MAP.items(), key=lambda x: -len(x[0])):
        if phrase in text_lower and phrase not in seen:
            entities.append({
                "text": phrase,
                "entity": info["entity"],
                "icd10": info["code"],
                "confidence": round(0.88 + (len(phrase) % 5) * 0.02, 2)
            })
            seen.add(phrase)

    return entities[:8]


def build_system_prompt() -> str:
    return """You are a clinical AI assistant for an NHS-aligned symptom checker prototype (PLP22106 academic project, Ravensbourne University London).

Your role: Given a patient's symptoms and extracted NLP entities, produce a structured JSON medical analysis.

CRITICAL: Always respond with ONLY valid JSON — no preamble, no markdown fences, no explanation outside the JSON.

Response format:
{
  "conditions": [
    {
      "name": "Condition Name",
      "icd10": "X00.0",
      "confidence": 87,
      "description": "Brief 1-sentence clinical description",
      "typical_duration": "X–Y days"
    }
  ],
  "risk_level": "LOW|MODERATE|HIGH|CRITICAL",
  "risk_reasoning": "One sentence explaining why this risk level was assigned",
  "triage_advice": "Clear next-step advice for the patient",
  "red_flags": ["list", "of", "warning", "signs", "to", "watch", "for"],
  "self_care": ["tip 1", "tip 2", "tip 3"],
  "gp_recommended": true|false,
  "emergency_999": false,
  "disclaimer": "This is not a medical diagnosis. Always consult a qualified GP."
}

Rules:
- Return exactly 3 conditions ordered by confidence (highest first), confidences must sum to 100
- risk_level CRITICAL only for chest pain + shortness of breath combos, signs of stroke, severe allergic reaction
- risk_level HIGH for: meningitis signs, severe chest pain, difficulty breathing
- risk_level MODERATE for: flu, COVID, GI infections with moderate symptoms
- risk_level LOW for: common cold, mild allergies, minor symptoms
- emergency_999: true ONLY if CRITICAL risk
- Be medically accurate but write for a general audience"""


def build_user_message(symptoms: str, entities: list) -> str:
    entity_str = json.dumps(entities, indent=2) if entities else "[]"
    return f"""Patient reported symptoms: "{symptoms}"

NLP-extracted medical entities (ICD-10 mapped):
{entity_str}

Analyse these symptoms and return the structured JSON response."""


def get_openrouter_api_key() -> str:
    return os.environ.get("OPENROUTER_API_KEY", "").strip()


def get_openrouter_model() -> str:
    return os.environ.get("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip() or DEFAULT_OPENROUTER_MODEL


def build_openrouter_headers(api_key: str) -> dict:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": os.environ.get("OPENROUTER_HTTP_REFERER", "http://127.0.0.1:5000"),
        "X-Title": os.environ.get("OPENROUTER_APP_NAME", "SymptomAI"),
    }
    return headers


def strip_json_fences(raw: str) -> str:
    raw = raw.strip()
    raw = re.sub(r"^```json\s*", "", raw)
    raw = re.sub(r"^```\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    return raw.strip()


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/nlp", methods=["POST"])
def nlp_extract():
    """Stage 1: Extract NLP entities from symptoms."""
    data = request.get_json()
    symptoms = data.get("symptoms", "").strip()
    if not symptoms:
        return jsonify({"error": "No symptoms provided"}), 400

    time.sleep(0.6)  # simulate processing
    entities = extract_nlp_entities(symptoms)
    return jsonify({"entities": entities, "input": symptoms})


@app.route("/api/analyse", methods=["POST"])
def analyse():
    """Stage 2-4: Run ML classifier + risk scoring via OpenRouter."""
    data = request.get_json()
    symptoms = data.get("symptoms", "").strip()
    entities = data.get("entities", [])

    if not symptoms:
        return jsonify({"error": "No symptoms provided"}), 400

    api_key = get_openrouter_api_key()
    if not api_key or api_key == "your-api-key-here":
        # Demo mode fallback
        return jsonify(get_demo_result(symptoms))

    try:
        model = get_openrouter_model()
        payload = {
            "model": model,
            "max_tokens": 1000,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": build_system_prompt()},
                {"role": "user", "content": build_user_message(symptoms, entities)},
            ],
        }
        response = requests.post(
            OPENROUTER_API_URL,
            headers=build_openrouter_headers(api_key),
            json=payload,
            timeout=90,
        )
        if response.status_code == 401:
            return jsonify({"error": "Invalid OpenRouter API key. Check your OPENROUTER_API_KEY."}), 401

        response.raise_for_status()
        body = response.json()
        raw = body.get("choices", [{}])[0].get("message", {}).get("content", "")
        if not raw:
            return jsonify({"error": "OpenRouter returned an empty model response."}), 502

        raw = strip_json_fences(raw)
        result = json.loads(raw)
        result["powered_by"] = body.get("model", model)
        return jsonify(result)

    except requests.RequestException as e:
        return jsonify({"error": f"OpenRouter request failed: {e}"}), 502
    except json.JSONDecodeError:
        return jsonify({"error": "Model response was not valid JSON. Try again or choose another model."}), 502
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/explain", methods=["POST"])
def explain():
    """Stream a detailed plain-English explanation of the results."""
    data = request.get_json()
    symptoms = data.get("symptoms", "")
    result = data.get("result", {})

    api_key = get_openrouter_api_key()
    if not api_key or api_key == "your-api-key-here":
        demo_text = (
            f"Based on the symptoms '{symptoms}', the AI model identified patterns consistent with "
            f"{result.get('conditions', [{}])[0].get('name', 'the listed conditions')}. "
            "In a real deployment, this section would stream a detailed clinical explanation using OpenRouter. "
            "The model analyses symptom combinations, cross-references ICD-10 codes, and provides evidence-based guidance."
        )
        def demo_stream():
            for word in demo_text.split():
                yield f"data: {word} \n\n"
                time.sleep(0.05)
            yield "data: [DONE]\n\n"
        return Response(
            stream_with_context(demo_stream()),
            content_type="text/event-stream; charset=utf-8",
            headers={"Cache-Control": "no-cache"},
        )

    conditions_str = ", ".join(c["name"] for c in result.get("conditions", []))
    risk = result.get("risk_level", "UNKNOWN")

    prompt = (
        f"A patient has reported these symptoms: '{symptoms}'. "
        f"The AI model predicted: {conditions_str} (risk: {risk}). "
        "In 3–4 clear, empathetic paragraphs written for a non-medical audience: "
        "1) Explain what these conditions mean, 2) Why the risk level was assigned, "
        "3) What the patient should do next, 4) What red flags to watch for. "
        "Do NOT use bullet points. Write as flowing prose. Keep it under 250 words. "
        "End with the disclaimer that this is not a medical diagnosis."
    )

    def generate():
        model = get_openrouter_model()
        payload = {
            "model": model,
            "max_tokens": 400,
            "temperature": 0.3,
            "stream": True,
            "messages": [{"role": "user", "content": prompt}],
        }

        try:
            with requests.post(
                OPENROUTER_API_URL,
                headers=build_openrouter_headers(api_key),
                json=payload,
                timeout=120,
                stream=True,
            ) as response:
                # OpenRouter streams SSE in UTF-8; force decoding to avoid mojibake.
                response.encoding = "utf-8"
                if response.status_code == 401:
                    yield "data: Invalid OpenRouter API key. Check your OPENROUTER_API_KEY.\n\n"
                    yield "data: [DONE]\n\n"
                    return
                if response.status_code >= 400:
                    err_text = response.text[:500].replace("\n", " ")
                    yield f"data: OpenRouter error: {err_text}\n\n"
                    yield "data: [DONE]\n\n"
                    return

                for raw_line in response.iter_lines(decode_unicode=False):
                    if not raw_line:
                        continue

                    line = raw_line.decode("utf-8", errors="replace")
                    if not line or not line.startswith("data: "):
                        continue
                    chunk = line[6:].strip()
                    if chunk == "[DONE]":
                        break

                    try:
                        event = json.loads(chunk)
                    except json.JSONDecodeError:
                        continue

                    delta = event.get("choices", [{}])[0].get("delta", {}).get("content")
                    if isinstance(delta, list):
                        text = "".join(part.get("text", "") for part in delta if isinstance(part, dict))
                    else:
                        text = delta or ""

                    if text:
                        yield f"data: {text}\n\n"
        except requests.RequestException as e:
            yield f"data: OpenRouter request failed: {e}\n\n"
        yield "data: [DONE]\n\n"

    return Response(
        stream_with_context(generate()),
        content_type="text/event-stream; charset=utf-8",
        headers={"Cache-Control": "no-cache"},
    )


def get_demo_result(symptoms: str) -> dict:
    """Fallback demo results when no API key is set."""
    s = symptoms.lower()
    if any(w in s for w in ["chest pain", "heart"]):
        return {
            "conditions": [
                {"name": "Angina / Cardiac Event", "icd10": "I20.9", "confidence": 72, "description": "Reduced blood flow to the heart causing chest discomfort.", "typical_duration": "Ongoing"},
                {"name": "Anxiety / Panic Attack", "icd10": "F41.0", "confidence": 18, "description": "Intense anxiety episode mimicking cardiac symptoms.", "typical_duration": "Minutes–hours"},
                {"name": "Costochondritis", "icd10": "M94.0", "confidence": 10, "description": "Inflammation of rib cartilage causing chest wall pain.", "typical_duration": "Weeks"},
            ],
            "risk_level": "HIGH", "risk_reasoning": "Chest pain with breathing difficulty requires urgent cardiac evaluation.",
            "triage_advice": "Call 999 or go to A&E immediately if pain is severe or spreading to your arm or jaw.",
            "red_flags": ["Pain radiating to arm or jaw", "Severe shortness of breath", "Loss of consciousness"],
            "self_care": ["Stop physical activity", "Sit or lie down", "Loosen tight clothing"],
            "gp_recommended": True, "emergency_999": False,
            "disclaimer": "This is not a medical diagnosis. Always consult a qualified GP.", "powered_by": "demo-mode"
        }
    elif any(w in s for w in ["meningitis", "stiff neck", "neck"]):
        return {
            "conditions": [
                {"name": "Bacterial Meningitis", "icd10": "G00.9", "confidence": 61, "description": "Life-threatening bacterial infection of the meninges.", "typical_duration": "Days–weeks"},
                {"name": "Viral Meningitis", "icd10": "G02", "confidence": 29, "description": "Viral inflammation of the meninges, usually less severe.", "typical_duration": "7–10 days"},
                {"name": "Migraine with Aura", "icd10": "G43.1", "confidence": 10, "description": "Severe headache with neurological symptoms.", "typical_duration": "4–72 hours"},
            ],
            "risk_level": "HIGH", "risk_reasoning": "Stiff neck with fever and light sensitivity are classic meningitis signs.",
            "triage_advice": "Go to A&E immediately. Do not wait for a GP appointment.",
            "red_flags": ["Non-blanching rash", "High fever", "Severe photophobia", "Confusion"],
            "self_care": ["Avoid bright lights", "Stay hydrated", "Rest in a quiet room"],
            "gp_recommended": True, "emergency_999": False,
            "disclaimer": "This is not a medical diagnosis. Always consult a qualified GP.", "powered_by": "demo-mode"
        }
    elif any(w in s for w in ["runny", "sneez", "mild"]):
        return {
            "conditions": [
                {"name": "Common Cold (Rhinovirus)", "icd10": "J00", "confidence": 82, "description": "Viral upper respiratory tract infection, typically mild.", "typical_duration": "7–10 days"},
                {"name": "Seasonal Allergic Rhinitis", "icd10": "J30.1", "confidence": 13, "description": "Immune response to airborne allergens like pollen.", "typical_duration": "Seasonal"},
                {"name": "Influenza (early stage)", "icd10": "J11.1", "confidence": 5, "description": "Viral infection that can progress rapidly.", "typical_duration": "5–7 days"},
            ],
            "risk_level": "LOW", "risk_reasoning": "Mild upper respiratory symptoms without fever suggest a simple cold.",
            "triage_advice": "Self-care at home. See a GP if symptoms worsen or last more than 10 days.",
            "red_flags": ["High fever above 39°C", "Difficulty swallowing", "Symptoms lasting >2 weeks"],
            "self_care": ["Rest and stay hydrated", "Paracetamol for discomfort", "Honey and lemon for sore throat"],
            "gp_recommended": False, "emergency_999": False,
            "disclaimer": "This is not a medical diagnosis. Always consult a qualified GP.", "powered_by": "demo-mode"
        }
    else:
        # Default: COVID-like
        return {
            "conditions": [
                {"name": "COVID-19 (SARS-CoV-2)", "icd10": "U07.1", "confidence": 87, "description": "Respiratory viral infection caused by the SARS-CoV-2 coronavirus.", "typical_duration": "5–14 days"},
                {"name": "Influenza A/B", "icd10": "J11.1", "confidence": 9, "description": "Seasonal influenza virus causing respiratory illness.", "typical_duration": "5–7 days"},
                {"name": "Common Cold (Rhinovirus)", "icd10": "J00", "confidence": 4, "description": "Mild viral upper respiratory infection.", "typical_duration": "7–10 days"},
            ],
            "risk_level": "MODERATE", "risk_reasoning": "Classic COVID-19 symptom pattern with fever and loss of taste.",
            "triage_advice": "Isolate at home. Take a lateral flow test. Contact NHS 111 if symptoms worsen.",
            "red_flags": ["Difficulty breathing", "Persistent chest pain", "Confusion", "Lips turning blue"],
            "self_care": ["Rest and hydrate", "Paracetamol for fever", "Monitor oxygen with a pulse oximeter if available"],
            "gp_recommended": False, "emergency_999": False,
            "disclaimer": "This is not a medical diagnosis. Always consult a qualified GP.", "powered_by": "demo-mode"
        }


if __name__ == "__main__":
    print("\n" + "="*55)
    print("  AI Symptom Checker — PLP22106")
    print("  Ravensbourne University London")
    print("="*55)
    api_key = get_openrouter_api_key()
    model = get_openrouter_model()
    if not api_key or api_key == "your-api-key-here":
        print("  ⚠  No API key detected — running in DEMO mode")
        print("  Set OPENROUTER_API_KEY in .env to enable live AI")
    else:
        print(f"  ✓  OpenRouter connected ({model})")
    print(f"  → Open: http://127.0.0.1:5000")
    print("="*55 + "\n")
    app.run(debug=True, port=5000)
