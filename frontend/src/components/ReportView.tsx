import { useState } from "react";
import type { ExecutionOut } from "../types";
import ClauseTable from "./ClauseTable";
import RiskList from "./RiskList";
import QAPanel from "./QAPanel";

const REC_LABELS: Record<string, string> = {
  READY_FOR_REVIEW: "Ready for review",
  MINOR_REVISIONS_RECOMMENDED: "Minor revisions recommended",
  LEGAL_REVIEW_REQUIRED: "Legal review required",
  PROCUREMENT_REVIEW_REQUIRED: "Procurement review required",
  HIGH_RISK_IMMEDIATE_REVIEW: "High risk — immediate review",
  REQUEST_MISSING_INFORMATION: "Request missing information",
};

function bannerClass(rec: string): string {
  if (rec === "HIGH_RISK_IMMEDIATE_REVIEW") return "high";
  if (rec === "READY_FOR_REVIEW") return "ready";
  return "medium";
}

type Tab = "summary" | "clauses" | "risks";

export default function ReportView({ execution, model }: { execution: ExecutionOut; model: string }) {
  const [tab, setTab] = useState<Tab>("summary");

  if (execution.status === "running") {
    return (
      <div className="card empty-state">
        <p>Mike Ross is reading the contract — extraction and risk-flagging are running in parallel per section…</p>
      </div>
    );
  }

  if (execution.status === "error" || !execution.result) {
    return <div className="error-box">Analysis failed: {execution.error || "Unknown error"}</div>;
  }

  const r = execution.result;
  const s = r.summary || {};
  const clauses = r.clauses || [];
  const risks = r.risks || [];
  const metadata = r.metadata || {};

  return (
    <div>
      <div className={`recommendation-banner ${bannerClass(r.recommendation)}`}>
        <div>
          <div className="rec-code">{REC_LABELS[r.recommendation] || r.recommendation}</div>
          <p className="muted" style={{ marginTop: 2 }}>
            Contract status: {(r.contract_status || "").replace("_", " ")} · Model: {execution.model_used || model}
          </p>
        </div>
      </div>

      <div className="tabs">
        <button className={`tab${tab === "summary" ? " active" : ""}`} onClick={() => setTab("summary")}>
          Summary
        </button>
        <button className={`tab${tab === "clauses" ? " active" : ""}`} onClick={() => setTab("clauses")}>
          Clauses ({clauses.filter((c) => c.present).length}/{clauses.length})
        </button>
        <button className={`tab${tab === "risks" ? " active" : ""}`} onClick={() => setTab("risks")}>
          Risks ({risks.length})
        </button>
      </div>

      {tab === "summary" && (
        <div className="card" style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div>
            <p className="eyebrow">Narrative</p>
            <p>{s.narrative}</p>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 16 }}>
            <SummaryField label="Purpose" value={s.purpose} />
            <SummaryField label="Parties" value={s.parties} />
            <SummaryField label="Key dates" value={s.key_dates} />
            <SummaryField label="Financial commitments" value={s.financial_commitments} />
            <SummaryField label="Major obligations" value={s.major_obligations} />
            <SummaryField label="Significant risks" value={s.significant_risks} />
            <SummaryField label="Important clauses" value={s.important_clauses} />
            <SummaryField label="Recommended next steps" value={s.recommended_next_steps} />
          </div>
          <div>
            <p className="eyebrow">Metadata</p>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 10 }}>
              {Object.entries(metadata).map(([k, v]) => (
                <div key={k}>
                  <div className="muted" style={{ textTransform: "capitalize" }}>{k.replace("_", " ")}</div>
                  <div style={{ fontSize: 13.5 }}>{v}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === "clauses" && (
        <div className="card">
          <ClauseTable clauses={clauses} />
        </div>
      )}

      {tab === "risks" && (
        <div className="card">
          <RiskList risks={risks} matrix={r.risk_matrix} />
        </div>
      )}

      <div style={{ marginTop: 24 }}>
        <QAPanel contractId={execution.contract_id} model={model} />
      </div>
    </div>
  );
}

function SummaryField({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="eyebrow" style={{ marginBottom: 2 }}>{label}</div>
      <p style={{ fontSize: 13.5 }}>{value}</p>
    </div>
  );
}
