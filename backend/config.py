"""
Shared configuration for all modules.
Update DB credentials and API keys here.
"""

import tempfile

# ── Groq API (shared across all modules for OCR/extraction) ─
GROQ_API_KEY = 
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL   = "llama-3.3-70b-versatile"

# ── MySQL ────────────────────────────────────────────────────
DB_CONFIG = {
    "host":     "localhost",
    "port":     3306,
    "user":     "root",
    "password": "Amanda@123",
    "database": "healthapp"
}

# ── File upload ──────────────────────────────────────────────
UPLOAD_FOLDER      = tempfile.gettempdir()
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "bmp", "tiff"}
MAX_CONTENT_MB     = 16
