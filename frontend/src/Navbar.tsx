export type View = "app" | "guide";

export default function Navbar({ view, onNavigate }: {
  view: View;
  onNavigate: (v: View) => void;
}) {
  return (
    <nav className="navbar">
      <button className="nav-brand" onClick={() => onNavigate("app")}>
        <span className="logo" aria-hidden>🩺</span> Discharge Summary Agent
      </button>
      <div className="nav-links">
        <button className={`nav-btn ${view === "app" ? "active" : ""}`}
                onClick={() => onNavigate("app")}>Generate</button>
        <button className={`nav-btn ${view === "guide" ? "active" : ""}`}
                onClick={() => onNavigate("guide")}>Guide</button>
      </div>
    </nav>
  );
}
