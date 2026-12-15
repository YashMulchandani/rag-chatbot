const BASE = import.meta.env.VITE_API_URL || "/api";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, options);
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok && res.status !== 422) {
    const detail =
      data.detail ||
      (typeof data === "object" ? Object.values(data).flat().join(" ") : "") ||
      `Request failed (${res.status})`;
    throw new Error(detail);
  }
  return data;
}

export const api = {
  health: () => request("/health/"),
  listDocuments: () => request("/documents/"),
  uploadDocument: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/documents/", { method: "POST", body: form });
  },
  deleteDocument: (id) => request(`/documents/${id}/`, { method: "DELETE" }),
  chat: (question, conversationId, documentIds) =>
    request("/chat/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        conversation_id: conversationId || null,
        document_ids: documentIds?.length ? documentIds : undefined,
      }),
    }),
};
