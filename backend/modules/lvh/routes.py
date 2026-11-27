"""
LVH Blueprint — all routes are prefixed with /api/lvh (set in app.py)
"""

import json
import base64
import datetime
import tempfile
import os

from flask import Blueprint, request, jsonify, send_file
from io import BytesIO

from db import get_db
from modules.lvh.model import (
    run_onnx_predict, run_gradcam,
    LVH_THRESHOLD, NUM_FRAMES, LVH_MODEL_LOADED
)
from modules.lvh.pdf import build_lvh_pdf

lvh_bp = Blueprint("lvh", __name__)


# ── Health ───────────────────────────────────────────────────
@lvh_bp.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "healthy", "model_loaded": LVH_MODEL_LOADED, "threshold": LVH_THRESHOLD})


# ── Fast ONNX predict ────────────────────────────────────────
@lvh_bp.route("/predict", methods=["POST"])
def predict():
    try:
        if "video" not in request.files:
            return jsonify({"error": "No video file provided"}), 400
        video_file = request.files["video"]
        if not video_file.filename:
            return jsonify({"error": "Empty filename"}), 400
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
            video_file.save(tmp.name)
            tmp_path = tmp.name
        try:
            lvh_prob, prediction, confidence = run_onnx_predict(tmp_path)
            return jsonify({
                "success":          True,
                "lvh_probability":  round(lvh_prob, 4),
                "prediction":       prediction,
                "prediction_label": "LVH Detected" if prediction else "No LVH",
                "threshold":        LVH_THRESHOLD,
                "confidence":       confidence,
            })
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Grad-CAM++ explain ───────────────────────────────────────
@lvh_bp.route("/explain", methods=["POST"])
def explain():
    try:
        if "video" not in request.files:
            return jsonify({"error": "No video file provided"}), 400
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
            request.files["video"].save(tmp.name)
            tmp_path = tmp.name
        try:
            import numpy as np
            heatmaps, frame_importance, top3_idx, probs = run_gradcam(tmp_path)
            lvh_prob   = float(probs[1])
            prediction = int(lvh_prob >= LVH_THRESHOLD)
            fi_arr     = np.array(frame_importance)
            peak_frame = int(np.argmax(fi_arr)) + 1
            high_act   = int((fi_arr > fi_arr.mean()).sum())
            spread     = "Focal" if high_act <= 4 else "Diffuse"
            risk = ("High" if lvh_prob >= 0.65 else "Borderline" if lvh_prob >= 0.40 else "Low")
            return jsonify({
                "success":          True,
                "heatmap_frames":   heatmaps,
                "frame_importance": frame_importance,
                "top3_frames":      top3_idx,
                "lvh_probability":  round(lvh_prob, 4),
                "prediction":       prediction,
                "prediction_label": "LVH Detected" if prediction else "No LVH",
                "threshold":        LVH_THRESHOLD,
                "peak_frame":       peak_frame,
                "high_act_count":   high_act,
                "spread":           spread,
                "risk_level":       risk,
                "confidence":       round(max(probs) * 100, 2),
                "num_frames":       NUM_FRAMES,
            })
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    except Exception as e:
        import traceback
        return jsonify({"success": False, "error": str(e), "trace": traceback.format_exc()}), 500


# ── PDF preview (no DB save) ─────────────────────────────────
@lvh_bp.route("/report", methods=["POST"])
def generate_report():
    try:
        data       = request.get_json()
        patient_id = data.get("patient_id", "—")
        report_date = datetime.datetime.now().strftime("%d %B %Y  %H:%M")
        buf = build_lvh_pdf(
            patient_id, data.get("doctor_name",""), data.get("doctor_comment",""),
            data.get("filename","echocardiogram"),
            float(data["lvh_probability"]), int(data["prediction"]),
            data["prediction_label"], float(data["threshold"]),
            float(data["confidence"]), int(data["peak_frame"]),
            int(data["high_act_count"]), data["spread"], data["risk_level"],
            int(data["num_frames"]), data["frame_importance"],
            data["top3_frames"], data["heatmap_frames"], report_date
        )
        return send_file(buf, mimetype="application/pdf",
                         as_attachment=True, download_name=f"lvh_report_{patient_id}.pdf")
    except Exception as e:
        import traceback
        return jsonify({"success": False, "error": str(e), "trace": traceback.format_exc()}), 500


