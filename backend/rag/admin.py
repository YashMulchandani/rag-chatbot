from django.contrib import admin

from .models import Chunk, Conversation, Document, Message


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["title", "status", "num_pages", "num_chunks", "created_at"]
    list_filter = ["status"]
    search_fields = ["title"]


@admin.register(Chunk)
class ChunkAdmin(admin.ModelAdmin):
    list_display = ["document", "index", "page"]
    exclude = ["embedding"]


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    fields = ["role", "content", "created_at"]
    readonly_fields = fields


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ["id", "created_at"]
    inlines = [MessageInline]
