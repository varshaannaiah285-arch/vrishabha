import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { OrgAuthProvider, useOrgAuth } from "./context/OrgAuthContext";
import { ForgotPasswordPage, RegisterPage, SignInPage } from "./pages/AuthPages";
import DashboardPage from "./pages/DashboardPage";
import LandingPage from "./pages/LandingPage";
import OrgAuthPage from "./pages/OrgAuthPage";
import OrgDashboardPage from "./pages/OrgDashboardPage";

function OrgProtectedRoute({ children }) {
  const { isOrgAuthenticated } = useOrgAuth();
  if (!isOrgAuthenticated) {
    return <Navigate to="/org-login" replace />;
  }
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <OrgAuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<SignInPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/org-login" element={<OrgAuthPage />} />
            <Route
              path="/org-dashboard/*"
              element={
                <OrgProtectedRoute>
                  <OrgDashboardPage />
                </OrgProtectedRoute>
              }
            />
            <Route
              path="/dashboard/*"
              element={
                <ProtectedRoute>
                  <DashboardPage />
                </ProtectedRoute>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </OrgAuthProvider>
    </AuthProvider>
  );
}
