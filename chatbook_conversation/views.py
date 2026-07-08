from rest_framework.viewsets import ViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication

from chatbook_conversation.Agents.agents import IntentClassifierAgent
from chatbook_conversation.Pgvectordb.pgvector import PGVectorStore
from chatbookapp.models import Profile , Book
from chatbook_conversation.utils import get_or_create_subscription, clean_chat_history,host_agent_chat_history
from logger import get_app_logger
from rest_framework.response import Response
from rest_framework import status
from django.http import HttpResponse, StreamingHttpResponse
from chatbook_conversation.streaming import openai_event_stream,openai_event_stream_app
import json
from openai import APIConnectionError, OpenAI
LOG = get_app_logger("conversation")


classifier_agent = IntentClassifierAgent()
vector_store = None
_reranker = None
_reranker_init_failed = False
MIN_RERANK_SCORE = 0.25
TOP_CONTEXT_DOCS = 3
OPENAI_OCR_MODEL = "gpt-4o-mini"
openai_ocr_client = OpenAI()


def safe_log_text(text, max_len=300):
    try:
        return str(text).encode("ascii", errors="replace").decode("ascii")[:max_len]
    except Exception:
        return "[LOG_PREVIEW_FAILED]"


def safe_log_info(message):
    try:
        LOG.info(message)
    except Exception as e:
        try:
            LOG.warning(f"Preview logging failed: {e}")
        except Exception:
            pass


def safe_log_warning(message):
    try:
        LOG.warning(message)
    except Exception:
        pass


def safe_log_error(message):
    try:
        LOG.error(message)
    except Exception:
        pass

def contains_final_answer_line(text):
    final_answer_re = re.compile(
        r"(?im)^\s*(?:answer\s*=\s*)?(?:[a-zA-Zα-ωΑ-Ω′'()\s]*=\s*)?"
        r"\d+(?:\.\d+)?(?:\s*[×x]\s*10\s*(?:\^?[-+]?\d+|[⁻−-]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+))?\s*"
        r"(?:kPa|Pa|MPa|N|J|W|V|A|Hz|kg|g|m|cm|mm|km|s|°C|K|mol|m/s|cm³|cm3|m³|m3|%|[a-zA-ZµμΩ°]+)?\s*[\.;,]?$"
    )
    return bool(final_answer_re.search(str(text or '')))

def safe_log_exception(message):
    try:
        LOG.exception(message)
    except Exception:
        pass


def get_vector_store():
    global vector_store
    if vector_store is None:
        vector_store = PGVectorStore()
    return vector_store


def get_first_request_value(data, keys, default=""):
    for key in keys:
        value = data.get(key)
        if value not in (None, ""):
            return value
    return default

def sanitize_chat_history_for_debug(chat_history):
    if not chat_history:
        return ""

    try:
        messages = json.loads(chat_history) if isinstance(chat_history, str) else chat_history
        sanitized_messages = []
        for message in messages:
            sanitized_message = dict(message)
            if sanitized_message.get("image"):
                sanitized_message["image"] = {
                    "image_present": True,
                    "image_length": len(str(sanitized_message.get("image"))),
                }
            sanitized_messages.append(sanitized_message)
        return json.dumps(sanitized_messages)
    except Exception:
        return "[CHAT_HISTORY_SANITIZE_FAILED]"


def summarize_chat_messages_for_debug(messages):
    summary = []
    for message in messages or []:
        content = message.get("content") if isinstance(message, dict) else None
        has_image = False
        text_length = 0
        if isinstance(content, list):
            for item in content:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "text":
                    text_length += len(str(item.get("text") or ""))
                elif item.get("type") == "image_url":
                    has_image = True
            content_type = "list"
        else:
            text_length = len(str(content or ""))
            content_type = type(content).__name__
        summary.append({
            "role": message.get("role") if isinstance(message, dict) else None,
            "content_type": content_type,
            "text_length": text_length,
            "image_present": has_image,
        })
    return summary


import re

OCR_PROMPT = """
You are extracting a textbook question from a user-cropped image.

STRICT RULES:

1. Detect all visible question numbers.

2. Select ONLY ONE question.

3. Prefer the question that is COMPLETELY visible.

4. Ignore questions that are:
   - truncated
   - partially visible
   - cut off
   - extending outside image boundaries

5. Never merge multiple questions.

6. Never extract neighboring questions.

7. If one question is fully visible and another is partially visible,
   ALWAYS choose the fully visible question.

8. Return the COMPLETE selected question exactly as written.

9. Do not solve the question.

10. Do not summarize.

11. Output only the selected question text.
"""

