import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import Navbar, { type View } from "./Navbar";
import Guide from "./Guide";
import {
  uploadPatient, getStatus, getSummary, downloadUrl,
  type SummaryResponse, type AgentState,
} from "./api";
import "./App.css";

type Phase = "idle" | "processing" | "done" | "error";

const STATUS_META: Record<string, { label: string; cls: string }> = {
  conflict: { label: "Conflict", cls: "chip-conflict" },
  pending: { label: "Pending", cls: "chip-pending" },
  missing: { label: "Missing", cls: "chip-missing" },
  present: { label: "Present", cls: "chip-present" },
};

function countStatuses(state: AgentState) {
  const counts: Record<string, string[]> = { present: [], pending: [], missing: [], conflict: [] };
  for (const fv of Object.values(state.fields)) {
    (counts[fv.status] ??= []).push(fv.label);
  }
  return counts;
}

function Banner({ state }: { state: AgentState }) {
  const counts = countStatuses(state);
  const flagged = counts.conflict.length + counts.pending.length + counts.missing.length;
  return (
    <div className="banner">
      <div className="chips">
        {(["conflict", "pending", "missing", "present"] as const).map((s) => (
          <span key={s} className={`chip ${STATUS_META[s].cls}`}>
            {STATUS_META[s].label}: {counts[s].length}
          </span>
        ))}
        <span className="chip chip-flag">Flags: {state.flags.length}</span>
      </div>
      {flagged > 0 && (
        <p className="banner-note">
          ⚠️{" "}
          {counts.conflict.length > 0 && <>Conflicts: <b>{counts.conflict.join(", ")}</b>. </>}
          {counts.pending.length > 0 && <>Pending: <b>{counts.pending.join(", ")}</b>. </>}
          {counts.missing.length > 0 && <>Missing: <b>{counts.missing.join(", ")}</b>. </>}
          These were deliberately not invented — each needs clinician review.
        </p>
      )}
    </div>
  );
}

export default function App() {
  const [view, setView] = useState<View>("app");
  const [phase, setPhase] = useState<Phase>("idle");
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [pid, setPid] = useState<string | null>(null);
  const [summary, setSummary] = useState<SummaryResponse | null>(null);
  const [error, setError] = useState("");
  const poll = useRef<number | null>(null);

  useEffect(() => () => { if (poll.current) window.clearInterval(poll.current); }, []);

  function reset() {
    if (poll.current) window.clearInterval(poll.current);
    setPhase("idle"); setFile(null); setName(""); setPid(null); setSummary(null); setError("");
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!file || !name.trim()) return;
    setError(""); setPhase("processing");
    try {
      const { patient_id } = await uploadPatient(file, name.trim());
      setPid(patient_id);
      poll.current = window.setInterval(() => checkStatus(patient_id), 2500);
    } catch (err) {
      setError((err as Error).message); setPhase("error");
    }
  }

  async function checkStatus(patientId: string) {
    try {
      const s = await getStatus(patientId);
      if (s.status === "done") {
        if (poll.current) window.clearInterval(poll.current);
        const sum = await getSummary(patientId);
        setSummary(sum); setPhase("done");
      } else if (s.status === "error") {
        if (poll.current) window.clearInterval(poll.current);
        setError(s.error || "Processing failed."); setPhase("error");
      }
    } catch {
      /* transient network hiccup — keep polling */
    }
  }

  return (
    <>
      <Navbar view={view} onNavigate={setView} />
      <div className="app">
        {view === "guide" ? (
          <Guide onStart={() => setView("app")} />
        ) : (
          <>
            <header className="header">
              <h1>Discharge Summary Agent</h1>
              <p className="sub">
                Upload a patient's source-note PDF and a name. The agent drafts a structured
                discharge summary <b>for clinician review</b> — nothing is invented; unknowns are
                flagged. <span className="synthetic">Synthetic data only.</span>{" "}
                <button className="link-btn" onClick={() => setView("guide")}>New here? Read the guide →</button>
              </p>
            </header>

            {phase === "idle" && (
              <form className="card upload" onSubmit={onSubmit}>
                <label className="field">
                  <span>Patient name</span>
                  <input value={name} onChange={(e) => setName(e.target.value)}
                         placeholder="e.g. Jane Doe" required />
                </label>
                <label className="field">
                  <span>Source-note PDF</span>
                  <input type="file" accept="application/pdf,.pdf"
                         onChange={(e) => setFile(e.target.files?.[0] ?? null)} required />
                </label>
                <button type="submit" disabled={!file || !name.trim()}>
                  Generate discharge summary
                </button>
                <p className="hint">First run OCRs every page (cached afterward) — this can take a minute.</p>
              </form>
            )}

            {phase === "processing" && (
              <div className="card status">
                <div className="spinner" />
                <p>Processing <b>{name}</b>… rendering pages, OCR, and running the agent.</p>
                <p className="hint">Patient id: <code>{pid}</code></p>
              </div>
            )}

            {phase === "error" && (
              <div className="card error">
                <h2>Something went wrong</h2>
                <p>{error}</p>
                <button onClick={reset}>Try again</button>
              </div>
            )}

            {phase === "done" && summary && (
              <div className="result">
                <div className="result-bar">
                  <div>
                    <h2>Draft for <b>{summary.patient_id}</b></h2>
                    <span className="draft-tag">DRAFT — not a finalized clinical document</span>
                  </div>
                  <div className="actions">
                    <a className="btn" href={downloadUrl(summary.patient_id, "md")}>⬇ Markdown</a>
                    <a className="btn" href={downloadUrl(summary.patient_id, "zip")}>⬇ Zip (+ trace)</a>
                    <button className="btn ghost" onClick={reset}>New summary</button>
                  </div>
                </div>
                <Banner state={summary.state} />
                <article className="card markdown">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{summary.markdown}</ReactMarkdown>
                </article>
              </div>
            )}
          </>
        )}
      </div>
    </>
  );
}
