import type { ExecutionOut, ModelListResponse } from "./types";

const BASE = "/api/v1";

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${body}`);
  }
  return res.json() as Promise<T>;
}

export function getModels(): Promise<ModelListResponse> {
  return fetch(`${BASE}/models`).then((r) => handle(r));
}

export function analyzeFile(file: File, model: string): Promise<ExecutionOut> {
  const form = new FormData();
  form.append("file", file);
  return fetch(`${BASE}/contracts/analyze-file?model=${encodeURIComponent(model)}`, {
    method: "POST",
    body: form,
  }).then((r) => handle(r));
}

export function analyzeText(contractText: string, model: string): Promise<ExecutionOut> {
  return fetch(`${BASE}/contracts/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ contract_text: contractText, model }),
  }).then((r) => handle(r));
}

export function getExecution(id: string): Promise<ExecutionOut> {
  return fetch(`${BASE}/contracts/executions/${id}`).then((r) => handle(r));
}

export function getExecutions(): Promise<ExecutionOut[]> {
  return fetch(`${BASE}/contracts/executions`).then((r) => handle(r));
}


export function askQuestion(
  contractId: string,
  question: string,
  threadId: string,
  model: string
): Promise<{ answer: string; grounded_on: string[] }> {
  return fetch(`${BASE}/chat/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ contract_id: contractId, question, thread_id: threadId, model }),
  }).then((r) => handle(r));
}
