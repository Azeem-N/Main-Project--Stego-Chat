from django.urls import path
from .views import (
    hello_api,
    PhoneTokenObtainPairView,
    register_api,
    profile_api,
    update_profile_api,

    user_list_api,
    chat_list_api,
    create_chat_api,
    message_history_api,
    send_message_api,
    mark_chat_read_api,
    mark_messages_read_api,
    delete_message_api,
    message_info_api,
    submit_public_key,
    get_peer_public_key,
)

urlpatterns = [
    # Health
    path("hello/", hello_api),

    # Auth
    path("login/", PhoneTokenObtainPairView.as_view()),
    path("register/", register_api),

    # Profile
    path("profile/", profile_api),
    path("profile/update/", update_profile_api),

    # Chat core
    path("users/", user_list_api),                 # real users
    path("chats/", chat_list_api),                 # chat list
    path("chats/create/", create_chat_api),        # create/get chat
    path("messages/<int:chat_id>/", message_history_api),
    path("messages/send/", send_message_api),
    path("chats/mark-read/", mark_chat_read_api),
    path("messages/read/<int:chat_id>/", mark_messages_read_api),
    path("messages/delete/<int:message_id>/", delete_message_api),
    path("messages/info/<int:message_id>/", message_info_api),
    # =====================
# DIFFIE–HELLMAN KEY EXCHANGE
# =====================
    path(
        "chats/<int:chat_id>/public-key/",
        submit_public_key,
        name="submit-public-key",
        ),

    path(
        "chats/<int:chat_id>/peer-public-key/",
        get_peer_public_key,
        name="get-peer-public-key",
        ),

    
]
