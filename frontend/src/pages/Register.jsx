import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const API = "http://localhost:5000/api/auth";

const SPECIALIZATIONS = [
  "Cardiologist",
  "General Practitioner",
  "Internist",
  "Cardiac Surgeon",
  "Radiologist",
  "Other",
];

const inp = {
  width: "100%",
  padding: "10px 13px",
  borderRadius: 8,
  border: "1.5px solid #c5cae9",
  fontSize: 14,
  outline: "none",
  boxSizing: "border-box",
  background: "#fafafa",
};

const label = {
  fontSize: 13,
  fontWeight: 600,
  color: "#444",
  display: "block",
  marginBottom: 4,
};

export default function Register() {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
    confirm: "",
    role: "",
    patient_id: "",
    specialization: "",
  });
  const [errors, setErrors] = useState([]);
  const [loading, setLoading] = useState(false);

  const handle = (e) => {
    const { name, value } = e.target;
    setForm((p) => ({ ...p, [name]: value }));
    setErrors([]);
  };

  const submit = async () => {
    const errs = [];
    if (!form.full_name.trim()) errs.push("Full name is required.");
    if (!form.email.includes("@")) errs.push("Valid email is required.");
    if (form.password.length < 6)
      errs.push("Password must be at least 6 characters.");
    if (form.password !== form.confirm) errs.push("Passwords do not match.");
    if (!form.role) errs.push("Please select a role.");
    if (form.role === "patient" && !form.patient_id.trim())
      errs.push("Patient ID is required.");
    if (form.role === "doctor" && !form.specialization)
      errs.push("Specialization is required.");
    if (errs.length) {
      setErrors(errs);
      return;
    }

    setLoading(true);
    try {
      const res = await fetch(`${API}/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: form.full_name.trim(),
          email: form.email.trim().toLowerCase(),
          password: form.password,
          role: form.role,
          patient_id:
            form.role === "patient" ? form.patient_id.trim() : undefined,
          specialization:
            form.role === "doctor" ? form.specialization : undefined,
        }),
      });
      const data = await res.json();
      if (!data.success) {
        setErrors(data.errors || [data.error || "Registration failed."]);
        return;
      }
      login(data.user);
      navigate("/dashboard");
    } catch {
      setErrors(["Cannot connect to server."]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: "linear-gradient(135deg,#e8eaf6 0%,#fce4ec 100%)",
        padding: "24px 0",
      }}
    >
      <div
        style={{
          background: "white",
          borderRadius: 16,
          padding: "36px 36px",
          boxShadow: "0 8px 32px rgba(26,35,126,0.12)",
          width: 420,
          maxWidth: "95vw",
        }}
      >
        <div style={{ textAlign: "center", marginBottom: 24 }}>
          <span style={{ fontSize: 36 }}>❤️</span>
          <h2 style={{ margin: "6px 0 4px", color: "#1a237e", fontSize: 20 }}>
            Create Account
          </h2>
          <p style={{ color: "#666", fontSize: 13, margin: 0 }}>
            Cardiac AI System
          </p>
        </div>

        {errors.length > 0 && (
          <div
            style={{
              background: "#ffebee",
              color: "#b71c1c",
              borderRadius: 8,
              padding: "10px 14px",
              marginBottom: 16,
              fontSize: 13,
            }}
          >
            {errors.map((e, i) => (
              <div key={i}>• {e}</div>
            ))}
          </div>
        )}

        {/* Full Name */}
        <label style={label}>Full Name</label>
        <input
          name="full_name"
          value={form.full_name}
          onChange={handle}
          style={{ ...inp, marginBottom: 13 }}
          placeholder="Dr. Jane Smith"
        />

        {/* Email */}
        <label style={label}>Email</label>
        <input
          name="email"
          value={form.email}
          onChange={handle}
          style={{ ...inp, marginBottom: 13 }}
          placeholder="you@example.com"
          type="email"
        />

        {/* Password */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: 12,
            marginBottom: 13,
          }}
        >
          <div>
            <label style={label}>Password</label>
            <input
              name="password"
              value={form.password}
              onChange={handle}
              style={inp}
              placeholder="••••••••"
              type="password"
            />
          </div>
          <div>
            <label style={label}>Confirm Password</label>
            <input
              name="confirm"
              value={form.confirm}
              onChange={handle}
              style={inp}
              placeholder="••••••••"
              type="password"
            />
          </div>
        </div>

        {/* Role */}
        <label style={label}>Role</label>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: 10,
            marginBottom: 13,
          }}
        >
          {["patient", "doctor"].map((r) => (
            <button
              key={r}
              onClick={() => setForm((p) => ({ ...p, role: r }))}
              style={{
                padding: "11px",
                borderRadius: 8,
                fontSize: 14,
                fontWeight: 600,
                cursor: "pointer",
                transition: "all 0.2s",
                border:
                  form.role === r ? "2px solid #1a237e" : "2px solid #e8eaf6",
                background: form.role === r ? "#e8eaf6" : "white",
                color: form.role === r ? "#1a237e" : "#666",
              }}
            >
              {r === "patient" ? "🧑 Patient" : "🩺 Doctor"}
            </button>
          ))}
        </div>

        {/* Patient ID — only for patients */}
        {form.role === "patient" && (
          <div
            style={{
              background: "#e3f2fd",
              borderRadius: 10,
              padding: "14px 16px",
              marginBottom: 13,
              border: "1.5px solid #90caf9",
            }}
          >
            <label style={{ ...label, color: "#0d47a1" }}>
              Patient ID{" "}
              <span style={{ fontSize: 11, fontWeight: 400 }}>
                (unique — used to link all your reports)
              </span>
            </label>
            <input
              name="patient_id"
              value={form.patient_id}
              onChange={handle}
              style={{ ...inp, background: "white" }}
              placeholder="e.g. PAT-2024-001"
            />
          </div>
        )}

        {/* Specialization — only for doctors */}
        {form.role === "doctor" && (
          <div
            style={{
              background: "#f3e5f5",
              borderRadius: 10,
              padding: "14px 16px",
              marginBottom: 13,
              border: "1.5px solid #ce93d8",
            }}
          >
            <label style={{ ...label, color: "#6a1b9a" }}>Specialization</label>
            <select
              name="specialization"
              value={form.specialization}
              onChange={handle}
              style={{ ...inp, background: "white" }}
            >
              <option value="">— Select specialization —</option>
              {SPECIALIZATIONS.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>
        )}

        <button
          onClick={submit}
          disabled={loading}
          style={{
            width: "100%",
            padding: "12px",
            borderRadius: 8,
            border: "none",
            background: loading ? "#9fa8da" : "#1a237e",
            color: "white",
            fontSize: 15,
            fontWeight: 700,
            cursor: loading ? "not-allowed" : "pointer",
            marginTop: 4,
          }}
        >
          {loading ? "Creating account…" : "Create Account"}
        </button>

        <p
          style={{
            textAlign: "center",
            marginTop: 18,
            fontSize: 13,
            color: "#666",
          }}
        >
          Already have an account?{" "}
          <Link
            to="/login"
            style={{
              color: "#1a237e",
              fontWeight: 600,
              textDecoration: "none",
            }}
          >
            Sign In
          </Link>
        </p>
      </div>
    </div>
  );
}
