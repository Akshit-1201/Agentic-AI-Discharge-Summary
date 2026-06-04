const STEPS: { title: string; detail: string }[] = [
  { title: "Enter the patient's name", detail: "Used only to label and organize the generated draft." },
  { title: "Upload the source-note PDF", detail: "One patient's scanned admission / progress / lab / medication notes." },
  { title: "Click “Generate discharge summary”", detail: "The agent OCRs every page and reasons over it. The first run takes about a minute (results are cached after that)." },
  { title: "Review the draft and the status banner", detail: "Every field is either cited from the notes, or marked Missing / Pending / Conflict and flagged. Nothing is invented." },
  { title: "Download the result", detail: "Export as Markdown, or as a Zip that also includes the step-by-step reasoning trace." },
];

const LEGEND: { cls: string; label: string; desc: string }[] = [
  { cls: "chip-present", label: "Present", desc: "found in the notes with a verbatim citation" },
  { cls: "chip-pending", label: "Pending", desc: "documented as awaited (e.g. a lab not yet resulted)" },
  { cls: "chip-missing", label: "Missing", desc: "not found anywhere — never guessed" },
  { cls: "chip-conflict", label: "Conflict", desc: "two notes disagree — both are shown, not resolved" },
  { cls: "chip-flag", label: "Flags", desc: "items escalated for clinician review" },
];

export default function Guide({ onStart }: { onStart: () => void }) {
  return (
    <div className="guide">
      <h2>How to use this</h2>
      <p className="sub">
        Upload a patient's messy source notes and get a structured, citation-backed
        discharge-summary <b>draft to review</b> — in a few clicks.
      </p>

      <ol className="guide-steps">
        {STEPS.map((s, i) => (
          <li className="guide-step" key={i}>
            <span className="step-num">{i + 1}</span>
            <div>
              <strong>{s.title}</strong>
              <p>{s.detail}</p>
            </div>
          </li>
        ))}
      </ol>

      <h3>What the status labels mean</h3>
      <ul className="legend">
        {LEGEND.map((l) => (
          <li key={l.label}>
            <span className={`chip ${l.cls}`}>{l.label}</span>
            <span>{l.desc}</span>
          </li>
        ))}
      </ul>

      <div className="card safety-note">
        <strong>⚠️ Always a draft for clinician review.</strong> The agent never invents a
        clinical fact — anything it cannot source is flagged, not filled in. Use{" "}
        <b>synthetic data only</b>; do not upload real patient information.
      </div>

      <button className="btn" onClick={onStart}>Start now →</button>
    </div>
  );
}
