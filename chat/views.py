from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework import status
from django.db.models import Count, Q, Max
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.views import TokenObtainPairView
from django.utils import timezone
from django.shortcuts import get_object_or_404



from .models import Chat, ChatParticipant, Message, ChatSecretKey
from .serializers import (
    PhoneTokenObtainPairSerializer,
    UserListSerializer,
    MessageSerializer,
)

from .crypto_utils import encrypt_message, decrypt_message
from .stego_utils import embed_message, extract_message

import os
import uuid

User = get_user_model()

MEDIA_DIR = "media"
os.makedirs(MEDIA_DIR, exist_ok=True)

# ==========================
# JWT LOGIN
# ==========================
class PhoneTokenObtainPairView(TokenObtainPairView):
    serializer_class = PhoneTokenObtainPairSerializer


# ==========================
# HEALTH CHECK
# ==========================
@api_view(["GET"])
def hello_api(request):
    return Response({"message": "API working"})


# ==========================
# USER LIST (START NEW CHAT)
# ==========================
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def user_list_api(request):
    users = User.objects.exclude(id=request.user.id)
    serializer = UserListSerializer(users, many=True)
    return Response(serializer.data)


# ==========================
# CHAT LIST 
# ==========================
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def chat_list_api(request):
    chats = (
        Chat.objects
        .filter(participants__user=request.user)
        .annotate(
            last_message_time=Max("messages__created_at"),
            unread_count=Count(
                "messages",
                filter=Q(messages__is_read=False)
                & ~Q(messages__sender=request.user)
            )
        )
        .order_by("-last_message_time", "-created_at")
    )

    data = []

    for chat in chats:
        other_user = chat.participants.exclude(
            user=request.user
        ).first().user

        last_message = chat.messages.order_by("-created_at").first()

        # ✅ PREVIEW LOGIC (IMPORTANT)
        preview = ""
        if last_message:
            if last_message.message_type == "text":
                preview = last_message.text
            elif last_message.message_type == "image":
                preview = "📷 Photo"
            elif last_message.message_type == "document":
                preview = "📎 Document"
            elif last_message.message_type == "audio":
                preview = "🎵 Audio"
            elif last_message.message_type == "stego":
                preview = "🔐 Secret message"

        data.append({
            "chat_id": chat.id,

            "user": {
                "id": other_user.id,
                "username": other_user.username,
                "profile_image": (
                    request.build_absolute_uri(other_user.profile_image.url)
                    if other_user.profile_image else None
                ),
            },

            "last_message": preview,

            "timestamp": (
                last_message.created_at
                if last_message else chat.created_at
            ),

            "unread_count": chat.unread_count,

            "last_message_sender": (
                last_message.sender.id
                if last_message else None
            ),
            "last_message_is_read": (
                last_message.is_read
                if last_message else False
            ),
        })

    return Response(data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_chat_read_api(request):
    chat_id = request.data.get("chat_id")

    if not chat_id:
        return Response(
            {"error": "chat_id required"},
            status=400
        )

    chat = Chat.objects.get(id=chat_id)

    # Security check
    if not chat.participants.filter(user=request.user).exists():
        return Response(
            {"error": "Unauthorized"},
            status=403
        )

    # Mark messages as read (only messages sent by other user)
    Message.objects.filter(
        chat=chat,
        is_read=False
    ).exclude(sender=request.user).update(is_read=True)

    return Response({"status": "marked as read"})


# ==========================
# CREATE / GET CHAT
# ==========================
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_chat_api(request):
    other_user_id = request.data.get("user_id")

    if not other_user_id:
        return Response(
            {"error": "user_id required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        other_user = User.objects.get(id=other_user_id)
    except User.DoesNotExist:
        return Response(
            {"error": "User not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    chat = Chat.objects.filter(
        participants__user=request.user
    ).filter(
        participants__user=other_user
    ).first()

    if not chat:
        chat = Chat.objects.create()
        ChatParticipant.objects.bulk_create([
            ChatParticipant(chat=chat, user=request.user),
            ChatParticipant(chat=chat, user=other_user),
        ])

    return Response({"chat_id": chat.id})


# ==========================
# MESSAGE HISTORY
# ==========================
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def message_history_api(request, chat_id):
    chat = Chat.objects.get(id=chat_id)

    if not chat.participants.filter(user=request.user).exists():
        return Response({"error": "Unauthorized"}, status=403)

    # ✅ FILTER OUT DELETED MESSAGES
    messages = chat.messages.filter(
        is_deleted=False
    ).order_by("created_at")

    serializer = MessageSerializer(
        messages,
        many=True,
        context={"request": request}
    )

    return Response(serializer.data)




# ==========================
# SEND MESSAGE (REST)
# ==========================
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def send_message_api(request):
    chat_id = request.data.get("chat_id")
    message_type = request.data.get("message_type", "text")
    text = request.data.get("text")
    file = request.FILES.get("file")

    ALLOWED_MESSAGE_TYPES = [
        "text",
        "secret",
        "image",
        "audio",
        "document",
        "stego",
    ]

    if not chat_id:
        return Response(
            {"error": "chat_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if message_type not in ALLOWED_MESSAGE_TYPES:
        return Response(
            {"error": "Invalid message_type"},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        chat = Chat.objects.get(id=chat_id)
    except Chat.DoesNotExist:
        return Response(
            {"error": "Chat not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    if not chat.participants.filter(user=request.user).exists():
        return Response(
            {"error": "Unauthorized"},
            status=status.HTTP_403_FORBIDDEN
        )

    # Text-based messages
    if message_type in ["text", "secret"] and not text:
        return Response(
            {"error": "Text is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Media-based messages
    if message_type in ["image", "audio", "document", "stego"] and not file:
        return Response(
            {"error": "File is required for media messages"},
            status=status.HTTP_400_BAD_REQUEST
        )

    message = Message.objects.create(
        chat=chat,
        sender=request.user,
        message_type=message_type,
        text=text if message_type in ["text", "secret"] else None,
        file=file if message_type in ["image", "audio", "document", "stego"] else None,
    )

    serializer = MessageSerializer(message)
    return Response(serializer.data, status=status.HTTP_201_CREATED)



# ==========================
# REGISTRATION
# ==========================
@api_view(["POST"])
@permission_classes([AllowAny])
def register_api(request):
    try:
        phone = request.data.get("phone")
        username = request.data.get("username")
        password = request.data.get("password")
        dob = request.data.get("date_of_birth")

        if not phone or not password or not username:
            return Response(
                {"error": "Phone, username and password required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if User.objects.filter(phone=phone).exists():
            return Response(
                {"error": "User already exists"},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = User.objects.create_user(
            phone=phone,
            password=password,
            username=username,
            date_of_birth=dob
        )

        return Response(
            {
                "status": "Registration successful",
                "user_id": user.id
            },
            status=status.HTTP_201_CREATED
        )

    except Exception as e:
        return Response(
            {"error": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# ==========================
# PROFILE
# ==========================
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def profile_api(request):
    user = request.user
    return Response({
        "phone": user.phone,
        "username": user.username,
        "date_of_birth": user.date_of_birth,
        "profile_image": (
            request.build_absolute_uri(user.profile_image.url)
            if user.profile_image else None
        ),
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def update_profile_api(request):
    user = request.user

    if "username" in request.data:
        user.username = request.data["username"]

    if "profile_image" in request.FILES:
        user.profile_image = request.FILES["profile_image"]

    user.save()
    return Response({"status": "Profile updated"})

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_messages_read_api(request, chat_id):
    chat = Chat.objects.get(id=chat_id)

    if not chat.participants.filter(user=request.user).exists():
        return Response({"error": "Unauthorized"}, status=403)

    Message.objects.filter(
        chat=chat,
        is_read=False
    ).exclude(sender=request.user).update(is_read=True)

    return Response({"status": "messages marked as read"})


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_message_api(request, message_id):
    try:
        message = Message.objects.get(
            id=message_id,
            sender=request.user
        )
    except Message.DoesNotExist:
        return Response(
            {"error": "Message not found or unauthorized"},
            status=status.HTTP_404_NOT_FOUND
        )

    # ✅ SOFT DELETE
    message.is_deleted = True
    message.deleted_at = timezone.now()
    message.save()

    return Response(status=status.HTTP_204_NO_CONTENT)



@api_view(["GET"])
@permission_classes([IsAuthenticated])
def message_info_api(request, message_id):
    message = Message.objects.get(id=message_id)

    if not message.chat.participants.filter(user=request.user).exists():
        return Response({"error": "Unauthorized"}, status=403)

    return Response({
        "id": message.id,
        "sender": message.sender.username,
        "created_at": message.created_at,
        "is_read": message.is_read,
    })

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_public_key(request, chat_id):
    chat = get_object_or_404(Chat, id=chat_id)
    public_key = request.data.get("public_key")

    if not public_key:
        return Response({"error": "Missing public key"}, status=400)

    participants = list(chat.participants.all())
    if participants[0].user == request.user:
        chat.user1_public_key = public_key
    else:
        chat.user2_public_key = public_key

    chat.save()
    return Response({"status": "ok"})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_peer_public_key(request, chat_id):
    chat = get_object_or_404(Chat, id=chat_id)
    participants = list(chat.participants.all())

    if participants[0].user == request.user:
        peer_key = chat.user2_public_key
    else:
        peer_key = chat.user1_public_key

    return Response({"peer_public_key": peer_key})



