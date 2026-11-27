"""
Cardiac AI System — Unified Flask Backend
Combines: Auth | LVH Detection | CHD Risk Prediction | Heart Failure Risk Prediction
"""

from flask import Flask
from flask_cors import CORS

from modules.auth.routes        import auth_bp
from modules.lvh.routes         import lvh_bp
from modules.chd.routes         import chd_bp
from modules.heart_failure.routes import hf_bp
from db import init_all_tables

app = Flask(__name__)

# ── CORS — allow all origins for all routes incl. preflight ──
CORS(app, resources={r"/*": {"origins": "*"}},
     supports_credentials=False,
     allow_headers=["Content-Type", "Authorization"],
     methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"])

# ── Register blueprints ──────────────────────────────────────
app.register_blueprint(auth_bp, url_prefix="/api/auth")
app.register_blueprint(lvh_bp,  url_prefix="/api/lvh")
app.register_blueprint(chd_bp,  url_prefix="/api/chd")
app.register_blueprint(hf_bp,   url_prefix="/api/hf")

# ── Create all DB tables on startup ─────────────────────────
init_all_tables()

if __name__ == "__main__":
    print("=" * 65)
    print("  Cardiac AI System  |  Unified Backend  |  Port 5000")
    print("=" * 65)
    print("  Auth              → /api/auth/...")
    print("  LVH Detection     → /api/lvh/...")
    print("  CHD Prediction    → /api/chd/...")
    print("  Heart Failure     → /api/hf/...")
    print("=" * 65)
    app.run(debug=True, host="0.0.0.0", port=5000)