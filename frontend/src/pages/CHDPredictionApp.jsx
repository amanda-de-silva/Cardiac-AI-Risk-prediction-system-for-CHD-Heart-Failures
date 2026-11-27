import React, { useState } from "react";
import {
  Heart,
  Activity,
  AlertCircle,
  CheckCircle,
  TrendingUp,
  Info,
  Upload,
  FileText,
  Image,
  X,
  Loader,
  Save,
  FileDown,
} from "lucide-react";

const FactorBar = ({ icon, label, value, isPositive }) => {
  const absValue = Math.abs(value);
  const percentage = Math.min(absValue * 100, 100);
  return (
    <div className="space-y-2">
      <div className="flex items-start gap-2">
        <div className={isPositive ? "text-green-600" : "text-red-600"}>
          {icon}
        </div>
        <div className="flex-1">
          <div className="text-sm text-gray-700">{label}</div>
          <div className="relative h-2 mt-2 overflow-hidden bg-gray-200 rounded-full">
            <div
              className={`absolute top-0 h-full transition-all ${isPositive ? "bg-green-500" : "bg-red-500"}`}
              style={{ width: `${percentage}%` }}
            />
          </div>
        </div>
        <div
          className={`text-sm font-semibold ${isPositive ? "text-green-600" : "text-red-600"}`}
        >
          {value > 0 ? "+" : ""}
          {value.toFixed(2)}
        </div>
      </div>
    </div>
  );
};

