import { useState } from "react";

type Reply = { answer: string; tools: string[]; source: { url: string; quote: string | null } | null };

export default function Ask({ api }: { api: string }) {
  const [question, setQuestion] = useState("");
  const [chat, setChat] = useState<{ question: string; reply: Reply }[]>([]);
  const [status, setStatus] = useState("");

  async function send() {
    setStatus("Thinking…");
    try {
      const res = await fetch(api + "/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          history: chat.slice(-3).flatMap((t) => [
            { role: "user", text: t.question },
            { role: "model", text: t.reply.answer.slice(0, 2000) },
          ]),
        }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Check your question and try again.");
      setChat((c) => [...c, { question, reply: body }]);
      setQuestion("");
      setStatus("");
    } catch (e) {
      setStatus((e as Error).message);
    }
  }

  return (
    <section>
      <h2>Ask about the data</h2>
      <p className="muted">Answers come from an AI model (Gemini) and can be wrong. Check the sources, and don’t type private information.</p>
      {chat.map(({ question, reply }, i) => (
        <div key={i} style={{ borderBottom: "1px solid var(--line)" }}>
          <p><strong>You:</strong> {question}</p>
          <p style={{ whiteSpace: "pre-wrap" }}>{reply.answer}</p>
          <p className="muted">Looked up: {reply.tools.join(", ") || "nothing"}</p>
          {reply.source ? (
            <p><a href={reply.source.url} target="_blank" rel="noreferrer">Open the most relevant source</a>
              <span className="muted" style={{ display: "block" }}>
                {reply.source.quote ? `Found in that document: “${reply.source.quote}”` : "No exact quote could be confirmed. Check the source."}
              </span></p>
          ) : <p className="muted">No linked document was read for this answer.</p>}
        </div>
      ))}
      <input value={question} maxLength={300} aria-label="Your question" placeholder="Why do the shortfall figures differ?"
        style={{ font: "inherit", width: "100%", boxSizing: "border-box", padding: ".5rem" }}
        onChange={(e) => setQuestion(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && question.trim().length > 2 && status !== "Thinking…" && send()} />
      <p><button onClick={send} disabled={question.trim().length < 3 || status === "Thinking…"}>Ask</button>{" "}
        {chat.length > 0 && <button disabled={status === "Thinking…"} onClick={() => { setChat([]); setStatus(""); }}>Clear chat</button>}</p>
      <p role="status">{status}</p>
    </section>
  );
}
