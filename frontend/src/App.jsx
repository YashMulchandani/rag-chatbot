import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import Sidebar from "./components/Sidebar.jsx";
import ChatPanel from "./components/ChatPanel.jsx";

export default function App() {
  const [documents, setDocuments] = useState([]);
  const [selected, setSelected] = useState([]); // empty = search all documents
  const [health, setHealth] = useState(null);
  const [messages, setMessages] = useState([]);
  const [conversationId, setConversationId] = useState(null);
  const [error, setError] = useState("");

  const refreshDocuments = useCallback(async () => {
    try {
      setDocuments(await api.listDocuments());
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    refreshDocuments();
    api.health().then(setHealth).catch(() => setHealth({ status: "down" }));
  }, [refreshDocuments]);

  const toggleSelected = (id) =>
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  const handleDeleted = (id) => {
    setSelected((s) => s.filter((x) => x !== id));
    refreshDocuments();
  };

  const newChat = () => {
    setMessages([]);
    setConversationId(null);
  };

  return (
    <div className="app">
      <Sidebar
        documents={documents}
        selected={selected}
        onToggle={toggleSelected}
        onUploaded={refreshDocuments}
        onDeleted={handleDeleted}
        onError={setError}
        health={health}
      />
      <ChatPanel
        messages={messages}
        setMessages={setMessages}
        conversationId={conversationId}
        setConversationId={setConversationId}
        selected={selected}
        documents={documents}
        onNewChat={newChat}
        onError={setError}
      />
      {error && (
        <div className="toast" role="alert" onClick={() => setError("")}>
          {error}
          <span className="toast-close">✕</span>
        </div>
      )}
    </div>
  );
}
