"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { FinBotAPI } from "@/lib/api";

const DEMO_ACCOUNTS = [
  { username: "alice", role: "Employee", dept: "General", icon: "👤", color: "bg-blue-100 text-blue-700" },
  { username: "bob", role: "Finance", dept: "Finance", icon: "💰", color: "bg-green-100 text-green-700" },
  { username: "carol", role: "Engineering", dept: "Engineering", icon: "⚙️", color: "bg-purple-100 text-purple-700" },
  { username: "dave", role: "Marketing", dept: "Marketing", icon: "📈", color: "bg-orange-100 text-orange-700" },
  { username: "eve", role: "C-Level", dept: "Executive", icon: "👑", color: "bg-red-100 text-red-700" },
];

export default function LoginPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const router = useRouter();

  const handleLogin = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setLoading(true);
    setError("");

    try {
      await FinBotAPI.login(username, password || `${username}123`);
      router.push("/chat");
    } catch (err: any) {
      setError(err.message || "Login failed. Check credentials.");
    } finally {
      setLoading(false);
    }
  };

  const selectDemoAccount = (u: string) => {
    setUsername(u);
    setPassword(`${u}123`);
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center p-4">
      <div className="max-w-md w-full bg-white rounded-2xl shadow-xl p-8 space-y-8">
        <div className="text-center">
          <h1 className="text-4xl font-bold text-slate-900 tracking-tight">FinBot</h1>
          <p className="mt-2 text-slate-500">Advanced RAG Knowledge Assistant</p>
        </div>

        {error && (
          <div className="bg-red-50 border-l-4 border-red-500 p-4 text-red-700 text-sm">
            {error}
          </div>
        )}

        <form className="space-y-4" onSubmit={handleLogin}>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Username</label>
            <input
              type="text"
              className="w-full px-4 py-2 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Enter username"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Password</label>
            <input
              type="password"
              className="w-full px-4 py-2 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              required
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full bg-slate-900 text-white py-3 rounded-lg font-semibold hover:bg-slate-800 transition-colors disabled:opacity-50"
          >
            {loading ? "Authenticating..." : "Sign In"}
          </button>
        </form>

        <div className="relative">
          <div className="absolute inset-0 flex items-center">
            <div className="w-full border-t border-slate-100"></div>
          </div>
          <div className="relative flex justify-center text-sm">
            <span className="px-2 bg-white text-slate-400">Quick Access Roles</span>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3">
          {DEMO_ACCOUNTS.map((acc) => (
            <button
              key={acc.username}
              onClick={() => selectDemoAccount(acc.username)}
              className={`flex items-center p-3 rounded-xl border border-transparent transition-all hover:border-slate-200 hover:shadow-sm ${
                username === acc.username ? " ring-2 ring-slate-900 outline-none" : "bg-slate-50"
              }`}
            >
              <div className={`w-10 h-10 rounded-lg flex items-center justify-center text-xl mr-4 ${acc.color}`}>
                {acc.icon}
              </div>
              <div className="text-left">
                <div className="font-semibold text-slate-900 capitalize">{acc.username}</div>
                <div className="text-xs text-slate-500">{acc.role} • {acc.dept}</div>
              </div>
              {username === acc.username && <div className="ml-auto text-slate-900">✓</div>}
            </button>
          ))}
        </div>
      </div>

      <p className="mt-8 text-slate-400 text-xs">
        &copy; 2024 FinSolve Technologies. Internal Use Only.
      </p>
    </div>
  );
}
