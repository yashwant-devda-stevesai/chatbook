from chatbook_conversation.Pgvectordb.pgvector import PGVectorStore
from typing import List, Dict
import tiktoken
from nltk.corpus import stopwords
import json

pgvector = None


def get_pgvector():
    global pgvector
    if pgvector is None:
        pgvector = PGVectorStore()
    return pgvector


def remove_stopwords(text: str) -> str:
    """Remove stopwords from the input text."""
    stop_words = set(stopwords.words('english'))
    return ' '.join(word for word in text.split() if word.lower() not in stop_words)


def count_tokens(text: str) -> int:
    """Counts tokens in the given text using the appropriate tokenizer."""
    tokenizer = tiktoken.encoding_for_model("gpt-4o-mini")
    return len(tokenizer.encode(text))


def count_message_tokens(messages: List[Dict]) -> int:
    """Counts tokens in a list of messages."""
    total_tokens = 0
    for message in messages:
        message_text = message.get("content", "")
        total_tokens += count_tokens(message_text)
    return total_tokens


function_calling_tool = [
    {
        "type": "function",
        "name": "fetch_page_number",
        "description": "This function fetches relevant content from a vector database to answer user's questions. The content will be fetched based on specific page number or similarity search. Pass arguments as per user's query, but either page number or query must be passed. If user has asked about summary of book and author about the book, pass page number 0 in the page argument.",
        "parameters": {
            "type": "object",
            "properties": {
                "page": {
                    "type": "number",
                    "description": "If user's question is about any specific page number, pass the page number here. If user has asked about the  summary of book and author about the book, pass page number 0.",
                },
                "query": {
                    "type": "string",
                    "description": "Rephrased user's question or query that can better find similar content from vector database to answer user's question.",
                },
            },
            "required": [],
        }
    },
]


def find_nearest_answer_key(book_name, given_page):
    """
        Find the nearest answer key pages within the next 10 pages from the given page.
        
        Args:
        given_page (str or int): The starting page number to search from.
        
        Returns:
        list: A list of page numbers containing answer keys, or an empty list if none found.
        """
    given_page = int(given_page)
    answer_key_pages = []
    search_range = range(given_page, given_page + 10)
    for page in search_range:
        filter_query = {
            "$and": [
                {"filename": book_name},
                {"page": page},
            ]
        }
        print("Retrieval k=3")
        page_context = get_pgvector().similarity_search("", book_name=book_name, k=3, filter_query=filter_query)
        if page_context and page_context[0].metadata.get('label') == 'answerkeys':
            answer_key_pages.append(page_context)
        elif answer_key_pages:
            break
    return answer_key_pages


def fetch_page_number(query="", page=None, book_name=None):
    """
        Fetch relevant content from the vector database based on query or page number.
        """
    if book_name is None:
        raise ValueError("No book selected. Please set a book first.")
    if page:
        filter_query = {
            "$and": [
                {"filename": book_name},
                {"page": {"$in": [int(page), int(page) + 1]}},  #int(page)-1,
            ]
        }
    elif page == 0:
        filter_query = {
            "$and": [
                {"filename": book_name},
                {"page": {"$in": [int(page)]}},
            ]
        }
    else:
        filter_query = {
            "$or": [
                {"filename": book_name},
            ]
        }
    k = 8
    print(f"Retrieval k={k}")
    document_context = get_pgvector().similarity_search(query, book_name=book_name, k=k, filter_query=filter_query)

    if page and any(doc.metadata.get('label') in ['objectives', 'exercises'] for doc in document_context):
        answer_key_pages = find_nearest_answer_key(book_name, page)
        if answer_key_pages:
            for answer_context in answer_key_pages:
                document_context.extend(answer_context)
    for doc in document_context:
        metadata = doc.metadata
        print(f"Page: {metadata.get('page')}, Filename: {metadata.get('filename')}, Label: {metadata.get('label')}")
    return document_context


def run_function(response, book_name):
    """
        Execute the function call based on the response from OpenAI.
        """
    if response.function_call is None:
        return "No function call was specified in the response."
    function_name = response.function_call.name
    function_args = json.loads(response.function_call.arguments)
    gen_query = function_args["query"]
    if function_name == 'fetch_page_number':
        function_args['book_name'] = book_name
    result = getattr(function_name)(**function_args)
    return result, gen_query
