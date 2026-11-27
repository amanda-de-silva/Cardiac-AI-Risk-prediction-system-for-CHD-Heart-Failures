import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const API = "http://localhost:5000/api/auth";
const PDF_API = "http://localhost:5000/api";

const MODULE_COLORS = {
  "LVH Detection": {
    bg: "#e8eaf6",
    border: "#5c6bc0",
    text: "#283593",
    icon: "🫀",
  },
  "CHD Prediction": {
    bg: "#fce4ec",
    border: "#e91e8c",
    text: "#880e4f",
    icon: "💔",
  },
  "Heart Failure": {
    bg: "#fff3e0",
    border: "#ff9800",
    text: "#e65100",
    icon: "⚠️",
  },
};

const RISK_COL = {
  High: "#b71c1c",
  "Very High": "#b71c1c",
  Moderate: "#e65100",
  Borderline: "#e65100",
  Low: "#2e7d32",
};

function RiskBadge({ level }) {
  const col = RISK_COL[level] || "#555";
  return (
    <span
      style={{
        background: col + "18",
        color: col,
        border: `1px solid ${col}40`,
        borderRadius: 20,
        padding: "2px 10px",
        fontSize: 12,
        fontWeight: 700,
      }}
    >
      {level || "—"}
    </span>
  );
}

function ReportCard({ r, onDownload }) {
  const m = MODULE_COLORS[r.module] || {
    bg: "#f5f5f5",
    border: "#999",
    text: "#333",
    icon: "📋",
  };
  const prob =
    r.lvh_probability ??
    r.probability ??
    (r.risk_percentage != null ? r.risk_percentage / 100 : null);

  return (
    <div
      style={{
        border: `1.5px solid ${m.border}`,
        borderRadius: 12,
        padding: "16px 18px",
        background: m.bg,
        marginBottom: 10,
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center",
        gap: 12,
        flexWrap: "wrap",
      }}
    >
      <div style={{ flex: 1, minWidth: 200 }}>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            marginBottom: 6,
          }}
        >
          <span style={{ fontSize: 18 }}>{m.icon}</span>
          <span style={{ fontWeight: 700, color: m.text, fontSize: 14 }}>
            {r.module}
          </span>
          <RiskBadge level={r.risk_level} />
        </div>
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: "4px 18px",
            fontSize: 12,
            color: "#555",
          }}
        >
          <span>
            👤 <b>{r.patient_id}</b>
          </span>
          {r.doctor_name && <span>🩺 {r.doctor_name}</span>}
          {prob != null && <span>📊 {(prob * 100).toFixed(1)}%</span>}
          <span>🕐 {r.created_at?.slice(0, 16).replace("T", " ")}</span>
        </div>
        {r.doctor_comment && (
          <div
            style={{
              marginTop: 6,
              fontSize: 12,
              color: "#666",
              fontStyle: "italic",
              background: "rgba(255,255,255,0.7)",
              borderRadius: 6,
              padding: "4px 8px",
            }}
          >
            "{r.doctor_comment.slice(0, 120)}
            {r.doctor_comment.length > 120 ? "…" : ""}"
          </div>
        )}
      </div>
      <button
        onClick={() => onDownload(r)}
        style={{
          padding: "8px 16px",
          borderRadius: 8,
          border: `1.5px solid ${m.border}`,
          background: "white",
          color: m.text,
          fontWeight: 600,
          fontSize: 13,
          cursor: "pointer",
          whiteSpace: "nowrap",
        }}
      >
        📄 Download PDF
      </button>
    </div>
  );
}

