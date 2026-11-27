"""
Heart Failure Blueprint — all routes prefixed with /api/hf (set in app.py)
"""

import base64
import datetime
import os

from flask import Blueprint, request, jsonify, send_file
from io import BytesIO

from db import get_db
from modules.heart_failure.model import (
    run_prediction, validate_input, HF_MODEL_LOADED, FEATURE_NAMES
)
from modules.heart_failure.pdf import build_hf_pdf
from shared.extraction import (
    hf_extract_from_pdf_text, hf_extract_from_image_text,
    extract_text_from_pdf, extract_text_from_image,
    save_upload, allowed_file
)

hf_bp = Blueprint("hf", __name__)


# ── Health ───────────────────────────────────────────────────
@hf_bp.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "healthy", "model_loaded": HF_MODEL_LOADED})


# ── Predict ──────────────────────────────────────────────────
@hf_bp.route("/predict", methods=["POST"])
def predict():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400
        result = run_prediction(data)
        if "error" in result:
            return jsonify(result), 400
        result["patient_data"] = data
        return jsonify(result)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Batch predict ────────────────────────────────────────────
@hf_bp.route("/batch_predict", methods=["POST"])
def batch_predict():
    try:
        data = request.get_json()
        if not data or "patients" not in data:
            return jsonify({"error": "No patients data provided"}), 400
        results = []
        for idx, pd_data in enumerate(data["patients"]):
            result = run_prediction(pd_data)
            result["patient_index"] = idx
            results.append(result)
        return jsonify({"success": True, "total_patients": len(data["patients"]), "results": results})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Feature info ─────────────────────────────────────────────
@hf_bp.route("/feature_info", methods=["GET"])
def feature_info():
    from modules.heart_failure.model import FEATURE_DESCRIPTIONS
    info = {f: {
        "description": FEATURE_DESCRIPTIONS.get(f,""),
        "type": "binary" if f in ["anaemia","diabetes","high_blood_pressure","sex"] else "continuous"
    } for f in FEATURE_NAMES}
    return jsonify({"features": info, "total_features": len(FEATURE_NAMES)})


# ── Extract: PDF ─────────────────────────────────────────────
@hf_bp.route("/extract/pdf", methods=["POST"])
def extract_pdf():
    try:
        if "file" not in request.files:
            return jsonify({"success": False, "error": "No file provided"}), 400
        file = request.files["file"]
        if not file.filename.lower().endswith(".pdf"):
            return jsonify({"success": False, "error": "File must be a PDF"}), 400
        path = save_upload(file)
        try:
            text = extract_text_from_pdf(path)
            if not text.strip():
                return jsonify({"success": False, "error": "Could not extract text"}), 400
            return jsonify({"success": True, "data": hf_extract_from_pdf_text(text)})
        finally:
            if os.path.exists(path): os.remove(path)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Extract: Images ──────────────────────────────────────────
@hf_bp.route("/extract/images", methods=["POST"])
def extract_images():
    try:
        files    = request.files.getlist("files")
        all_data = {k: None for k in ["anaemia","creatinine_phosphokinase","ejection_fraction","platelets","serum_creatinine","serum_sodium"]}
        processed, errors = [], []
        for file in files:
            if not file.filename or not allowed_file(file.filename): continue
            path = save_upload(file)
            try:
                text = extract_text_from_image(path)
                if text.strip():
                    for k, v in hf_extract_from_image_text(text).items():
                        if all_data.get(k) is None and v is not None: all_data[k] = v
                    processed.append(file.filename)
            except Exception as e:
                errors.append(f"{file.filename}: {e}")
            finally:
                if os.path.exists(path): os.remove(path)
        return jsonify({"success": True, "data": all_data, "processed_files": processed,
                        "errors": errors or None})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Extract: Combined ────────────────────────────────────────
@hf_bp.route("/extract/combined", methods=["POST"])
def extract_combined():
    try:
        combined, pdf_data, image_data, errors = {}, None, None, []
        if "pdf" in request.files:
            f = request.files["pdf"]
            if f.filename and f.filename.lower().endswith(".pdf"):
                path = save_upload(f)
                try:
                    text = extract_text_from_pdf(path)
                    if text.strip():
                        pdf_data = hf_extract_from_pdf_text(text)
                        combined.update(pdf_data)
                except Exception as e:
                    errors.append(f"PDF: {e}")
                finally:
                    if os.path.exists(path): os.remove(path)
        if "images" in request.files:
            image_data = {k: None for k in ["anaemia","creatinine_phosphokinase","ejection_fraction","platelets","serum_creatinine","serum_sodium"]}
            for img in request.files.getlist("images"):
                if not img.filename or not allowed_file(img.filename): continue
                path = save_upload(img)
                try:
                    text = extract_text_from_image(path)
                    if text.strip():
                        for k, v in hf_extract_from_image_text(text).items():
                            if image_data.get(k) is None and v is not None: image_data[k] = v
                except Exception as e:
                    errors.append(f"Image: {e}")
                finally:
                    if os.path.exists(path): os.remove(path)
            combined.update(image_data)
        if not pdf_data and not image_data:
            return jsonify({"success": False, "error": "No valid files provided"}), 400
        return jsonify({"success": True, "data": combined,
                        "sources": {"pdf": pdf_data is not None, "images": image_data is not None},
                        "errors": errors or None})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── PDF preview (no DB save) ─────────────────────────────────
