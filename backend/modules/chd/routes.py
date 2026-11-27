"""
CHD Blueprint — all routes prefixed with /api/chd (set in app.py)
"""

import base64
import datetime
import os
import tempfile

from flask import Blueprint, request, jsonify, send_file
from io import BytesIO

from db import get_db
from modules.chd.model import run_prediction, CHD_MODEL_LOADED, FEATURE_NAMES, build_features
from modules.chd.pdf import build_chd_pdf
from shared.extraction import (
    chd_extract_from_pdf_text, chd_extract_from_image_text,
    extract_text_from_pdf, extract_text_from_image,
    save_upload, allowed_file
)

chd_bp = Blueprint("chd", __name__)

CHD_FORM_FIELDS = [
    "gender","age","education","currentSmoker","cigsPerDay",
    "BPMeds","prevalentStroke","prevalentHyp","diabetes",
    "totChol","sysBP","diaBP","BMI","Pulse","glucose"
]


# ── Health ───────────────────────────────────────────────────
@chd_bp.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "healthy", "model_loaded": CHD_MODEL_LOADED})


# ── Predict ──────────────────────────────────────────────────
@chd_bp.route("/predict", methods=["POST"])
def predict():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400
        return jsonify(run_prediction(data))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


# ── SHAP explain (chart) ─────────────────────────────────────
@chd_bp.route("/explain", methods=["POST"])
def explain():
    try:
        import shap
        import numpy as np
        import base64
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from io import BytesIO as BIO
        from modules.chd.model import model, scaler, pca, CHD_MODEL_LOADED

        if not CHD_MODEL_LOADED:
            return jsonify({"success": False, "error": "Model not loaded"}), 500

        data = request.get_json()
        df   = build_features(data)
        X_pca = pca.transform(scaler.transform(df))
        explainer   = shap.TreeExplainer(model)
        shap_values = explainer.shap_values(X_pca)
        feat_names  = [f"PC{i+1}" for i in range(12)]
        sv = shap_values[1][0] if isinstance(shap_values, list) else shap_values[0]
        indices = np.argsort(np.abs(sv))[::-1][:6]

        plt.figure(figsize=(10, 6))
        plt.barh([feat_names[i] for i in indices], [sv[i] for i in indices])
        plt.xlabel("SHAP Value (Impact on Prediction)")
        plt.title("Top 6 Feature Contributions")
        plt.tight_layout()
        buf = BIO()
        plt.savefig(buf, format="png", dpi=100, bbox_inches="tight")
        buf.seek(0)
        img_str = base64.b64encode(buf.read()).decode()
        plt.close()

        return jsonify({
            "success":            True,
            "shap_plot":          img_str,
            "feature_importance": {feat_names[i]: float(sv[i]) for i in indices},
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


# ── Extract: PDF ─────────────────────────────────────────────
@chd_bp.route("/extract/pdf", methods=["POST"])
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
                return jsonify({"success": False, "error": "Could not extract text from PDF"}), 400
            return jsonify({"success": True, "data": chd_extract_from_pdf_text(text)})
        finally:
            if os.path.exists(path): os.remove(path)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Extract: Images ──────────────────────────────────────────
@chd_bp.route("/extract/images", methods=["POST"])
def extract_images():
    try:
        files    = request.files.getlist("files")
        all_data = {k: None for k in ["sysBP","diaBP","Pulse","totChol","glucose"]}
        processed, errors = [], []
        for file in files:
            if not file.filename or not allowed_file(file.filename): continue
            path = save_upload(file)
            try:
                text = extract_text_from_image(path)
                if text.strip():
                    for k, v in chd_extract_from_image_text(text).items():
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
@chd_bp.route("/extract/combined", methods=["POST"])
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
                        pdf_data = chd_extract_from_pdf_text(text)
                        combined.update(pdf_data)
                except Exception as e:
                    errors.append(f"PDF: {e}")
                finally:
                    if os.path.exists(path): os.remove(path)
        if "images" in request.files:
            image_data = {k: None for k in ["sysBP","diaBP","Pulse","totChol","glucose"]}
            for img in request.files.getlist("images"):
                if not img.filename or not allowed_file(img.filename): continue
                path = save_upload(img)
                try:
                    text = extract_text_from_image(path)
                    if text.strip():
                        for k, v in chd_extract_from_image_text(text).items():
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


# ── PDF preview ──────────────────────────────────────────────
@chd_bp.route("/report", methods=["POST"])
def generate_report():
    try:
        data       = request.get_json() or {}
        patient_id = data.get("patient_id", "—")
        report_date = datetime.datetime.now().strftime("%d %B %Y  %H:%M")
        prediction_result = {
            "prediction":      data.get("prediction", 0),
            "risk_level":      data.get("risk_level", "Unknown"),
            "risk_percentage": data.get("risk_percentage", 0),
            "probability":     data.get("probability", {"low_risk": 1.0, "high_risk": 0.0}),
            "interpretation":  data.get("interpretation", ""),
        }
        form_data = {k: data.get(k) for k in CHD_FORM_FIELDS}
        buf = build_chd_pdf(patient_id, data.get("doctor_name",""), data.get("doctor_comment",""),
                             form_data, prediction_result, report_date)
        return send_file(buf, mimetype="application/pdf",
                         as_attachment=True, download_name=f"chd_report_{patient_id}.pdf")
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Save report to DB ────────────────────────────────────────
@chd_bp.route("/save-report", methods=["POST"])
def save_report():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "error": "No data provided"}), 400
        patient_id = (data.get("patient_id") or "").strip()
        if not patient_id:
            return jsonify({"success": False, "error": "patient_id is required"}), 400
        doctor_name    = (data.get("doctor_name")    or "").strip()
        doctor_comment = (data.get("doctor_comment") or "").strip()
        report_date    = datetime.datetime.now().strftime("%d %B %Y  %H:%M")
        prediction_result = {
            "prediction":      data.get("prediction", 0),
            "risk_level":      data.get("risk_level", "Unknown"),
            "risk_percentage": data.get("risk_percentage", 0),
            "probability":     data.get("probability", {"low_risk": 1.0, "high_risk": 0.0}),
            "interpretation":  data.get("interpretation", ""),
        }
        form_data = {k: data.get(k) for k in CHD_FORM_FIELDS}
        pdf_bytes = build_chd_pdf(patient_id, doctor_name, doctor_comment,
                                   form_data, prediction_result, report_date).getvalue()
        conn = get_db()
        cur  = conn.cursor()
        cur.execute("""
            INSERT INTO chd (
                patient_id, doctor_name, doctor_comment,
                gender, age, education, current_smoker, cigs_per_day, bmi,
                bp_meds, prevalent_stroke, prevalent_hyp, diabetes,
                sys_bp, dia_bp, pulse, tot_chol, glucose,
                prediction, risk_level, risk_percentage,
                prob_low_risk, prob_high_risk, interpretation, pdf_data
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            patient_id, doctor_name, doctor_comment,
            form_data.get("gender"),  form_data.get("age"),   form_data.get("education"),
            form_data.get("currentSmoker"), form_data.get("cigsPerDay"), form_data.get("BMI"),
            form_data.get("BPMeds"),  form_data.get("prevalentStroke"),
            form_data.get("prevalentHyp"), form_data.get("diabetes"),
            form_data.get("sysBP"),   form_data.get("diaBP"),
            form_data.get("Pulse"),   form_data.get("totChol"), form_data.get("glucose"),
            prediction_result["prediction"], prediction_result["risk_level"],
            prediction_result["risk_percentage"],
            prediction_result["probability"].get("low_risk", 0),
            prediction_result["probability"].get("high_risk", 0),
            prediction_result["interpretation"], pdf_bytes,
        ))
        conn.commit()
        record_id = cur.lastrowid
        cur.close(); conn.close()
        return jsonify({
            "success":    True,
            "record_id":  record_id,
            "pdf_base64": base64.b64encode(pdf_bytes).decode("utf-8"),
            "message":    f"CHD report saved with ID {record_id}"
        })
    except Exception as e:
        import traceback
        return jsonify({"success": False, "error": str(e), "trace": traceback.format_exc()}), 500


# ── List reports ─────────────────────────────────────────────
@chd_bp.route("/reports", methods=["GET"])
def list_reports():
    try:
        conn = get_db()
        cur  = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT id, patient_id, doctor_name, gender, age,
                   prediction, risk_level, risk_percentage, created_at
            FROM chd ORDER BY created_at DESC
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
@chd_bp.route("/reports/<int:report_id>/pdf", methods=["GET"])
def download_pdf(report_id):
    try:
        conn = get_db()
        cur  = conn.cursor()
        cur.execute("SELECT pdf_data, patient_id FROM chd WHERE id=%s", (report_id,))
        row = cur.fetchone()
        cur.close(); conn.close()
        if not row:
            return jsonify({"error": "Report not found"}), 404
        return send_file(BytesIO(row[0]), mimetype="application/pdf",
                         as_attachment=True,
                         download_name=f"chd_report_{row[1]}_{report_id}.pdf")
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
