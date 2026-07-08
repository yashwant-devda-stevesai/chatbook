from dotenv import load_dotenv
from chatbook_conversation.Agents.agents import IntentClassifierAgent
import json
load_dotenv()


def test_intent_classifier_agent():
    classifier = IntentClassifierAgent()
    completion = classifier.run_agent("""on which page number the  given question is present""")
    print(json.loads(completion.choices[0].message.content))


test_intent_classifier_agent()

# import unittest
# import json
# from dotenv import load_dotenv
# from chatbook_conversation.Agents.agents import IntentClassifierAgent

# # Load environment variables
# load_dotenv()

# class TestIntentClassifierAgent(unittest.TestCase):
#     def test_intent_classifier_agent(self):
#         classifier = IntentClassifierAgent()
#         completion = classifier.run_agent("on which page number the given question is present")
#         response_content = completion.choices[0].message.content
#         parsed_response = json.loads(response_content)
#         print(parsed_response)
#         self.assertIn("intent", parsed_response, "Response should contain 'intent'.")
#         self.assertIn("current_page_no", parsed_response, "Response should contain 'current_page_no'.")
#         self.assertIsInstance(parsed_response["intent"], str, "'intent' should be a string.")
#         self.assertIsInstance(parsed_response["current_page_no"], int, "'current_page_no' should be an integer.")

# # Run the test
# if __name__ == "__main__":
#     unittest.main()
