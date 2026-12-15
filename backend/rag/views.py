from django.conf import settings
from django.db import connection
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Conversation, Document
from .serializers import ChatRequestSerializer, DocumentSerializer, MessageSerializer, UploadSerializer
from .services.answer import answer_question
from .services.ingest import ingest_document
from .services.providers import ProviderError, get_provider


@api_view(["GET"])
def health(request):
    try:
        provider = get_provider()
        provider_info = {"name": provider.name, "chat_model": provider.chat_model, "embed_model": provider.embed_model}
    except ProviderError as exc:
        provider_info = {"name": settings.RAG["PROVIDER"], "error": str(exc)}
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
    return Response({"status": "ok", "provider": provider_info, "documents": Document.objects.filter(status="ready").count()})


@api_view(["GET", "POST"])
def documents(request):
    if request.method == "GET":
        return Response(DocumentSerializer(Document.objects.all(), many=True).data)

    upload = UploadSerializer(data=request.data)
    upload.is_valid(raise_exception=True)
    f = upload.validated_data["file"]
    doc = Document.objects.create(title=f.name[:255], file=f, content_type=f.content_type or "", size_bytes=f.size)
    ingest_document(doc)
    code = status.HTTP_201_CREATED if doc.status == Document.Status.READY else status.HTTP_422_UNPROCESSABLE_ENTITY
    return Response(DocumentSerializer(doc).data, status=code)


@api_view(["DELETE"])
def document_detail(request, pk: int):
    doc = get_object_or_404(Document, pk=pk)
    doc.file.delete(save=False)
    doc.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["POST"])
def chat(request):
    req = ChatRequestSerializer(data=request.data)
    req.is_valid(raise_exception=True)
    data = req.validated_data

    conversation_id = data.get("conversation_id")
    if conversation_id:
        conversation = get_object_or_404(Conversation, pk=conversation_id)
    else:
        conversation = Conversation.objects.create()

    try:
        message = answer_question(data["question"], conversation, data.get("document_ids") or None)
    except ProviderError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    return Response({"conversation_id": str(conversation.id), "message": MessageSerializer(message).data})


@api_view(["GET"])
def conversation_messages(request, pk):
    conversation = get_object_or_404(Conversation, pk=pk)
    return Response(MessageSerializer(conversation.messages.all(), many=True).data)