export default function CHDPredictionApp() {
  const [formData, setFormData] = useState({
    gender: 0,
    age: "",
    currentSmoker: 0,
    cigsPerDay: "",
    BPMeds: 0,
    prevalentStroke: 0,
    prevalentHyp: 0,
    diabetes: 0,
    totChol: "",
    sysBP: "",
    diaBP: "",
    BMI: "",
    Pulse: "",
    glucose: "",
    education: "High School",
  });

  const [errors, setErrors] = useState({});
  const [prediction, setPrediction] = useState(null);
  const [explanation, setExplanation] = useState(null);
  const [loading, setLoading] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [showExplanation, setShowExplanation] = useState(false);
  const [pdfFile, setPdfFile] = useState(null);
  const [imageFiles, setImageFiles] = useState([]);
  const [extractionResults, setExtractionResults] = useState(null);

  // Doctor / save state
  const [patientId, setPatientId] = useState("");
  const [doctorName, setDoctorName] = useState("");
  const [doctorComment, setDoctorComment] = useState("");
  const [saveLoading, setSaveLoading] = useState(false);
  const [pdfLoading, setPdfLoading] = useState(false);
  const [savedRecord, setSavedRecord] = useState(null);

  const API_URL = "http://localhost:5000/api/chd";

  const clamp = (v, min, max) => Math.min(Math.max(v, min), max);

  const fieldRules = {
    age: { min: 0, max: 120, label: "Age" },
    cigsPerDay: { min: 0, max: 200, label: "Cigarettes Per Day" },
    totChol: { min: 0, max: 700, label: "Total Cholesterol" },
    sysBP: { min: 90, max: 300, label: "Systolic BP" },
    diaBP: { min: 0, max: 200, label: "Diastolic BP" },
    BMI: { min: 0, max: 100, label: "BMI" },
    Pulse: { min: 0, max: 300, label: "Pulse" },
    glucose: { min: 0, max: 600, label: "Glucose" },
  };

  const validateField = (name, value) => {
    const rule = fieldRules[name];
    if (!rule) return "";
    if (value < rule.min) return `${rule.label} must be at least ${rule.min}`;
    if (value > rule.max) return `${rule.label} must be at most ${rule.max}`;
    return "";
  };

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    if (
      [
        "gender",
        "currentSmoker",
        "BPMeds",
        "prevalentStroke",
        "prevalentHyp",
        "diabetes",
      ].includes(name)
    ) {
      const parsed = parseFloat(value);
      setFormData((prev) => {
        const updated = { ...prev, [name]: parsed };
        if (name === "currentSmoker" && parsed === 0) updated.cigsPerDay = "";
        return updated;
      });
      return;
    }
    if (name === "education") {
      setFormData((prev) => ({ ...prev, education: value }));
      return;
    }
    if (value === "") {
      setErrors((prev) => ({ ...prev, [name]: "" }));
      setFormData((prev) => ({ ...prev, [name]: "" }));
      return;
    }
    let parsed = parseFloat(value);
    if (isNaN(parsed)) parsed = 0;
    if (parsed < 0) parsed = 0;
    setErrors((prev) => ({ ...prev, [name]: validateField(name, parsed) }));
    setFormData((prev) => ({ ...prev, [name]: parsed }));
  };

  const handleBlur = (e) => {
    const { name, value } = e.target;
    const rule = fieldRules[name];
    if (!rule || value === "") return;
    let parsed = parseFloat(value);
    if (isNaN(parsed)) parsed = rule.min;
    const clamped = clamp(parsed, rule.min, rule.max);
    setErrors((prev) => ({ ...prev, [name]: validateField(name, clamped) }));
    setFormData((prev) => ({ ...prev, [name]: clamped }));
  };

  const hasErrors = () => Object.values(errors).some((e) => e !== "");

  const handlePdfUpload = (e) => {
    const file = e.target.files[0];
    if (file && file.type === "application/pdf") setPdfFile(file);
    else alert("Please upload a valid PDF file");
  };

  const handleImageUpload = (e) => {
    const files = Array.from(e.target.files).filter((f) =>
      [
        "image/png",
        "image/jpeg",
        "image/jpg",
        "image/bmp",
        "image/tiff",
      ].includes(f.type),
    );
    setImageFiles((prev) => [...prev, ...files]);
  };

  const extractDataFromFiles = async () => {
    if (!pdfFile && imageFiles.length === 0) {
      alert("Please upload at least one file");
      return;
    }
    setExtracting(true);
    setExtractionResults(null);
    try {
      const fd = new FormData();
      if (pdfFile) fd.append("pdf", pdfFile);
      imageFiles.forEach((f) => fd.append("images", f));
      const res = await fetch(`${API_URL}/extract/combined`, {
        method: "POST",
        body: fd,
      });
      const result = await res.json();
      if (result.success) {
        setExtractionResults(result);
        const d = result.data;
        setFormData((prev) => ({
          ...prev,
          age: d.age ?? prev.age,
          gender: d.gender ?? prev.gender,
          education: d.education ?? prev.education,
          currentSmoker: d.currentSmoker ?? prev.currentSmoker,
          cigsPerDay:
            d.currentSmoker === 0 ? "" : (d.cigsPerDay ?? prev.cigsPerDay),
          BPMeds: d.BPMeds ?? prev.BPMeds,
          prevalentStroke: d.prevalentStroke ?? prev.prevalentStroke,
          prevalentHyp: d.prevalentHyp ?? prev.prevalentHyp,
          diabetes: d.diabetes ?? prev.diabetes,
          totChol: d.totChol ?? prev.totChol,
          sysBP: d.sysBP ?? prev.sysBP,
          diaBP: d.diaBP ?? prev.diaBP,
          BMI: d.BMI ?? prev.BMI,
          Pulse: d.Pulse ?? prev.Pulse,
          glucose: d.glucose ?? prev.glucose,
        }));
        alert("Data extracted and form auto-filled successfully!");
      } else {
        alert(`Extraction failed: ${result.error}`);
      }
    } catch {
      alert("Failed to connect to backend.");
    } finally {
      setExtracting(false);
    }
  };

  const buildPayload = () => ({
    ...formData,
    gender: Number(formData.gender),
    age: Number(formData.age),
    currentSmoker: Number(formData.currentSmoker),
    cigsPerDay:
      formData.currentSmoker !== 1 ? 0 : Number(formData.cigsPerDay || 0),
    BPMeds: Number(formData.BPMeds),
    prevalentStroke: Number(formData.prevalentStroke),
    prevalentHyp: Number(formData.prevalentHyp),
    diabetes: Number(formData.diabetes),
    totChol: Number(formData.totChol),
    sysBP: Number(formData.sysBP),
    diaBP: Number(formData.diaBP),
    BMI: Number(formData.BMI),
    Pulse: Number(formData.Pulse),
    glucose: Number(formData.glucose),
  });

  const handlePredict = async () => {
    if (hasErrors()) {
      alert("Please fix validation errors before predicting.");
      return;
    }
    const required = {
      age: "Age",
      totChol: "Total Cholesterol",
      sysBP: "Systolic BP",
      diaBP: "Diastolic BP",
      BMI: "BMI",
      Pulse: "Pulse",
      glucose: "Glucose",
    };
    const missing = Object.entries(required)
      .filter(
        ([k]) =>
          formData[k] === "" ||
          formData[k] === null ||
          formData[k] === undefined,
      )
      .map(([, l]) => l);
    if (missing.length > 0) {
      alert(`Please fill in:\n• ${missing.join("\n• ")}`);
      return;
    }

    setLoading(true);
    setShowExplanation(false);
    setSavedRecord(null);
    try {
      const res = await fetch(`${API_URL}/predict`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(buildPayload()),
      });
      const data = await res.json();
      if (!data || data.risk_level === undefined) {
        alert("Unexpected server response.");
        return;
      }
      setPrediction(data);
    } catch (e) {
      alert("Error: " + e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleExplain = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/explain`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(formData),
      });
      const data = await res.json();
      setExplanation(data);
      setShowExplanation(true);
    } catch (e) {
      alert("Error: " + e.message);
    } finally {
      setLoading(false);
    }
  };

  // ── Preview PDF (no save) ──────────────────────────────────
  const handlePreviewPDF = async () => {
    if (!prediction) return;
    setPdfLoading(true);
    try {
      const payload = {
        ...buildPayload(),
        ...prediction,
        patient_id: patientId || "—",
        doctor_name: doctorName,
        doctor_comment: doctorComment,
      };
      const res = await fetch(`${API_URL}/report`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        const e = await res.json();
        alert(e.error || "PDF failed");
        return;
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `chd_report_${patientId || "patient"}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      alert("Failed to generate PDF.");
    } finally {
      setPdfLoading(false);
    }
  };

  // ── Save to DB + download PDF ──────────────────────────────
  const handleSaveReport = async () => {
    if (!prediction) return;
    if (!patientId.trim()) {
      alert("Please enter a Patient ID before saving.");
      return;
    }
    setSaveLoading(true);
    setSavedRecord(null);
    try {
      const payload = {
        ...buildPayload(),
        ...prediction,
        patient_id: patientId.trim(),
        doctor_name: doctorName.trim(),
        doctor_comment: doctorComment.trim(),
      };
      const res = await fetch(`${API_URL}/save-report`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (data.success) {
        setSavedRecord({ id: data.record_id, message: data.message });
        const bytes = Uint8Array.from(atob(data.pdf_base64), (c) =>
          c.charCodeAt(0),
        );
        const blob = new Blob([bytes], { type: "application/pdf" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `chd_report_${patientId}_ID${data.record_id}.pdf`;
        a.click();
        URL.revokeObjectURL(url);
      } else {
        alert(data.error || "Failed to save report");
      }
    } catch {
      alert("Failed to connect to backend.");
    } finally {
      setSaveLoading(false);
    }
  };

  const inputClass = (name) =>
    `w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 ${errors[name] ? "border-red-400 bg-red-50" : "border-gray-300"}`;

  // ────────────────────────────────────────────────────────────
  // SHAP EXPLANATION VIEW
  // ────────────────────────────────────────────────────────────
  if (showExplanation && explanation) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-50 to-blue-50">
        <div className="container px-4 py-8 mx-auto max-w-7xl">
          <div className="mb-8 text-center">
            <div className="flex items-center justify-center gap-3 mb-3">
              <Activity className="w-10 h-10 text-indigo-600" />
              <h1 className="text-4xl font-bold text-gray-800">
                CHD Risk Prediction System
              </h1>
            </div>
          </div>
          <div className="p-6 bg-white shadow-lg rounded-xl">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-xl font-bold text-gray-800">
                Model Explanation (SHAP)
              </h2>
              <button
                onClick={() => setShowExplanation(false)}
                className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200"
              >
                Back to Results
              </button>
            </div>
            <img
              src={`data:image/png;base64,${explanation.shap_plot}`}
              alt="SHAP"
              className="w-full mb-6 rounded-lg shadow-md"
            />
            <div className="p-4 rounded-lg bg-gray-50">
              <h3 className="mb-3 font-semibold">Feature Impact Values</h3>
              <div className="space-y-2">
                {Object.entries(explanation.feature_importance).map(
                  ([f, v]) => (
                    <div key={f} className="flex items-center justify-between">
                      <span className="font-medium">{f}</span>
                      <span
                        className={`font-mono ${v > 0 ? "text-red-600" : "text-green-600"}`}
                      >
                        {v > 0 ? "+" : ""}
                        {v.toFixed(4)}
                      </span>
                    </div>
                  ),
                )}
              </div>
            </div>
            <div className="p-3 mt-4 text-sm text-yellow-800 border border-yellow-200 rounded-lg bg-yellow-50">
              <strong>Note:</strong> Positive values increase risk prediction,
              negative values decrease it.
            </div>
          </div>
        </div>
      </div>
    );
  }

  // ────────────────────────────────────────────────────────────
  // MAIN VIEW
  // ────────────────────────────────────────────────────────────
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-blue-50">
      <div className="container px-4 py-8 mx-auto max-w-7xl">
        {/* Header */}
        <div className="mb-8 text-center">
          <div className="flex items-center justify-center gap-3 mb-3">
            <Activity className="w-10 h-10 text-indigo-600" />
            <h1 className="text-4xl font-bold text-gray-800">
              CHD Risk Prediction System
            </h1>
          </div>
          <p className="text-lg text-gray-600">
            AI-powered clinical decision support with explainable predictions
          </p>
        </div>

        {/* File Upload */}
        <div className="p-6 mb-6 bg-white shadow-lg rounded-xl">
          <h2 className="flex items-center mb-4 text-2xl font-bold text-gray-800">
            <Upload className="w-6 h-6 mr-2 text-indigo-600" />
            Data Extraction from Files
          </h2>
          <div className="grid grid-cols-1 gap-4 mb-4 md:grid-cols-2">
            <div>
              <label className="block mb-2 text-sm font-medium text-gray-700">
                <FileText className="inline w-4 h-4 mr-1" />
                Upload PDF (Patient Demographics)
              </label>
              <input
                type="file"
                accept=".pdf"
                onChange={handlePdfUpload}
                className="w-full px-4 py-2 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
              />
              {pdfFile && (
                <div className="flex items-center justify-between p-2 mt-2 rounded bg-blue-50">
                  <span className="text-sm text-blue-700">{pdfFile.name}</span>
                  <button
                    onClick={() => setPdfFile(null)}
                    className="text-red-500 hover:text-red-700"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              )}
            </div>
            <div>
              <label className="block mb-2 text-sm font-medium text-gray-700">
                <Image className="inline w-4 h-4 mr-1" />
                Upload Images (Medical Reports)
              </label>
              <input
                type="file"
                accept="image/*"
                multiple
                onChange={handleImageUpload}
                className="w-full px-4 py-2 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
              />
              {imageFiles.length > 0 && (
                <div className="flex flex-wrap gap-2 mt-2">
                  {imageFiles.map((f, i) => (
                    <div
                      key={i}
                      className="flex items-center gap-1 p-2 rounded bg-green-50"
                    >
                      <span className="text-sm text-green-700">{f.name}</span>
                      <button
                        onClick={() =>
                          setImageFiles((prev) =>
                            prev.filter((_, j) => j !== i),
                          )
                        }
                        className="text-red-500 hover:text-red-700"
                      >
                        <X className="w-4 h-4" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
          <button
            onClick={extractDataFromFiles}
            disabled={extracting || (!pdfFile && imageFiles.length === 0)}
            className="w-full py-3 font-semibold text-white bg-purple-600 rounded-lg hover:bg-purple-700 disabled:bg-gray-400 disabled:cursor-not-allowed"
          >
            {extracting ? (
              <span className="flex items-center justify-center">
                <Loader className="w-5 h-5 mr-2 animate-spin" />
                Extracting Data...
              </span>
            ) : (
              "Extract & Auto-Fill Form"
            )}
          </button>
          {extractionResults && (
            <div className="p-4 mt-4 border-l-4 border-green-500 bg-green-50">
              <p className="font-semibold text-green-700">
                ✅ {extractionResults.message}
              </p>
              {extractionResults.errors?.length > 0 && (
                <ul className="mt-2 text-sm text-orange-600 list-disc list-inside">
                  {extractionResults.errors.map((e, i) => (
                    <li key={i}>{e}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* LEFT — patient form */}
          <div className="p-6 bg-white shadow-lg rounded-xl">
            <h2 className="mb-6 text-xl font-bold text-gray-800">
              Patient Information
            </h2>
            <div className="space-y-6">
              {/* Demographics */}
              <div>
                <h3 className="flex items-center gap-2 mb-4 text-base font-semibold text-gray-700">
                  <Info className="w-4 h-4" />
                  Demographics
                </h3>
                <div className="space-y-4">
                  <div>
                    <label className="block mb-1 text-sm font-medium text-gray-700">
                      Gender
                    </label>
                    <select
                      name="gender"
                      value={formData.gender}
                      onChange={handleInputChange}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
                    >
                      <option value={0}>Female</option>
                      <option value={1}>Male</option>
                    </select>
                  </div>
                  <div>
                    <label className="block mb-1 text-sm font-medium text-gray-700">
                      Age (years){" "}
                      <span className="text-xs text-gray-400">0 – 120</span>
                    </label>
                    <input
                      type="number"
                      name="age"
                      value={formData.age}
                      min={0}
                      max={120}
                      placeholder="e.g. 45"
                      onChange={handleInputChange}
                      onBlur={handleBlur}
                      className={inputClass("age")}
                    />
                    {errors.age && (
                      <p className="mt-1 text-xs text-red-500">{errors.age}</p>
                    )}
                  </div>
                  <div>
                    <label className="block mb-1 text-sm font-medium text-gray-700">
                      Education
                    </label>
                    <select
                      name="education"
                      value={formData.education}
                      onChange={handleInputChange}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
                    >
                      <option>Elementary</option>
                      <option>High School</option>
                      <option>College</option>
                      <option>Graduate</option>
                    </select>
                  </div>
                </div>
              </div>

              {/* Lifestyle */}
              <div>
                <h3 className="flex items-center gap-2 mb-4 text-base font-semibold text-gray-700">
                  <Activity className="w-4 h-4" />
                  Lifestyle
                </h3>
                <div className="space-y-4">
                  <div>
                    <label className="block mb-1 text-sm font-medium text-gray-700">
                      Current Smoker
                    </label>
                    <select
                      name="currentSmoker"
                      value={formData.currentSmoker}
                      onChange={handleInputChange}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
                    >
                      <option value={0}>No</option>
                      <option value={1}>Yes</option>
                    </select>
                  </div>
                  <div>
                    <label
                      className={`block mb-1 text-sm font-medium ${formData.currentSmoker === 0 ? "text-gray-400" : "text-gray-700"}`}
                    >
                      Cigarettes Per Day
                      {formData.currentSmoker === 0 && (
                        <span className="ml-1 text-xs italic">(disabled)</span>
                      )}
                    </label>
                    <input
                      type="number"
                      name="cigsPerDay"
                      value={formData.cigsPerDay}
                      min={0}
                      placeholder="e.g. 10"
                      onChange={handleInputChange}
                      onBlur={handleBlur}
                      disabled={formData.currentSmoker === 0}
                      className={`w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 ${
                        formData.currentSmoker === 0
                          ? "bg-gray-100 text-gray-400 border-gray-200 cursor-not-allowed"
                          : errors.cigsPerDay
                            ? "border-red-400 bg-red-50"
                            : "border-gray-300"
                      }`}
                    />
                  </div>
                  <div>
                    <label className="block mb-1 text-sm font-medium text-gray-700">
                      BMI
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      name="BMI"
                      value={formData.BMI}
                      min={0}
                      max={100}
                      placeholder="e.g. 24.5"
                      onChange={handleInputChange}
                      onBlur={handleBlur}
                      className={inputClass("BMI")}
                    />
                    {errors.BMI && (
                      <p className="mt-1 text-xs text-red-500">{errors.BMI}</p>
                    )}
                  </div>
                </div>
              </div>

              {/* Medical History */}
              <div>
                <h3 className="mb-4 text-base font-semibold text-gray-700">
                  Medical History
                </h3>
                <div className="space-y-4">
                  {[
                    { name: "BPMeds", label: "BP Medication" },
                    { name: "prevalentStroke", label: "Prevalent Stroke" },
                    { name: "prevalentHyp", label: "Hypertension" },
                    { name: "diabetes", label: "Diabetes" },
                  ].map(({ name, label }) => (
                    <div key={name}>
                      <label className="block mb-1 text-sm font-medium text-gray-700">
                        {label}
                      </label>
                      <select
                        name={name}
                        value={formData[name]}
                        onChange={handleInputChange}
                        className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
                      >
                        <option value={0}>No</option>
                        <option value={1}>Yes</option>
                      </select>
                    </div>
                  ))}
                </div>
              </div>

              {/* Vital Signs */}
              <div>
                <h3 className="mb-4 text-base font-semibold text-gray-700">
                  Vital Signs
                </h3>
                <div className="space-y-4">
                  {[
                    {
                      name: "sysBP",
                      label: "Systolic BP (mmHg)",
                      hint: "90–300",
                      step: "0.1",
                    },
                    {
                      name: "diaBP",
                      label: "Diastolic BP (mmHg)",
                      hint: "",
                      step: "0.1",
                    },
                    {
                      name: "Pulse",
                      label: "Pulse (bpm)",
                      hint: "",
                      step: "1",
                    },
                  ].map(({ name, label, hint, step }) => (
                    <div key={name}>
                      <label className="block mb-1 text-sm font-medium text-gray-700">
                        {label}{" "}
                        {hint && (
                          <span className="text-xs text-gray-400">{hint}</span>
                        )}
                      </label>
                      <input
                        type="number"
                        step={step}
                        name={name}
                        value={formData[name]}
                        placeholder={`e.g. ${name === "sysBP" ? "120" : name === "diaBP" ? "80" : "72"}`}
                        onChange={handleInputChange}
                        onBlur={handleBlur}
                        className={inputClass(name)}
                      />
                      {errors[name] && (
                        <p className="mt-1 text-xs text-red-500">
                          {errors[name]}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* Lab Results */}
              <div>
                <h3 className="mb-4 text-base font-semibold text-gray-700">
                  Lab Results
                </h3>
                <div className="space-y-4">
                  {[
                    {
                      name: "totChol",
                      label: "Total Cholesterol (mg/dL)",
                      step: "0.1",
                    },
                    { name: "glucose", label: "Glucose (mg/dL)", step: "1" },
                  ].map(({ name, label, step }) => (
                    <div key={name}>
                      <label className="block mb-1 text-sm font-medium text-gray-700">
                        {label}
                      </label>
                      <input
                        type="number"
                        step={step}
                        name={name}
                        value={formData[name]}
                        placeholder={
                          name === "totChol" ? "e.g. 200" : "e.g. 85"
                        }
                        onChange={handleInputChange}
                        onBlur={handleBlur}
                        className={inputClass(name)}
                      />
                      {errors[name] && (
                        <p className="mt-1 text-xs text-red-500">
                          {errors[name]}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <button
                onClick={handlePredict}
                disabled={loading || hasErrors()}
                className="flex items-center justify-center w-full gap-2 px-6 py-3 font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:bg-gray-400 disabled:cursor-not-allowed"
              >
                {loading ? "Processing..." : "Predict Risk"}
                <TrendingUp className="w-5 h-5" />
              </button>
            </div>
          </div>

          {/* RIGHT — results + doctor comment */}
          <div className="space-y-6">
            {/* Risk Assessment Card */}
            <div className="p-6 bg-white shadow-lg rounded-xl">
              <div className="flex items-center gap-2 mb-6">
                <CheckCircle className="w-5 h-5 text-indigo-600" />
                <h2 className="text-xl font-semibold text-gray-800">
                  AI Risk Assessment
                </h2>
              </div>

              {!prediction ? (
                <div className="flex flex-col items-center justify-center h-64">
                  <Activity className="w-20 h-20 mb-4 text-gray-300" />
                  <p className="text-lg text-center text-gray-400">
                    Enter patient data and click "Predict Risk" to see results
                  </p>
                </div>
              ) : (
                <>
                  <div
                    className={`rounded-xl p-6 mb-6 ${
                      prediction.risk_level === "Low" ||
                      prediction.risk_level === "Moderate"
                        ? "bg-yellow-50 border-2 border-yellow-200"
                        : "bg-red-50 border-2 border-red-200"
                    }`}
                  >
                    <div className="text-center">
                      <div className="mb-2 text-sm text-gray-600">
                        Risk Level
                      </div>
                      <div
                        className={`text-5xl font-bold mb-2 ${
                          prediction.risk_level === "Low" ||
                          prediction.risk_level === "Moderate"
                            ? "text-yellow-600"
                            : "text-red-600"
                        }`}
                      >
                        {prediction.risk_level?.toUpperCase() ?? "—"}
                      </div>
                      <div className="mb-1 text-3xl font-semibold text-gray-800">
                        {prediction.risk_percentage?.toFixed(1) ?? "—"}%
                        probability
                      </div>
                      <div className="text-sm text-gray-600">
                        of CHD event in 10 years
                      </div>
                    </div>
                  </div>

                  <div className="p-6 mb-6 border-2 border-indigo-200 rounded-xl bg-indigo-50">
                    <div className="text-center">
                      <div className="mb-2 text-sm font-medium text-gray-600">
                        Risk Stage
                      </div>
                      {(() => {
                        const n =
                          prediction.risk_level === "Low"
                            ? 1
                            : prediction.risk_level === "Moderate"
                              ? 2
                              : prediction.risk_level === "High"
                                ? 3
                                : 4;
                        const tc = [
                          "",
                          "text-green-600",
                          "text-yellow-600",
                          "text-orange-600",
                          "text-red-600",
                        ][n];
                        const bc = [
                          "",
                          "bg-green-500",
                          "bg-yellow-500",
                          "bg-orange-500",
                          "bg-red-500",
                        ][n];
                        const lb = [
                          "",
                          "Low Risk",
                          "Medium Risk",
                          "High Risk",
                          "Very High Risk",
                        ][n];
                        return (
                          <>
                            <div className="flex items-center justify-center gap-3 mb-3">
                              <div className={`text-6xl font-bold ${tc}`}>
                                {n}
                              </div>
                              <div className="text-left">
                                <div className={`text-lg font-bold ${tc}`}>
                                  Stage {n}
                                </div>
                                <div className="text-sm text-gray-600">
                                  {lb}
                                </div>
                              </div>
                            </div>
                            <div className="flex justify-center gap-1 mt-4">
                              {[1, 2, 3, 4].map((s) => (
                                <div
                                  key={s}
                                  className={`h-2 flex-1 rounded-full ${s <= n ? bc : "bg-gray-300"}`}
                                />
                              ))}
                            </div>
                            <div className="flex justify-between mt-2 text-xs text-gray-500">
                              <span>Low</span>
                              <span>Medium</span>
                              <span>High</span>
                              <span>Very High</span>
                            </div>
                          </>
                        );
                      })()}
                    </div>
                  </div>

                  <div
                    className={`flex items-center gap-2 p-4 mb-6 border-l-4 rounded ${
                      prediction.prediction === 1
                        ? "border-red-500 bg-red-50"
                        : "border-green-500 bg-green-50"
                    }`}
                  >
                    {prediction.prediction === 1 ? (
                      <>
                        <AlertCircle className="w-5 h-5 text-red-600" />
                        <span className="font-medium text-red-800">
                          CHD Event Risk Detected
                        </span>
                      </>
                    ) : (
                      <>
                        <CheckCircle className="w-5 h-5 text-green-600" />
                        <span className="font-medium text-green-800">
                          No CHD Event Expected
                        </span>
                      </>
                    )}
                  </div>

                  <div>
                    <h3 className="mb-4 text-lg font-semibold text-gray-800">
                      Key Contributing Factors
                    </h3>
                    <div className="space-y-4">
                      <FactorBar
                        icon={<TrendingUp className="w-4 h-4" />}
                        label={`Age (${formData.age} years)`}
                        value={formData.age > 60 ? 0.45 : -0.15}
                        isPositive={formData.age <= 60}
                      />
                      <FactorBar
                        icon={<Activity className="w-4 h-4" />}
                        label={`Systolic BP (${formData.sysBP} mmHg)`}
                        value={formData.sysBP > 130 ? 0.35 : -0.1}
                        isPositive={formData.sysBP <= 130}
                      />
                      <FactorBar
                        icon={<AlertCircle className="w-4 h-4" />}
                        label={`Cholesterol (${formData.totChol} mg/dL)`}
                        value={formData.totChol > 240 ? 0.28 : -0.08}
                        isPositive={formData.totChol <= 240}
                      />
                      <FactorBar
                        icon={<Info className="w-4 h-4" />}
                        label={`Smoking (${formData.currentSmoker === 1 ? "Active" : "Non-smoker"})`}
                        value={formData.currentSmoker === 1 ? 0.32 : -0.2}
                        isPositive={formData.currentSmoker === 0}
                      />
                      <FactorBar
                        icon={<Heart className="w-4 h-4" />}
                        label={`Diabetes (${formData.diabetes === 1 ? "Present" : "Absent"})`}
                        value={formData.diabetes === 1 ? 0.25 : -0.12}
                        isPositive={formData.diabetes === 0}
                      />
                    </div>
                  </div>

                
                </>
              )}
            </div>

            {/* ── Doctor Review & Save Panel ── */}
            {prediction && (
              <div className="p-6 bg-white border-2 border-indigo-200 shadow-lg rounded-xl">
                <h2 className="flex items-center gap-2 mb-5 text-xl font-bold text-gray-800">
                  <Save className="w-5 h-5 text-indigo-600" />
                  Doctor Review &amp; Save to Database
                </h2>

                <div className="grid grid-cols-1 gap-4 mb-4 md:grid-cols-2">
                  <div>
                    <label className="block mb-1 text-sm font-semibold text-indigo-700">
                      Patient ID <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="text"
                      value={patientId}
                      onChange={(e) => setPatientId(e.target.value)}
                      placeholder="e.g. PT-2024-001"
                      className="w-full px-3 py-2 border border-indigo-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block mb-1 text-sm font-semibold text-indigo-700">
                      Doctor Name
                    </label>
                    <input
                      type="text"
                      value={doctorName}
                      onChange={(e) => setDoctorName(e.target.value)}
                      placeholder="e.g. Dr. Smith"
                      className="w-full px-3 py-2 border border-indigo-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                    />
                  </div>
                </div>

                <div className="mb-5">
                  <label className="block mb-1 text-sm font-semibold text-indigo-700">
                    Doctor's Comment
                  </label>
                  <textarea
                    value={doctorComment}
                    onChange={(e) => setDoctorComment(e.target.value)}
                    placeholder="Enter clinical notes, observations, or recommendations for this patient..."
                    rows={4}
                    className="w-full px-3 py-2 border border-indigo-300 rounded-lg resize-y focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                  />
                </div>

                <div className="flex gap-3">
                  <button
                    onClick={handleSaveReport}
                    disabled={saveLoading}
                    className="flex items-center justify-center flex-1 gap-2 py-3 font-semibold text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:bg-gray-400 disabled:cursor-not-allowed"
                  >
                    {saveLoading ? (
                      <>
                        <Loader className="w-4 h-4 animate-spin" />
                        Saving &amp; Generating PDF…
                      </>
                    ) : (
                      <>
                        <Save className="w-4 h-4" />
                        Submit &amp; Save to DB
                      </>
                    )}
                  </button>
                  <button
                    onClick={handlePreviewPDF}
                    disabled={pdfLoading}
                    className="flex items-center justify-center gap-2 px-5 py-3 font-semibold text-indigo-700 border-2 border-indigo-300 rounded-lg hover:bg-indigo-50 disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    {pdfLoading ? (
                      <Loader className="w-4 h-4 animate-spin" />
                    ) : (
                      <FileDown className="w-4 h-4" />
                    )}
                    Preview PDF
                  </button>
                </div>

                {savedRecord && (
                  <div className="flex items-center gap-3 p-4 mt-4 border border-green-300 rounded-lg bg-green-50">
                    <CheckCircle className="w-6 h-6 text-green-600 shrink-0" />
                    <div>
                      <p className="font-semibold text-green-800">
                        Report Saved Successfully!
                      </p>
                      <p className="text-sm text-green-700">
                        {savedRecord.message} — PDF downloaded automatically.
                      </p>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
          {/* end right column */}
        </div>
      </div>
    </div>
  );
}