export default function Dashboard() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchId, setSearchId] = useState("");
  const [activeTab, setActiveTab] = useState("all");
  const [error, setError] = useState("");

  // Doctors can search any patient; patients auto-load their own
  useEffect(() => {
    if (!user) {
      navigate("/login");
      return;
    }
    if (user.role === "patient") fetchReports(user.patient_id);
    else fetchAllReports();
  }, [user]);

  const fetchReports = async (pid) => {
    if (!pid) return;
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API}/reports/${encodeURIComponent(pid)}`);
      const data = await res.json();
      if (data.success) setReports(data.reports);
      else setError(data.error || "Failed to load reports.");
    } catch {
      setError("Cannot connect to server.");
    } finally {
      setLoading(false);
    }
  };

  const fetchAllReports = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API}/all-reports`);
      const data = await res.json();
      if (data.success) setReports(data.reports);
      else setError(data.error || "Failed to load reports.");
    } catch {
      setError("Cannot connect to server.");
    } finally {
      setLoading(false);
    }
  };

  const downloadPdf = async (r) => {
    const endpoints = {
      "LVH Detection": `/api/lvh/reports/${r.id}/pdf`,
      "CHD Prediction": `/api/chd/reports/${r.id}/pdf`,
      "Heart Failure": `/api/hf/reports/${r.id}/pdf`,
    };
    const url = `http://localhost:5000${endpoints[r.module]}`;
    try {
      const res = await fetch(url);
      if (!res.ok) {
        alert("PDF not found.");
        return;
      }
      const blob = await res.blob();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${r.module.replace(/ /g, "_")}_${r.patient_id}_${r.id}.pdf`;
      a.click();
    } catch {
      alert("Failed to download PDF.");
    }
  };

  if (!user) return null;

  const tabs = ["all", "LVH Detection", "CHD Prediction", "Heart Failure"];
  const visible =
    activeTab === "all"
      ? reports
      : reports.filter((r) => r.module === activeTab);

  // For doctor: filter by search ID if typed
  const displayed =
    user.role === "doctor" && searchId.trim()
      ? visible.filter((r) =>
          r.patient_id?.toLowerCase().includes(searchId.toLowerCase()),
        )
      : visible;

  return (
    <div style={{ minHeight: "100vh", background: "#f5f7ff" }}>
     

      <div style={{ maxWidth: 960, margin: "0 auto", padding: "28px 20px" }}>
        {/* Welcome card */}
        <div
          style={{
            background: "white",
            borderRadius: 14,
            padding: "20px 24px",
            marginBottom: 22,
            boxShadow: "0 2px 12px rgba(26,35,126,0.08)",
            display: "flex",
            alignItems: "center",
            gap: 16,
          }}
        >
          <div
            style={{
              width: 52,
              height: 52,
              borderRadius: "50%",
              background: user.role === "doctor" ? "#f3e5f5" : "#e3f2fd",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: 24,
            }}
          >
            {user.role === "doctor" ? "🩺" : "🧑"}
          </div>
          <div style={{ flex: 1 }}>
            <h2 style={{ margin: 0, color: "#1a237e", fontSize: 17 }}>
              Welcome back, {user.full_name}
            </h2>
            <p style={{ margin: "2px 0 0", color: "#666", fontSize: 13 }}>
              {user.role === "doctor"
                ? `${user.specialization} — You can view reports for all patients.`
                : `Your Patient ID is ${user.patient_id}. All your reports are listed below.`}
            </p>
          </div>
          <div style={{ textAlign: "right" }}>
            <div style={{ fontSize: 28, fontWeight: 700, color: "#1a237e" }}>
              {reports.length}
            </div>
            <div style={{ fontSize: 12, color: "#888" }}>Total Reports</div>
          </div>
        </div>

        {/* Doctor: search bar */}
        {user.role === "doctor" && (
          <div style={{ display: "flex", gap: 10, marginBottom: 18 }}>
            <input
              value={searchId}
              onChange={(e) => setSearchId(e.target.value)}
              placeholder="🔍  Filter by Patient ID…"
              style={{
                flex: 1,
                padding: "10px 14px",
                borderRadius: 8,
                border: "1.5px solid #c5cae9",
                fontSize: 14,
                outline: "none",
              }}
            />
            <button
              onClick={() =>
                searchId.trim()
                  ? fetchReports(searchId.trim())
                  : fetchAllReports()
              }
              style={{
                padding: "10px 20px",
                borderRadius: 8,
                border: "none",
                background: "#1a237e",
                color: "white",
                fontWeight: 600,
                fontSize: 14,
                cursor: "pointer",
              }}
            >
              Search
            </button>
            {searchId && (
              <button
                onClick={() => {
                  setSearchId("");
                  fetchAllReports();
                }}
                style={{
                  padding: "10px 14px",
                  borderRadius: 8,
                  border: "1.5px solid #c5cae9",
                  background: "white",
                  color: "#555",
                  fontSize: 13,
                  cursor: "pointer",
                }}
              >
                Clear
              </button>
            )}
          </div>
        )}

        {/* Module tabs */}
        <div
          style={{
            display: "flex",
            gap: 6,
            marginBottom: 18,
            flexWrap: "wrap",
          }}
        >
          {tabs.map((t) => {
            const count =
              t === "all"
                ? reports.length
                : reports.filter((r) => r.module === t).length;
            const m = MODULE_COLORS[t];
            return (
              <button
                key={t}
                onClick={() => setActiveTab(t)}
                style={{
                  padding: "7px 16px",
                  borderRadius: 20,
                  fontSize: 13,
                  fontWeight: 600,
                  cursor: "pointer",
                  border: "2px solid",
                  borderColor:
                    activeTab === t ? m?.border || "#1a237e" : "#e0e0e0",
                  background: activeTab === t ? m?.bg || "#e8eaf6" : "white",
                  color: activeTab === t ? m?.text || "#1a237e" : "#666",
                }}
              >
                {t === "all" ? "All" : t} ({count})
              </button>
            );
          })}
        </div>

        {/* Error */}
        {error && (
          <div
            style={{
              background: "#ffebee",
              color: "#b71c1c",
              borderRadius: 8,
              padding: "10px 16px",
              marginBottom: 16,
              fontSize: 13,
            }}
          >
            {error}
          </div>
        )}

        {/* Reports list */}
        {loading ? (
          <div
            style={{
              textAlign: "center",
              padding: "40px",
              color: "#888",
              fontSize: 15,
            }}
          >
            Loading reports…
          </div>
        ) : displayed.length === 0 ? (
          <div
            style={{
              background: "white",
              borderRadius: 14,
              padding: "48px 24px",
              textAlign: "center",
              boxShadow: "0 2px 12px rgba(26,35,126,0.06)",
            }}
          >
            <div style={{ fontSize: 40, marginBottom: 12 }}>📋</div>
            <p style={{ color: "#888", fontSize: 15, margin: 0 }}>
              {user.role === "patient"
                ? "No reports found for your Patient ID yet. Run an analysis to create one."
                : "No reports found. Use the search above to look up a specific patient."}
            </p>
          </div>
        ) : (
          <div>
            {displayed.map((r, i) => (
              <ReportCard
                key={`${r.module}-${r.id}-${i}`}
                r={r}
                onDownload={downloadPdf}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
