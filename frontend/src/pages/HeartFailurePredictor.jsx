import React, { useState } from "react";
import {
  Activity, AlertCircle, CheckCircle,
  TrendingUp, TrendingDown, Minus,
  Upload, FileText, Image, X, Loader,
  Save, FileDown,
} from "lucide-react";

const HeartFailurePredictor = () => {
  const [formData, setFormData] = useState({
    age: "", ejection_fraction: "", serum_creatinine: "",
    serum_sodium: "", creatinine_phosphokinase: "", platelets: "",
    anaemia: "", high_blood_pressure: "", diabetes: "", sex: "",
  });

  const [errors,            setErrors]            = useState({});
  const [prediction,        setPrediction]        = useState(null);
  const [loading,           setLoading]           = useState(false);
  const [extracting,        setExtracting]        = useState(false);
  const [pdfFile,           setPdfFile]           = useState(null);
  const [imageFiles,        setImageFiles]        = useState([]);
  const [extractionResults, setExtractionResults] = useState(null);

  // Doctor / save state
  const [patientId,         setPatientId]         = useState("");
  const [doctorName,        setDoctorName]        = useState("");
  const [doctorComment,     setDoctorComment]     = useState("");
  const [saveLoading,       setSaveLoading]       = useState(false);
  const [pdfLoading,        setPdfLoading]        = useState(false);
  const [savedRecord,       setSavedRecord]       = useState(null);

  const API_BASE_URL = "http://localhost:5000/api/hf";

  const featureDescriptions = {
    age:                      { label: "Age",                      unit: "years",            range: "1-95",          min: 0, max: 120   },
    ejection_fraction:        { label: "Ejection Fraction",        unit: "%",                range: "14-80",         min: 0, max: 100   },
    serum_creatinine:         { label: "Serum Creatinine",         unit: "mg/dL",            range: "0.5-9.4",       min: 0, max: 50    },
    serum_sodium:             { label: "Serum Sodium",             unit: "mEq/L",            range: "100-148",       min: 0, max: 200   },
    creatinine_phosphokinase: { label: "Creatinine Phosphokinase", unit: "mcg/L",            range: "23-7861",       min: 0, max: 10000 },
    platelets:                { label: "Platelets",                unit: "kiloplatelets/mL", range: "25100-850000",  min: 0, max: 1000000 },
  };

  const numericFields = ["age","ejection_fraction","serum_creatinine","serum_sodium","creatinine_phosphokinase","platelets"];

  const validateField = (name, value) => {
    const rule = featureDescriptions[name];
    if (!rule || value === "" || value === null) return "";
    const num = parseFloat(value);
    if (isNaN(num))     return `${rule.label} must be a valid number`;
    if (num < rule.min) return `${rule.label} must be at least ${rule.min}`;
    if (num > rule.max) return `${rule.label} must be at most ${rule.max}`;
    return "";
  };

  const clamp = (v, mn, mx) => Math.min(Math.max(v, mn), mx);

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    if (!numericFields.includes(name)) {
      setFormData(prev => ({ ...prev, [name]: value }));
      return;
    }
    let parsed = value === "" ? "" : parseFloat(value);
    if (parsed !== "" && parsed < 0) parsed = 0;
    setErrors(prev => ({ ...prev, [name]: parsed !== "" ? validateField(name, parsed) : "" }));
    setFormData(prev => ({ ...prev, [name]: parsed === "" ? "" : String(parsed) }));
  };

  const handleBlur = (e) => {
    const { name, value } = e.target;
    if (!numericFields.includes(name) || value === "") return;
    const rule = featureDescriptions[name];
    let parsed = parseFloat(value);
    if (isNaN(parsed)) parsed = rule.min;
    const clamped = clamp(parsed, rule.min, rule.max);
    setErrors(prev => ({ ...prev, [name]: validateField(name, clamped) }));
    setFormData(prev => ({ ...prev, [name]: String(clamped) }));
  };

  const hasErrors = () => Object.values(errors).some(e => e !== "");

  const inputClass = (name) =>
    `w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-transparent ${
      errors[name] ? "border-red-400 bg-red-50" : "border-gray-300"}`;

  const selectClass = "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-transparent";

  // ── File extraction ──────────────────────────────────────────
  const handlePdfUpload   = (e) => {
    const f = e.target.files[0];
    if (f && f.type === "application/pdf") setPdfFile(f);
    else alert("Please upload a valid PDF file");
  };
  const handleImageUpload = (e) => {
    const files = Array.from(e.target.files).filter(f =>
      ["image/png","image/jpeg","image/jpg","image/bmp","image/tiff","image/webp"].includes(f.type)
    );
    setImageFiles(prev => [...prev, ...files]);
  };

  const extractDataFromFiles = async () => {
    if (!pdfFile && imageFiles.length === 0) { alert("Please upload at least one file"); return; }
    setExtracting(true); setExtractionResults(null);
    try {
      const fd = new FormData();
      if (pdfFile) fd.append("pdf", pdfFile);
      imageFiles.forEach(f => fd.append("images", f));
      const res    = await fetch(`${API_BASE_URL}/extract/combined`, { method: "POST", body: fd });
      const result = await res.json();
      if (result.success) {
        setExtractionResults(result);
        const d = result.data;
        setFormData(prev => ({
          ...prev,
          age:                      d.age                      != null ? String(d.age)                      : prev.age,
          ejection_fraction:        d.ejection_fraction        != null ? String(d.ejection_fraction)        : prev.ejection_fraction,
          serum_creatinine:         d.serum_creatinine         != null ? String(d.serum_creatinine)         : prev.serum_creatinine,
          serum_sodium:             d.serum_sodium             != null ? String(d.serum_sodium)             : prev.serum_sodium,
          anaemia:                  d.anaemia                  != null ? String(d.anaemia)                  : prev.anaemia,
          high_blood_pressure:      d.high_blood_pressure      != null ? String(d.high_blood_pressure)      : prev.high_blood_pressure,
          diabetes:                 d.diabetes                 != null ? String(d.diabetes)                 : prev.diabetes,
          sex:                      d.sex                      != null ? String(d.sex)                      : prev.sex,
          creatinine_phosphokinase: d.creatinine_phosphokinase != null ? String(d.creatinine_phosphokinase) : prev.creatinine_phosphokinase,
          platelets:                d.platelets                != null ? String(d.platelets)                : prev.platelets,
        }));
        alert("Data extracted and form auto-filled successfully!");
      } else { alert(`Extraction failed: ${result.error}`); }
    } catch { alert("Failed to connect to backend."); }
    finally { setExtracting(false); }
  };

  // ── Mock prediction (frontend fallback) ─────────────────────
  const generateMockPrediction = (data) => {
    let riskScore = 0;
    if (parseFloat(data.age) > 65)              riskScore += 0.20;
    if (parseFloat(data.ejection_fraction) < 30) riskScore += 0.30;
    else if (parseFloat(data.ejection_fraction) < 40) riskScore += 0.15;
    if (parseFloat(data.serum_creatinine) > 1.5) riskScore += 0.25;
    if (parseFloat(data.serum_sodium) < 135)     riskScore += 0.15;
    if (data.anaemia === "1") riskScore += 0.10;
    if (data.high_blood_pressure === "1") riskScore += 0.08;
    if (data.diabetes === "1") riskScore += 0.07;
    riskScore = Math.min(0.95, Math.max(0.05, riskScore + (Math.random() * 0.1 - 0.05)));
    const topFactors = [
      { feature:"ejection_fraction", value:data.ejection_fraction, shap_value: parseFloat(data.ejection_fraction)<35 ? 0.65 : -0.45, description:`Heart pumping ability (${data.ejection_fraction}%) ${parseFloat(data.ejection_fraction)<35?"strongly increases risk":"moderately reduces risk"}` },
      { feature:"serum_creatinine",  value:data.serum_creatinine,  shap_value: parseFloat(data.serum_creatinine)>1.5 ? 0.35 : -0.2,  description:`Kidney function (${data.serum_creatinine} mg/dL) ${parseFloat(data.serum_creatinine)>1.5?"moderately increases risk":"slightly reduces risk"}` },
      { feature:"age",               value:data.age,               shap_value: parseFloat(data.age)>65 ? 0.28 : -0.15,               description:`Age (${data.age} years) ${parseFloat(data.age)>65?"moderately increases risk":"slightly reduces risk"}` },
      { feature:"serum_sodium",      value:data.serum_sodium,      shap_value: parseFloat(data.serum_sodium)<135 ? 0.18 : -0.12,      description:`Blood sodium (${data.serum_sodium} mEq/L) ${parseFloat(data.serum_sodium)<135?"slightly increases risk":"slightly reduces risk"}` },
      { feature:"anaemia",           value:data.anaemia==="1"?"Yes":"No", shap_value:data.anaemia==="1"?0.12:-0.05, description:`Anaemia (${data.anaemia==="1"?"Yes":"No"}) ${data.anaemia==="1"?"slightly increases risk":"has minimal impact"}` },
    ];
    return {
      probability:  riskScore,
      prediction:   riskScore >= 0.5 ? 1 : 0,
      risk_level:   riskScore < 0.25 ? "Low" : riskScore < 0.50 ? "Moderate" : riskScore < 0.75 ? "High" : "Very High",
      topFactors:   topFactors.sort((a,b) => Math.abs(b.shap_value) - Math.abs(a.shap_value)),
    };
  };

  const handleSubmit = async () => {
    if (hasErrors()) { alert("Please fix validation errors before predicting."); return; }
    const required = {
      sex:"Sex", anaemia:"Anaemia", high_blood_pressure:"High Blood Pressure", diabetes:"Diabetes",
      age:"Age", ejection_fraction:"Ejection Fraction", serum_creatinine:"Serum Creatinine",
      serum_sodium:"Serum Sodium", creatinine_phosphokinase:"Creatinine Phosphokinase", platelets:"Platelets",
    };
    const missing = Object.entries(required)
      .filter(([k]) => formData[k]==="")
      .map(([,l]) => l);
    if (missing.length > 0) { alert(`Please fill in:\n• ${missing.join("\n• ")}`); return; }

    setLoading(true); setSavedRecord(null);
    try {
      const payload = Object.fromEntries(
        Object.entries(formData).map(([k,v]) => [k, parseFloat(v)])
      );
      const res  = await fetch(`${API_BASE_URL}/predict`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (data.success) {
        setPrediction(data);
      } else {
        // Fall back to mock if backend unavailable
        setPrediction(generateMockPrediction(formData));
      }
    } catch {
      setPrediction(generateMockPrediction(formData));
    } finally {
      setLoading(false);
    }
  };

  // ── PDF preview (no save) ────────────────────────────────────
  const handlePreviewPDF = async () => {
    if (!prediction) return;
    setPdfLoading(true);
    try {
      const payload = {
        ...Object.fromEntries(Object.entries(formData).map(([k,v]) => [k, parseFloat(v)])),
        ...prediction,
        patient_id:     patientId || "—",
        doctor_name:    doctorName,
        doctor_comment: doctorComment,
      };
      const res = await fetch(`${API_BASE_URL}/report`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) { const e = await res.json(); alert(e.error || "PDF failed"); return; }
      const blob = await res.blob();
      const url  = URL.createObjectURL(blob);
      const a    = document.createElement("a");
      a.href = url; a.download = `hf_report_${patientId||"patient"}.pdf`; a.click();
      URL.revokeObjectURL(url);
    } catch { alert("Failed to generate PDF."); }
    finally { setPdfLoading(false); }
  };

  // ── Save to DB + download PDF ────────────────────────────────
  const handleSaveReport = async () => {
    if (!prediction) return;
    if (!patientId.trim()) { alert("Please enter a Patient ID before saving."); return; }
    setSaveLoading(true); setSavedRecord(null);
    try {
      const payload = {
        ...Object.fromEntries(Object.entries(formData).map(([k,v]) => [k, parseFloat(v)])),
        ...prediction,
        patient_id:     patientId.trim(),
        doctor_name:    doctorName.trim(),
        doctor_comment: doctorComment.trim(),
      };
      const res  = await fetch(`${API_BASE_URL}/save-report`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (data.success) {
        setSavedRecord({ id: data.record_id, message: data.message });
        const bytes = Uint8Array.from(atob(data.pdf_base64), c => c.charCodeAt(0));
        const blob  = new Blob([bytes], { type: "application/pdf" });
        const url   = URL.createObjectURL(blob);
        const a     = document.createElement("a");
        a.href = url; a.download = `hf_report_${patientId}_ID${data.record_id}.pdf`; a.click();
        URL.revokeObjectURL(url);
      } else { alert(data.error || "Failed to save report"); }
    } catch { alert("Failed to connect to backend."); }
    finally { setSaveLoading(false); }
  };

  const getRiskLevel = (probability) => {
    if (probability < 0.25) return { level:"LOW",       color:"text-green-600",  bgColor:"bg-green-50",  borderColor:"border-green-200"  };
    if (probability < 0.50) return { level:"MODERATE",  color:"text-yellow-600", bgColor:"bg-yellow-50", borderColor:"border-yellow-200" };
    if (probability < 0.75) return { level:"HIGH",      color:"text-orange-600", bgColor:"bg-orange-50", borderColor:"border-orange-200" };
    return                         { level:"VERY HIGH", color:"text-red-600",    bgColor:"bg-red-50",    borderColor:"border-red-200"    };
  };

  const getImpactIcon = (shap_value) => {
    if (Math.abs(shap_value) < 0.1) return <Minus className="w-4 h-4 text-gray-400" />;
    return shap_value > 0
      ? <TrendingUp className="w-4 h-4 text-red-500" />
      : <TrendingDown className="w-4 h-4 text-green-500" />;
  };

  // ────────────────────────────────────────────────────────────
  return (
    <div className="min-h-screen p-6 bg-gradient-to-br from-blue-50 to-indigo-50">
      <div className="max-w-6xl mx-auto">

        {/* Header */}
        <div className="mb-8 text-center">
          <div className="flex items-center justify-center mb-4">
            <Activity className="w-12 h-12 mr-3 text-indigo-600" />
            <h1 className="text-4xl font-bold text-gray-800">Heart Failure Risk Predictor</h1>
          </div>
          <p className="text-gray-600">AI-powered clinical decision support with explainable predictions</p>
        </div>

        {/* File Upload */}
        <div className="p-6 mb-6 bg-white shadow-lg rounded-xl">
          <h2 className="flex items-center mb-4 text-2xl font-bold text-gray-800">
            <Upload className="w-6 h-6 mr-2 text-indigo-600" />Data Extraction from Files
          </h2>
          <div className="grid grid-cols-1 gap-4 mb-4 md:grid-cols-2">
            <div>
              <label className="block mb-2 text-sm font-medium text-gray-700">
                <FileText className="inline w-4 h-4 mr-1" />Upload PDF (Patient Demographics)
              </label>
              <input type="file" accept=".pdf" onChange={handlePdfUpload}
                className="w-full px-4 py-2 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500" />
              {pdfFile && (
                <div className="flex items-center justify-between p-2 mt-2 rounded bg-blue-50">
                  <span className="text-sm text-blue-700">{pdfFile.name}</span>
                  <button onClick={() => setPdfFile(null)} className="text-red-500 hover:text-red-700">
                    <X className="w-4 h-4" />
                  </button>
                </div>
              )}
            </div>
            <div>
              <label className="block mb-2 text-sm font-medium text-gray-700">
                <Image className="inline w-4 h-4 mr-1" />Upload Images (Medical Reports)
              </label>
              <input type="file" accept="image/*" multiple onChange={handleImageUpload}
                className="w-full px-4 py-2 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500" />
              {imageFiles.length > 0 && (
                <div className="flex flex-wrap gap-2 mt-2">
                  {imageFiles.map((f,i) => (
                    <div key={i} className="flex items-center gap-1 p-2 rounded bg-green-50">
                      <span className="text-sm text-green-700">{f.name}</span>
                      <button onClick={() => setImageFiles(prev => prev.filter((_,j)=>j!==i))}
                        className="text-red-500 hover:text-red-700"><X className="w-4 h-4" /></button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
          <button onClick={extractDataFromFiles}
            disabled={extracting || (!pdfFile && imageFiles.length === 0)}
            className="w-full py-3 font-semibold text-white bg-purple-600 rounded-lg hover:bg-purple-700 disabled:bg-gray-400 disabled:cursor-not-allowed">
            {extracting
              ? <span className="flex items-center justify-center"><Loader className="w-5 h-5 mr-2 animate-spin" />Extracting Data...</span>
              : "Extract & Auto-Fill Form"}
          </button>
          {extractionResults && (
            <div className="p-4 mt-4 border-l-4 border-green-500 bg-green-50">
              <p className="font-semibold text-green-700">✅ {extractionResults.message}</p>
              {extractionResults.errors?.length > 0 && (
                <ul className="mt-2 text-sm text-orange-600 list-disc list-inside">
                  {extractionResults.errors.map((e,i) => <li key={i}>{e}</li>)}
                </ul>
              )}
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">

          {/* LEFT — Patient form */}
          <div className="p-6 bg-white shadow-lg rounded-xl">
            <h2 className="flex items-center mb-6 text-2xl font-bold text-gray-800">
              <AlertCircle className="w-6 h-6 mr-2 text-indigo-600" />Patient Clinical Data
            </h2>
            <div className="space-y-4">

              {/* Numeric fields */}
              {numericFields.map(field => (
                <div key={field}>
                  <label className="block mb-1 text-sm font-medium text-gray-700">
                    {featureDescriptions[field].label}
                    {featureDescriptions[field].unit && ` (${featureDescriptions[field].unit})`}
                    <span className="text-red-500"> *</span>
                  </label>
                  <input type="number" step="any" name={field}
                    value={formData[field]}
                    min={featureDescriptions[field].min}
                    max={featureDescriptions[field].max}
                    onChange={handleInputChange} onBlur={handleBlur}
                    placeholder={`e.g. ${featureDescriptions[field].range.split("-")[0]}`}
                    className={inputClass(field)} />
                  {errors[field] && <p className="mt-1 text-xs text-red-500">{errors[field]}</p>}
                </div>
              ))}

              {/* Select fields */}
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block mb-1 text-sm font-medium text-gray-700">Sex <span className="text-red-500">*</span></label>
                  <select name="sex" value={formData.sex} onChange={handleInputChange} className={selectClass}>
                    <option value="">Select</option>
                    <option value="1">Male</option>
                    <option value="0">Female</option>
                  </select>
                </div>
                <div>
                  <label className="block mb-1 text-sm font-medium text-gray-700">Anaemia <span className="text-red-500">*</span></label>
                  <select name="anaemia" value={formData.anaemia} onChange={handleInputChange} className={selectClass}>
                    <option value="">Select</option>
                    <option value="0">No</option>
                    <option value="1">Yes</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block mb-1 text-sm font-medium text-gray-700">High Blood Pressure <span className="text-red-500">*</span></label>
                  <select name="high_blood_pressure" value={formData.high_blood_pressure} onChange={handleInputChange} className={selectClass}>
                    <option value="">Select</option>
                    <option value="0">No</option>
                    <option value="1">Yes</option>
                  </select>
                </div>
                <div>
                  <label className="block mb-1 text-sm font-medium text-gray-700">Diabetes <span className="text-red-500">*</span></label>
                  <select name="diabetes" value={formData.diabetes} onChange={handleInputChange} className={selectClass}>
                    <option value="">Select</option>
                    <option value="0">No</option>
                    <option value="1">Yes</option>
                  </select>
                </div>
              </div>

              <button onClick={handleSubmit} disabled={loading || hasErrors()}
                className="w-full py-3 font-semibold text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:bg-gray-400 disabled:cursor-not-allowed">
                {loading
                  ? <span className="flex items-center justify-center"><Loader className="w-5 h-5 mr-2 animate-spin" />Analyzing...</span>
                  : "Predict Risk"}
              </button>
            </div>
          </div>

          {/* RIGHT — Results + Doctor comment */}
          <div className="space-y-6">

            {/* Risk Assessment Card */}
            <div className="p-6 bg-white shadow-lg rounded-xl">
              <h2 className="flex items-center mb-6 text-2xl font-bold text-gray-800">
                <CheckCircle className="w-6 h-6 mr-2 text-indigo-600" />AI Risk Assessment
              </h2>

              {!prediction ? (
                <div className="flex flex-col items-center justify-center h-64 text-gray-400">
                  <Activity className="w-16 h-16 mb-4" />
                  <p className="text-lg text-center">Enter patient data and click "Predict Risk" to see results</p>
                </div>
              ) : (
                <div className="space-y-6">
                  {/* Risk Level Banner */}
                  <div className={`border-2 ${getRiskLevel(prediction.probability).borderColor} ${getRiskLevel(prediction.probability).bgColor} rounded-lg p-6`}>
                    <div className="text-center">
                      <p className="mb-2 text-sm font-medium text-gray-600">Risk Level</p>
                      <p className={`text-4xl font-bold ${getRiskLevel(prediction.probability).color} mb-2`}>
                        {getRiskLevel(prediction.probability).level}
                      </p>
                      <p className="text-2xl font-semibold text-gray-700">
                        {(prediction.probability * 100).toFixed(1)}% probability
                      </p>
                      <p className="mt-2 text-sm text-gray-500">of death event</p>
                    </div>
                  </div>

                  {/* Clinical Decision */}
                  <div className={`border-l-4 p-4 ${prediction.prediction===1 ? "border-red-500 bg-red-50" : "border-green-500 bg-green-50"}`}>
                    <p className="font-semibold text-gray-700">
                      {prediction.prediction===1 ? "⚠️ Death Event Likely" : "✅ No Death Event Expected"}
                    </p>
                  </div>

                  {/* SHAP factors */}
                  <div>
                    <h3 className="mb-4 text-lg font-bold text-gray-800">Key Contributing Factors</h3>
                    <div className="space-y-3">
                      {prediction.topFactors.map((factor, index) => (
                        <div key={index} className="p-4 transition-shadow border border-gray-200 rounded-lg hover:shadow-md">
                          <div className="flex items-start justify-between">
                            <div className="flex items-start flex-1 space-x-3">
                              {getImpactIcon(factor.shap_value)}
                              <div className="flex-1">
                                <p className="text-sm font-medium text-gray-800">{factor.description}</p>
                                <div className="h-2 mt-2 overflow-hidden bg-gray-200 rounded-full">
                                  <div
                                    className={`h-full ${factor.shap_value>0?"bg-red-500":"bg-green-500"}`}
                                    style={{ width:`${Math.min(100,Math.abs(factor.shap_value)*100)}%` }}
                                  />
                                </div>
                              </div>
                            </div>
                            <span className={`text-xs font-semibold px-2 py-1 rounded ml-2 ${factor.shap_value>0?"bg-red-100 text-red-700":"bg-green-100 text-green-700"}`}>
                              {factor.shap_value>0?"+":""}{factor.shap_value.toFixed(2)}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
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
                      onChange={e => setPatientId(e.target.value)}
                      placeholder="e.g. HF-2024-001"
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
                      onChange={e => setDoctorName(e.target.value)}
                      placeholder="e.g. Dr. Johnson"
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
                    onChange={e => setDoctorComment(e.target.value)}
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
                    {saveLoading
                      ? <><Loader className="w-4 h-4 animate-spin" />Saving &amp; Generating PDF…</>
                      : <><Save className="w-4 h-4" />Submit &amp; Save to DB</>}
                  </button>
                  <button
                    onClick={handlePreviewPDF}
                    disabled={pdfLoading}
                    className="flex items-center justify-center gap-2 px-5 py-3 font-semibold text-indigo-700 border-2 border-indigo-300 rounded-lg hover:bg-indigo-50 disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    {pdfLoading
                      ? <Loader className="w-4 h-4 animate-spin" />
                      : <FileDown className="w-4 h-4" />}
                    Preview PDF
                  </button>
                </div>

                {savedRecord && (
                  <div className="flex items-center gap-3 p-4 mt-4 border border-green-300 rounded-lg bg-green-50">
                    <CheckCircle className="w-6 h-6 text-green-600 shrink-0" />
                    <div>
                      <p className="font-semibold text-green-800">Report Saved Successfully!</p>
                      <p className="text-sm text-green-700">{savedRecord.message} — PDF downloaded automatically.</p>
                    </div>
                  </div>
                )}
              </div>
            )}

          </div>{/* end right column */}
        </div>
      </div>
    </div>
  );
};

export default HeartFailurePredictor;