def is_objective_question(text):
    if not text:
        return False
    matches = re.findall(r'\([a-d]\)', text, re.IGNORECASE)
    matches2 = re.findall(r'\b[A-D]\.', text)
    return len(matches) >= 2 or len(matches2) >= 2

def get_leading_question_number(text):
    match = re.match(r'^\s*(\d+)\s*\.', str(text or ''))
    return match.group(1) if match else None


def find_question_number_index(text, question_number):
    if not text or not question_number:
        return -1
    pattern = rf'(?m)(^|[^\d]){re.escape(str(question_number))}\s*\.'
    match = re.search(pattern, str(text))
    if not match:
        return -1
    return match.start() + len(match.group(1) or '')


def trim_text_before_question_number(text, question_number):
    source = str(text or '')
    index = find_question_number_index(source, question_number)
    if index == -1:
        return source, False
    return source[index:].lstrip(), True


def has_solution_signal(text):
    return bool(re.search(r'\b(solution|thus)\b|\bα\s*=', str(text or ''), re.IGNORECASE))


def sort_docs_for_target_question(docs, question_number):
    if not question_number:
        return docs

    def score_doc(doc):
        page_content = getattr(doc, 'page_content', '') or ''
        metadata = getattr(doc, 'metadata', {}) or {}
        answer_context = metadata.get('answer_context', '') or ''
        combined = f'{page_content}\n{answer_context}'
        score = 0
        if find_question_number_index(page_content, question_number) != -1:
            score += 100
        if find_question_number_index(answer_context, question_number) != -1:
            score += 50
        if has_solution_signal(combined):
            score += 10
        return score

    return sorted(docs, key=score_doc, reverse=True)

ANSWER_LIKE_OCR_PHRASES = (
    "the answer is",
    "correct answer",
    "is 40c",

    "is 373 k",
    "is 373k",
)


def is_answer_like_ocr_text(text):
    normalized = str(text or "").lower()
    compact = normalized.replace(chr(176), "").replace("  ", " ")
    return any(phrase in normalized or phrase in compact for phrase in ANSWER_LIKE_OCR_PHRASES)


def extract_text_from_base64_image(image_data):
    if not image_data:
        return ""

    image_url = str(image_data).strip()
    if not image_url.lower().startswith("data:image"):
        compact_image_data = "".join(image_url.split())
        image_url = f"data:image/jpeg;base64,{compact_image_data}"

    safe_log_info(f"OCR_MODEL={OPENAI_OCR_MODEL}")
    safe_log_info(f"OCR_REQUEST image_present={bool(image_url)} image_length={len(image_url)}")
    safe_log_info("OCR_REQUEST_STARTED")
    try:
        import time
        ocr_start = time.perf_counter()
        response = openai_ocr_client.chat.completions.create(
            model=OPENAI_OCR_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": OCR_PROMPT,
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": image_url, "detail": "high"},
                        },
                    ],
                }
            ],
            temperature=0.0,
        )
        extracted_text = (response.choices[0].message.content or "").strip()
        ocr_latency = (time.perf_counter() - ocr_start) * 1000
        safe_log_info("OCR_REQUEST_SUCCESS")
        safe_log_info(f"OCR_LATENCY_MS={round(ocr_latency, 2)}")
        
        # Post Processing Validation
        question_numbers = re.findall(r'(?m)^\s*(\d+)\.', extracted_text)
        if len(question_numbers) > 1:
            safe_log_warning(f"MULTIPLE_QUESTIONS_DETECTED={question_numbers}")
            
        def score_question_block(block_text):
            lines = [line.strip() for line in block_text.splitlines() if line.strip()]
            return {
                "line_count": len(lines),
                "char_count": len(block_text),
                "is_complete": len(lines) >= 3
            }

        # Split into blocks based on question numbers
        blocks = re.split(r'(?m)^\s*(?=\d+\.)', extracted_text)
        detected_question_blocks = [b.strip() for b in blocks if b.strip()]
        
        if len(detected_question_blocks) > 1:
            question_candidates = []
            partial_questions = []
            fully_visible_questions = []
            
            for question_block in detected_question_blocks:
                score = score_question_block(question_block)
                cand = {"text": question_block, "score": score}
                question_candidates.append(cand)
                if score["is_complete"]:
                    fully_visible_questions.append(question_block)
                else:
                    partial_questions.append(question_block)
            
            complete_questions = [q for q in question_candidates if q["score"]["is_complete"]]
            
            if complete_questions:
                selected_question_candidate = max(complete_questions, key=lambda x: x["score"]["char_count"])
            else:
                selected_question_candidate = max(question_candidates, key=lambda x: x["score"]["char_count"])
                
            selected_question_text = selected_question_candidate["text"]
            
            # Logging
            safe_log_info(f"DETECTED_QUESTION_NUMBERS={question_numbers}")
            safe_log_info(f"FULLY_VISIBLE_QUESTIONS={len(fully_visible_questions)}")
            safe_log_info(f"PARTIAL_QUESTIONS={len(partial_questions)}")
            
            selected_match = re.search(r'(?m)^\s*(\d+)\.', selected_question_text)
            selected_question_number = selected_match.group(1) if selected_match else "UNKNOWN"
            safe_log_info(f"SELECTED_QUESTION_NUMBER={selected_question_number}")
            
            extracted_text = selected_question_text

        if is_answer_like_ocr_text(extracted_text):
            safe_log_warning("OCR_EXTRACTION_REJECTED_ANSWER_LIKE_TEXT")
            safe_log_info(f"OCR_EXTRACTED_TEXT={safe_log_text(extracted_text, 300)}")
            return ""
        return extracted_text
    except Exception:
        safe_log_exception("OCR_REQUEST_FAILED")
        return ""


