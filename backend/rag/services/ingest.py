"""Ingestion pipeline: file -> pages -> chunks -> embeddings -> rows in Postgres."""
import logging

from django.conf import settings
from django.db import transaction

from rag.models import Chunk, Document

from .chunking import chunk_text
from .extract import ExtractionError, extract_pages
from .providers import ProviderError, get_provider

log = logging.getLogger(__name__)


def ingest_document(document: Document) -> Document:
    cfg = settings.RAG
    try:
        pages = extract_pages(document.file.path)
        pieces: list[tuple[int | None, str]] = []
        for page in pages:
            for text in chunk_text(page.text, cfg["CHUNK_SIZE"], cfg["CHUNK_OVERLAP"]):
                pieces.append((page.number, text))

        embeddings = get_provider().embed([text for _, text in pieces])

        with transaction.atomic():
            document.chunks.all().delete()
            Chunk.objects.bulk_create(
                Chunk(document=document, index=i, page=page, text=text, embedding=emb)
                for i, ((page, text), emb) in enumerate(zip(pieces, embeddings))
            )
            document.num_pages = len([p for p in pages if p.number]) or 1
            document.num_chunks = len(pieces)
            document.status = Document.Status.READY
            document.error = ""
            document.save()
        log.info("Ingested %s: %d chunks", document.title, len(pieces))
    except (ExtractionError, ProviderError) as exc:
        document.status = Document.Status.FAILED
        document.error = str(exc)
        document.save(update_fields=["status", "error"])
        log.warning("Ingestion failed for %s: %s", document.title, exc)
    return document
