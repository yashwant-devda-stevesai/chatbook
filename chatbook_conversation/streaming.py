from logger import get_app_logger

from chatbook_conversation.Agents.chatbook_agent import BookAssistant
from chatbook_conversation.Agents.agents import HostAgent
import time
import json
from chatbookapp.models import Book ,ChatConversation
from chatbook_conversation.utils import save_chat_conversation
assistant = BookAssistant()
host_agent = HostAgent()

LOG = get_app_logger("conversation")

def split_into_words(text):
    """Helper method to split text into words while preserving punctuation."""
    words = []
    current_word = ""
    for char in text:
        if char.isspace():
            if current_word:
                words.append(current_word)
            words.append(char)
            current_word = ""
        elif char in '.,!?;:':
            if current_word:
                words.append(current_word)
            words.append(char)
            current_word = ""
        else:
            current_word += char

    if current_word:
        words.append(current_word)

    return words


def get_primary_citation_page(citation_pages):
    pages = []
    for page in citation_pages or []:
        if page is None:
            continue
        try:
            pages.append(int(page))
        except (TypeError, ValueError):
            pages.append(page)

    return pages[0] if pages else None


def format_page_citation(citation_pages):
    page = get_primary_citation_page(citation_pages)
    if page is None:
        return ""
    LOG.info(f"CITATION_PAGE_USED: {page}")
    return f" (Page {page})"


def openai_event_stream(profile, user_input, context=None, history=None, book_name=None,author_name=None, image_path=None, language=None, citation_pages=None):
    """Helper method to stream the response with completion status metadata."""
    full_ai_response = ""
    finish_reasons = []
    
    try:
        print("STREAM_BOOK_NAME:", book_name)
        print("STREAM_AUTHOR_NAME:", author_name)
        model_response = host_agent.run_agent(user_input, context=context, history=history,
                                        image_path=image_path, language=language, book_name=book_name,
                                        author_name=author_name,)
        print("RAW_MODEL_RESPONSE:", model_response)
        for chunk in model_response:
            finish_reasons.append(chunk.choices[0].finish_reason)
            chunk_content = chunk.choices[0].delta.content or ""
            print("RAW_MODEL_RESPONSE_CHUNK:", chunk_content)
            full_ai_response += chunk_content
    
            # For each chunk, send both content and status
            response_data = {
                "content": chunk_content,
                "status": {
                    "finish_reason": chunk.choices[0].finish_reason,
                    "is_complete": True  # Will be updated on final chunk
                }
            }
            safe_response_data = str(response_data).encode("ascii", "backslashreplace").decode("ascii")
            LOG.debug(f"Streaming chunk: {safe_response_data}")
            
            # On the final chunk, check completion status
            if chunk.choices[0].finish_reason is not None:
                response_data["status"]["is_complete"] = (chunk.choices[0].finish_reason == "stop")
         
            yield "data: " + json.dumps(response_data) + "\n\n"
            time.sleep(0.05)

        citation = format_page_citation(citation_pages)
        if citation:
            full_ai_response += citation
            response_data = {
                "content": citation,
                "status": {
                    "finish_reason": "citation",
                    "is_complete": True
                }
            }
            yield "data: " + json.dumps(response_data) + "\n\n"
        LOG.info(f"FINAL_CITATION_PAGE: {get_primary_citation_page(citation_pages)}")
        LOG.info(f"ANSWER_LENGTH: {len(full_ai_response)}")
            
    except Exception as e:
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
        # print("==== Finalizing Chat Conversation Save ====")
        # print("Book Name:", book_name)
        # print("Profile:", profile)
        # print("User Input:", user_input)
        # print("Full AI Response:", full_ai_response)
        
        lower_resp = full_ai_response.lower()
        if "cannot find the answer" in lower_resp or "not contained in the provided context" in lower_resp:
            LOG.info("ANSWER_FOUND_IN_CONTEXT=False")
        else:
            LOG.info("ANSWER_FOUND_IN_CONTEXT=True")
            
        save_chat_conversation(book_name, profile, user_input, full_ai_response)




def openai_event_stream_app(profile, user_input, context=None, history=None, book_name=None, author_name=None, image_path=None, language=None, citation_pages=None):
    """Helper method to stream the response with completion status for mobile app."""
    full_ai_response = ""
    finish_reasons = []
    
    try:
        model_response = host_agent.run_agent(
            user_input=user_input,
            context=context,
            history=history,
            book_name=book_name,  # Ensure book_name is passed
            author_name=author_name,  # Ensure author_name is passed
            image_path=image_path,
            language=language
        )
        print("RAW_MODEL_RESPONSE:", model_response)
        for chunk in model_response:
            current_finish_reason = chunk.choices[0].finish_reason
            finish_reasons.append(current_finish_reason)
            chunk_content = chunk.choices[0].delta.content or ""
            print("RAW_MODEL_RESPONSE_CHUNK:", chunk_content)
            full_ai_response += chunk_content
    
            response_data = {
                "content": chunk_content,
                "status": {
                    "finish_reason": current_finish_reason,
                    "is_complete": True
                }
            }
            
            if current_finish_reason is not None:
                response_data["status"]["is_complete"] = (current_finish_reason == "stop")
         
            yield "data: " + json.dumps(response_data) + "\n\n"
            time.sleep(0.05)

        citation = format_page_citation(citation_pages)
        if citation:
            full_ai_response += citation
            response_data = {
                "content": citation,
                "status": {
                    "finish_reason": "citation",
                    "is_complete": True
                }
            }
            yield "data: " + json.dumps(response_data) + "\n\n"
            
        LOG.info(f"FINAL_CITATION_PAGE: {get_primary_citation_page(citation_pages)}")
        LOG.info(f"ANSWER_LENGTH: {len(full_ai_response)}")
        
        import re
        # Simple heuristic to detect if the LLM followed the instruction to provide a direct numerical answer
        if len(full_ai_response) < 150 and any(char.isdigit() for char in full_ai_response):
            LOG.info("FINAL_ANSWER_DETECTED=True")
            ans_match = re.search(r'([\d\.]+(?:\s*[a-zA-ZμµΩ°]+)?)', full_ai_response)
            extracted_text = ans_match.group(1) if ans_match else full_ai_response.replace('\n', ' ').strip()
            LOG.info(f'FINAL_ANSWER_TEXT="{extracted_text}"')
            
            
    except Exception as e:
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
        lower_resp = full_ai_response.lower()
        if "cannot find the answer" in lower_resp or "not contained in the provided context" in lower_resp:
            LOG.info("ANSWER_FOUND_IN_CONTEXT=False")
        else:
            LOG.info("ANSWER_FOUND_IN_CONTEXT=True")
            
        save_chat_conversation(book_name, profile, user_input, full_ai_response)
        
        
        
