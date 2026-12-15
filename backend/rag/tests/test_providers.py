import httpx
import pytest

from rag.services import providers
from rag.services.providers import OllamaProvider, OpenAIProvider, ProviderError


class FakeResponse:
    def __init__(self, data, status=200):
        self._data, self.status_code, self.text = data, status, str(data)

    def json(self):
        return self._data


@pytest.fixture
def calls(monkeypatch):
    log = []

    def fake_post(url, json=None, headers=None, timeout=None):
        log.append((url, json, headers))
        if url.endswith("/embeddings"):
            return FakeResponse({"data": [{"index": i, "embedding": [0.1] * 768} for i in range(len(json["input"]))]})
        if url.endswith("/chat/completions"):
            return FakeResponse({"choices": [{"message": {"content": " Answer [1] "}}]})
        if url.endswith("/api/embed"):
            return FakeResponse({"embeddings": [[0.2] * 768 for _ in json["input"]]})
        if url.endswith("/api/chat"):
            return FakeResponse({"message": {"content": "Local answer [1]"}})
        return FakeResponse({"error": "nope"}, status=500)

    monkeypatch.setattr(providers.httpx, "post", fake_post)
    return log


def test_openai_requires_key(settings):
    settings.RAG = {**settings.RAG, "OPENAI_API_KEY": ""}
    with pytest.raises(ProviderError, match="OPENAI_API_KEY"):
        OpenAIProvider()


def test_openai_embed_and_chat(settings, calls):
    settings.RAG = {**settings.RAG, "OPENAI_API_KEY": "sk-test"}
    p = OpenAIProvider()
    assert len(p.embed(["a", "b"])) == 2
    url, payload, headers = calls[0]
    assert payload["dimensions"] == 768 and headers["Authorization"] == "Bearer sk-test"
    assert p.chat([{"role": "user", "content": "hi"}]) == "Answer [1]"


def test_ollama_embed_and_chat(calls):
    p = OllamaProvider()
    assert len(p.embed(["a", "b", "c"])) == 3
    assert p.chat([{"role": "user", "content": "hi"}]) == "Local answer [1]"
    assert calls[-1][1]["stream"] is False


def test_wrong_embedding_size_gives_clear_error(settings, monkeypatch):
    monkeypatch.setattr(providers.httpx, "post", lambda *a, **k: FakeResponse({"embeddings": [[0.0] * 384]}))
    with pytest.raises(ProviderError, match="EMBEDDING_DIM=384"):
        OllamaProvider().embed(["x"])


def test_unreachable_server_gives_clear_error(monkeypatch):
    def boom(*a, **k):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(providers.httpx, "post", boom)
    with pytest.raises(ProviderError, match="Could not reach ollama"):
        OllamaProvider().chat([{"role": "user", "content": "hi"}])
