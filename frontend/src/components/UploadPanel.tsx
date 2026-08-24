import { useRef, useState } from "react";

interface Props {
  onFile: (file: File) => void;
  onText: (text: string) => void;
  busy: boolean;
}

export default function UploadPanel({ onFile, onText, busy }: Props) {
  const [dragging, setDragging] = useState(false);
  const [pasteMode, setPasteMode] = useState(false);
  const [pasted, setPasted] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  function handleDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) onFile(file);
  }

  return (
    <div className="card" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div>
        <p className="eyebrow">Step 1</p>
        <h2 className="section-heading">Upload a vendor contract</h2>
        <p className="muted">PDF or plain text. Mike Ross reads every section, not a sample of it.</p>
      </div>

      {!pasteMode ? (
        <label
          className={`upload-zone${dragging ? " dragging" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.txt"
            disabled={busy}
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) onFile(file);
            }}
          />
          <strong style={{ color: "var(--ink)" }}>Drop a .pdf or .txt here, or click to browse</strong>
          <p className="muted" style={{ marginTop: 6 }}>Max 15MB</p>
        </label>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <textarea
            value={pasted}
            onChange={(e) => setPasted(e.target.value)}
            placeholder="Paste the full contract text here..."
            rows={10}
            style={{ padding: 12, border: "1px solid var(--line)", borderRadius: 3, fontFamily: "inherit" }}
          />
          <button className="btn btn-primary" disabled={busy || pasted.trim().length < 50} onClick={() => onText(pasted)}>
            Analyze pasted text
          </button>
        </div>
      )}

      <button className="btn btn-ghost" onClick={() => setPasteMode((p) => !p)} disabled={busy}>
        {pasteMode ? "Upload a file instead" : "Paste text instead"}
      </button>
    </div>
  );
}
