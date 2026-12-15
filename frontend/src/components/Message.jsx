import { useState } from "react";

// Turn "[2]" markers in the answer into clickable citation chips.
function renderWithCitations(text, onCite) {
  const parts = text.split(/(\[\d+\])/g);
  return parts.map((part, i) => {
    const m = part.match(/^\[(\d+)\]$/);
    if (!m) return <span key={i}>{part}</span>;
    const n = Number(m[1]);
    return (
      <button key={i} className="cite" onClick={() => onCite(n)} title={`Show source ${n}`}>
        {n}
      </button>
    );
  });
}

export default function Message({ message }) {
  const [open, setOpen] = useState(null);
  const sources = message.sources || [];
  const shown = sources.filter((s) => s.cited);
  const list = shown.length ? shown : sources;

  return (
    <div className={`msg ${message.role}`}>
      <div className="bubble">
        <div className="content">
          {message.role === "assistant" ? renderWithCitations(message.content, (n) => setOpen(open === n ? null : n)) : message.content}
        </div>
        {message.role === "assistant" && list.length > 0 && (
          <div className="sources">
            <span className="sources-label">Sources</span>
            {list.map((s) => (
              <div key={s.n} className={`source ${open === s.n ? "open" : ""}`}>
                <button className="source-head" onClick={() => setOpen(open === s.n ? null : s.n)}>
                  <span className="source-n">{s.n}</span>
                  <span className="source-title">
                    {s.document}
                    {s.page ? ` · p. ${s.page}` : ""}
                  </span>
                  <span className="source-score">{Math.round(s.score * 100)}% match</span>
                </button>
                {open === s.n && <p className="snippet">“{s.snippet}{s.snippet.length >= 400 ? "…" : ""}”</p>}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
