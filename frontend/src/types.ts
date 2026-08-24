export interface ModelOption {
  id: string;
  label: string;
  is_default: boolean;
}

export interface ModelListResponse {
  models: ModelOption[];
  fallback_chain: string[];
}

export interface ClauseOut {
  clause_type: string;
  present: boolean;
  text_span: string | null;
  confidence: number;
}

export interface RiskOut {
  clause_type: string;
  severity: "low" | "medium" | "high";
  rationale: string;
  playbook_rule_id: string | null;
  source_span: string | null;
  section_ref: string | null;
}

export interface RiskMatrixOut {
  commercial: number;
  legal: number;
  operational: number;
  compliance: number;
  overall_score: number;
}

export interface ExecutiveSummaryOut {
  purpose: string;
  parties: string;
  commercial_overview: string;
  key_dates: string;
  financial_commitments: string;
  major_obligations: string;
  significant_risks: string;
  important_clauses: string;
  recommended_next_steps: string;
  narrative: string;
}

export interface PipelineResultOut {
  contract_status: string;
  metadata: Record<string, string>;
  clauses: ClauseOut[];
  absence_flags: string[];
  risks: RiskOut[];
  risk_matrix: RiskMatrixOut;
  summary: ExecutiveSummaryOut;
  confidence: Record<string, number>;
  recommendation: string;
}

export interface NodeTraceEntry {
  name: string;
  status: string;
  count?: number;
}

export interface ExecutionOut {
  id: string;
  contract_id: string;
  status: "running" | "done" | "error";
  model_used: string | null;
  started_at: string;
  completed_at: string | null;
  node_trace: NodeTraceEntry[];
  result: PipelineResultOut | null;
  error: string | null;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}
