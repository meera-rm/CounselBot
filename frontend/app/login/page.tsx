"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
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
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function signIn(username: string) {
    setBusy(username);
    setError(null);
    try {
      setToken(await login(username, DEMO_PASSWORD));
      router.push("/");
    } catch {
      setError("Sign-in failed. Check that the API is running.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <main>
      <h1>CounselBot</h1>
      <p>Choose a demo account to sign in.</p>
      {error && <p className="error">{error}</p>}
      <div className="demo-list">
        {DEMO_USERS.map((u) => (
          <button key={u.username} disabled={busy !== null} onClick={() => signIn(u.username)}>
            <strong>{u.username}</strong>
            <br />
            <span>{u.label}</span>
          </button>
        ))}
      </div>

      <style jsx>{`
        main {
          max-width: 1000px;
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
          margin-bottom: 30px;
        }
        .error {
          background: #fee;
          color: #c00;
          padding: 12px;
          border-radius: 6px;
          margin-bottom: 20px;
          border: 1px solid #fcc;
        }
        .demo-list {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
          gap: 15px;
          margin-top: 30px;
        }
        button {
          padding: 20px;
          background: #f0f4f8;
          border: 1px solid #ddd;
          border-radius: 8px;
          cursor: pointer;
          transition: all 0.2s;
          text-align: left;
        }
        button:hover:not(:disabled) {
          background: #e3f2fd;
          border-color: #2c5282;
          box-shadow: 0 2px 8px rgba(44, 82, 130, 0.15);
        }
        button:disabled {
          opacity: 0.5;
          cursor: not-allowed;
        }
        strong {
          display: block;
          color: #1a3a3a;
          font-size: 15px;
          margin-bottom: 6px;
        }
        span {
          display: block;
          color: #666;
          font-size: 13px;
          line-height: 1.4;
        }
      `}</style>
    </main>
  );
}
