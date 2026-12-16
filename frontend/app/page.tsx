"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { ApiError, ChatResponse, Me, chat, me } from "@/lib/api";
import { getToken, setToken } from "@/lib/session";

type Turn = { id: string; question: string; response: ChatResponse | null; error: string | null };

const RETRIEVAL_LABEL = { hybrid_rag: "Hybrid RAG", sql_rag: "SQL RAG" };

export default function ChatPage() {
  const router = useRouter();
  const [token, setLocalToken] = useState<string | null>(null);
  const [user, setUser] = useState<Me | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);

  useEffect(() => {
    const t = getToken();
    if (!t) {
      router.replace("/login");
      return;
    }
    setLocalToken(t);
    me(t)
      .then(setUser)
      .catch(() => {
        setToken(null);
        router.replace("/login");
      });
  }, [router]);

  function signOut() {
    setToken(null);
    router.push("/login");
  }

  async function ask(e: FormEvent) {
    e.preventDefault();
    const q = question.trim();
    if (!q || !token || sending) return;
    setSending(true);
    setQuestion("");
    try {
      const response = await chat(token, q);
      setTurns((prev) => [...prev, { id: crypto.randomUUID(), question: q, response, error: null }]);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setToken(null);
        router.replace("/login");
        return;
      }
      setTurns((prev) => [...prev, { id: crypto.randomUUID(), question: q, response: null, error: "The request failed." }]);
    } finally {
      setSending(false);
    }
  }

  return (
    <>
      <header>
        <div className="badges">
          <span className="badge"><strong>{user?.username ?? "…"}</strong></span>
          <span className="badge">Role: {user?.role ?? "…"}</span>
          <span className="badge">Collections: {user?.collections.join(", ") ?? "…"}</span>
          <span className="badge">Matters: {user?.matters.join(", ") ?? "…"}</span>
        </div>
        <button onClick={signOut}>Sign out</button>
      </header>

      <main>
        {turns.map((t) => (
          <div key={t.id} className={`card${t.response?.access_status === "role_restricted" ? " restricted" : ""}`}>
            <p className="question">{t.question}</p>
            {t.error && <p className="error">{t.error}</p>}
            {t.response && (
              <>
                <p className="answer">{t.response.answer}</p>
                <div className="badges">
                  <span className="badge">{RETRIEVAL_LABEL[t.response.retrieval_type]}</span>
                  <span className="badge">{t.response.access_status}</span>
                </div>
                {t.response.sources.length > 0 && (
                  <ul className="sources">
                    {t.response.sources.map((s, j) => (
                      <li key={j}>
                        {s.source_document}, {s.section_title}
                      </li>
                    ))}
                  </ul>
                )}
              </>
            )}
          </div>
        ))}

        <form className="ask" onSubmit={ask}>
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a question about your documents or data"
          />
          <button type="submit" disabled={sending || !token}>
            {sending ? "Asking…" : "Ask"}
          </button>
        </form>
      </main>
    </>
  );
}
