from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import User, Chat, ChatParticipant, Message
from django.contrib.auth import authenticate

# ==========================
# JWT LOGIN (PHONE BASED)
# ==========================
class PhoneTokenObtainPairSerializer(TokenObtainPairSerializer):
    username_field = 'phone'

    def validate(self, attrs):
        phone = attrs.get("phone")
        password = attrs.get("password")

        user = authenticate(
            request=self.context.get("request"),
            phone=phone,
            password=password
        )

        if not user:
            raise serializers.ValidationError(
                "Invalid phone number or password"
            )

        data = super().validate(attrs)
        data["user_id"] = user.id
        data["username"] = user.username
        return data


# ==========================
# USER LIST SERIALIZER
# (for start new chat)
# ==========================
class UserListSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "phone", "username", "profile_image"]


# ==========================
# MESSAGE SERIALIZER
# ==========================
class MessageSerializer(serializers.ModelSerializer):
    # ✅ sender as integer ID (for isMe logic)
    sender = serializers.IntegerField(
        source="sender.id",
        read_only=True
    )

    sender_phone = serializers.CharField(
        source="sender.phone",
        read_only=True
    )

    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            "id",
            "chat",
            "sender",          # integer
            "sender_phone",
            "message_type",
            "text",            # ✅ REQUIRED
            "file_url",        # ✅ REQUIRED
            "is_read",
            "created_at",
        ]

    def get_file_url(self, obj):
        if obj.file:
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.file.url)
            return obj.file.url
        return None




# ==========================
# CHAT LIST SERIALIZER
# (WhatsApp-style list)
# ==========================
class ChatListSerializer(serializers.Serializer):
    chat_id = serializers.IntegerField()
    user = serializers.DictField()
    last_message = serializers.CharField(allow_blank=True)
    timestamp = serializers.DateTimeField()
