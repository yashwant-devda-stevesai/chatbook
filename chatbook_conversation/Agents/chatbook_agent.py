import os
from dotenv import load_dotenv
from openai import OpenAI
import json
from .tools import function_calling_tool, remove_stopwords, count_message_tokens, count_tokens, find_nearest_answer_key, \
    fetch_page_number, run_function
from .system_prompts import  EXTRACT_QUERY_SYSTEM_PROMPT

load_dotenv()


class BookAssistant:

    def __init__(self):

        self.session_timeout = 3600
        self.OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
        self.client = OpenAI(api_key=self.OPENAI_API_KEY)
        self.current_book_name = None

    def extract_query(self, user_input, chat_history):
        """
        Extract query parameters from user input using OpenAI function calling.
        """

        question_prompt = f"""
                Given the following conversation and a follow-up question, rephrase the follow-up question so that it is a standalone question in its original language.
                Chat History:
                {chat_history}
                Follow-Up Input: {user_input}
                Standalone Question:
                """
        messages = [
            {"role": "system", "content": EXTRACT_QUERY_SYSTEM_PROMPT},
            {"role": "user", "content": question_prompt}
        ]

        token_count = count_message_tokens(messages)
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            functions=function_calling_tool,
            # function_call="auto"
            function_call={"name": "fetch_page_number"},
            temperature=0.1
        )
        return response.choices[0].message, token_count

    def extract_data(self, context, query, book_name, language, image_path=None, page_no=None, ):
        """
        Generate response based on context and query using OpenAI.
        """

        assistant_prompt = f"The current discussion is focused on the book titled '{book_name}'. Please frame your responses and questions in the context of this specific book."

        if image_path:
            base64_image = image_path

            system_prompt = f"""
            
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
                
                
                
            """

            user_prompt = f"""
                    Here is the user's query about this image:
                          
                    {query}
                    ======================
                    And here is the relevant book content to answer user's query:
                    {context}
                    ======================
                    **Remember:**
                - Always respond in the language specified by the user. Languages: {language}. Regardless of the language the user asks in, always provide responses in the specified language.
                Please process the image and respond accordingly.
                   
            """

            messages = [
                {"role": "assistant", "content": assistant_prompt},
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": [
                    {"type": "text", "text": user_prompt},
                    {"type": "image_url", "image_url": {"url": base64_image, "detail": "low"}},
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
                - Do not include page references or page citations in your answer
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

    def greet_user(self, user_input, book_name, language):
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
        input_tokens = 0
        output_tokens = 0
        total_tokens = 0

        ai_response = ""
        valid_greetings = ["Hello", "Hi", "Greetings", "Hey", "Good morning", "Good afternoon", "Good evening",
                           "Happy Spring", "Happy", 'Good', "helo", 'hy', "hyy"]

        if any(greeting.lower() in user_input.lower() for greeting in valid_greetings):
            for chunk in self.greet_user(user_input, book_name, language):
            
                ai_response += chunk
                yield chunk
            ai_response_tokens = count_tokens(ai_response)
            output_tokens += ai_response_tokens
            

        else:
            # Both user_input and image_path are provided
            if user_input is not None and image_path is not None:
               
                context = fetch_page_number(query=user_input, page=page_no)
                page_contents = [doc.page_content for doc in context]
                page_contents = [remove_stopwords(page) for page in page_contents]
                page_contents_tokens = sum(count_tokens(page) for page in page_contents)
                input_tokens += page_contents_tokens

                for chunk in self.extract_data(context=page_contents, query=user_input, image_path=image_path,
                                               page_no=page_no, book_name=self.current_book_name, language=language):
                  
                    ai_response += chunk
                    yield chunk
                ai_response_tokens = count_tokens(ai_response)
                output_tokens += ai_response_tokens
            # user_input is provided, but image_path is None
            elif user_input is not None:
            
                
                response, prompt_tokens = self.extract_query(user_input, chat_history)
               
                total_tokens += prompt_tokens
                if response.function_call:
                    content, gen_query = run_function(response, book_name)
                    page_contents = [doc.page_content for doc in content]
                    page_contents = [remove_stopwords(page) for page in page_contents]
                    page_contents_tokens = sum(count_tokens(page) for page in page_contents)
                    input_tokens += page_contents_tokens

                    for chunk in self.extract_data(context=page_contents, query=gen_query, image_path=image_path,
                                                   page_no=page_no, book_name=self.current_book_name,
                                                   language=language):
                       
                        ai_response += chunk
                        yield chunk
                    ai_response_tokens = count_tokens(ai_response)
                    output_tokens += ai_response_tokens
                else:
                    yield response.content
                    ai_response_tokens = count_tokens(response.content)
                    total_tokens += ai_response_tokens
            # image_path is provided, but user_input is None
            elif image_path is not None:
               
                context = fetch_page_number(query=user_input, page=page_no)
                page_contents = [doc.page_content for doc in context]
                page_contents = [remove_stopwords(page) for page in page_contents]
                page_contents_tokens = sum(count_tokens(page) for page in page_contents)
                input_tokens += page_contents_tokens

                for chunk in self.extract_data(context=page_contents, query=user_input, image_path=image_path,
                                               page_no=page_no, book_name=self.current_book_name, language=language):
                    
                    ai_response += chunk
                    yield chunk
                ai_response_tokens = count_tokens(ai_response)
                output_tokens += ai_response_tokens

        print(
            f"\n\nTotal tokens used: {input_tokens + output_tokens}\nInput token: {input_tokens}\nOutput token: {output_tokens}\n\n")
