import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import Message from "./Message.jsx";

const SUGGESTIONS = [
  "Summarise the key points of this document",
  "What are the main deadlines or dates mentioned?",
  "List any costs, prices or limits",
];

export default function ChatPanel({
  messages,
  setMessages,
  conversationId,
  setConversationId,
  selected,
  documents,
  onNewChat,
  onError,
}) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);
  const hasDocs = documents.some((d) => d.status === "ready");

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const ask = async (text) => {
    const q = (text ?? question).trim();
    if (!q || loading) return;
    setQuestion("");
    setMessages((m) => [...m, { id: `u-${Date.now()}`, role: "user", content: q }]);
    setLoading(true);
    try {
      const res = await api.chat(q, conversationId, selected);
      setConversationId(res.conversation_id);
      setMessages((m) => [...m, res.message]);
    } catch (e) {
      onError(e.message);
      setMessages((m) => [...m, { id: `e-${Date.now()}`, role: "assistant", content: "Sorry, something went wrong. Please try again.", sources: [] }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="chat">
      <header className="chat-header">
        <div>
          <h2>Chat</h2>
          <p className="muted">Answers come only from your documents, with numbered sources.</p>
        </div>
        <button className="ghost-btn" onClick={onNewChat} disabled={!messages.length}>
          + New chat
        </button>
      </header>

      <section className="messages">
        {!messages.length && (
          <div className="welcome">
            <h3>{hasDocs ? "What would you like to know?" : "Start by uploading a document"}</h3>
            <p className="muted">
              {hasDocs
                ? "Ask in plain English. Every answer links back to the passages it used."
                : "Add a PDF, text or Markdown file on the left. It will be split into passages and indexed for search."}
            </p>
            {hasDocs && (
              <div className="suggestions">
                {SUGGESTIONS.map((s) => (
                  <button key={s} onClick={() => ask(s)}>
                    {s}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
        {messages.map((m) => (
          <Message key={m.id} message={m} />
        ))}
        {loading && (
          <div className="msg assistant">
            <div className="bubble typing">
              <span />
              <span />
              <span />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </section>

      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          ask();
        }}
      >
        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              ask();
            }
          }}
          placeholder={hasDocs ? "Ask a question about your documents…" : "Upload a document to start"}
          disabled={!hasDocs}
          rows={1}
          maxLength={2000}
        />
        <button type="submit" disabled={!hasDocs || loading || !question.trim()}>
          Send
        </button>
      </form>
    </main>
  );
}
