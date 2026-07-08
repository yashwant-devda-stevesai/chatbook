import os
import time
import json
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# We use a simple local evaluator, but this can be integrated with `ragas` library
# pip install ragas
# from ragas import evaluate
# from ragas.metrics import faithfulness, answer_relevancy, context_precision

class RAGEvaluator:
    def __init__(self, endpoint="http://127.0.0.1:8000/api/conversation/"):
        self.endpoint = endpoint
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('TEST_USER_JWT_TOKEN', 'YOUR_TOKEN_HERE')}"
        }

    def evaluate_test_set(self, test_cases, book_name):
        print(f"Starting Evaluation on {len(test_cases)} questions for book '{book_name}'...")
        results = []
        
        for idx, test in enumerate(test_cases):
            print(f"\nEvaluating Q{idx+1}: {test['question']}")
            start_time = time.time()
            
            payload = {
                "message": test['question'],
                "book_name": book_name,
                "chat_history": "[]"
            }
            
            try:
                # Assuming the endpoint is using StreamingHttpResponse as per views.py
                response = requests.post(self.endpoint, json=payload, headers=self.headers, stream=True)
                
                full_response = ""
                for line in response.iter_lines():
                    if line:
                        decoded_line = line.decode('utf-8')
                        if decoded_line.startswith("data: "):
                            data = json.loads(decoded_line[6:])
                            full_response += data.get("content", "")
                
                latency = round(time.time() - start_time, 2)
                
                # Check for hallucinations / grounding
                is_hallucinated = "I cannot find the answer" in full_response
                has_citation = "[Page" in full_response
                
                # Simple exact match check for the answer (Ragas does this via LLMs)
                exact_match = any(str(ans).lower() in full_response.lower() for ans in test['expected_answers'])

                result = {
                    "question": test['question'],
                    "expected": test['expected_answers'],
                    "actual": full_response,
                    "latency_sec": latency,
                    "found_in_context": not is_hallucinated,
                    "cited_page": has_citation,
                    "exact_match": exact_match
                }
                results.append(result)
                print(f"Result: Match={exact_match}, Latency={latency}s, Citation={has_citation}")
                
            except Exception as e:
                print(f"Error evaluating Q{idx+1}: {e}")
                
        self.print_summary(results)

    def print_summary(self, results):
        if not results:
            return
            
        total = len(results)
        matches = sum(1 for r in results if r["exact_match"])
        citations = sum(1 for r in results if r["cited_page"])
        avg_latency = sum(r["latency_sec"] for r in results) / total
        
        print("\n" + "="*40)
        print("EVALUATION SUMMARY")
        print("="*40)
        print(f"Total Questions Evaluated: {total}")
        print(f"Exact Match Rate (Recall): {round((matches/total)*100, 2)}%")
        print(f"Citation Rate (Grounding): {round((citations/total)*100, 2)}%")
        print(f"Average Latency: {round(avg_latency, 2)}s")
        print("="*40)


if __name__ == "__main__":
    # Gold standard test set
    test_cases = [
        {
            "question": "What is the formula for kinetic energy?",
            "expected_answers": ["1/2 mv^2", "0.5 mv^2"]
        },
        {
            "question": "State Newton's third law of motion.",
            "expected_answers": ["equal and opposite reaction", "every action"]
        }
    ]
    
    # Run the evaluator
    evaluator = RAGEvaluator()
    evaluator.evaluate_test_set(test_cases, book_name="hc-verma-concepts-of-physics-2")
