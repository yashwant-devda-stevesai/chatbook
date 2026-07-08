from django.urls import path
from chatbook_conversation.views import ChatViewSet

urlpatterns = [
    path('conversation/', ChatViewSet.as_view({'post': 'conversation'}), name='conversation'),
    ]