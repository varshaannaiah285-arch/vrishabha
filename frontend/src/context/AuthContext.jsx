import React, { createContext, useContext, useEffect, useState } from "react";
import { authApi, getStoredToken, setStoredToken } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function verifySession() {
      const token = getStoredToken();
      if (!token) {
        if (active) setLoading(false);
        return;
      }
      try {
        const profile = await authApi.me();
        if (active) setUser(profile);
      } catch {
        setStoredToken(null);
        if (active) setUser(null);
      } finally {
        if (active) setLoading(false);
      }
    }
    verifySession();
    return () => {
      active = false;
    };
  }, []);

  async function login(email, password, rememberMe = false) {
    const res = await authApi.login({ email, password, remember_me: rememberMe });
    setStoredToken(res.access_token);
    setUser(res.user);
    return res.user;
  }

  async function register(payload) {
    const res = await authApi.register(payload);
    setStoredToken(res.access_token);
    setUser(res.user);
    return res.user;
  }

  async function verifyPhoneOtp(payload) {
    const res = await authApi.verifyPhoneOtp(payload);
    if (res.requires_registration) {
      return res;
    }
    setStoredToken(res.access_token);
    setUser(res.user);
    return res;
  }

  async function completePhoneRegistration(payload) {
    const res = await authApi.completePhoneRegistration(payload);
    setStoredToken(res.access_token);
    setUser(res.user);
    return res.user;
  }

  async function logout() {
    try {
      await authApi.logout();
    } catch {
      // Clear local session even if token already expired
    }
    setStoredToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, isAuthenticated: Boolean(user), login, register, verifyPhoneOtp, completePhoneRegistration, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
