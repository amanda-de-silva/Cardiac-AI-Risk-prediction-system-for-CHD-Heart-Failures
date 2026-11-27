"""
CHD model loading, prediction, SHAP explanations, and mock fallback.
"""

import numpy as np
import pandas as pd
import joblib
from pathlib import Path

BASE_DIR   = Path(__file__).resolve().parents[3]
MODEL_DIR  = BASE_DIR / "backend" / "models"

FEATURE_NAMES = [
    "gender", "age", "education", "currentSmoker", "cigsPerDay",
    "BPMeds", "prevalentStroke", "prevalentHyp", "diabetes",
    "totChol", "sysBP", "diaBP", "BMI", "Pulse", "glucose"
]

try:
    model  = joblib.load(MODEL_DIR / "best_extratrees_pca.pkl")
    scaler = joblib.load(MODEL_DIR / "scaler.pkl")
    pca    = joblib.load(MODEL_DIR / "pca.pkl")
    CHD_MODEL_LOADED = True
    print("✅ CHD models loaded")
except Exception as e:
    model = scaler = pca = None
    CHD_MODEL_LOADED = False
    print(f"⚠️  CHD models not found: {e}  (mock mode)")


def build_features(data: dict) -> pd.DataFrame:
    education_map = {"Elementary": 0, "High School": 1, "College": 2, "Graduate": 3}
    row = {
        "gender":          data.get("gender", 0),
        "age":             data.get("age", 50),
        "education":       education_map.get(data.get("education", "High School"), 1),
        "currentSmoker":   data.get("currentSmoker", 0),
        "cigsPerDay":      data.get("cigsPerDay", 0),
        "BPMeds":          data.get("BPMeds", 0),
        "prevalentStroke": data.get("prevalentStroke", 0),
        "prevalentHyp":    data.get("prevalentHyp", 0),
        "diabetes":        data.get("diabetes", 0),
        "totChol":         data.get("totChol", 200),
        "sysBP":           data.get("sysBP", 120),
        "diaBP":           data.get("diaBP", 80),
        "BMI":             data.get("BMI", 25),
        "heartRate":       data.get("Pulse", 70),
        "glucose":         data.get("glucose", 85),
    }
    df = pd.DataFrame([row])
    df["pulse_pressure"] = df["sysBP"] - df["diaBP"]
    df["MAP"]            = (2 * df["diaBP"] + df["sysBP"]) / 3
    df["age_x_sysBP"]   = df["age"] * df["sysBP"]
    return df


def run_prediction(data: dict):
    df = build_features(data)
    if CHD_MODEL_LOADED:
        X_pca      = pca.transform(scaler.transform(df))
        prediction = int(model.predict(X_pca)[0])
        probability = model.predict_proba(X_pca)[0]
    else:
        prediction, probability = mock_predict(data)
    risk_pct   = probability[1] * 100
    risk_level = ("Low" if risk_pct < 25 else "Moderate" if risk_pct < 50 else
                  "High" if risk_pct < 75 else "Very High")
    return {
        "success":         True,
        "prediction":      prediction,
        "probability":     {"low_risk": float(probability[0]), "high_risk": float(probability[1])},
        "risk_percentage": float(risk_pct),
        "risk_level":      risk_level,
        "interpretation":  f"{'High' if prediction == 1 else 'Low'} risk of CHD in 10 years",
    }


def mock_predict(features: dict):
    risk = 0
    if features.get("age", 0) > 60:         risk += 0.20
    if features.get("currentSmoker", 0):    risk += 0.15
    if features.get("sysBP", 0) > 140:      risk += 0.15
    if features.get("totChol", 0) > 240:    risk += 0.10
    if features.get("diabetes", 0):         risk += 0.10
    risk = min(0.9, max(0.1, risk + (np.random.random() * 0.1 - 0.05)))
    return (1 if risk > 0.5 else 0), np.array([1 - risk, risk])
