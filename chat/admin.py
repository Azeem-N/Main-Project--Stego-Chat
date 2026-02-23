from django.contrib import admin
from .models import User, Chat, ChatParticipant, Message


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("phone", "username", "is_active", "is_staff")
    search_fields = ("phone", "username")


@admin.register(Chat)
class ChatAdmin(admin.ModelAdmin):
    list_display = ("id", "is_group", "created_at")


@admin.register(ChatParticipant)
class ChatParticipantAdmin(admin.ModelAdmin):
    list_display = ("chat", "user")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("chat", "sender", "message_type", "created_at")
    list_filter = ("message_type", "created_at")