@hf_bp.route("/report", methods=["POST"])
def generate_report():
    try:
        data        = request.get_json() or {}
        patient_id  = data.get("patient_id", "—")
        report_date = datetime.datetime.now().strftime("%d %B %Y  %H:%M")
        prediction_result = {
            "prediction":  data.get("prediction", 0),
            "risk_level":  data.get("risk_level", "Unknown"),
            "probability": data.get("probability", 0),
            "topFactors":  data.get("topFactors", []),
        }
        form_data = {k: data.get(k) for k in FEATURE_NAMES}
        buf = build_hf_pdf(patient_id, data.get("doctor_name",""), data.get("doctor_comment",""),
                            form_data, prediction_result, report_date)
        return send_file(buf, mimetype="application/pdf",
                         as_attachment=True, download_name=f"hf_report_{patient_id}.pdf")
    except Exception as e:
        return jsonify({"success": False, "error": str(e), "trace": traceback.format_exc()}), 500


# ── Save report to DB ────────────────────────────────────────
@hf_bp.route("/save-report", methods=["POST"])
def save_report():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "error": "No JSON data received"}), 400

        # ── Required: prediction result must exist ────────────
        if data.get("prediction") is None and data.get("risk_level") is None:
            return jsonify({"success": False,
                            "error": "No prediction result found. Please run a prediction first."}), 400

        # ── Optional patient/doctor details — use defaults ────
        patient_id     = (data.get("patient_id")     or "").strip() or "Not specified"
        doctor_name    = (data.get("doctor_name")    or "").strip()
        doctor_comment = (data.get("doctor_comment") or "").strip()
        report_date    = datetime.datetime.now().strftime("%d %B %Y  %H:%M")

        prediction_result = {
            "prediction":  int(data.get("prediction")  or 0),
            "risk_level":  str(data.get("risk_level")  or "Unknown"),
            "probability": float(data.get("probability") or 0),
            "topFactors":  data.get("topFactors") or [],
        }
        # Build form_data — fall back to None (displayed as "—" in PDF)
        form_data = {k: data.get(k) for k in FEATURE_NAMES}
        pdf_bytes = build_hf_pdf(patient_id, doctor_name, doctor_comment,
                                  form_data, prediction_result, report_date).getvalue()
        conn = get_db()
        cur  = conn.cursor()
        cur.execute("""
            INSERT INTO heart_failure (
                patient_id, doctor_name, doctor_comment,
                age, sex, anaemia, diabetes, high_blood_pressure,
                ejection_fraction, creatinine_phosphokinase,
                platelets, serum_creatinine, serum_sodium,
                prediction, risk_level, probability, pdf_data
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            patient_id, doctor_name, doctor_comment,
            form_data.get("age"),        form_data.get("sex"),
            form_data.get("anaemia"),    form_data.get("diabetes"),
            form_data.get("high_blood_pressure"),
            form_data.get("ejection_fraction"),
            form_data.get("creatinine_phosphokinase"),
            form_data.get("platelets"),
            form_data.get("serum_creatinine"),
            form_data.get("serum_sodium"),
            prediction_result["prediction"],
            prediction_result["risk_level"],
            prediction_result["probability"],
            pdf_bytes,
        ))
        conn.commit()
        record_id = cur.lastrowid
        cur.close(); conn.close()
        return jsonify({
            "success":    True,
            "record_id":  record_id,
            "pdf_base64": base64.b64encode(pdf_bytes).decode("utf-8"),
            "message":    f"HF report saved with ID {record_id}"
        })
    except Exception as e:
        import traceback
        return jsonify({"success": False, "error": str(e), "trace": traceback.format_exc()}), 500


# ── List reports ─────────────────────────────────────────────
@hf_bp.route("/reports", methods=["GET"])
def list_reports():
    try:
        conn = get_db()
        cur  = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT id, patient_id, doctor_name, age, sex,
                   prediction, risk_level, probability, created_at
            FROM heart_failure ORDER BY created_at DESC
        """)
        rows = cur.fetchall()
        cur.close(); conn.close()
        for r in rows:
            if isinstance(r.get("created_at"), datetime.datetime):
                r["created_at"] = r["created_at"].strftime("%Y-%m-%d %H:%M:%S")
        return jsonify({"success": True, "reports": rows})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Download PDF ─────────────────────────────────────────────
@hf_bp.route("/reports/<int:report_id>/pdf", methods=["GET"])
def download_pdf(report_id):
    try:
        conn = get_db()
        cur  = conn.cursor()
        cur.execute("SELECT pdf_data, patient_id FROM heart_failure WHERE id=%s", (report_id,))
        row = cur.fetchone()
        cur.close(); conn.close()
        if not row:
            return jsonify({"error": "Report not found"}), 404
        return send_file(BytesIO(row[0]), mimetype="application/pdf",
                         as_attachment=True,
                         download_name=f"hf_report_{row[1]}_{report_id}.pdf")
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500