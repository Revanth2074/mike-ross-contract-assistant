import type { RiskMatrixOut, RiskOut } from "../types";

function MatrixCell({ label, score }: { label: string; score: number }) {
  return (
    <div className="matrix-cell">
      <div className="matrix-label">{label}</div>
      <div className="matrix-score">{score.toFixed(1)}</div>
    </div>
  );
}

export default function RiskList({ risks, matrix }: { risks: RiskOut[]; matrix: RiskMatrixOut }) {
  const sorted = [...risks].sort((a, b) => {
    const rank = { high: 0, medium: 1, low: 2 } as const;
    return rank[a.severity] - rank[b.severity];
  });

  return (
    <div>
      <div className="matrix-grid">
        <MatrixCell label="Overall" score={matrix.overall_score} />
        <MatrixCell label="Legal" score={matrix.legal} />
        <MatrixCell label="Commercial" score={matrix.commercial} />
        <MatrixCell label="Operational" score={matrix.operational} />
        <MatrixCell label="Compliance" score={matrix.compliance} />
      </div>

      {sorted.length === 0 ? (
        <p className="muted">No risks were flagged against the internal playbook.</p>
      ) : (
        sorted.map((r, i) => (
          <div className={`file-tab risk-${r.severity}`} key={i}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
              <span className="clause-type-name">{r.clause_type}</span>
              <span className={`severity-stamp ${r.severity}`}>{r.severity}</span>
            </div>
            <p style={{ marginTop: 8 }}>{r.rationale}</p>
            {r.source_span && <p className="quoted" style={{ marginTop: 6 }}>“{r.source_span}”</p>}
            <p className="rule-ref">
              {r.playbook_rule_id ? `Playbook rule: ${r.playbook_rule_id}` : "No playbook rule cited"}
              {r.section_ref ? ` · ${r.section_ref}` : ""}
            </p>
          </div>
        ))
      )}
    </div>
  );
}
