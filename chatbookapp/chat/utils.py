# utils.py
import base64
import json
import hashlib
from django.conf import settings
import requests


class PhonePeUtils:
    @staticmethod
    def generate_checksum(payload, salt_key):
        # Convert payload to string and encode
        payload_str = json.dumps(payload, separators=(',', ':'))
        encoded_payload = base64.b64encode(payload_str.encode()).decode()
        
        # Generate checksum string
        checksum_str = f"{encoded_payload}/pg/v1/pay{salt_key}"
        # Generate SHA256 hash
        return hashlib.sha256(checksum_str.encode()).hexdigest()

    @staticmethod
    def generate_payment_url(amount, transaction_id):
        payload = {
            "merchantId": settings.PHONEPAY_MERCHANT_ID,
            "merchantTransactionId": str(transaction_id),
            "merchantUserId": "MUID" + str(transaction_id)[:8],
            "amount": int(amount * 100),  # Convert to paisa
            "redirectUrl": f"http://127.0.0.1:8000/payment/success/?transaction_id={transaction_id}",
            "redirectMode": "POST",
            "callbackUrl": f"https://355a-106-219-86-239.ngrok-free.app/payment/callback/",
            "mobileNumber": "9999999999",  # Optional: Add customer mobile
            "paymentInstrument": {
                "type": "PAY_PAGE"
            }
        }

        # Generate base64 encoded payload
        base64_payload = base64.b64encode(json.dumps(payload, separators=(',', ':')).encode()).decode()
        
        # Generate checksum
        checksum = PhonePeUtils.generate_checksum(payload, settings.PHONEPAY_SALT_KEY)
        
        # Prepare headers with X-VERIFY
        headers = {
            "Content-Type": "application/json",
            "X-VERIFY": f"{checksum}###{settings.PHONEPAY_SALT_INDEX}"
        }

        # PhonePe API URL
        api_url = "https://api-preprod.phonepe.com/apis/pg-sandbox/pg/v1/pay"
        
        # Make the request
        response = requests.post(
            api_url,
            json={
                "request": base64_payload
            },
            headers=headers,
            verify=True
        )
        
        return response.json()
   
   