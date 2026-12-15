import { useRef, useState } from "react";
import { api } from "../api";

const ACCEPT = ".pdf,.txt,.md,.markdown";

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export default function Sidebar({ documents, selected, onToggle, onUploaded, onDeleted, onError, health }) {
  const inputRef = useRef(null);
  const [uploading, setUploading] = useState([]);
  const [dragging, setDragging] = useState(false);

  const uploadFiles = async (files) => {
    for (const file of files) {
      setUploading((u) => [...u, file.name]);
      try {
        const doc = await api.uploadDocument(file);
        if (doc.status === "failed") onError(`${file.name}: ${doc.error}`);
      } catch (e) {
        onError(`${file.name}: ${e.message}`);
      } finally {
        setUploading((u) => u.filter((n) => n !== file.name));
        onUploaded();
      }
    }
  };

  const onDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    uploadFiles([...e.dataTransfer.files]);
  };

  const remove = async (doc) => {
    if (!window.confirm(`Remove "${doc.title}" and its search index?`)) return;
    try {
      await api.deleteDocument(doc.id);
      onDeleted(doc.id);
    } catch (e) {
      onError(e.message);
    }
  };

  const provider = health?.provider;

  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="logo">◆</div>
        <div>
          <h1>DocChat</h1>
          <p>Ask questions about your documents</p>
        </div>
      </div>

      <div
        className={`dropzone ${dragging ? "dragging" : ""}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
      >
        <div className="dropzone-icon">⇪</div>
        <strong>Upload documents</strong>
        <span>PDF, TXT or Markdown · drag & drop or click</span>
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPT}
          multiple
          hidden
          onChange={(e) => {
            uploadFiles([...e.target.files]);
            e.target.value = "";
          }}
        />
      </div>

      <div className="doc-header">
        <span>Documents</span>
        <span className="muted">{selected.length ? `${selected.length} selected` : "searching all"}</span>
      </div>

      <ul className="doc-list">
        {uploading.map((name) => (
          <li key={`up-${name}`} className="doc processing">
            <div className="doc-main">
              <span className="spinner" />
              <span className="doc-title">{name}</span>
            </div>
            <span className="doc-meta">Reading and indexing…</span>
          </li>
        ))}
        {documents.map((doc) => (
          <li key={doc.id} className={`doc ${doc.status} ${selected.includes(doc.id) ? "selected" : ""}`}>
            <div className="doc-main">
              <label className="doc-pick">
                <input
                  type="checkbox"
                  checked={selected.includes(doc.id)}
                  onChange={() => onToggle(doc.id)}
                  disabled={doc.status !== "ready"}
                />
                <span className="doc-title" title={doc.title}>
                  {doc.title}
                </span>
              </label>
              <button className="icon-btn" onClick={() => remove(doc)} title="Remove document">
                ✕
              </button>
            </div>
            <span className="doc-meta">
              {doc.status === "ready" && `${doc.num_pages} page${doc.num_pages === 1 ? "" : "s"} · ${doc.num_chunks} chunks · ${formatSize(doc.size_bytes)}`}
              {doc.status === "failed" && <span className="error-text">{doc.error}</span>}
            </span>
          </li>
        ))}
        {!documents.length && !uploading.length && <li className="empty">No documents yet.</li>}
      </ul>

      <div className="provider">
        <span className={`dot ${health?.status === "ok" && !provider?.error ? "ok" : "bad"}`} />
        {provider ? (
          <span>
            {provider.name}
            {provider.chat_model ? ` · ${provider.chat_model}` : ""}
            {provider.error ? ` · ${provider.error}` : ""}
          </span>
        ) : (
          <span>Connecting…</span>
        )}
      </div>
    </aside>
  );
}
