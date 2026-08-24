import type { ClauseOut } from "../types";

export default function ClauseTable({ clauses }: { clauses: ClauseOut[] }) {
  const present = clauses.filter((c) => c.present);
  const absent = clauses.filter((c) => !c.present);

  return (
    <div>
      <h3 style={{ fontSize: 15, marginBottom: 10 }}>Found in this contract ({present.length})</h3>
      {present.map((c) => (
        <div className="file-tab" key={c.clause_type}>
          <div className="clause-type-name">{c.clause_type}</div>
          {c.text_span && <p className="quoted" style={{ marginTop: 6, color: "var(--ink-text)" }}>“{c.text_span}”</p>}
          <p className="muted" style={{ marginTop: 4 }}>Confidence: {(c.confidence * 100).toFixed(0)}%</p>
        </div>
      ))}

      {absent.length > 0 && (
        <>
          <h3 style={{ fontSize: 15, margin: "22px 0 10px" }}>Not found ({absent.length})</h3>
          {absent.map((c) => (
            <div className="file-tab absent" key={c.clause_type}>
              <div className="clause-type-name">{c.clause_type}</div>
              <p className="muted">No evidence found in the contract text.</p>
            </div>
          ))}
        </>
      )}
    </div>
  );
}
