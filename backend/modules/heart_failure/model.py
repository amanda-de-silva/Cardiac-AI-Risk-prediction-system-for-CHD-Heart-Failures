"""
Heart Failure model loading, prediction, SHAP explanations.

Model files expected in backend/models/:
  model_hf.pkl   — calibrated pipeline (may be classifier OR regressor)
  scaler_hf.pkl  — StandardScaler
  xgb_model.pkl  — raw XGBoostClassifier (used for probability + SHAP)
"""

import numpy as np
import pandas as pd
import pickle
import traceback
from pathlib import Path

BASE_DIR  = Path(__file__).resolve().parents[3]
MODEL_DIR = BASE_DIR / "backend" / "models" /"heart"

FEATURE_NAMES = [
    "age", "anaemia", "creatinine_phosphokinase", "diabetes",
    "ejection_fraction", "high_blood_pressure", "platelets",
    "serum_creatinine", "serum_sodium", "sex"
]

FEATURE_DESCRIPTIONS = {
    "age":                      "older age",
    "ejection_fraction":        "reduced heart pumping ability",
    "serum_creatinine":         "impaired kidney function",
    "serum_sodium":             "low blood sodium level",
    "anaemia":                  "presence of anaemia",
    "high_blood_pressure":      "history of high blood pressure",
    "platelets":                "platelet count",
    "diabetes":                 "diabetes status",
    "creatinine_phosphokinase": "elevated muscle enzyme levels",
    "sex":                      "biological sex",
}

# ── Load models ───────────────────────────────────────────────
model     = None
scaler    = None
xgb_model = None
explainer = None
HF_MODEL_LOADED = False
_load_error = ""

try:
    import shap

    with open(MODEL_DIR / "model.pkl",  "rb") as f: model     = pickle.load(f)
    with open(MODEL_DIR / "scaler.pkl", "rb") as f: scaler    = pickle.load(f)
    with open(MODEL_DIR / "xgb_model.pkl", "rb") as f: xgb_model = pickle.load(f)

    explainer = shap.TreeExplainer(xgb_model)
    HF_MODEL_LOADED = True
    print("✅ Heart Failure models loaded")

    # Log what kind of model_hf is so we know how to call it
    try:
        from sklearn.base import is_classifier
        _model_hf_is_classifier = is_classifier(model)
    except Exception:
        _model_hf_is_classifier = hasattr(model, "classes_")
    print(f"   model_hf.pkl is_classifier={_model_hf_is_classifier}  "
          f"has_predict_proba={hasattr(model,'predict_proba')}")

except Exception as e:
    _load_error = str(e)
    print(f"⚠️  HF models not found: {e}  (mock mode active)")


# ── Helpers ───────────────────────────────────────────────────

def _get_probability(patient_df, patient_scaled):
    """
    Returns float death probability using the best available method:
      1. xgb_model.predict_proba  (raw XGBoost — always a classifier)
      2. model.predict_proba       (calibrated pipeline — only if it's a classifier)
      3. model.predict             (regressor output — clamp to [0,1])
    """
    # Preferred: raw XGBoost classifier
    if xgb_model is not None and hasattr(xgb_model, "predict_proba"):
        try:
            return float(xgb_model.predict_proba(patient_scaled)[0][1])
        except Exception:
            pass

    # Fallback 1: calibrated pipeline if it's a classifier
    if model is not None and hasattr(model, "predict_proba"):
        try:
            from sklearn.base import is_classifier
            if is_classifier(model):
                return float(model.predict_proba(patient_df)[0][1])
        except Exception:
            pass

    # Fallback 2: regressor — use raw prediction clamped to [0, 1]
    if model is not None and hasattr(model, "predict"):
        try:
            raw = float(model.predict(patient_df)[0])
            return float(np.clip(raw, 0.0, 1.0))
        except Exception:
            pass

    raise RuntimeError("No usable model found to generate a prediction.")


def interpret_shap_value(shap_val):
    a = abs(shap_val)
    if a >= 0.6:   return "strongly increases risk"   if shap_val > 0 else "strongly reduces risk"
    elif a >= 0.3: return "moderately increases risk" if shap_val > 0 else "moderately reduces risk"
    elif a >= 0.1: return "slightly increases risk"   if shap_val > 0 else "slightly reduces risk"
    return "has minimal impact"


