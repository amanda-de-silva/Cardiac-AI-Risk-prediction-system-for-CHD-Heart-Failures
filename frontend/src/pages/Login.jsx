import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const API = "http://localhost:5000/api/auth";

const inp = {
  width: "100%",
  padding: "11px 14px",
  borderRadius: 8,
  border: "1.5px solid #c5cae9",
  fontSize: 14,
  outline: "none",
  boxSizing: "border-box",
  background: "#fafafa",
};

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handle = (e) =>
    setForm((p) => ({ ...p, [e.target.name]: e.target.value }));

  const submit = async () => {
    setError("");
    setLoading(true);
    try {
      const res = await fetch(`${API}/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      });
      const data = await res.json();
      if (!data.success) {
        setError(data.error || "Login failed.");
        return;
      }
      login(data.user);
      navigate("/dashboard");
    } catch {
      setError("Cannot connect to server.");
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
      }}
    >
      <div
        style={{
          background: "white",
          borderRadius: 16,
          padding: "40px 36px",
          boxShadow: "0 8px 32px rgba(26,35,126,0.12)",
          width: 380,
          maxWidth: "95vw",
        }}
      >
        <div style={{ textAlign: "center", marginBottom: 28 }}>
          <span style={{ fontSize: 40 }}>❤️</span>
          <h2 style={{ margin: "8px 0 4px", color: "#1a237e", fontSize: 22 }}>
            Cardiac AI System
          </h2>
          <p style={{ color: "#666", fontSize: 13, margin: 0 }}>
            Sign in to your account
          </p>
        </div>

        {error && (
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
            {error}
          </div>
        )}

        <label
          style={{
            fontSize: 13,
            fontWeight: 600,
            color: "#444",
            display: "block",
            marginBottom: 4,
          }}
        >
          Email
        </label>
        <input
          name="email"
          value={form.email}
          onChange={handle}
          style={{ ...inp, marginBottom: 14 }}
          placeholder="you@example.com"
          type="email"
        />

        <label
          style={{
            fontSize: 13,
            fontWeight: 600,
            color: "#444",
            display: "block",
            marginBottom: 4,
          }}
        >
          Password
        </label>
        <input
          name="password"
          value={form.password}
          onChange={handle}
          style={{ ...inp, marginBottom: 22 }}
          placeholder="••••••••"
          type="password"
          onKeyDown={(e) => e.key === "Enter" && submit()}
        />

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
          }}
        >
          {loading ? "Signing in…" : "Sign In"}
        </button>

        <p
          style={{
            textAlign: "center",
            marginTop: 20,
            fontSize: 13,
            color: "#666",
          }}
        >
          Don't have an account?{" "}
          <Link
            to="/register"
            style={{
              color: "#1a237e",
              fontWeight: 600,
              textDecoration: "none",
            }}
          >
            Register
          </Link>
        </p>
      </div>
    </div>
  );
}
