from django.db import models
from django.contrib.auth.models import (
    AbstractBaseUser,
    PermissionsMixin,
    BaseUserManager
)
from django.utils import timezone


# ==========================
# USER MANAGER
# ==========================
class UserManager(BaseUserManager):
    def create_user(self, phone, password=None, **extra_fields):
        if not phone:
            raise ValueError("Phone number is required")

        user = self.model(phone=phone, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(phone, password, **extra_fields)


# ==========================
# USER MODEL
# ==========================
class User(AbstractBaseUser, PermissionsMixin):
    phone = models.CharField(max_length=15, unique=True)
    username = models.CharField(max_length=50)
    date_of_birth = models.DateField(null=True, blank=True)
    profile_image = models.ImageField(
        upload_to="profiles/",
        null=True,
        blank=True
    )

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = ["username"]

    def __str__(self):
        return self.phone


# ==========================
# CHAT (CONVERSATION)
# ==========================
class Chat(models.Model):
    is_group = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    user1_public_key = models.TextField(null=True, blank=True)
    user2_public_key = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"Chat {self.id}"


# ==========================
# CHAT PARTICIPANTS
# ==========================
class ChatParticipant(models.Model):
    chat = models.ForeignKey(
        Chat,
        on_delete=models.CASCADE,
        related_name="participants"
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="chats"
    )

    class Meta:
        unique_together = ("chat", "user")

    def __str__(self):
        return f"{self.user.phone} in Chat {self.chat.id}"


# ==========================
# MESSAGES
# ==========================
class Message(models.Model):
    MESSAGE_TYPES = (
        ("text", "Text"),
        ("image", "Image"),
        ("audio", "Audio"),
        ("document", "Document"),
        ("stego", "Steganography"),
        ("secret", "Secret Message"),
    )

    chat = models.ForeignKey(
        Chat,
        on_delete=models.CASCADE,
        related_name="messages"
    )
    sender = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="sent_messages"
    )

    message_type = models.CharField(
        max_length=20,
        choices=MESSAGE_TYPES,
        default="text"
    )
    text = models.TextField(blank=True, null=True)
    file = models.FileField(
        upload_to="chat_files/",
        blank=True,
        null=True
    )

    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.sender.phone} → Chat {self.chat.id}"
    
class ChatSecretKey(models.Model):
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    encrypted_key = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('chat', 'user')

