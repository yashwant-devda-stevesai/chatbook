# urls.py
urlpatterns = [
    path('conversation/', ChatViewSet.as_view({'post': 'conversation'}), name='conversation'),
]

# views.py
from rest_framework.viewsets import ViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.response import Response
from rest_framework import status
from django.http import HttpResponse, StreamingHttpResponse
from sqlalchemy.exc import OperationalError
from psycopg2 import OperationalError as PsycopgError
import time
from functools import wraps

from chatbook_conversation.Agents.agents import IntentClassifierAgent
from chatbook_conversation.Pgvectordb.pgvector import PGVectorStore
from chatbookapp.models import Profile, Book
from chatbook_conversation.utils import get_or_create_subscription, clean_chat_history, host_agent_chat_history
from logger import get_app_logger
from chatbook_conversation.streaming import openai_event_stream, openai_event_stream_app
import json
from openai import APIConnectionError

LOG = get_app_logger("conversation")

classifier_agent = IntentClassifierAgent()
vector_store = PGVectorStore()


def retry_db_operation(max_retries=3, delay=1):
    """Decorator to retry database operations"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except (OperationalError, PsycopgError) as e:
                    if attempt == max_retries - 1:
                        LOG.error(f"Database operation failed after {max_retries} attempts: {str(e)}")
                        raise e
                    LOG.warning(f"Database operation failed, retrying in {delay}s... (attempt {attempt + 1}/{max_retries})")
                    time.sleep(delay)
            return None
        return wrapper
    return decorator


@retry_db_operation(max_retries=3, delay=1)
def get_vector_context(vector_store, user_input, book_name, page=None):
    """Wrapper function for vector similarity search with retry logic"""
    return vector_store.similarity_search(query=user_input, book_name=book_name, page=page)


class ChatViewSet(ViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def conversation(self, request):
        """
        /conversation endpoint to begin or resume a conversation.
        """
        try:
            # Extract input data
            user_input = request.data.get('message', '')
            chat_history = request.data.get('chat_history')
            image_path = request.data.get('image_path', None)
            language = request.data.get('language')
            page_no = request.data.get('page_no', None)
            book_name = request.data.get('book_name')
            device = request.data.get('device', None)

            # Validate required inputs
            if not user_input.strip():
                return Response({
                    'error': 'Message cannot be empty'
                }, status=status.HTTP_400_BAD_REQUEST)

            if not book_name:
                return Response({
                    'error': 'Book name is required'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Save chat history to file
            if chat_history:
                try:
                    with open('chat_history.txt', 'w', encoding='utf-8') as f:
                        f.write("[CHAT_HISTORY_REDACTED length=%s]" % len(chat_history or ""))
                except IOError as e:
                    LOG.warning(f"Failed to write chat history to file: {str(e)}")

            chat_history_without_img = clean_chat_history(chat_history)

            # Get book object
            try:
                book = Book.objects.get(book_name=book_name)
                LOG.debug(f"Resolved book_name: {book_name}, Book object: {book.book_name}")
            except Book.DoesNotExist:
                return Response({
                    'status': 'error',
                    'error': f"Sorry, we couldn't find the book '{book_name}'."
                }, status=status.HTTP_404_NOT_FOUND)

            # Get user profile
            try:
                profile = Profile.objects.get(id=request.user.id)
                LOG.debug(f"User Profile in conversation: {profile.id}")
            except Profile.DoesNotExist:
                return Response({
                    'error': 'User profile not found'
                }, status=status.HTTP_404_NOT_FOUND)

            # Get subscription
            subscription = get_or_create_subscription(profile, book_name)
            LOG.debug(f"User Subscription in conversation: {subscription.id}")

            # Validate subscription
            if subscription.is_expired():
                return Response({
                    'error': f'Your subscription has expired on date {subscription.end_date}.'
                }, status=status.HTTP_409_CONFLICT)

            if not subscription.can_ask_question():
                return Response({
                    'error': 'You have reached your question limit for this subscription.'
                }, status=status.HTTP_403_FORBIDDEN)

            # Get intent classification
            try:
                completion = classifier_agent.run_agent(user_input=user_input, history=chat_history_without_img)
                created_chat_history = host_agent_chat_history(chat_history)
            except APIConnectionError as e:
                LOG.error(f"OpenAI API connection error: {str(e)}")
                return Response({
                    'error': 'There was an issue connecting to the AI service. Please try again later.'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)

            # Parse intent classification result
            try:
                completion_content = completion.choices[0].message.content
                intent_data = json.loads(completion_content)
                
                LOG.debug(f"Raw intent response: {completion_content}")
                
                user_intent = intent_data.get("intent", "default")
                is_old_context_required = intent_data.get("is_old_context_required", False)
                current_page_no = intent_data.get("current_page_no", -1)
            
            except (json.JSONDecodeError, KeyError) as e:
                LOG.warning(f"Failed to parse intent data: {str(e)}")
                user_intent = "default"
                is_old_context_required = False
                current_page_no = -1

            if image_path is not None:
                is_old_context_required = False

            LOG.debug(f"User intent: {user_intent}, is_old_context_required: {is_old_context_required}, current_page_no: {current_page_no}")

            # Get context based on intent
            context = self._get_context_for_intent(
                user_intent, user_input, book_name, page_no, 
                current_page_no, is_old_context_required
            )

            # Increment question count
            subscription.increment_question_count()
            
            # LOG.debug(f"Context being sent: {context}")
            # LOG.debug(f"Chat history being sent: {created_chat_history}")
            # LOG.debug(f"User Input: {user_input} page_no:{page_no} book_name: {book.book_name}")
            
            # Save chat history
            try:
                with open('latest_chat_history.json', 'w') as f:
                    json.dump(created_chat_history, f)
            except IOError as e:
                LOG.warning(f"Failed to write chat history JSON: {str(e)}")

            # Return streaming response
            if device == "MOBILE_APP":
                response = StreamingHttpResponse(
                    openai_event_stream_app(
                        profile=profile,  
                        user_input=user_input, 
                        context=context, 
                        history=created_chat_history,
                        book_name=book_name,
                        image_path=image_path,
                        language=language
                    ),
                    content_type='text/event-stream'
                )
                response['X-Accel-Buffering'] = 'no'
                print("==== Response Streaming ====")
                print("Response Headers Metadata:", dict(response.items()))
                return response
            else:
                response = StreamingHttpResponse(
                    openai_event_stream(
                        profile=profile,  
                        user_input=user_input, 
                        context=context, 
                        history=created_chat_history,
                        book_name=book_name,
                        image_path=image_path,
                        language=language
                    ),
                    content_type='text/event-stream'
                )
                response['X-Accel-Buffering'] = 'no'
                return response

        except (OperationalError, PsycopgError) as db_error:
            LOG.error(f"Database connection error: {str(db_error)}")
            return Response({
                'error': 'Database service temporarily unavailable. Please try again in a moment.'
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        except Exception as e:
            LOG.error(f"Unexpected error in conversation: {str(e)}")
            return Response({
                'error': 'An unexpected error occurred. Please try again.'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def _get_context_for_intent(self, user_intent, user_input, book_name, page_no, current_page_no, is_old_context_required):
        """Extract context retrieval logic with proper error handling"""
        context = ''
        
        try:
            if user_intent == "question_from_book" and not is_old_context_required and current_page_no == -1 and page_no is None:
                page = None
                document_context = get_vector_context(vector_store, user_input, book_name, page)
                context = self._build_context_from_documents(document_context)
                self._save_context_to_file(context)
                
            elif user_intent == "question_from_book" and not is_old_context_required and page_no is None:
                document_context = get_vector_context(vector_store, user_input, book_name, current_page_no)
                context = self._build_context_from_documents(document_context)
                self._save_context_to_file(context)

            elif page_no:
                document_context = get_vector_context(vector_store, user_input, book_name, page_no)
                context = self._build_context_from_documents(document_context)
                self._save_context_to_file(context)

            elif user_intent == "question_from_book" and is_old_context_required and not current_page_no:
                context = self._read_latest_context()
                
            elif user_intent == "general":
                context = f"The current discussion is focused on the book titled '{book_name}'. Please frame your responses and questions in the context of this specific book."
                
            else:
                context = self._read_latest_context()

        except (OperationalError, PsycopgError) as db_error:
            LOG.error(f"Database error while getting context: {str(db_error)}")
            context = "I'm having trouble accessing the book content due to a database issue. Please try again in a moment."
            
        except Exception as e:
            LOG.error(f"Error getting context for intent: {str(e)}")
            context = "I'm having trouble accessing the book content. Please try again."

        return context

    def _build_context_from_documents(self, document_context):
        """Build context string from document results"""
        context = ''
        if document_context:
            for doc in document_context:
                metadata = doc.metadata
                page_contents = doc.page_content
                context += f"This is current Page number: {metadata.get('page')}, This is current book: {metadata.get('filename')}, Label: {metadata.get('label')}, Context: {page_contents},\n\n **Below is the answer key for page number ({metadata.get('page')}). SteveAI Lab Book Agent must refer to this answer key for any questions related to page number ({metadata.get('page')}) \n\n {metadata.get('answer_context')}**"
        return context

    def _save_context_to_file(self, context):
        """Save context to file with error handling"""
        try:
            with open('latest_context.txt', 'w', encoding='utf-8') as f:
                f.write(context)
        except IOError as e:
            LOG.warning(f"Failed to write context to file: {str(e)}")

    def _read_latest_context(self):
        """Read context from file with error handling"""
        try:
            with open('latest_context.txt', 'r', encoding='utf-8') as f:
                return f.read()
        except (IOError, FileNotFoundError) as e:
            LOG.warning(f"Failed to read context from file: {str(e)}")
            return "No previous context available."


# agents.py
from chatbook_conversation.Agents.agent import OpenAIAgents
from chatbook_conversation.Agents.system_prompts import HOST_AGENT, INTENT_CLASSIFIER_AGENT


class HostAgent(OpenAIAgents):
    def run_agent(self, user_input, model="gpt-4o-mini", history=None, context=None, image_path=None, language=None):
        print("this is the user input", user_input)
        return self.run(
            user_input=user_input,
            system_prompt=HOST_AGENT,
            model=model,
            history=history,
            context=context,
            image_path=image_path,
            language=language
        )


class IntentClassifierAgent(OpenAIAgents):
    def run_agent(self, user_input, model="gpt-4o-mini", history=None): 
        print("this is the user input2", user_input)
        intent = self.run(
            user_input=user_input,
            history=history,
            system_prompt=INTENT_CLASSIFIER_AGENT,
            model=model,
            stream=False,
            response_format={"type": "json_object"}
        )
        return intent


# pgvector.py - Enhanced PGVectorStore class
class PGVectorStore:
    def __init__(self):
        self.vector_store = None
        self._initialize_connection()
    
    def _initialize_connection(self):
        """Initialize vector store connection with proper error handling"""
        try:
            # Your existing vector store initialization code here
            # Example: self.vector_store = YourVectorStoreImplementation()
            pass
        except Exception as e:
            LOG.error(f"Failed to initialize vector store: {e}")
            raise
    
    def _ensure_connection(self):
        """Ensure vector store connection is alive"""
        try:
            if not self.vector_store or not self._test_connection():
                self._initialize_connection()
        except Exception as e:
            LOG.error(f"Connection check failed: {e}")
            self._initialize_connection()
    
    def _test_connection(self):
        """Test if the current connection is alive"""
        try:
            # Perform a simple query to test connection
            # Adjust this based on your actual vector store implementation
            return True
        except:
            return False

    def similarity_search(self, query, book_name, k=8, page=None, filter_query=None):
        """
        Performs a similarity search on the vector store with enhanced error handling.
        """
        try:
            self._ensure_connection()
            print(f"Retrieval k={k}")
            
            if page:
                filter_query = {
                    "$and": [
                        {"filename": book_name},
                        {"page": {"$in": [int(page), int(page)+1, int(page)-1]}}
                    ]
                }
            elif page == 0:
                filter_query = {
                    "$and": [
                        {"filename": book_name},
                        {"page": {"$in": [int(page)]}}
                    ]
                }
            else:        
                filter_query = {
                    "$or": [
                        {"filename": book_name}
                    ]
                }
            
            LOG.debug(f"Filter query: {filter_query}")
            return self.vector_store.similarity_search(query, k=k, filter=filter_query)
            
        except (OperationalError, PsycopgError) as e:
            LOG.error(f"Database error in similarity search: {e}")
            # Attempt to reinitialize connection and retry once
            self._initialize_connection()
            return self.vector_store.similarity_search(query, k=k, filter=filter_query)


# streaming.py
from logger import get_app_logger
from chatbook_conversation.Agents.chatbook_agent import BookAssistant
from chatbook_conversation.Agents.agents import HostAgent
import time
import json
from chatbookapp.models import Book, ChatConversation
from chatbook_conversation.utils import save_chat_conversation

assistant = BookAssistant()
host_agent = HostAgent()

LOG = get_app_logger("conversation")


def openai_event_stream(profile, user_input, context=None, history=None, book_name=None, image_path=None, language=None):
    """Helper method to stream the response with completion status metadata."""
    full_ai_response = ""
    finish_reasons = []
    
    try:
        for chunk in host_agent.run_agent(user_input, context=context, history=history, 
                                        image_path=image_path, language=language):
            finish_reasons.append(chunk.choices[0].finish_reason)
            chunk_content = chunk.choices[0].delta.content or ""
            full_ai_response += chunk_content
    
            # For each chunk, send both content and status
            response_data = {
                "content": chunk_content,
                "status": {
                    "finish_reason": chunk.choices[0].finish_reason,
                    "is_complete": True  # Will be updated on final chunk
                }
            }
            LOG.debug(f"Streaming chunk: {response_data}")
            
            # On the final chunk, check completion status
            if chunk.choices[0].finish_reason is not None:
                response_data["status"]["is_complete"] = (chunk.choices[0].finish_reason == "stop")
         
            yield "data: " + json.dumps(response_data) + "\n\n"
            time.sleep(0.05)
            
    except Exception as e:
        LOG.error(f"Error in streaming: {str(e)}")
        error_data = {
            "content": "",
            "status": {
                "finish_reason": "error",
                "is_complete": True,
                "error": str(e)
            }
        }
        yield "data: " + json.dumps(error_data) + "\n\n"
    
    finally:
        print("==== Finalizing Chat Conversation Save ====")
        print("Book Name:", book_name)
        print("Profile:", profile)
        print("User Input:", user_input)
        print("Full AI Response:", full_ai_response)
        try:
            save_chat_conversation(book_name, profile, user_input, full_ai_response)
        except Exception as e:
            LOG.error(f"Failed to save chat conversation: {str(e)}")


def openai_event_stream_app(profile, user_input, context=None, history=None, book_name=None, image_path=None, language=None):
    """Helper method to stream the response with completion status for mobile app."""
    full_ai_response = ""
    finish_reasons = []
    
    try:
        for chunk in host_agent.run_agent(user_input, context=context, history=history, 
                                        image_path=image_path, language=language):
            # Track finish reason
            current_finish_reason = chunk.choices[0].finish_reason
            finish_reasons.append(current_finish_reason)
            
            chunk_content = chunk.choices[0].delta.content or ""
            full_ai_response += chunk_content
    
            # For each chunk, send both content and status
            response_data = {
                "content": chunk_content,
                "status": {
                    "finish_reason": current_finish_reason,
                    "is_complete": True  # Will be updated on final chunk
                }
            }
            
            # On the final chunk, check completion status
            if current_finish_reason is not None:
                response_data["status"]["is_complete"] = (current_finish_reason == "stop")
         
            yield "data: " + json.dumps(response_data) + "\n\n"
            time.sleep(0.05)  # Add a small delay to help the front end process the stream
            
    except Exception as e:
        LOG.error(f"Error in mobile app streaming: {str(e)}")
        error_data = {
            "content": "",
            "status": {
                "finish_reason": "error",
                "is_complete": True,
                "error": str(e)
            }
        }
        yield "data: " + json.dumps(error_data) + "\n\n"
    
    finally:
        print("==== Finalizing Chat Conversation Save ====")
        print("Book Name:", book_name)
        print("Profile:", profile)
        print("User Input:", user_input)
        print("Full AI Response:", full_ai_response)
        try:
            save_chat_conversation(book_name, profile, user_input, full_ai_response)
        except Exception as e:
            LOG.error(f"Failed to save chat conversation: {str(e)}")
