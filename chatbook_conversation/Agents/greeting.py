


def greet_user(user_input,book_name,language):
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
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        stream=True,
        temperature=0.1,
        max_tokens=400
    )
    
    for chunk in response:
        if chunk.choices[0].delta.content is not None:
            yield chunk.choices[0].delta.content

       