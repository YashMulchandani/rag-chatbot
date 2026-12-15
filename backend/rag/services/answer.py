"""Retrieval + grounded answer generation with numbered citations."""
from __future__ import annotations

import re
from dataclasses import dataclass

from django.conf import settings
from pgvector.django import CosineDistance

from rag.models import Chunk, Conversation, Message

from .providers import get_provider

SYSTEM_PROMPT = """You are a helpful assistant that answers questions using ONLY the numbered context passages below.

Rules:
- Cite every fact with the passage number in square brackets, e.g. [2]. Use several citations if needed, e.g. [1][3].
- If the answer is not in the context, say you couldn't find it in the uploaded documents. Do not guess.
- Be concise and use plain language. Use short bullet points for lists.

Context:
{context}"""

NO_DOCS_ANSWER = "Upload a document first, then ask me about it."
NOT_FOUND_ANSWER = "I couldn't find anything relevant to that in the uploaded documents."


@dataclass
class Retrieved:
    chunk: Chunk
    distance: float


def retrieve(question: str, top_k: int | None = None, document_ids: list[int] | None = None) -> list[Retrieved]:
    cfg = settings.RAG
    provider = get_provider()
    max_distance = cfg["MAX_DISTANCE"] if cfg["MAX_DISTANCE"] is not None else provider.default_max_distance
    query_vec = provider.embed([question])[0]
    qs = Chunk.objects.select_related("document").filter(document__status="ready")
    if document_ids:
        qs = qs.filter(document_id__in=document_ids)
    qs = qs.annotate(distance=CosineDistance("embedding", query_vec)).order_by("distance")[: top_k or cfg["TOP_K"]]
    return [Retrieved(c, float(c.distance)) for c in qs if c.distance <= max_distance]


def build_context(results: list[Retrieved]) -> str:
    blocks = []
    for n, r in enumerate(results, start=1):
        where = f"{r.chunk.document.title}" + (f", page {r.chunk.page}" if r.chunk.page else "")
        blocks.append(f"[{n}] ({where})\n{r.chunk.text}")
    return "\n\n".join(blocks)


def cited_numbers(answer: str, max_n: int) -> list[int]:
    nums = []
    for match in re.findall(r"\[(\d+)\]", answer):
        n = int(match)
        if 1 <= n <= max_n and n not in nums:
            nums.append(n)
    return nums


def answer_question(question: str, conversation: Conversation, document_ids: list[int] | None = None) -> Message:
    from rag.models import Document

    Message.objects.create(conversation=conversation, role=Message.Role.USER, content=question)

    if not Document.objects.filter(status="ready").exists():
        return Message.objects.create(conversation=conversation, role=Message.Role.ASSISTANT, content=NO_DOCS_ANSWER)

    results = retrieve(question, document_ids=document_ids)
    if not results:
        return Message.objects.create(conversation=conversation, role=Message.Role.ASSISTANT, content=NOT_FOUND_ANSWER)

    messages = [{"role": "system", "content": SYSTEM_PROMPT.format(context=build_context(results))}]
    # Short chat history so follow-up questions ("what about the second one?") work.
    turns = settings.RAG["HISTORY_TURNS"] * 2
    history = list(conversation.messages.order_by("-created_at", "-id")[1 : turns + 1])
    for msg in reversed(history):
        messages.append({"role": msg.role, "content": msg.content})
    messages.append({"role": "user", "content": question})

    answer = get_provider().chat(messages)

    cited = cited_numbers(answer, len(results))
    sources = []
    for n, r in enumerate(results, start=1):
        sources.append(
            {
                "n": n,
                "document_id": r.chunk.document_id,
                "document": r.chunk.document.title,
                "page": r.chunk.page,
                "chunk": r.chunk.index,
                "score": round(1 - r.distance, 3),
                "snippet": r.chunk.text[:400],
                "cited": n in cited,
            }
        )
    return Message.objects.create(
        conversation=conversation, role=Message.Role.ASSISTANT, content=answer, sources=sources
    )
