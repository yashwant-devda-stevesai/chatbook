from abc import ABC
from openai import OpenAI
from tenacity import retry, wait_exponential, stop_after_attempt
from openai.types.chat.chat_completion import ChatCompletion
from openai._streaming import Stream
from openai.types.chat.chat_completion_chunk import ChatCompletionChunk

from logger import get_app_logger

LOG = get_app_logger("conversation")
from .system_prompts import ADD_IMAGE_PROMPT
import re

def summarize_messages_for_debug(messages):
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

EXPLANATION_REQUEST_RE = re.compile(
    r"\b(explain|explanation|solution|solve|steps?|derive|why|how)\b",
    re.IGNORECASE,
)
MCQ_CONTEXT_RE = re.compile(
    r"(\([a-d]\).*?){2,}|\b[A-D]\.\s+|\b(objective|mcq|choose|multiple\s+choice)\b",
    re.IGNORECASE | re.DOTALL,
)
WORKED_SOLUTION_CONTEXT_RE = re.compile(
    r"\b(solution|worked\s+example|example|therefore|hence|thus)\s*:",
    re.IGNORECASE,
)
NUMERICAL_CONTEXT_RE = re.compile(
    r"(?=.*\d)(\b(find|calculate|determine|evaluate|compute)\b|[=+\-*/^]|"
    r"\b(cm|mm|m|km|kg|g|s|hz|n|j|pa|w|v|a|mol|m/s|m\s*s|cm3|cm\^3)\b)",
    re.IGNORECASE,
)

FINAL_NUMERICAL_ANSWER_RE = re.compile(
    r"(?im)^\s*(?:answer\s*=\s*)?(?:[a-zA-Zα-ωΑ-Ω′'()\s]*=\s*)?"
    r"([-+]?\d+(?:\.\d+)?(?:\s*[×x]\s*10\s*(?:\^?[-+]?\d+|[⁻−-]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+))?\s*"
    r"(?:kPa|Pa|MPa|N|J|W|V|A|Hz|kg|g|m|cm|mm|km|s|°C|K|mol|m/s|cm³|cm3|m³|m3|%|[a-zA-ZµμΩ°]+(?:\s*[-/]\s*[a-zA-Z0-9µμΩ°]+)*)?)\s*[\.;,]?$"
)


def extract_authoritative_numerical_answer(context):
    context_text = str(context or "")
    candidates = []
    for match in FINAL_NUMERICAL_ANSWER_RE.finditer(context_text):
        answer = match.group(1).strip()
        if answer:
            candidates.append(answer)
    return candidates[-1] if candidates else None


def get_answer_style_instruction(context, user_input):
    context_text = str(context or "")
    user_text = str(user_input or "")
    combined_text = f"{context_text}\n{user_text}"
    user_asked_for_explanation = bool(EXPLANATION_REQUEST_RE.search(user_text))

    if context_text and MCQ_CONTEXT_RE.search(context_text):
        if user_asked_for_explanation:
            return (
                "\n\nANSWER STYLE CLASSIFICATION: MCQ_OR_OBJECTIVE.\n"
                "Format the response as:\n"
                "Answer: <option>\n\n"
                "Explanation:\n"
                "<brief explanation from the retrieved context only>\n"
                "Use the option letter/text from the retrieved context or answer key."
            )
        return (
            "\n\nANSWER STYLE CLASSIFICATION: MCQ_OR_OBJECTIVE.\n"
            "Format the response exactly as:\n"
            "Answer: <option>\n"
            "Do not include an explanation."
        )

    if NUMERICAL_CONTEXT_RE.search(combined_text):
        authoritative_answer = extract_authoritative_numerical_answer(context_text)
        authoritative_instruction = ""
        if authoritative_answer:
            authoritative_instruction = (
                f"The retrieved textbook context already contains the authoritative final numerical answer: {authoritative_answer}. "
                "Use this value directly in Answer and Final Answer. Do NOT recompute, correct, average, reinterpret, or replace it. "
            )
        return (
            "\n\nANSWER STYLE CLASSIFICATION: NUMERICAL_PROBLEM.\n"
            f"{authoritative_instruction}"
            "If a retrieved context line contains a final value like '= 120 kPa' or 'Answer = 120 kPa', that value is authoritative. "
            "The model must never recalculate a textbook numerical answer when the final answer already exists in retrieved context. "
            "Always use this exact format for numerical questions:\n"
            "Answer: <final answer>\n\n"
            "Given:\n"
            "• <list all given values from the question/context>\n\n"
            "Formula:\n"
            "• <write the formula used>\n\n"
            "Calculation:\n"
            "• <show substitutions step by step>\n\n"
            "Result:\n"
            "• <show intermediate results if present>\n\n"
            "Final Answer:\n"
            "• <clearly highlight the final answer>\n"
            "Keep mathematical symbols and units intact. "
            "Do not skip steps that appear in the textbook solution. "
            "If the retrieved context contains a Solution section, summarize the actual solution steps from the book. "
            "Use only the retrieved context."
        )

    if context_text and WORKED_SOLUTION_CONTEXT_RE.search(context_text):
        return (
            "\n\nANSWER STYLE CLASSIFICATION: WORKED_SOLUTION.\n"
            "Format the response exactly as:\n"
            "Answer: <final answer>\n\n"
            "Explanation:\n"
            "<summarized solution steps from the retrieved context only>"
        )

    return ""

class GenAIAgents(ABC):
    '''The template for any agent, subclass using this template must defined there own methods'''

    def run(self, user_input, history: [] = None):
        pass


class OpenAIAgents(ABC):
    """This is template to create the openAI agents"""

    def __init__(self):
        self.client = OpenAI()

    def create_messages(self, user_input, system_prompt="You are a helpful assistant", history=None, context=None,image_path=None,language=None):
        system_prompt+=ADD_IMAGE_PROMPT
        if context:
            system_prompt += get_answer_style_instruction(context, user_input)
            system_prompt += f"Use the below context to provide the answers, if needed. Do not include page references or page citations in your answer:\n\n{context}."
        messages = [
            {"role": "system", "content": system_prompt},
        ]
        if history:
            messages.extend(history)
        user_language=[
            {"role": "system", "content": f"**Always respond in the language specified by the user. Languages: {language}. Regardless of the language the user asks in, always provide responses in the specified language."},
        ]
        messages.extend(user_language)
        if image_path:
            image_url={"role": "user", "content": [
                {"type": "text", "text": user_input},
                {"type": "image_url", "image_url": {"url": image_path,"detail": "low"}},
                ]}
            messages.append(image_url)
        else:
            messages.append({"role": "user", "content": user_input})
        return messages

    @retry(wait=wait_exponential(multiplier=1, min=2, max=10), stop=stop_after_attempt(3))
    def run(self, user_input, system_prompt, model="gpt-4o-mini", history = None, stream=True, context=None,image_path=None,language=None,
            **kwargs) -> ChatCompletion | \
                         Stream[
                             ChatCompletionChunk]:
        messages = self.create_messages(user_input=user_input,
                                        system_prompt=system_prompt,
                                        history=history, context=context,
                                        image_path=image_path,
                                        language=language
                                        )
        print("PROMPT_MESSAGES_METADATA:", summarize_messages_for_debug(messages))
        # LOG.debug(f"Messages sent to OpenAI: {messages}")
        response = self.client.chat.completions.create(
            model=model,
            messages=messages,
            stream=stream,
            temperature=0.1,
            max_tokens=400,
            **kwargs
        )
        return response



