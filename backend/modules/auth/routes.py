"""
Auth Blueprint — /api/auth/...
Handles: register, login, profile, per-user report listing.
"""

import hashlib
import os
import datetime
import traceback

from flask import Blueprint, request, jsonify
from db import get_db

auth_bp = Blueprint("auth", __name__)

SPECIALIZATIONS = [
    "Cardiologist", "General Practitioner", "Internist",
    "Cardiac Surgeon", "Radiologist", "Other"
]

# ── Helpers ──────────────────────────────────────────────────

def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    hashed = hashlib.sha256((salt + password).encode()).hexdigest()
    return f"{salt}:{hashed}"

def verify_password(password: str, stored: str) -> bool:
    try:
        salt, hashed = stored.split(":")
        return hashlib.sha256((salt + password).encode()).hexdigest() == hashed
    except Exception:
        return False

def get_user_by_id(user_id):
    conn = get_db()
    cur  = conn.cursor(dictionary=True)
    cur.execute("SELECT id, full_name, email, role, patient_id, specialization, created_at FROM users WHERE id=%s", (user_id,))
    row  = cur.fetchone()
    cur.close(); conn.close()
    return row

# ── Register ─────────────────────────────────────────────────
@auth_bp.route("/register", methods=["POST"])
def register():
    try:
        data           = request.get_json() or {}
        full_name      = (data.get("full_name")      or "").strip()
        email          = (data.get("email")           or "").strip().lower()
        password       = (data.get("password")        or "").strip()
        role           = (data.get("role")            or "").strip()          # "patient" | "doctor"
        patient_id     = (data.get("patient_id")      or "").strip()          # required if patient
        specialization = (data.get("specialization")  or "").strip()          # required if doctor

        # ── Validation ───────────────────────────────────────
        errors = []
        if not full_name:               errors.append("Full name is required.")
        if not email or "@" not in email: errors.append("Valid email is required.")
        if len(password) < 6:           errors.append("Password must be at least 6 characters.")
        if role not in ("patient", "doctor"): errors.append("Role must be 'patient' or 'doctor'.")
        if role == "patient" and not patient_id:
            errors.append("Patient ID is required for patient accounts.")
        if role == "doctor" and not specialization:
            errors.append("Specialization is required for doctor accounts.")
        if errors:
            return jsonify({"success": False, "errors": errors}), 400

        conn = get_db()
        cur  = conn.cursor(dictionary=True)

        # Check email unique
        cur.execute("SELECT id FROM users WHERE email=%s", (email,))
        if cur.fetchone():
            cur.close(); conn.close()
            return jsonify({"success": False, "errors": ["Email already registered."]}), 409

        # Check patient_id unique for patients
        if role == "patient":
            cur.execute("SELECT id FROM users WHERE patient_id=%s AND role='patient'", (patient_id,))
            if cur.fetchone():
                cur.close(); conn.close()
                return jsonify({"success": False, "errors": ["Patient ID already in use."]}), 409

        pw_hash = hash_password(password)
        cur.execute("""
            INSERT INTO users (full_name, email, password_hash, role, patient_id, specialization)
            VALUES (%s,%s,%s,%s,%s,%s)
        """, (
            full_name, email, pw_hash, role,
            patient_id   if role == "patient" else None,
            specialization if role == "doctor"  else None,
        ))
        conn.commit()
        user_id = cur.lastrowid
        cur.close(); conn.close()

        user = get_user_by_id(user_id)
        return jsonify({"success": True, "user": user, "message": "Registration successful."}), 201

    except Exception as e:
        return jsonify({"success": False, "error": str(e), "trace": traceback.format_exc()}), 500


# ── Login ────────────────────────────────────────────────────
@auth_bp.route("/login", methods=["POST"])
def login():
    try:
        data     = request.get_json() or {}
        email    = (data.get("email")    or "").strip().lower()
        password = (data.get("password") or "").strip()

        if not email or not password:
            return jsonify({"success": False, "error": "Email and password are required."}), 400

        conn = get_db()
        cur  = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
        cur.close(); conn.close()

        if not user or not verify_password(password, user["password_hash"]):
            return jsonify({"success": False, "error": "Invalid email or password."}), 401

        # Return user without password hash
        safe_user = {k: v for k, v in user.items() if k != "password_hash"}
        if isinstance(safe_user.get("created_at"), datetime.datetime):
            safe_user["created_at"] = safe_user["created_at"].strftime("%Y-%m-%d %H:%M:%S")

        return jsonify({"success": True, "user": safe_user})

    except Exception as e:
        return jsonify({"success": False, "error": str(e), "trace": traceback.format_exc()}), 500


