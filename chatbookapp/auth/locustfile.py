from locust import HttpUser, TaskSet, task, between
import random
import string
import json

# Utility to generate random emails
def random_email():
    return f"{''.join(random.choices(string.ascii_lowercase, k=8))}@example.com"

# Utility to generate random usernames
def random_username():
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))

class RegisterTasks(TaskSet):

    @task
    def register_user(self):
        # Generate random user data
        username = random_username()
        email = random_email()
        password = "REPLACE_WITH_STRONG_PASSWORD"

        payload = {
            "username": username,
            "email": email,
            "password": password
        }

        # Make the POST request to the Register endpoint
        with self.client.post("/askpdf/api/auth/register", json=payload, catch_response=True) as response:
            if response.status_code == 201:
                response.success()
                # Extract email to use for OTP verification
                email = payload['email']
                otp_payload = {
                    "email": email,
                    "otp_code": "1234"  # Replace with actual OTP if required
                }
                # Test Verify OTP endpoint
                self.verify_otp(otp_payload)
            else:
                response.failure(f"Failed with status code {response.status_code}")

    def verify_otp(self, otp_payload):
        with self.client.post("/askpdfapi/auth/verify-otp", json=otp_payload, catch_response=True) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Failed OTP verification with status code {response.status_code}")

class UserBehavior(HttpUser):
    tasks = [RegisterTasks]
    wait_time = between(1, 5)  # Wait between 1 and 5 seconds between requests
