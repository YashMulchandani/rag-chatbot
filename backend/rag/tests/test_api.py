import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from pypdf import PdfWriter
from rest_framework.test import APIClient

from rag.models import Chunk, Document, Message
from rag.services.answer import cited_numbers

pytestmark = pytest.mark.django_db

HANDBOOK = b"""Acme Remote Work Handbook

Working hours
Core hours are 11am to 4pm in your local time zone. Outside core hours you can plan your own schedule.

Equipment
Every employee gets a laptop budget of 1500 USD every three years. Monitors and chairs are reimbursed up to 400 USD.

Leave policy
Employees get 24 days of paid leave per year. Unused leave can be carried over, up to 5 days, into the next year.
"""


@pytest.fixture
def client():
    return APIClient()


def upload(client, name="handbook.txt", content=HANDBOOK, ctype="text/plain"):
    return client.post("/api/documents/", {"file": SimpleUploadedFile(name, content, content_type=ctype)}, format="multipart")


def test_health(client):
    res = client.get("/api/health/")
    assert res.status_code == 200
    assert res.json()["provider"]["name"] == "demo"


def test_upload_creates_ready_document_with_chunks(client):
    res = upload(client)
    assert res.status_code == 201, res.json()
    body = res.json()
    assert body["status"] == "ready"
    assert body["num_chunks"] >= 1
    assert Chunk.objects.filter(document_id=body["id"]).count() == body["num_chunks"]


def test_rejects_unsupported_file_type(client):
    res = upload(client, name="photo.png", content=b"\x89PNG", ctype="image/png")
    assert res.status_code == 400
    assert Document.objects.count() == 0


def test_empty_pdf_is_marked_failed(client):
    buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(buf)
    res = upload(client, name="scan.pdf", content=buf.getvalue(), ctype="application/pdf")
    assert res.status_code == 422
    assert res.json()["status"] == "failed"
    assert "No text found" in res.json()["error"]


def test_chat_answers_from_document_with_citations(client):
    upload(client)
    res = client.post("/api/chat/", {"question": "How many days of paid leave do employees get?"}, format="json")
    assert res.status_code == 200, res.json()
    msg = res.json()["message"]
    assert "24 days" in msg["content"]
    assert msg["sources"], "expected sources"
    cited = [s for s in msg["sources"] if s["cited"]]
    assert cited and cited[0]["document"] == "handbook.txt"


def test_follow_up_reuses_conversation(client):
    upload(client)
    first = client.post("/api/chat/", {"question": "What is the laptop budget?"}, format="json").json()
    conv = first["conversation_id"]
    second = client.post("/api/chat/", {"question": "What are the core hours?", "conversation_id": conv}, format="json")
    assert second.json()["conversation_id"] == conv
    history = client.get(f"/api/conversations/{conv}/messages/").json()
    assert [m["role"] for m in history] == ["user", "assistant", "user", "assistant"]


def test_chat_without_documents_asks_for_upload(client):
    res = client.post("/api/chat/", {"question": "Anything?"}, format="json")
    assert res.status_code == 200
    assert "Upload a document" in res.json()["message"]["content"]


def test_chat_validates_question(client):
    assert client.post("/api/chat/", {"question": ""}, format="json").status_code == 400


def test_delete_document_removes_chunks(client):
    doc_id = upload(client).json()["id"]
    assert client.delete(f"/api/documents/{doc_id}/").status_code == 204
    assert not Document.objects.exists()
    assert not Chunk.objects.exists()


def test_cited_numbers_ignores_out_of_range_and_duplicates():
    assert cited_numbers("A [1] B [3][1] C [9]", max_n=3) == [1, 3]


def test_messages_are_stored(client):
    upload(client)
    client.post("/api/chat/", {"question": "What is reimbursed for monitors?"}, format="json")
    assert Message.objects.filter(role="assistant").count() == 1


def test_off_topic_question_is_not_answered(client):
    upload(client)
    res = client.post("/api/chat/", {"question": "Who won the football world cup?"}, format="json")
    assert "couldn't find" in res.json()["message"]["content"]


def test_markdown_sample_document(client, settings):
    from pathlib import Path

    sample = Path(settings.BASE_DIR).parent / "samples" / "remote-work-handbook.md"
    upload(client, name="remote-work-handbook.md", content=sample.read_bytes(), ctype="text/markdown")
    res = client.post("/api/chat/", {"question": "Can unused leave be carried over?"}, format="json")
    assert "5 days" in res.json()["message"]["content"]