# ── Get profile ──────────────────────────────────────────────
@auth_bp.route("/profile/<int:user_id>", methods=["GET"])
def get_profile(user_id):
    try:
        user = get_user_by_id(user_id)
        if not user:
            return jsonify({"success": False, "error": "User not found."}), 404
        if isinstance(user.get("created_at"), datetime.datetime):
            user["created_at"] = user["created_at"].strftime("%Y-%m-%d %H:%M:%S")
        return jsonify({"success": True, "user": user})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Reports for a patient (all 3 modules) ────────────────────
@auth_bp.route("/reports/<patient_id>", methods=["GET"])
def get_patient_reports(patient_id):
    """
    Returns all saved reports across LVH, CHD, Heart Failure
    for the given patient_id — used by both patients and doctors.
    """
    try:
        conn = get_db()
        cur  = conn.cursor(dictionary=True)

        def fmt(rows, module):
            for r in rows:
                if isinstance(r.get("created_at"), datetime.datetime):
                    r["created_at"] = r["created_at"].strftime("%Y-%m-%d %H:%M:%S")
                r["module"] = module
                r.pop("pdf_data", None)        # never send blob in list
                r.pop("xai_json", None)
                r.pop("frame_importance", None)
                r.pop("top3_frames", None)
            return rows

        cur.execute("""
            SELECT id, patient_id, doctor_name, doctor_comment,
                   prediction_label, lvh_probability, confidence,
                   risk_level, created_at
            FROM lvh WHERE patient_id=%s ORDER BY created_at DESC
        """, (patient_id,))
        lvh_rows = fmt(cur.fetchall(), "LVH Detection")

        cur.execute("""
            SELECT id, patient_id, doctor_name, doctor_comment,
                   prediction, risk_level, risk_percentage, created_at
            FROM chd WHERE patient_id=%s ORDER BY created_at DESC
        """, (patient_id,))
        chd_rows = fmt(cur.fetchall(), "CHD Prediction")

        cur.execute("""
            SELECT id, patient_id, doctor_name, doctor_comment,
                   prediction, risk_level, probability, created_at
            FROM heart_failure WHERE patient_id=%s ORDER BY created_at DESC
        """, (patient_id,))
        hf_rows = fmt(cur.fetchall(), "Heart Failure")

        cur.close(); conn.close()

        all_reports = sorted(
            lvh_rows + chd_rows + hf_rows,
            key=lambda r: r["created_at"], reverse=True
        )
        return jsonify({"success": True, "reports": all_reports, "patient_id": patient_id})

    except Exception as e:
        return jsonify({"success": False, "error": str(e), "trace": traceback.format_exc()}), 500


# ── All reports (doctor view — all patients) ─────────────────
@auth_bp.route("/all-reports", methods=["GET"])
def get_all_reports():
    """Doctors only: returns reports for ALL patients."""
    try:
        conn = get_db()
        cur  = conn.cursor(dictionary=True)

        def fmt(rows, module):
            for r in rows:
                if isinstance(r.get("created_at"), datetime.datetime):
                    r["created_at"] = r["created_at"].strftime("%Y-%m-%d %H:%M:%S")
                r["module"] = module
                r.pop("pdf_data", None)
                r.pop("xai_json", None)
                r.pop("frame_importance", None)
                r.pop("top3_frames", None)
            return rows

        cur.execute("""
            SELECT id, patient_id, doctor_name, prediction_label,
                   lvh_probability, risk_level, created_at FROM lvh ORDER BY created_at DESC
        """)
        lvh_rows = fmt(cur.fetchall(), "LVH Detection")

        cur.execute("""
            SELECT id, patient_id, doctor_name, prediction,
                   risk_level, risk_percentage, created_at FROM chd ORDER BY created_at DESC
        """)
        chd_rows = fmt(cur.fetchall(), "CHD Prediction")

        cur.execute("""
            SELECT id, patient_id, doctor_name, prediction,
                   risk_level, probability, created_at FROM heart_failure ORDER BY created_at DESC
        """)
        hf_rows = fmt(cur.fetchall(), "Heart Failure")

        cur.close(); conn.close()
        all_reports = sorted(
            lvh_rows + chd_rows + hf_rows,
            key=lambda r: r["created_at"], reverse=True
        )
        return jsonify({"success": True, "reports": all_reports})

    except Exception as e:
        return jsonify({"success": False, "error": str(e), "trace": traceback.format_exc()}), 500