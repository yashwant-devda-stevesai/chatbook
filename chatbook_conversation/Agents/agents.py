from chatbook_conversation.Agents.agent import OpenAIAgents
from chatbook_conversation.Agents.system_prompts import HOST_AGENT,INTENT_CLASSIFIER_AGENT
from logger import get_app_logger
LOG = get_app_logger("conversation")

class HostAgent(OpenAIAgents):

    def run_agent(self, user_input,model="gpt-4o-mini", history = None,context=None,book_name=None, author_name=None,image_path=None,language=None):
       
        system_prompt = HOST_AGENT.format(
            book_name=book_name or "Unknown Book",
            author_name=author_name or "Unknown Author"
        )
        if context and len(context) > 0:
            system_prompt += "\n\nCRITICAL INSTRUCTION: Context is provided. You MUST treat this query as book-related. NEVER return generic responses like 'Please ask a question related to the book'."
        
        LOG.debug(f"book_name: {book_name}, author_name: {author_name}, Formatted HOST_AGENT prompt: {system_prompt}")
        
        return self.run(user_input=user_input,
                        system_prompt=system_prompt,
                        model=model,
                        history=history,
                        context=context,
                        image_path=image_path,
                        language=language
                        )


class IntentClassifierAgent(OpenAIAgents):

    def run_agent(self,user_input,model="gpt-4o-mini",history= None): 
        intent = self.run(
            user_input= user_input,
            history=history,
            system_prompt=INTENT_CLASSIFIER_AGENT,
            model=model,
            stream=False,
            response_format={"type": "json_object"}
            
        )
        return intent

