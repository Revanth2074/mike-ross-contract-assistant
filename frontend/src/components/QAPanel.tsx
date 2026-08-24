import { useState } from "react";
import { askQuestion } from "../api";
import type { ChatMessage } from "../types";

interface Props {
  contractId: string;
  model: string;
}

export default function QAPanel({ contractId, model }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [groundedOn, setGroundedOn] = useState<Record<number, string[]>>({});
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const threadId = `thread-${contractId}`;

  async function submit() {
    const q = question.trim();
    if (!q || asking) return;
    setQuestion("");
    setMessages((prev) => [...prev, { role: "user", content: q }]);
    setAsking(true);
    try {
      const res = await askQuestion(contractId, q, threadId, model);
      setMessages((prev) => {
        const next = [...prev, { role: "assistant" as const, content: res.answer }];
        setGroundedOn((g) => ({ ...g, [next.length - 1]: res.grounded_on }));
        return next;
      });
    } catch (e) {
      setMessages((prev) => [...prev, { role: "assistant", content: `Couldn't reach the assistant: ${e}` }]);
    } finally {
      setAsking(false);
    }
  }

  return (
    <div className="qa-panel card">
      <p className="eyebrow">Cross-examine the report</p>
      <h3 style={{ fontSize: 17, marginBottom: 12 }}>Ask about a specific clause or risk</h3>

      <div className="qa-thread">
        {messages.length === 0 && (
          <p className="muted">
            e.g. “Why was the termination clause flagged?” or “What's the notice period?”
          </p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`qa-msg ${m.role}`}>
            {m.content}
            {m.role === "assistant" && groundedOn[i]?.length > 0 && (
              <div className="qa-grounded">Grounded on: {groundedOn[i].join(", ")}</div>
            )}
          </div>
        ))}
        {asking && <div className="qa-msg assistant muted">Thinking it through…</div>}
      </div>

      <div className="qa-input-row">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && submit()}
          placeholder="Ask a follow-up question..."
          disabled={asking}
        />
        <button className="btn btn-primary" onClick={submit} disabled={asking || !question.trim()}>
          Ask
        </button>
      </div>
    </div>
  );
}
