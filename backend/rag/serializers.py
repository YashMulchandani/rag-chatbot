from pathlib import Path

from django.conf import settings
from rest_framework import serializers

from .models import Document, Message
from .services.extract import SUPPORTED_EXTENSIONS


class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = ["id", "title", "content_type", "size_bytes", "status", "error", "num_pages", "num_chunks", "created_at"]
        read_only_fields = fields


class UploadSerializer(serializers.Serializer):
    file = serializers.FileField()

    def validate_file(self, f):
        ext = Path(f.name).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise serializers.ValidationError("Upload a PDF, TXT or Markdown file.")
        limit = settings.RAG["MAX_UPLOAD_MB"] * 1024 * 1024
        if f.size > limit:
            raise serializers.ValidationError(f"File is larger than {settings.RAG['MAX_UPLOAD_MB']} MB.")
        return f


class ChatRequestSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=2000, trim_whitespace=True)
    conversation_id = serializers.UUIDField(required=False, allow_null=True)
    document_ids = serializers.ListField(child=serializers.IntegerField(), required=False, allow_empty=True)


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["id", "role", "content", "sources", "created_at"]
