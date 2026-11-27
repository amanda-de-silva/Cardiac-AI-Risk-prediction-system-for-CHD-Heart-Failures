// cardiac_ai_system/frontend/src/App.jsx
import {
  BrowserRouter,
  Routes,
  Route,
  NavLink,
  Navigate,
  useNavigate,
} from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import LVHDetectionApp from "./pages/LVHDetectionApp";
import CHDPredictionApp from "./pages/CHDPredictionApp";
import HeartFailurePredictor from "./pages/HeartFailurePredictor";

// ── Must live INSIDE <BrowserRouter> to use useNavigate ──────
function AppShell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  return (
    <>
      {/* Nav — only when logged in */}
      {user && (
        <nav
          style={{
            background: "#1a237e",
            padding: "0 20px",
            display: "flex",
            alignItems: "center",
            boxShadow: "0 2px 8px rgba(0,0,0,0.3)",
            flexWrap: "wrap",
          }}
        >
          <span
            style={{
              color: "white",
              fontWeight: 700,
              fontSize: 17,
              marginRight: 24,
              padding: "14px 0",
            }}
          >
            ❤️ Cardiac AI
          </span>

          {/* AI tool links — doctors only */}
          {user.role === "doctor" &&
            [
              { to: "/lvh", label: "🫀 LVH Detection" },
              { to: "/chd", label: "💔 CHD Prediction" },
              { to: "/hf", label: "⚠️ Heart Failure" },
            ].map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                style={({ isActive }) => ({
                  color: isActive ? "#90caf9" : "rgba(255,255,255,0.75)",
                  textDecoration: "none",
                  padding: "15px 18px",
                  fontWeight: isActive ? 700 : 400,
                  fontSize: 14,
                  borderBottom: isActive
                    ? "3px solid #90caf9"
                    : "3px solid transparent",
                })}
              >
                {label}
              </NavLink>
            ))}

          <div style={{ flex: 1 }} />

          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 8,
              padding: "6px 0",
            }}
          >
            <span
              style={{
                color: "rgba(255,255,255,0.7)",
                fontSize: 13,
                whiteSpace: "nowrap",
              }}
            >
              {user.role === "doctor" ? "🩺" : "🧑"} {user.full_name}
              {user.role === "patient" && (
                <span style={{ color: "#90caf9", marginLeft: 6, fontSize: 12 }}>
                  ({user.patient_id})
                </span>
              )}
            </span>
            <NavLink
              to="/dashboard"
              style={({ isActive }) => ({
                color: isActive ? "#90caf9" : "rgba(255,255,255,0.85)",
                textDecoration: "none",
                padding: "7px 12px",
                background: isActive ? "rgba(255,255,255,0.12)" : "transparent",
                borderRadius: 7,
                fontSize: 13,
                fontWeight: 600,
                whiteSpace: "nowrap",
              })}
            >
              📋 My Reports
            </NavLink>
            <button
              onClick={() => {
                logout();
                navigate("/login");
              }}
              style={{
                padding: "7px 12px",
                borderRadius: 7,
                border: "1.5px solid rgba(255,255,255,0.35)",
                background: "transparent",
                color: "rgba(255,255,255,0.85)",
                fontSize: 13,
                cursor: "pointer",
                fontWeight: 600,
                whiteSpace: "nowrap",
              }}
            >
              Sign Out
            </button>
          </div>
        </nav>
      )}

      {/* Routes */}
      <Routes>
        {/* Public */}
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />

        {/* Protected — any logged-in user */}
        <Route
          path="/dashboard"
          element={user ? <Dashboard /> : <Navigate to="/login" replace />}
        />

        {/* Protected — doctors only */}
        <Route
          path="/lvh"
          element={
            user?.role === "doctor" ? (
              <LVHDetectionApp />
            ) : (
              <Navigate to="/dashboard" replace />
            )
          }
        />
        <Route
          path="/chd"
          element={
            user?.role === "doctor" ? (
              <CHDPredictionApp />
            ) : (
              <Navigate to="/dashboard" replace />
            )
          }
        />
        <Route
          path="/hf"
          element={
            user?.role === "doctor" ? (
              <HeartFailurePredictor />
            ) : (
              <Navigate to="/dashboard" replace />
            )
          }
        />

        {/* Default */}
        <Route
          path="/"
          element={<Navigate to={user ? "/dashboard" : "/login"} replace />}
        />
        <Route
          path="*"
          element={<Navigate to={user ? "/dashboard" : "/login"} replace />}
        />
      </Routes>
    </>
  );
}

export default function App() {
  return (
    <AuthProvider>
        <AppShell /> {/* useNavigate is safe here — inside BrowserRouter */}
    </AuthProvider>
  );
}
