// Typed client for the discharge-summary backend (FastAPI).
// Base URL comes from VITE_API_URL (see .env); defaults to the local uvicorn port.

const BASE = (import.meta.env.VITE_API_URL as string) ?? "http://localhost:8000";

export interface Citation { doc: string; page: number; quote: string }
export interface FieldValue {
  label: string;
  value: string | null;
  status: "present" | "missing" | "pending" | "conflict";
  citations: Citation[];
  notes: string;
}
export interface Flag { field: string; reason: string; severity: "info" | "warning" | "critical" }
export interface AgentState {
  patient_id: string;
  step_count: number;
  fields: Record<string, FieldValue>;
  med_reconciliation: unknown | null;
  flags: Flag[];
}
export interface SummaryResponse { patient_id: string; markdown: string; state: AgentState }
export interface StatusResponse {
  patient_id: string;
  status: "processing" | "done" | "error";
  error?: string;
  result?: unknown;
}

export async function uploadPatient(file: File, name: string): Promise<{ patient_id: string; status: string }> {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("name", name);
  const r = await fetch(`${BASE}/api/patients`, { method: "POST", body: fd });
  if (!r.ok) {
    const d = await r.json().catch(() => ({ detail: r.statusText }));
    throw new Error(d.detail || "Upload failed");
  }
  return r.json();
}

export async function getStatus(pid: string): Promise<StatusResponse> {
  const r = await fetch(`${BASE}/api/patients/${pid}/status`);
  if (!r.ok) throw new Error("Could not fetch status");
  return r.json();
}

export async function getSummary(pid: string): Promise<SummaryResponse> {
  const r = await fetch(`${BASE}/api/patients/${pid}/summary`);
  if (!r.ok) throw new Error("Summary not ready");
  return r.json();
}

export function downloadUrl(pid: string, format: "md" | "zip" = "md"): string {
  return `${BASE}/api/patients/${pid}/download?format=${format}`;
}
