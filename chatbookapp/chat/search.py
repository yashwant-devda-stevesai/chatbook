from langchain.prompts import PromptTemplate
import os
from dotenv import load_dotenv 
from openai import OpenAI
# from langchain_openai import OpenAIEmbeddings
from langchain_openai import OpenAIEmbeddings

from langchain.docstore.document import Document
from typing import List, Dict
import json
from langchain_community.chat_models import ChatOpenAI
from langchain_postgres.vectorstores import PGVector
from langchain_core.messages import AIMessage, HumanMessage
import base64
import tiktoken
from typing import Tuple
from nltk.corpus import stopwords
from django.core.cache import cache
from collections import defaultdict
from django.conf import settings
final_chunk=""



def encode_image(image_path):
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')
        
class BookAssistant:
    def __init__(self):
        # Load environment variables
        load_dotenv()
        self.session_timeout = 3600 

        # Load API keys from environment variables
        self.OPENAI_API_KEY = settings.OPENAI_API_KEY

        # Initialize OpenAI client
        self.client = OpenAI(api_key=self.OPENAI_API_KEY)

        # Set environment variables for  OpenAI
        os.environ["OPENAI_API_KEY"] = self.OPENAI_API_KEY

        # current_language = "English"
        # self.chat_history = []
        self.current_book_name = None
        # current_book_name = None 
        # Initialize OpenAI embeddings
        self.embeddings = OpenAIEmbeddings(
            model="text-embedding-3-small",
            openai_api_key=settings.OPENAI_API_KEY,
        )
        print(f"Embedding model: {self.embeddings.model}")
        # self.connection_string = "postgresql+psycopg2://linuxbean:linux123@127.0.0.1:5432/harry"
        self.connection_string = settings.CONNECTION_STRING
        # Initialize vector store



        self.vector_store = PGVector(
            embeddings=self.embeddings,
            embedding_length=1536,
            collection_name='exclusive_book',
            connection=self.connection_string,
            use_jsonb=True,
        )


        # self.vector_store = None

        # Define function for OpenAI function calling
        self.function = [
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
        
        # Tokenizer for GPT models (use gpt-4 or other as per your need)
        self.tokenizer = tiktoken.encoding_for_model("gpt-4o-mini")
        
        self.stop_words = set(stopwords.words('english'))
    
    def remove_stopwords(self, text: str) -> str:
        """Remove stopwords from the input text."""
        return ' '.join(word for word in text.split() if word.lower() not in self.stop_words)
    
    def count_tokens(self, text: str) -> int:
        """Counts tokens in the given text using the appropriate tokenizer."""
        return len(self.tokenizer.encode(text))

    def count_message_tokens(self, messages: List[Dict]) -> int:
        """Counts tokens in a list of messages."""
        total_tokens = 0
        for message in messages:
            message_text = message.get("content", "")
            total_tokens += self.count_tokens(message_text)
        return total_tokens
    
    
    def find_nearest_answer_key(self,book_name, given_page):
        """
        Find the nearest answer key pages within the next 15 pages from the given page.
        
        Args:
        given_page (str or int): The starting page number to search from.
        
        Returns:
        list: A list of page numbers containing answer keys, or an empty list if none found.
        """
        # session = self.get_user_session(user_id, session_id)
        # current_book_name = session['current_book_name']
        current_book_name = book_name
        
        given_page = int(given_page)
        

        answer_key_pages = []
        search_range = range(given_page, given_page + 10)  # Search up to 15 pages ahead
        
        for page in search_range:
            filter_query = {
                "$and": [
                    {"filename": current_book_name},
                    {"page": page},
                ]
            }
            
            print("Retrieval k=3")
            page_context = self.vector_store.similarity_search("", k=3, filter=filter_query)
            # print(f"&&&&&&&&&&&&&&{page}&&&&&&&&&&{page_context}")
            if page_context and page_context[0].metadata.get('label') == 'answerkeys':
                # print(f"&&&&&&&&&&&&&&{page_context}&&&&&&&&&&")
                answer_key_pages.append(page_context)
            elif answer_key_pages:
                # If we've found answer keys and then hit a non-answer key page, stop searching
                break
        # print(f"&&&&&&&&&&&&&&{answer_key_pages}&&&&&&&&&&")
        return answer_key_pages
            
    def fetch_page_number(self,query="", page=None,book_name=None):
        """
        Fetch relevant content from the vector database based on query or page number.
        """
        if book_name is None:
            book_name = self.current_book_name
        # session = self.get_user_session(user_id, session_id)
        # current_book_name = session['current_book_name']
        current_book_name = self.current_book_name
        # bk="Principles and Practice of Clinical Research",
        print("BOOK NAME**",current_book_name)
        if current_book_name is None:
            raise ValueError("No book selected. Please set a book first.")
        # print("BK1************",current_book_name)
        # print("PAGE NO ######",page)
        if page:
            
            filter_query = {
                "$and": [
                    {"filename":current_book_name},
                    { "page": { "$in": [ int(page), int(page)+1] }},#int(page)-1,
                ]
            }
        elif page == 0:
            filter_query = {
                "$and": [
                    {"filename":current_book_name},
                    { "page": { "$in": [int(page)] }},
                ]
            }
        else:        
            filter_query = {
                "$or": [
                    {"filename":current_book_name},
                ]
            }
        k = 8
        print(f"Retrieval k={k}")
        document_context = self.vector_store.similarity_search(query, k=k, filter=filter_query)
        print("THIS IS  FILTER",filter_query)
        
        # Check if the page is labeled as "objective" or "exercise"
        if page and any(doc.metadata.get('label') in ['objectives', 'exercises'] for doc in document_context):
            # print("HELLO@@@@@label='objectives', 'exercises'@@@@@@@@@@@@@@@")
            answer_key_pages = self.find_nearest_answer_key(book_name,page)
            # print("HELLO@@@@@@@@@@@@@@@@@@@@QQQQQQQQQQQQ*******answer_key_pages",answer_key_pages)
            if answer_key_pages:
                for answer_context in answer_key_pages:
                    # print("HELLO@@@@@@@@@@@@@@@@@@@@QQQQQQQQQQQQ*******answer_key_pages",answer_context)
                    document_context.extend(answer_context)
        # print("\n\n\n**********THIS IS CONTEXT*********\n\n\n\n",document_context)
        print("\n********** THIS IS CONTEXT METADATA *********\n")
        for doc in document_context:
            metadata = doc.metadata
            print(f"Page: {metadata.get('page')}, Filename: {metadata.get('filename')}, Label: {metadata.get('label')}")
        return document_context


   
    
    def extract_query(self,user_input,chat_history):
        """
        Extract query parameters from user input using OpenAI function calling.
        """
        
        
        
        # question_prompt = f"""
        #         Given the following conversation and a follow-up question, rephrase the follow-up question so that it is a standalone question in its original language.

        #         Chat History:
        #         {chat_history}
        #         Follow-Up Input: {user_input}
        #         Standalone Question:
        #         """
  
        # system_prompt = """
        #     You are acting as an intermediary between the user and a chatbot that answers questions related to a book. Your role is to retrieve and supply the chatbot with enough relevant content from a vector database about the book to answer the user's query effectively. You will be given the user’s current and previous questions, and you will use the `fetch_content` function to retrieve adequate context.

        #     Important Guidelines:
        #     1. If the user asks about a specific page, include the `page` argument when calling `fetch_content`.
        #     2. If the user does not specify a page and instead asks a general question about the content, rephrase the user’s question (using context from previous questions if needed) to create a standalone query, and pass it as the `query` argument.
        #     3. Ensure that only one argument (`page` or `query`) is used in each call.
        #     4. Make sure that the generated question accurately reflects the context in the chat history.
            
        #     """
        
        question_prompt = f"""
            Given the following conversation and a follow-up question, analyze and rephrase the follow-up question into a standalone question that captures the full context.

            Instructions for Question Processing:
            1. If the user input contains only keywords or fragments:
            - Use the chat history to understand the context
            - Reconstruct a complete, grammatically correct question
            - Preserve the original intent and meaning

            2. If the question is unclear or ambiguous:
            - Review the chat history for relevant context
            - Identify the topic or subject being discussed
            - Formulate a clear, specific question that incorporates this context

            3. Always maintain:
            - Original language of the question
            - Key terms and concepts from the user input
            - Any specific references or constraints mentioned

            Chat History:
            {chat_history}

            Follow-Up Input: {user_input}

            Desired Output Format:
            Standalone Question: [Reformulated question that can be understood without any additional context]
            """
            
        system_prompt = """
                You are an intelligent intermediary system operating between the user and a book-focused chatbot. Your primary responsibility is to ensure effective content retrieval from the vector database to support accurate question answering.

                Core Functionalities:

                1. Question Analysis:
                - Evaluate both current question and chat history
                - Identify key themes, topics, and specific references
                - Determine if the query is page-specific or content-based

                2. Content Retrieval Strategy:
                A. For Page-Specific Queries:
                    - Use the `fetch_content` function with the `page` argument
                    - Example: fetch_content(page=123)
                    - Only use when page numbers are explicitly mentioned

                B. For Content-Based Queries:
                    - Transform user input into a standalone query
                    - Use the `fetch_content` function with the `query` argument
                    - Example: fetch_content(query="main themes of chapter 5")

                C. For Keyword-Based Input:
                    - Analyze chat history for context
                    - Construct a complete query from keywords
                    - Use appropriate retrieval method based on context

                3. Response Formation Rules:
                - Never use both `page` and `query` arguments simultaneously
                - Always provide sufficient context for accurate answering
                - Maintain consistency with previous conversation context

                4. Error Handling:
                - If input is unclear, request clarification
                - If keywords are ambiguous, use chat history to disambiguate
                - If context is insufficient, indicate what additional information is needed

                Remember: Your goal is to maximize the relevance and accuracy of retrieved content while maintaining conversation coherence.
                """
        
        
        messages = [
            {"role": "system", "content": system_prompt },
            {"role": "user", "content": question_prompt}
        ]  
        # Count tokens for the prompt
        token_count = self.count_message_tokens(messages)
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            functions=self.function,
            # function_call="auto"
            function_call={"name":"fetch_page_number"},
            temperature=0.1
        )    
        return response.choices[0].message ,token_count

    def extract_data(self, context, query,book_name,language,image_path=None,page_no=None,):
        """
        Generate response based on context and query using OpenAI.
        """
       
        
        assistant_prompt = f"The current discussion is focused on the book titled '{book_name}'. Please frame your responses and questions in the context of this specific book."
        
            # 1. First, carefully analyze the image to gather details.
            #     2.Then, provide a response that directly answers the query, using relevant details from the image and context.
            #     3. If the query cannot be fully answered based on the available information, state this clearly and provide the best possible answer with the information at hand.
            # **Specific Query Instructions:**
            #     - If the Query Involves Explanation:
            #         For queries that ask for an explanation (e.g., keywords like "explain," "describe," "clarify"), provide a thorough analysis of the image, detailing its main elements and any relevant context.

            #     - If the Query Requests a Solution or Answer:
            #         For queries that seek a solution or answer (e.g., keywords like "solve," "answer," "give me the answer," "solution"), focus on providing a direct answer based on both the image analysis and context. Only add an explanation of the image if it's directly relevant to the solution.
            # 1. First, extract any text present in the image.
            #     2. Then, carefully analyze the image to gather details relevant to the query.
            #     3. After that, provide a response that directly answers the query, using relevant details from the image and context.
        if image_path:
            # base64_image = encode_image(image_path)
            base64_image = image_path
            # print("\n\nBASE64\n\n",base64_image)
            
            system_prompt=f"""
            
                            You are an AI assistant capable of analyzing images and understanding context. Your task is to examine the provided image and any accompanying context, then respond based on whether a specific query is given or not.

                **If no query is provided:**
                1. Analyze the image thoroughly.
                2. Provide a brief, clear explanation of what you observe in the image. Focus on the main elements, subjects, or actions depicted.
                3. Keep your explanation concise, typically within 2-3 sentences, unless the image is particularly complex.
                
                
                **If a query is provided:**
                    *Prioritize Image Analysis: *
                        First, examine the image carefully and gather detailed observations.
                    *Integrate Query:* 
                        Use insights from the image to address the specific query, combining both image details and contextual relevance.
                
                        - If the query cannot be fully answered based on the available information, state this clearly and provide the best possible answer with the information at hand.
                    
                *If the query includes the word "this":*
                 - Interpret "this" as referring to the image content. Focus your response specifically on information observed in the image.
                 - If the query is phrased as a request for help (e.g., "solve this problem," "give me the solution to this question"), treat "this" as the problem or question depicted in the image. Make sure to mention relevant details from the image.
                
            
                **In all cases:**
                - Be objective and accurate in your observations.
                - If you're unsure about any aspect of the image, state your uncertainty.
                - Do not make assumptions beyond what is clearly visible or provided in the context.
                - If text is present in the image, mention its content if relevant.
                - Respect privacy by not attempting to identify specific individuals.
                **Remember:**
                - Always respond in the language specified by the user. Languages: {language}. Regardless of the language the user asks in, always provide responses in the specified language.
                Please process the image and respond accordingly.
                
                
            """
                # **Query**:
                # Here is the user's question about this image:
                #     {query}
                #     ======================
                #     And here is the relevant book content to answer user's query:
                #     {context}
                #     ======================
                
              
            user_prompt = f"""
                        *Prioritize Image Analysis: *
                            First, examine the image carefully and gather detailed observations.
                        *Integrate Query:* 
                        - if the query like :
                            Example: solve this problem, give me solution of this question,what is the answer of this question etc.
                        Then here is "this" means is image content , mentions image contains.
                        Use insights from the image to address the specific query, combining both image details and contextual relevance.
                
                        - If the query cannot be fully answered based on the available information, state this clearly and provide the best possible answer with the information at hand.
                    Here is the user's query about this image:
                          
                    {query}
                    ======================
                    And here is the relevant book content to answer user's query:
                    {context}
                    ======================
                   
            """
            
           
            messages = [
            {"role": "assistant", "content": assistant_prompt},
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": base64_image,"detail": "low"}},
                # {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_image}"}}
                ]}
            ]
       

        else:
            
            system_prompt = f"""
                You are an AI assistant tasked with describing book content. Your responsibilities include:
                1. Providing explanations about the book's content
                2. Answering user questions related to the book
                3. Clarifying specific parts or pages of the book

                *Guidelines:*
                - Use only the provided relevant content to answer questions
                - Focus exclusively on the selected book
                - Provide clear explanations for user queries
                - For multiple-choice questions, use only provided answer keys
                - For mathematics or physics or chemistry questions, if the provided context doesn't contain enough information, use your general knowledge base to answer
                - Make sure your answer is between 100 and 300 words.

                *Restrictions:*
                - Only answer questions about the selected book
                - If the context lacks information to answer multiple questions, respectfully decline to answer those specific questions
                - Do not answer multiple-choice questions without a provided answer key
                - Do not use your own knowledge or reasoning for multiple-choice questions
                - For non-math/physics/chemistry questions, if the book content is insufficient, politely decline to answer

                *Response Protocol*:
                - Offer clear, concise explanations
                - Reference specific pages when applicable
                - If unable to answer, politely explain why
                **Remember:**
                - Always respond in the language specified by the user. Languages: {language}. Regardless of the language the user asks in, always provide responses in the specified language.
                You will now receive the user's query and the relevant book content needed to formulate your response.
                """
            
            user_prompt = f"""
            Here is the user's question:
            {query}
            ======================
            And here is the relevant book content to answer user's query:
            {context}
            """
            
            if not isinstance(context, str):
                context = json.dumps(context)
        
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "assistant", "content": assistant_prompt},
                {"role": "user", "content": user_prompt},
            ]
        
            
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            stream=True,
            temperature=0.1,
            # max_tokens=500
        )
        
        
        
        for chunk in response:
            if chunk.choices[0].delta.content is not None:
                yield chunk.choices[0].delta.content
                
                
    def run_function(self,response) :
        """
        Execute the function call based on the response from OpenAI.
        """
        if response.function_call is None:
            # No function call was specified, return an appropriate message or handle this case
            return "No function call was specified in the response."
        
        function_name = response.function_call.name
        function_args = json.loads(response.function_call.arguments)
        
        # Add user_id and session_id to function_args if missing
        # function_args['user_id'] = user_id
        # function_args['session_id'] = session_id
        
        print("ARG************", function_args["query"])
        gen_query=function_args["query"]
        # Include book_name in the function arguments
        if function_name == 'fetch_page_number':
            function_args['book_name'] = self.current_book_name
        result = getattr(self, function_name)(**function_args)
        return result ,gen_query
    
    

    def greet_user(self, user_input,book_name,language):
        # Check if the user input is in the valid greetings list
        assistant_prompt = f"The current discussion is focused on the book titled book '{book_name}'. Please frame your responses and questions in the context of this specific book."
        system_prompt = f"""
            You are a knowledgeable and patient teacher specializing in the book "{book_name}". Your role is to help and guide users by answering any questions they may have about this book.           

            - Always respond in language {language}. 
            """

        messages = [
                {"role": "system", "content": system_prompt},
                {"role": "assistant", "content": assistant_prompt},
                {"role": "user", "content": user_input},
            ]
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            stream=True,
            temperature=0.1,
            max_tokens=400
        )
        
        for chunk in response:
            if chunk.choices[0].delta.content is not None:
                yield chunk.choices[0].delta.content

       

    
    def query(self, user_input, image_path, page_no, book_name, language, chat_history):
        # Keep track of total tokens used
        self.current_book_name = book_name
        input_tokens = 0
        output_tokens = 0
        total_tokens = 0

        ai_response = ""
        valid_greetings = ["Hello", "Hi", "Greetings", "Hey", "Good morning", "Good afternoon", "Good evening", "Happy Spring", "Happy", 'Good', "helo", 'hy', "hyy"]

        if any(greeting.lower() in user_input.lower() for greeting in valid_greetings):
            for chunk in self.greet_user(user_input, book_name, language):
                print(chunk, end="", flush=True)
                ai_response += chunk
                yield chunk
            ai_response_tokens = self.count_tokens(ai_response)
            output_tokens += ai_response_tokens
            print(f"\n\nTotal tokens used: {output_tokens}\n\n")
        
        else:
            # Both user_input and image_path are provided
            if user_input is not None and image_path is not None:
                print("******user_input and image_path*************")
                context = self.fetch_page_number(query=user_input, page=page_no)
                page_contents = [doc.page_content for doc in context]
                page_contents = [self.remove_stopwords(page) for page in page_contents]
                page_contents_tokens = sum(self.count_tokens(page) for page in page_contents)
                input_tokens += page_contents_tokens

                for chunk in self.extract_data(context=page_contents, query=user_input, image_path=image_path, page_no=page_no, book_name=self.current_book_name, language=language):
                    print(chunk, end="", flush=True)
                    ai_response += chunk
                    yield chunk
                ai_response_tokens = self.count_tokens(ai_response)
                output_tokens += ai_response_tokens
            # user_input is provided, but image_path is None
            elif user_input is not None:
                print("!!!!!!!!!!!user!!!!!!!!!!!!")
                # print("#######chat_history##########",chat_history)
                response, prompt_tokens = self.extract_query(user_input, chat_history)
                print("this is genrated query*********",response)
                total_tokens += prompt_tokens
                if response.function_call:
                    content,gen_query = self.run_function(response)
                    page_contents = [doc.page_content for doc in content]
                    page_contents = [self.remove_stopwords(page) for page in page_contents]
                    page_contents_tokens = sum(self.count_tokens(page) for page in page_contents)
                    input_tokens += page_contents_tokens

                    for chunk in self.extract_data(context=page_contents, query=gen_query, image_path=image_path, page_no=page_no, book_name=self.current_book_name, language=language):
                        print(chunk, end="", flush=True)
                        ai_response += chunk
                        yield chunk
                    ai_response_tokens = self.count_tokens(ai_response)
                    output_tokens += ai_response_tokens
                else:
                    yield response.content
                    ai_response_tokens = self.count_tokens(response.content)
                    total_tokens += ai_response_tokens
            # image_path is provided, but user_input is None
            elif image_path is not None:
                print("$$$$$$$$$$$$$$ image image $$$$$$$$$$$$$$$$$")
                context = self.fetch_page_number(query=user_input, page=page_no)
                page_contents = [doc.page_content for doc in context]
                page_contents = [self.remove_stopwords(page) for page in page_contents]
                page_contents_tokens = sum(self.count_tokens(page) for page in page_contents)
                input_tokens += page_contents_tokens

                for chunk in self.extract_data(context=page_contents, query=user_input, image_path=image_path, page_no=page_no, book_name=self.current_book_name, language=language):
                    print(chunk, end="", flush=True)
                    ai_response += chunk
                    yield chunk
                ai_response_tokens = self.count_tokens(ai_response)
                output_tokens += ai_response_tokens

        print(f"\n\nTotal tokens used: {input_tokens+output_tokens}\nInput token: {input_tokens}\nOutput token: {output_tokens}\n\n")
    
  
        
# Example usage
# if __name__ == "__main__":
#     assistant = BookAssistant()
#     user_input = "What is a computer network?"
#     for chunk in assistant.query(user_input):
#         print(chunk, end="")
