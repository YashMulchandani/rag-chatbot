"""LLM providers: embeddings + chat completions behind one small interface.

- OpenAIProvider: hosted models (needs OPENAI_API_KEY). Also works with any
  OpenAI-compatible API by changing OPENAI_BASE_URL.
- OllamaProvider: free local models (https://ollama.com).
- DemoProvider: no network, no key. Hash-based embeddings and an extractive
  "answer" built from the retrieved text. Used by the test suite and for a
  zero-setup demo; it is not a real language model.
"""
from __future__ import annotations

import hashlib
import math
import re
from functools import lru_cache

import httpx
from django.conf import settings


class ProviderError(Exception):
    """Raised when the model provider fails or is misconfigured."""


class BaseProvider:
    name = "base"
    chat_model = ""
    embed_model = ""
    # Passages further than this (cosine distance) from the question are ignored.
    default_max_distance = 0.8

    def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    def chat(self, messages: list[dict]) -> str:
        raise NotImplementedError

    # Shared helpers --------------------------------------------------------
    def _check_dims(self, vectors: list[list[float]]) -> list[list[float]]:
        expected = settings.RAG["EMBEDDING_DIM"]
        for v in vectors:
            if len(v) != expected:
                raise ProviderError(
                    f"{self.name} returned {len(v)}-dimension embeddings but EMBEDDING_DIM is "
                    f"{expected}. Set EMBEDDING_DIM={len(v)} and recreate the database."
                )
        return vectors

    def _post(self, url: str, payload: dict, headers: dict | None = None) -> dict:
        try:
            resp = httpx.post(url, json=payload, headers=headers or {}, timeout=settings.RAG["REQUEST_TIMEOUT"])
        except httpx.HTTPError as exc:
            raise ProviderError(f"Could not reach {self.name}: {exc}") from exc
        if resp.status_code >= 400:
            raise ProviderError(f"{self.name} returned HTTP {resp.status_code}: {resp.text[:300]}")
        return resp.json()


class OpenAIProvider(BaseProvider):
    name = "openai"

    def __init__(self):
        cfg = settings.RAG
        if not cfg["OPENAI_API_KEY"]:
            raise ProviderError("OPENAI_API_KEY is not set.")
        self.base = cfg["OPENAI_BASE_URL"].rstrip("/")
        self.headers = {"Authorization": f"Bearer {cfg['OPENAI_API_KEY']}"}
        self.chat_model = cfg["OPENAI_CHAT_MODEL"]
        self.embed_model = cfg["OPENAI_EMBED_MODEL"]
        self.dims = cfg["EMBEDDING_DIM"]

    def embed(self, texts):
        out: list[list[float]] = []
        for start in range(0, len(texts), 96):  # stay well under request size limits
            batch = texts[start : start + 96]
            payload = {"model": self.embed_model, "input": batch}
            if self.embed_model.startswith("text-embedding-3"):
                payload["dimensions"] = self.dims  # v3 models can shorten vectors
            data = self._post(f"{self.base}/embeddings", payload, self.headers)
            out.extend(item["embedding"] for item in sorted(data["data"], key=lambda d: d["index"]))
        return self._check_dims(out)

    def chat(self, messages):
        data = self._post(
            f"{self.base}/chat/completions",
            {"model": self.chat_model, "messages": messages, "temperature": 0.1},
            self.headers,
        )
        return data["choices"][0]["message"]["content"].strip()


class OllamaProvider(BaseProvider):
    name = "ollama"

    def __init__(self):
        cfg = settings.RAG
        self.base = cfg["OLLAMA_BASE_URL"].rstrip("/")
        self.chat_model = cfg["OLLAMA_CHAT_MODEL"]
        self.embed_model = cfg["OLLAMA_EMBED_MODEL"]

    def embed(self, texts):
        out: list[list[float]] = []
        for start in range(0, len(texts), 32):
            data = self._post(f"{self.base}/api/embed", {"model": self.embed_model, "input": texts[start : start + 32]})
            out.extend(data["embeddings"])
        return self._check_dims(out)

    def chat(self, messages):
        data = self._post(
            f"{self.base}/api/chat",
            {"model": self.chat_model, "messages": messages, "stream": False, "options": {"temperature": 0.1}},
        )
        return data["message"]["content"].strip()


_WORD = re.compile(r"[a-z0-9]+")
_STOP = set(
    "a an the and or of to in on for with is are was were be been it this that these those "
    "what which who whom how why when where do does did can could should would will i you we "
    "they he she my your our their as at by from about into than then so if not no".split()
)


def _stem(word: str) -> str:
    # Tiny stemmer so "monitors" matches "monitor"; enough for the demo.
    for suffix in ("ing", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def _tokens(text: str) -> list[str]:
    return [_stem(w) for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 1]


class DemoProvider(BaseProvider):
    """Deterministic, offline provider. Good for tests; not a real LLM."""

    name = "demo"
    # Hash embeddings score lower than real models, so be more lenient.
    default_max_distance = 0.97
    chat_model = "extractive-demo"
    embed_model = "hashing-demo"

    def __init__(self):
        self.dims = settings.RAG["EMBEDDING_DIM"]

    def embed(self, texts):
        vectors = []
        for text in texts:
            vec = [0.0] * self.dims
            for g in set(_tokens(text)):
                h = int(hashlib.md5(g.encode()).hexdigest(), 16)
                vec[h % self.dims] += 1.0 if (h >> 8) & 1 else -1.0
            norm = math.sqrt(sum(x * x for x in vec)) or 1.0
            vectors.append([x / norm for x in vec])
        return vectors

    def chat(self, messages):
        """Return the context sentences that best match the question, with citations."""
        system = messages[0]["content"]
        question = messages[-1]["content"]
        q = set(_tokens(question))
        blocks = re.findall(r"\[(\d+)\][^\n]*\n(.*?)(?=\n\[\d+\]|\Z)", system, flags=re.S)
        need = max(1, round(len(q) / 3))
        scored = []
        for num, body in blocks:
            for sentence in re.split(r"(?<=[.!?])\s+|\n+", body):
                if sentence.lstrip().startswith("#"):
                    continue
                overlap = len(q & set(_tokens(sentence)))
                if overlap >= need and len(sentence.strip()) > 20:
                    scored.append((overlap, sentence.strip(), num))
        if not scored:
            return "I couldn't find that in the uploaded documents."
        scored.sort(key=lambda s: -s[0])
        picked, seen = [], set()
        for _, sentence, num in scored:
            if sentence not in seen:
                picked.append(f"{sentence} [{num}]")
                seen.add(sentence)
            if len(picked) == 3:
                break
        return "Based on your documents: " + " ".join(picked)


_PROVIDERS = {"openai": OpenAIProvider, "ollama": OllamaProvider, "demo": DemoProvider}


@lru_cache(maxsize=1)
def get_provider() -> BaseProvider:
    name = settings.RAG["PROVIDER"]
    if name not in _PROVIDERS:
        raise ProviderError(f"Unknown LLM_PROVIDER '{name}'. Use one of: {', '.join(_PROVIDERS)}.")
    return _PROVIDERS[name]()
