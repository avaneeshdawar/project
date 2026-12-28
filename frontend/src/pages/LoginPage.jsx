import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Shield } from "lucide-react";
import { api } from "../api/client";

export default function LoginPage({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  async function submit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.post("/api/auth/login", { username: username.trim(), password });
      onLogin(res.user);
      navigate(res.user.role === "admin" ? "/admin" : "/officer");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-[75vh] flex items-center justify-center px-4 py-12 bg-[#1B2632]">
      <form onSubmit={submit} className="w-full max-w-sm rounded-2xl border border-[#344659] bg-[#243241] p-6 text-white shadow-xl space-y-4">
        <div className="flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#FFC21A] text-[#1B2632]">
            <Shield className="h-5 w-5" />
          </span>
          <div>
            <h1 className="font-display text-xl font-bold">Staff sign in</h1>
            <p className="text-xs text-slate-300">CivicDesk control room (Sample)</p>
          </div>
        </div>
        {error && <div className="rounded-lg bg-red-900/50 border border-red-500/50 px-3 py-2 text-xs text-red-100">{error}</div>}
        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">Username</label>
          <input required value={username} onChange={(e) => setUsername(e.target.value)} className="w-full rounded-lg border border-[#344659] bg-[#1B2632] px-3 py-2 text-sm text-white" />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">Password</label>
          <input required type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="w-full rounded-lg border border-[#344659] bg-[#1B2632] px-3 py-2 text-sm text-white" />
        </div>
        <button disabled={loading} type="submit" className="w-full rounded-xl bg-[#1859C9] py-2.5 text-sm font-semibold text-white hover:bg-[#1348A6] cursor-pointer">
          {loading ? "Signing in..." : "Log in"}
        </button>
      </form>
    </div>
  );
}
