"""
Shared file extraction utilities (OCR + Groq LLM parsing).
Used by CHD and Heart Failure modules.
"""

import os
import json
import requests
import tempfile
import pytesseract
import platform
from werkzeug.utils import secure_filename
from config import GROQ_API_KEY, GROQ_API_URL, GROQ_MODEL, UPLOAD_FOLDER, ALLOWED_EXTENSIONS

if platform.system() == "Windows":
    pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _call_groq(prompt: str) -> str:
    """Send a prompt to Groq and return the raw text response."""
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": "You are a medical data extraction assistant. Respond ONLY with valid JSON."},
            {"role": "user",   "content": prompt},
        ],
        "temperature": 0.1,
        "max_tokens":  500,
    }
    resp = requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=30)
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"].strip()
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0].strip()
    elif "```" in content:
        content = content.split("```")[1].split("```")[0].strip()
    return content


def save_upload(file) -> str:
    """Save an uploaded file to the temp folder and return its path."""
    filename = secure_filename(file.filename)
    path = os.path.join(UPLOAD_FOLDER, filename)
    file.save(path)
    return path


def extract_text_from_pdf(file_path: str) -> str:
    """Extract all text from a PDF file."""
    import PyPDF2
    with open(file_path, "rb") as f:
        return "".join(p.extract_text() or "" for p in PyPDF2.PdfReader(f).pages)


def extract_text_from_image(file_path: str) -> str:
    """Run OCR on an image file and return the text."""
    from PIL import Image as PILImage
    return pytesseract.image_to_string(PILImage.open(file_path))


# ── HF-specific extraction ───────────────────────────────────

def hf_extract_from_pdf_text(text: str) -> dict:
    template = '{"age":null,"sex":null,"high_blood_pressure":null,"diabetes":null}'
    try:
        raw = _call_groq(f"Extract age, sex, high_blood_pressure, diabetes from:\n\n{text}\n\nRespond ONLY: {template}")
        return _hf_normalize_pdf(json.loads(raw))
    except Exception as e:
        print(f"HF PDF extract error: {e}")
        return json.loads(template)


def hf_extract_from_image_text(text: str) -> dict:
    keys = ["anaemia","creatinine_phosphokinase","ejection_fraction","platelets","serum_creatinine","serum_sodium"]
    template = json.dumps({k: None for k in keys})
    try:
        raw = _call_groq(f"Extract {', '.join(keys)} from:\n\n{text}\n\nRespond ONLY: {template}")
        return _hf_normalize_image(json.loads(raw))
    except Exception as e:
        print(f"HF image extract error: {e}")
        return {k: None for k in keys}


def _hf_normalize_pdf(data: dict) -> dict:
    d = data.copy()
    if d.get("sex"):
        s = str(d["sex"]).strip().upper()
        d["sex"] = 1 if s in ["MALE","M","1"] else (0 if s in ["FEMALE","F","0"] else None)
    for key in ["high_blood_pressure","diabetes"]:
        if d.get(key) is not None:
            v = d[key]
            if isinstance(v, bool):               d[key] = int(v)
            elif str(v).upper() in ["TRUE","YES","1","POSITIVE"]:  d[key] = 1
            elif str(v).upper() in ["FALSE","NO","0","NEGATIVE"]:  d[key] = 0
            else:                                  d[key] = None
    return d


def _hf_normalize_image(data: dict) -> dict:
    d = data.copy()
    if d.get("anaemia") is not None:
        v = d["anaemia"]
        if isinstance(v, bool):                    d["anaemia"] = int(v)
        elif str(v).upper() in ["TRUE","YES","1","POSITIVE"]: d["anaemia"] = 1
        elif str(v).upper() in ["FALSE","NO","0","NEGATIVE"]: d["anaemia"] = 0
        else:                                       d["anaemia"] = None
    return d


# ── CHD-specific extraction ──────────────────────────────────

def chd_extract_from_pdf_text(text: str) -> dict:
    keys = ["age","gender","education","currentSmoker","cigsPerDay","BPMeds","prevalentStroke","prevalentHyp","BMI","diabetes"]
    template = json.dumps({k: None for k in keys})
    try:
        raw = _call_groq(f"From this PDF text, extract: {', '.join(keys)}\n\n{text}\n\nRespond ONLY: {template}")
        return _chd_normalize_pdf(json.loads(raw))
    except Exception as e:
        print(f"CHD PDF extract error: {e}")
        return {k: None for k in keys}


def chd_extract_from_image_text(text: str) -> dict:
    keys = ["sysBP","diaBP","Pulse","totChol","glucose"]
    template = json.dumps({k: None for k in keys})
    try:
        raw = _call_groq(
            f'From this medical report, extract sysBP, diaBP, Pulse, totChol, glucose.\n'
            f'If you see "Blood Pressure" like "120/80", extract sysBP=120 and diaBP=80.\n\n'
            f'{text}\n\nRespond ONLY: {template}'
        )
        return json.loads(raw)
    except Exception as e:
        print(f"CHD image extract error: {e}")
        return {k: None for k in keys}


def _chd_normalize_pdf(data: dict) -> dict:
    d = data.copy()
    if d.get("gender"):
        g = str(d["gender"]).strip().upper()
        d["gender"] = 1 if g in ["MALE","M","1"] else (0 if g in ["FEMALE","F","0"] else None)
    for key in ["currentSmoker","BPMeds","prevalentStroke","prevalentHyp","diabetes"]:
        if d.get(key) is not None:
            v = d[key]
            if isinstance(v, bool):               d[key] = int(v)
            elif str(v).upper() in ["TRUE","YES","1","POSITIVE","SMOKER"]:     d[key] = 1
            elif str(v).upper() in ["FALSE","NO","0","NEGATIVE","NON-SMOKER"]: d[key] = 0
            else:                                  d[key] = None
    return d