def generate_shap_explanations(patient_data, shap_values):
    explanations = []
    for i, feature in enumerate(FEATURE_NAMES):
        sv  = float(shap_values[i])
        impact = interpret_shap_value(sv)
        val    = float(patient_data[feature]) if hasattr(patient_data, "__getitem__") \
                 else float(patient_data.iloc[0][feature])
        label  = FEATURE_DESCRIPTIONS.get(feature, feature)
        if feature == "ejection_fraction":
            desc = f"Heart pumping ability ({val:.0f}%) {impact}"
        elif feature == "serum_creatinine":
            desc = f"Serum creatinine ({val:.1f} mg/dL) {impact}"
        elif feature == "age":
            desc = f"Patient age ({val:.0f} yrs) {impact}"
        elif feature == "serum_sodium":
            desc = f"Serum sodium ({val:.0f} mEq/L) {impact}"
        else:
            desc = f"{label.capitalize()} {impact}"
        explanations.append({
            "feature":     feature,
            "value":       val,
            "impact":      impact,
            "shap_value":  sv,
            "description": desc,
        })
    explanations.sort(key=lambda x: abs(x["shap_value"]), reverse=True)
    return explanations


def get_risk_level(probability):
    if probability < 0.25: return "Low"
    if probability < 0.50: return "Moderate"
    if probability < 0.75: return "High"
    return "Very High"


def validate_input(data):
    errors = []
    for f in FEATURE_NAMES:
        if f not in data:
            errors.append(f"Missing required field: {f}")
    validations = {
        "age":                      (1,   95),
        "ejection_fraction":        (14,  80),
        "serum_creatinine":         (0.5, 9.4),
        "serum_sodium":             (0,   148),
        "creatinine_phosphokinase": (0,   7861),
        "platelets":                (0,   850000),
        "anaemia":                  (0,   1),
        "high_blood_pressure":      (0,   1),
        "diabetes":                 (0,   1),
        "sex":                      (0,   1),
    }
    for f, (mn, mx) in validations.items():
        if f in data:
            try:
                v = float(data[f])
                if not (mn <= v <= mx):
                    errors.append(f"{f} must be between {mn} and {mx}")
            except (ValueError, TypeError):
                errors.append(f"{f} must be a valid number")
    return errors


def run_prediction(data: dict):
    errs = validate_input(data)
    if errs:
        return {"error": "Validation failed", "details": errs}

    patient_df     = pd.DataFrame([{f: float(data[f]) for f in FEATURE_NAMES}])
    patient_scaled = scaler.transform(patient_df) if scaler is not None else patient_df.values

    if HF_MODEL_LOADED:
        try:
            death_prob   = _get_probability(patient_df, patient_scaled)
            death_pred   = int(death_prob >= 0.5)

            # SHAP on xgb_model with scaled data
            shap_vals    = explainer.shap_values(patient_scaled)
            # TreeExplainer may return list (binary) or array
            if isinstance(shap_vals, list):
                shap_row = shap_vals[1][0] if len(shap_vals) > 1 else shap_vals[0][0]
            else:
                shap_row = shap_vals[0]

            explanations = generate_shap_explanations(patient_df.iloc[0], shap_row)
            model_ver    = "XGBoost"

        except Exception as e:
            # Model failed — fall back to mock so frontend always gets a result
            print(f"⚠️  Prediction error (falling back to mock): {e}\n{traceback.format_exc()}")
            death_prob, explanations = mock_predict(patient_df.iloc[0])
            death_pred = int(death_prob >= 0.5)
            model_ver  = "Mock (model error)"
    else:
        death_prob, explanations = mock_predict(patient_df.iloc[0])
        death_pred = int(death_prob >= 0.5)
        model_ver  = "Mock (models not loaded)"

    return {
        "success":       True,
        "prediction":    death_pred,
        "probability":   float(death_prob),
        "risk_level":    get_risk_level(death_prob),
        "topFactors":    explanations[:5],
        "allFactors":    explanations,
        "model_version": model_ver,
    }


def mock_predict(patient_data):
    risk = 0.0
    if patient_data["age"] > 65:                 risk += 0.20
    if patient_data["ejection_fraction"] < 30:   risk += 0.30
    elif patient_data["ejection_fraction"] < 40: risk += 0.15
    if patient_data["serum_creatinine"] > 1.5:   risk += 0.25
    if patient_data["serum_sodium"] < 135:       risk += 0.15
    if patient_data["anaemia"] == 1:             risk += 0.10
    if patient_data["high_blood_pressure"] == 1: risk += 0.08
    risk = min(0.95, max(0.05, risk + (np.random.random() * 0.1 - 0.05)))
    mock_shap = []
    for feature in FEATURE_NAMES:
        if feature == "ejection_fraction":
            sv = -0.5 if patient_data[feature] > 40 else 0.6
        elif feature == "serum_creatinine":
            sv = 0.3 if patient_data[feature] > 1.5 else -0.2
        elif feature == "age":
            sv = 0.25 if patient_data[feature] > 65 else -0.15
        elif feature == "serum_sodium":
            sv = 0.18 if patient_data[feature] < 135 else -0.12
        else:
            sv = float(np.random.uniform(-0.15, 0.15))
        mock_shap.append(sv)
    return risk, generate_shap_explanations(patient_data, mock_shap)