# ── Save report to DB ────────────────────────────────────────
@lvh_bp.route("/save-report", methods=["POST"])
def save_report():
    try:
        data       = request.get_json()
        patient_id = (data.get("patient_id") or "").strip() or "Unknown"
        report_date = datetime.datetime.now().strftime("%d %B %Y  %H:%M")
        pdf_buf = build_lvh_pdf(
            patient_id, data.get("doctor_name",""), data.get("doctor_comment",""),
            data.get("filename","echocardiogram"),
            float(data["lvh_probability"]), int(data["prediction"]),
            data["prediction_label"], float(data["threshold"]),
            float(data["confidence"]), int(data["peak_frame"]),
            int(data["high_act_count"]), data["spread"], data["risk_level"],
            int(data["num_frames"]), data["frame_importance"],
            data["top3_frames"], data["heatmap_frames"], report_date
        )
        pdf_bytes = pdf_buf.getvalue()
        conn = get_db()
        cur  = conn.cursor()
        cur.execute("""
            INSERT INTO lvh (
                patient_id, doctor_name, doctor_comment, video_filename,
                prediction, prediction_label, lvh_probability, confidence,
                risk_level, threshold, peak_frame, high_act_count, spread,
                num_frames, frame_importance, top3_frames, xai_json, pdf_data
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            patient_id, data.get("doctor_name",""), data.get("doctor_comment",""),
            data.get("filename","echocardiogram"),
            int(data["prediction"]), data["prediction_label"],
            float(data["lvh_probability"]), float(data["confidence"]),
            data["risk_level"], float(data["threshold"]),
            int(data["peak_frame"]), int(data["high_act_count"]), data["spread"],
            int(data["num_frames"]),
            json.dumps(data["frame_importance"]),
            json.dumps(data["top3_frames"]),
            json.dumps({k: v for k, v in data.items() if k != "heatmap_frames"}),
            pdf_bytes,
        ))
        conn.commit()
        record_id = cur.lastrowid
        cur.close(); conn.close()
        return jsonify({
            "success":    True,
            "record_id":  record_id,
            "pdf_base64": base64.b64encode(pdf_bytes).decode("utf-8"),
            "message":    f"LVH report saved with ID {record_id}"
        })
    except Exception as e:
        import traceback
        return jsonify({"success": False, "error": str(e), "trace": traceback.format_exc()}), 500


# ── List reports ─────────────────────────────────────────────
@lvh_bp.route("/reports", methods=["GET"])
def list_reports():
    try:
        conn = get_db()
        cur  = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT id, patient_id, doctor_name, prediction, prediction_label,
                   lvh_probability, risk_level, confidence, created_at
            FROM lvh ORDER BY created_at DESC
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
@lvh_bp.route("/reports/<int:report_id>/pdf", methods=["GET"])
def download_pdf(report_id):
    try:
        conn = get_db()
        cur  = conn.cursor()
        cur.execute("SELECT pdf_data, patient_id FROM lvh WHERE id=%s", (report_id,))
        row = cur.fetchone()
        cur.close(); conn.close()
        if not row:
            return jsonify({"error": "Report not found"}), 404
        pdf_data, patient_id = row
        return send_file(BytesIO(pdf_data), mimetype="application/pdf",
                         as_attachment=True,
                         download_name=f"lvh_report_{patient_id}_{report_id}.pdf")
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Update threshold ─────────────────────────────────────────
@lvh_bp.route("/update-threshold", methods=["POST"])
def update_threshold():
    from modules.lvh import model as lvh_model
    try:
        new_val = float(request.get_json().get("threshold", LVH_THRESHOLD))
        if not 0 <= new_val <= 1:
            return jsonify({"error": "Threshold must be between 0 and 1"}), 400
        lvh_model.LVH_THRESHOLD = new_val
        return jsonify({"success": True, "threshold": new_val})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
