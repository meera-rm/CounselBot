"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { login } from "@/lib/api";
import { setToken } from "@/lib/session";

const DEMO_PASSWORD = "demo@123";

const DEMO_USERS = [
  { username: "gc.sharma", label: "General counsel (all matters)" },
  { username: "adv.rao", label: "Corporate counsel, MTR-017" },
  { username: "adv.nair", label: "Corporate counsel, MTR-031" },
  { username: "adv.khan", label: "Litigation counsel, MTR-031 and MTR-044" },
  { username: "adv.iyer", label: "Litigation counsel, MTR-044" },
  { username: "comp.deshpande", label: "Compliance officer, MTR-023" },
  { username: "comp.bose", label: "Compliance officer, no matters" },
  { username: "para.sneha", label: "Paralegal, MTR-017" },
];

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function handleUsernameChange(selected: string) {
    setUsername(selected);
    setPassword(DEMO_PASSWORD);
    setError(null);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!username) {
      setError("Please select a username");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      setToken(await login(username, password));
      router.push("/");
    } catch {
      setError("Sign-in failed. Check that the API is running.");
    } finally {
      setLoading(false);
    }
  }

  const selectedUser = DEMO_USERS.find((u) => u.username === username);

  return (
    <main>
      <h1>CounselBot</h1>
      <p>Sign in with a demo account.</p>
      {error && <p className="error">{error}</p>}
      <form onSubmit={handleSubmit} className="login-form">
        <div className="form-group">
          <label htmlFor="username">Username</label>
          <select
            id="username"
            value={username}
            onChange={(e) => handleUsernameChange(e.target.value)}
            disabled={loading}
          >
            <option value="">-- Select a user --</option>
            {DEMO_USERS.map((u) => (
              <option key={u.username} value={u.username}>
                {u.username} ({u.label})
              </option>
            ))}
          </select>
        </div>

        {username && selectedUser && (
          <div className="user-details">
            <p>
              <strong>Role:</strong> {selectedUser.label}
            </p>
          </div>
        )}

        <div className="form-group">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            value={password}
            readOnly
            placeholder="Auto-filled when username selected"
          />
        </div>

        <button type="submit" disabled={loading || !username}>
          {loading ? "Signing in..." : "Sign In"}
        </button>
      </form>

      <style jsx>{`
        main {
          max-width: 500px;
          margin: 60px auto;
          padding: 20px;
          text-align: center;
          font-family: system-ui, -apple-system, sans-serif;
        }
        h1 {
          color: #1a3a3a;
          margin-bottom: 10px;
        }
        p {
          color: #666;
          margin-bottom: 20px;
        }
        .error {
          background: #fee;
          color: #c00;
          padding: 12px;
          border-radius: 6px;
          margin-bottom: 20px;
          border: 1px solid #fcc;
        }
        .login-form {
          background: #f9f9f9;
          padding: 30px;
          border-radius: 8px;
          border: 1px solid #ddd;
        }
        .form-group {
          margin-bottom: 20px;
          text-align: left;
        }
        label {
          display: block;
          margin-bottom: 8px;
          font-weight: 600;
          color: #333;
        }
        select,
        input {
          width: 100%;
          padding: 10px 12px;
          border: 1px solid #ccc;
          border-radius: 6px;
          font-size: 14px;
          font-family: inherit;
          box-sizing: border-box;
        }
        select:focus,
        input:focus {
          outline: none;
          border-color: #2c5282;
          box-shadow: 0 0 0 3px rgba(44, 82, 130, 0.1);
        }
        input[readonly] {
          background: #f0f0f0;
          color: #666;
          cursor: not-allowed;
        }
        .user-details {
          background: #e8f4f8;
          padding: 12px;
          border-radius: 6px;
          margin-bottom: 20px;
          text-align: left;
        }
        .user-details p {
          margin: 4px 0;
          color: #333;
          font-size: 14px;
        }
        button {
          width: 100%;
          padding: 12px;
          background: #2c5282;
          color: white;
          border: none;
          border-radius: 6px;
          font-size: 16px;
          font-weight: 600;
          cursor: pointer;
          transition: background 0.2s;
        }
        button:hover:not(:disabled) {
          background: #1a365d;
        }
        button:disabled {
          background: #ccc;
          cursor: not-allowed;
        }
      `}</style>
    </main>
  );
}
