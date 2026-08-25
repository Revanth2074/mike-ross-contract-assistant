import { useState, useEffect } from "react";
import { analyzeFile, analyzeText, getExecution, getExecutions } from "./api";
import ModelSelector from "./components/ModelSelector";
import UploadPanel from "./components/UploadPanel";
import ReportView from "./components/ReportView";
import type { ExecutionOut } from "./types";

export default function App() {
  const [model, setModel] = useState("");
  const [execution, setExecution] = useState<ExecutionOut | null>(null);
  const [history, setHistory] = useState<ExecutionOut[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getExecutions()
      .then((data) => setHistory(data))
      .catch((err) => console.error("Failed to load reviews history:", err));
  }, []);


  async function runFile(file: File) {
    setBusy(true);
    setError(null);
    try {
      const result = await analyzeFile(file, model);
      setExecution(result);
      setHistory((h) => [result, ...h.filter((x) => x.id !== result.id)]);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  async function runText(text: string) {
    setBusy(true);
    setError(null);
    try {
      const result = await analyzeText(text, model);
      setExecution(result);
      setHistory((h) => [result, ...h.filter((x) => x.id !== result.id)]);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  async function reopen(id: string) {
    try {
      const result = await getExecution(id);
      setExecution(result);
    } catch (e) {
      setError(String(e));
    }
  }

  return (
    <div className="app-shell">
      <aside className="rail">
        <div className="brand">
          <span className="brand-mark">Mike Ross</span>
          <span className="brand-sub">Vendor Contract Review Assistant</span>
        </div>

        <ModelSelector value={model} onChange={setModel} />

        {history.length > 0 && (
          <div>
            <p className="muted" style={{ color: "rgba(233,230,221,0.6)", fontSize: 12, marginBottom: 8 }}>
              Recent reviews
            </p>
            <div className="session-list">
              {history.map((h) => (
                <div
                  key={h.id}
                  className={`session-item${execution?.id === h.id ? " active" : ""}`}
                  onClick={() => reopen(h.id)}
                >
                  {h.result?.metadata?.title && h.result.metadata.title !== "Not specified in contract"
                    ? h.result.metadata.title
                    : h.id.slice(0, 8)}
                  <div style={{ opacity: 0.7 }}>{h.status}</div>
                </div>
              ))}
            </div>
          </div>
        )}
      </aside>

      <main className="main">
        {!execution ? (
          <>
            <UploadPanel onFile={runFile} onText={runText} busy={busy} />
            {busy && <p className="muted" style={{ marginTop: 14 }}>Running ingestion, parallel extraction + risk-flagging, and summarization…</p>}
            {error && <div className="error-box" style={{ marginTop: 14 }}>{error}</div>}
          </>
        ) : (
          <>
            <button className="btn btn-ghost" style={{ marginBottom: 18 }} onClick={() => setExecution(null)}>
              ← New review
            </button>
            {error && <div className="error-box" style={{ marginBottom: 14 }}>{error}</div>}
            <ReportView execution={execution} model={model} />
          </>
        )}
      </main>
    </div>
  );
}
