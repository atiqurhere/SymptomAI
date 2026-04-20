# SymptomAI — AI Healthcare Symptom Checker
### PLP22106 · Professional Life Practice · Ravensbourne University London

**Team:** Md. Atiqur Rahman · Abu Taher · Moajjem Bhuiyan

---

## What This Is

A working prototype of an AI-powered symptom checker that demonstrates:
- **NLP entity extraction** — symptoms → ICD-10 medical codes
- **ML classification** — ranked condition predictions with confidence scores
- **Risk triage** — LOW / MODERATE / HIGH / CRITICAL severity scoring
- **Streaming AI explanation** — OpenRouter-hosted models generate plain-English clinical summaries

The app works in **Demo Mode** (no API key needed) with realistic pre-built results, or in **Live Mode** with a real OpenRouter API key for genuine AI responses.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11 + Flask |
| AI/LLM | OpenRouter (default: anthropic/claude-sonnet-4) |
| NLP | Custom ICD-10 entity extractor (simulates spaCy) |
| Frontend | Vanilla HTML + CSS + JavaScript |
| Fonts | Space Mono + DM Sans + DM Mono |
| Styling | Custom CSS with CSS variables, no frameworks |

---

## Quick Start

### 1. Install dependencies

```bash
cd symptom-checker
pip install -r requirements.txt
```

### 2. Set your API key (optional — works without it)

```bash
cp .env.example .env
# Edit .env and paste your OpenRouter API key
# Get one at: https://openrouter.ai/keys
```

### 3. Run the app

```bash
python app.py
```

### 4. Open in browser

```
http://127.0.0.1:5000
```

---

## Demo Mode vs Live Mode

| Feature | Demo Mode | Live Mode |
|---------|-----------|-----------|
| Symptom analysis | Pre-built results | Real OpenRouter model |
| NLP extraction | ICD-10 keyword map | ICD-10 keyword map |
| AI explanation | Sample text | Streamed from OpenRouter |
| API key needed | No | Yes |
| Status badge | 🟡 Demo mode | 🟢 OpenRouter API · live |

Demo mode supports these symptom sets:
- `fever, dry cough, fatigue, loss of taste` → COVID-19
- `chest pain, shortness of breath, sweating` → Cardiac
- `headache, stiff neck, light sensitivity, fever` → Meningitis
- `runny nose, mild sore throat, sneezing` → Common cold
- `abdominal pain, nausea, vomiting, diarrhoea` → GI infection
- Any other input → COVID-like default result

---

## Project Structure

```
symptom-checker/
├── app.py                  # Flask backend + OpenRouter API + NLP logic
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template
├── .gitignore
├── README.md
├── templates/
│   └── index.html          # Main UI template
└── static/
    ├── css/
    │   └── style.css       # Dark luxury design system
    └── js/
        └── app.js          # Frontend: pipeline animation + API calls + SSE streaming
```

---

## API Endpoints

### `POST /api/nlp`
Extract ICD-10 entities from symptom text.
```json
// Request
{ "symptoms": "fever, dry cough, fatigue" }

// Response
{
  "entities": [
    { "text": "fever", "entity": "Pyrexia", "icd10": "R50.9", "confidence": 0.92 },
    { "text": "dry cough", "entity": "Dry cough", "icd10": "R05.9", "confidence": 0.90 },
    { "text": "fatigue", "entity": "Fatigue", "icd10": "R53.83", "confidence": 0.88 }
  ]
}
```

### `POST /api/analyse`
Run ML classification + risk scoring (via OpenRouter API or demo fallback).
```json
// Request
{ "symptoms": "fever, dry cough, fatigue", "entities": [...] }

// Response
{
  "conditions": [
    { "name": "COVID-19", "icd10": "U07.1", "confidence": 87, "description": "...", "typical_duration": "5–14 days" },
    ...
  ],
  "risk_level": "MODERATE",
  "risk_reasoning": "...",
  "triage_advice": "...",
  "red_flags": ["...", "..."],
  "self_care": ["...", "..."],
  "gp_recommended": false,
  "emergency_999": false,
  "powered_by": "anthropic/claude-sonnet-4"
}
```

### `POST /api/explain`
Stream a plain-English explanation (Server-Sent Events).
```json
// Request
{ "symptoms": "...", "result": { ... } }

// Response: SSE stream
data: The symptoms you...
data: described suggest...
data: [DONE]
```

---

## Presentation Tips

1. **Open the app before presenting** — it loads instantly on localhost
2. **Use the quick-select chips** for fast demos without typing
3. **Demo flow (recommended):**
   - Start: type `fever, dry cough, fatigue, loss of taste` → shows COVID + MODERATE risk
   - Then: click `Cardiac` chip → shows HIGH risk + A&E badge
   - Then: click `Mild cold` → shows LOW risk + self-care
  - Finally: click **Generate explanation** to stream the live OpenRouter model response
4. **The status badge** in the top-right shows whether OpenRouter API is connected

---

## Ethical Considerations

- Every output includes a mandatory medical disclaimer
- No symptom data is stored or logged
- The tool explicitly states it is not a medical diagnosis
- Designed with NHS MHRA AI as Medical Device guidelines in mind
- Risk levels are conservative (errs toward seeking professional help)

---

## Academic Context

This project satisfies:
- **LO1** — Explores AI Healthcare as a professional computing landscape
- **LO2** — Demonstrates ideation, prototyping, and reflective practice
- **LO3** — Evidences Python, Flask, NLP pipeline, OpenRouter API, and streaming SSE

**Regulated by:** UK MHRA · NHS AI Lab Standards · UK GDPR / Data Protection Act 2018

---

*This is a prototype for academic demonstration. Not for clinical use.*