def get_reranker():
    # Permanently disabled to avoid WinError 1114 thread crashes and 9s latency
    return None


class ChatViewSet(ViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def conversation(self, request):
        """
        /conversation endpoint to begin or resume a conversation.
        """
        user_input = request.data.get('message', '')
        chat_history = request.data.get('chat_history')
        image_path = request.data.get('image_path', None)
        ocr_text_raw = request.data.get('ocr_text')
        ocr_text_camel = request.data.get('ocrText')
        extracted_text = request.data.get('extracted_text')
        recognized_text = request.data.get('recognized_text')
        ocr_text = get_first_request_value(
            request.data,
            ('ocr_text', 'ocrText', 'extracted_text', 'extractedText', 'recognized_text', 'recognizedText'),
        )
        language = request.data.get('language')
        page_no = request.data.get('page_no', None)
        book_name = request.data.get('book_name')
        device = request.data.get('device',None)

        raw_image_received = bool(image_path) or bool(request.FILES)
        safe_log_info(f"REQUEST_KEYS: {list(request.data.keys())}")
        safe_log_info(f"RAW_IMAGE_RECEIVED: {raw_image_received}")
        safe_log_info(f"IMAGE_PATH_PRESENT: {bool(image_path)}")
        safe_log_info(f"UPLOADED_IMAGE_FILES: {list(request.FILES.keys())}")
        safe_log_info(f"message: {safe_log_text(user_input, 1000)}")
        safe_log_info(f"ocr_text: {safe_log_text(ocr_text_raw, 1000)}")
        safe_log_info(f"ocrText: {safe_log_text(ocr_text_camel, 1000)}")
        safe_log_info(f"extracted_text: {safe_log_text(extracted_text, 1000)}")
        safe_log_info(f"recognized_text: {safe_log_text(recognized_text, 1000)}")
        if image_path:
            safe_log_info(f"IMAGE_RECEIVED=True, IMAGE_LENGTH={len(image_path)}")
        else:
            safe_log_info("IMAGE_RECEIVED=False")
        safe_log_info(f"OCR_TEXT: {safe_log_text(ocr_text, 1000)}")
        safe_log_info(f"USER_INPUT_BEFORE_OCR: {safe_log_text(user_input, 1000)}")
        if raw_image_received:
            safe_log_info("OCR_STAGE_STARTED=True")
            if image_path:
                ocr_text = extract_text_from_base64_image(image_path)
            else:
                ocr_text = str(ocr_text or "").strip()
            safe_log_info(f"OCR_TEXT_LENGTH={len(ocr_text or '')}")
            safe_log_info(f"OCR_EXTRACTED_TEXT={safe_log_text(ocr_text, 1000)}")
            user_input = ocr_text
        else:
            safe_log_info("OCR_STAGE_STARTED=False")
        safe_log_info(f"USER_INPUT: {safe_log_text(user_input, 1000)}")
        if raw_image_received and not str(user_input or "").strip():
            safe_log_warning("IMAGE_RECEIVED_BUT_NO_QUERY_TEXT")
            return Response({
                'status': 'error',
                'error': 'Unable to extract text from uploaded image.'
            }, status=status.HTTP_400_BAD_REQUEST)

        if chat_history:
            open('chat_history.txt', 'w', encoding='utf-8').write(sanitize_chat_history_for_debug(chat_history))
        chat_history_without_img = clean_chat_history(chat_history)
        
        if book_name:
            try:
                book = Book.objects.get(book_name=book_name)
                safe_log_info(f"Resolved book_name: {book_name}, Book object: {book.book_name}, book author name:{book.author_name}")
            except Book.DoesNotExist:
                return Response({
                    'status': 'error',
                    'error': f"Sorry, we couldn't find the book '{book_name}'."
                }, status=status.HTTP_404_NOT_FOUND)
                
                
        profile = (Profile.objects.get)(id=request.user.id)
        LOG.debug(f"User Profile in conversation: {profile.id}")
        subscription = get_or_create_subscription(profile, book_name)
        LOG.debug(f"User Subscription in conversation: {subscription.id}")
        if not profile:
            return Response({
                'profile': 'User profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        if subscription.is_expired():
            return Response({
                'error': f'Your subscription has expired on date {subscription.end_date}.'
            }, status=status.HTTP_409_CONFLICT)

        if not subscription.can_ask_question():
            return Response({
                'error': 'You have reached your question limit for this subscription.'
            }, status=status.HTTP_403_FORBIDDEN)

        created_chat_history = host_agent_chat_history(chat_history)
        
        if book_name:
            user_intent = "question_from_book"
            is_old_context_required = False
            current_page_no = page_no if page_no is not None else -1
            print("FORCED_BOOK_INTENT:", user_intent)
        else:
            try:
                completion = classifier_agent.run_agent(user_input=user_input, history=chat_history_without_img)
            except APIConnectionError as e:
                safe_log_error(f"OpenAI API connection error: {str(e)}")
                return Response({
                    'error': 'There was an issue connecting to the AI service. Please try again later.'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
           
            try:
                completion_content = completion.choices[0].message.content
                intent_data = json.loads(completion_content)
                user_intent = intent_data.get("intent", "default")
                is_old_context_required = intent_data.get("is_old_context_required", False)
                current_page_no = intent_data.get("current_page_no", -1)
                print("CLASSIFIER_RAW:", completion_content)
                print("USER_INTENT:", user_intent)
                print("IS_OLD_CONTEXT_REQUIRED:", is_old_context_required)
                print("CURRENT_PAGE_NO:", current_page_no)
            except (json.JSONDecodeError, KeyError) as e:
                user_intent = "default"
                is_old_context_required = False
                current_page_no = -1

        if image_path is not None:
            is_old_context_required= False
        # LOG.debug(f"User intent: {user_intent},is_old_context_required: {is_old_context_required},current_page_no: {current_page_no}")
        context = ''
        citation_pages = []
        
        query_vector = None
        if (user_intent == "question_from_book" and not is_old_context_required) or page_no:
            try:
                import time
                embed_start = time.perf_counter()
                query_vector = get_vector_store().embeddings.embed_query(user_input)
                safe_log_info(f"EMBEDDING_TIME_MS={round((time.perf_counter()-embed_start)*1000, 2)}")
            except Exception as e:
                safe_log_error(f"Embedding failed: {e}")

        # If user intent is to chat with book query context from vectorDB and append to host agent

        def generate_context_string(docs, query_text):
            print("PRE_RERANK_DOCS:", len(docs))
            safe_log_info(f"QUERY: {safe_log_text(query_text)}")

            ranked_docs = docs
            target_question_number = get_leading_question_number(query_text)
            safe_log_info(f"TARGET_QUESTION_NUMBER={target_question_number or 'NONE'}")
            ranked_docs = sort_docs_for_target_question(ranked_docs, target_question_number)
            filtered_docs = ranked_docs[:TOP_CONTEXT_DOCS]
            reranker_status = "UNAVAILABLE"
            top_score = None
            second_score = None

            print("POST_RERANK_DOCS:", len(ranked_docs))
            print(f"RERANKER_STATUS={reranker_status}")
            safe_log_info(f"RERANKER_STATUS={reranker_status}")

            compressed_context = ""
            seen_doc_keys = set()
            used_pages = []
            context_docs = filtered_docs[:TOP_CONTEXT_DOCS]
            question_docs = []
            if target_question_number:
                question_docs = [
                    doc for doc in context_docs
                    if find_question_number_index(getattr(doc, 'page_content', '') or '', target_question_number) != -1
                    or find_question_number_index((getattr(doc, 'metadata', {}) or {}).get('answer_context', '') or '', target_question_number) != -1
                ]
            primary_doc = question_docs[0] if question_docs else (context_docs[0] if context_docs else None)
            primary_page = primary_doc.metadata.get('page') if primary_doc else None
            primary_doc_length = len(primary_doc.page_content) if primary_doc else 0

            print("PRIMARY_PAGE:", primary_page)
            print("DOC_LENGTH:", primary_doc_length)
            safe_log_info(f"PRIMARY_PAGE: {primary_page}")
            safe_log_info(f"DOC_LENGTH: {primary_doc_length}")
            
            for doc in context_docs:
                meta = doc.metadata
                page = meta.get('page')
                page_cont = doc.page_content
                answer_key = meta.get('answer_context', 'No answer key available.')
                if target_question_number:
                    trimmed_page_cont, page_trimmed = trim_text_before_question_number(page_cont, target_question_number)
                    trimmed_answer_key, answer_trimmed = trim_text_before_question_number(answer_key, target_question_number)
                    if page_trimmed:
                        page_cont = trimmed_page_cont
                    if answer_trimmed:
                        answer_key = trimmed_answer_key
                doc_key = (page, page_cont[:200], answer_key[:200])
                if doc_key in seen_doc_keys:
                    continue
                seen_doc_keys.add(doc_key)
                if page is not None and page not in used_pages:
                    used_pages.append(page)
                compressed_context += f"Context: {page_cont}\n\n Answer Key: {answer_key}\n\n---\n\n"
            
            print("COMPRESSED_CONTEXT_LENGTH:", len(compressed_context))
            safe_log_info(f"CONTEXT_LENGTH={len(compressed_context)}")
            safe_log_info(f"CONTEXT_PREVIEW={safe_log_text(compressed_context, 300)}")
            safe_log_info(f"QUESTION_MATCHED_PAGE={primary_page}")
            safe_log_info(f"CONTEXT_AFTER_TRIMMING={safe_log_text(compressed_context, 1000)}")
            safe_log_info(f"TOP_PAGE: {primary_page}")
            safe_log_info(f"FINAL_CITATION_PAGE: {primary_page}")
            return compressed_context, ([primary_page] if primary_page is not None else [])

        if user_intent == "question_from_book" and not is_old_context_required and current_page_no == -1 and  page_no==None:
            page=None
            print("ENTERING RETRIEVAL")
            safe_log_info(f"QUERY_FOR_RETRIEVAL={safe_log_text(user_input, 1000)}")
            safe_log_info(f"OCR_TEXT_USED_FOR_RETRIEVAL={raw_image_received}")
            document_context = get_vector_store().similarity_search(query=user_input,book_name=book_name,page=page,query_vector=query_vector)
            print("CONVERSATION_RETRIEVED_DOCS:", len(document_context))
            print("RETRIEVED_DOCS:", len(document_context))
            
            generated_context, citation_pages = generate_context_string(document_context, user_input)
            
            if is_objective_question(user_input) and citation_pages:
                primary_page = citation_pages[0]
                if primary_page is not None:
                    try:
                        p = int(primary_page)
                        pages_to_fetch = [p - 1, p, p + 1]
                        extended_docs = get_vector_store().similarity_search(
                            query=user_input,
                            book_name=book_name,
                            page=pages_to_fetch,
                            query_vector=query_vector
                        )
                        import time
                        ans_query = user_input + " answer key solution"
                        ans_embed_start = time.perf_counter()
                        ans_vector = get_vector_store().embeddings.embed_query(ans_query)
                        safe_log_info(f"ANS_EMBEDDING_TIME_MS={round((time.perf_counter()-ans_embed_start)*1000, 2)}")
                        
                        answer_key_docs = get_vector_store().similarity_search(
                            query=ans_query,
                            book_name=book_name,
                            page=None,
                            query_vector=ans_vector
                        )
                        # Guarantee answer key doc by explicitly appending top 1 to top 3 extended docs
                        combined_docs = extended_docs[:3] + answer_key_docs[:2]
                        global TOP_CONTEXT_DOCS
                        old_top = TOP_CONTEXT_DOCS
                        TOP_CONTEXT_DOCS = 5
                        extended_context, _ = generate_context_string(combined_docs, user_input)
                        TOP_CONTEXT_DOCS = old_top
                        generated_context = extended_context
                    except ValueError:
                        pass
            
            context += generated_context
            open('latest_context.txt', 'w', encoding='utf-8').write(context)
            
        
        elif user_intent == "question_from_book" and not is_old_context_required and page_no==None:
            print("ENTERING RETRIEVAL")
            safe_log_info(f"QUERY_FOR_RETRIEVAL={safe_log_text(user_input, 1000)}")
            safe_log_info(f"OCR_TEXT_USED_FOR_RETRIEVAL={raw_image_received}")
            document_context = get_vector_store().similarity_search(query=user_input,book_name=book_name,page=current_page_no,query_vector=query_vector)
            print("CONVERSATION_RETRIEVED_DOCS:", len(document_context))
            print("RETRIEVED_DOCS:", len(document_context))
            
            generated_context, citation_pages = generate_context_string(document_context, user_input)
            context += generated_context
            open('latest_context.txt', 'w', encoding='utf-8').write(context)

        elif page_no:
            print("ENTERING RETRIEVAL")
            safe_log_info(f"QUERY_FOR_RETRIEVAL={safe_log_text(user_input, 1000)}")
            safe_log_info(f"OCR_TEXT_USED_FOR_RETRIEVAL={raw_image_received}")
            document_context = get_vector_store().similarity_search(query=user_input,book_name=book_name,page=page_no,query_vector=query_vector)
            print("CONVERSATION_RETRIEVED_DOCS:", len(document_context))
            print("RETRIEVED_DOCS:", len(document_context))
            
            generated_context, citation_pages = generate_context_string(document_context, user_input)
            context += generated_context
            open('latest_context.txt', 'w', encoding='utf-8').write(context)

        elif user_intent == "question_from_book" and is_old_context_required and not current_page_no :
            context += open('latest_context.txt', encoding='utf-8').read()
        elif user_intent == "general":
             context+=f"The current discussion is focused on the book titled '{book_name}'. Please frame your responses and questions in the context of this specific book."
        else:
            context += open('latest_context.txt', encoding='utf-8').read()
        

    
        # Increment question count asynchronously 
        subscription.increment_question_count()
        # LOG.debug(f"Context being sent: {context}")
        print("FINAL_CONTEXT_LENGTH:", len(context))
        print("FINAL_CONTEXT_PREVIEW:", safe_log_text(context, 300))
        safe_log_info(f"ANSWER_MODEL_CONTEXT_LENGTH={len(context)}")
        safe_log_info(f"ANSWER_MODEL_CONTEXT_PRESENT={bool(context.strip())}")
        safe_log_info(f"FINAL_CONTEXT_FULL={context}")
        safe_log_info(f"CONTAINS_FINAL_ANSWER_LINE={contains_final_answer_line(context)}")
        safe_log_info(f"CONTAINS_120_KPA={'120 kpa' in str(context or '').lower()}")
        safe_log_info(f"ANSWER_MODEL_IMAGE_PRESENT=False")
        # LOG.debug(f"Chat history being sent: {created_chat_history}")
        # LOG.debug(f"User Input: {user_input} page_no:{page_no} book_name: {book}")
        open('latest_chat_history.json', 'w').write(json.dumps(summarize_chat_messages_for_debug(created_chat_history)))
        if device == "MOBILE_APP":
            response = StreamingHttpResponse(
            openai_event_stream_app(profile=profile,  
            user_input=user_input, 
            context=context, 
            history=created_chat_history,
            book_name=book_name,
            author_name=book.author_name,
            image_path=None,
            language=language,
            citation_pages=citation_pages),
            content_type='text/event-stream')
            response['X-Accel-Buffering'] = 'no'
            # print("==== Response Streaming ====")
            # print("Response Headers:", response)
            return response
        else:
            response = StreamingHttpResponse(
                openai_event_stream(profile=profile,  
                user_input=user_input, 
                context=context, 
                history=created_chat_history,
                book_name=book_name,
                author_name=book.author_name,
                image_path=None,
                language=language,
                citation_pages=citation_pages),
                content_type='text/event-stream')
            response['X-Accel-Buffering'] = 'no'
    
            return response


