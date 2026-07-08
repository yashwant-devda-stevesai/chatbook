from chatbookapp.models import Profile, Book, Subscription,ChatConversation
from django.utils import timezone
from dateutil.relativedelta import relativedelta
import json





def get_or_create_subscription(profile, book_name):
        """Fetch user's subscription for the given book or create a free subscription if possible."""
        # try:
        book = Book.objects.get(book_name=book_name)
        subscription = Subscription.objects.filter(profile=profile, book=book).first()
        if subscription:
            return subscription

        subscription = Subscription.objects.create(
            profile=profile,
            book=book,
            plan_type='BASIC',
            duration='MONTHLY',
            price=0,
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + relativedelta(months=1)
        )
        return subscription
        # except Book.DoesNotExist:
        #     return None



def clean_chat_history(chat_history):
    """Helper method to process and clean chat history."""
    if not chat_history:
        return []
    
    chat_history = json.loads(chat_history)
    chat_history = [{k: v for k, v in message.items() if k != 'image'} for message in chat_history]
    
    transformed_history = []
    for message in chat_history:
        if message["sender"] == "user":
            transformed_history.append({
                "role": "user",
                "content": message["text"]
            })
        elif message["sender"] == "assistant":
            transformed_history.append({
                "role": "assistant",
                "content": message["text"]
            })
    open('transformed_history.txt', 'w', encoding='utf-8').write(str(transformed_history))
    return transformed_history

def host_agent_chat_history(chat_history):
    """Helper method to process and clean chat history."""
    if not chat_history:
        return []
    chat_history = json.loads(chat_history)
    transformed_history = []
    for message in chat_history:
        if message["sender"] == "user":
            content = [{"type": "text", "text": message["text"]}]
            transformed_history.append({
                "role": "user",
                "content": content
            })
        elif message["sender"] == "assistant":
            transformed_history.append({
                "role": "assistant",
                "content": message["text"]
            })
    
    open('transformed_history.txt', 'w', encoding='utf-8').write(str(transformed_history))
    return transformed_history

# def save_chat_conversation(book_name,profile,user_input=None,ai_response=None):
#      ChatConversation.objects.create(
#             book=book_name,
#             profile=profile,
#             user_question=user_input,
#             ai_response=ai_response
#         )

# from .models import ChatConversation
from chatbookapp.models import Book ,ChatConversation
def save_chat_conversation(book_name, profile, user_input=None, ai_response=None):
    try:
        book_instance = Book.objects.get(book_name=book_name)
    except Book.DoesNotExist:
        book_instance = Book.objects.create(book_name=book_name)

    ChatConversation.objects.create(
        book=book_instance,
        profile=profile,
        user_question=user_input,
        ai_response=ai_response
    )
