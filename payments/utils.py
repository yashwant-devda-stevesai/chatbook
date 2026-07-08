
# utils.py


from django.conf import settings
from django.utils import timezone
import json
import base64
import hashlib
import requests
from datetime import timedelta
from .models import PaymentTransaction, PaymentInitiation, PaymentInstrument, Subscription

class PhonePeUtils:
    @staticmethod
    def generate_checksum(payload, salt_key):
        """Generate checksum for PhonePe API"""
        if isinstance(payload, str):
            payload_str = payload  # Callback verification
        else:
            payload_str = json.dumps(payload, separators=(',', ':'))
            payload_str = base64.b64encode(payload_str.encode()).decode()
        
        checksum_str = f"{payload_str}/pg/v1/pay{salt_key}" if not isinstance(payload, str) else f"{payload}{salt_key}"
        return hashlib.sha256(checksum_str.encode()).hexdigest()

    @staticmethod
    def calculate_subscription_end_date(duration):
        """Calculate subscription end date based on duration"""
        today = timezone.now().date()
        if duration == 'MONTHLY':
            return today + timedelta(days=30)
        elif duration == 'YEARLY':
            return today + timedelta(days=365)
        return today

    @staticmethod
    def generate_payment_url(user, amount, transaction_id, subscription_data=None):
        """Generate PhonePe payment URL and create payment initiation record"""
        try:
            payload = {
                "merchantId": settings.PHONEPAY_MERCHANT_ID,
                "merchantTransactionId": str(transaction_id),
                "merchantUserId": f"MUID{user.id}_{transaction_id[:8]}",
                "amount": int(amount * 100),
                "redirectUrl": settings.PHONEPAY_REDIRECT_URL ,
                # "redirectUrl": settings.PHONEPAY_REDIRECT_URL + f"?transaction_id={transaction_id}",
                "redirectMode": "POST",
                "callbackUrl": settings.PHONEPAY_CALLBACK_URL,
                "mobileNumber": "",
                "paymentInstrument": {"type": "PAY_PAGE"}
            }

            base64_payload = base64.b64encode(json.dumps(payload, separators=(',', ':')).encode()).decode()
            checksum = PhonePeUtils.generate_checksum(payload, settings.PHONEPAY_SALT_KEY)
            
            headers = {
                "Content-Type": "application/json",
                "X-VERIFY": f"{checksum}###{settings.PHONEPAY_SALT_INDEX}"
            }
            pay_api_url=f"{settings.PHONEPAY_API_URL}/pay"
            response = requests.post(pay_api_url, json={"request": base64_payload}, headers=headers, verify=True)
            response_data = response.json()

            if response_data.get('success'):
                # Create payment initiation record
                payment_initiation = PaymentInitiation.objects.create(
                    user=user,
                    merchant_id=settings.PHONEPAY_MERCHANT_ID,
                    merchant_transaction_id=transaction_id,
                    redirect_url=response_data['data']['instrumentResponse']['redirectInfo']['url'],
                    redirect_method=response_data['data']['instrumentResponse']['redirectInfo']['method'],
                    amount=amount,
                )
                
                # Create payment transaction record
                transaction = PaymentTransaction.objects.create(
                    user=user,
                    success=False,
                    code=response_data['code'],
                    message=response_data['message'],
                    merchant_id=settings.PHONEPAY_MERCHANT_ID,
                    merchant_transaction_id=transaction_id,
                    amount=amount,
                    state='PENDING'
                )

                # Create or update subscription with pending status if subscription data is provided
                if subscription_data:
                    subscription = Subscription.objects.create(
                        profile=user,
                        book_id=subscription_data['book_id'],
                        plan_type=subscription_data['plan_type'],
                        duration=subscription_data['duration'],
                        price=amount,
                        merchant_transaction_id=transaction_id,
                        payment_status='PENDING',
                        end_date=PhonePeUtils.calculate_subscription_end_date(subscription_data['duration'])
                    )
                
                return {'success': True, 'payment_url': payment_initiation.redirect_url, 'transaction': transaction}
            
            return {'success': False, 'error': response_data.get('message', 'Payment initiation failed')}

        except Exception as e:
            return {'success': False, 'error': str(e)}

    @staticmethod
    def verify_callback(request_data, x_verify_header):
        """Verify PhonePe callback authenticity and update transaction and subscription"""
        try:
            if not x_verify_header:
                return {'success': False, 'error': 'Missing X-VERIFY header'}

            base64_response = request_data['response']
            decoded_data = json.loads(base64.b64decode(base64_response).decode())
            
            calculated_checksum = PhonePeUtils.generate_checksum(base64_response, settings.PHONEPAY_SALT_KEY)
            received_checksum = x_verify_header.split('###')[0]
            
            if calculated_checksum != received_checksum:
                return {'success': False, 'error': 'Checksum verification failed'}
            
            merchant_transaction_id = decoded_data['data']['merchantTransactionId']
            
            # Update transaction
            transaction = PaymentTransaction.objects.get(merchant_transaction_id=merchant_transaction_id)
            transaction.success = decoded_data['success']
            transaction.code = decoded_data['code']
            transaction.message = decoded_data['message']
            transaction.transaction_id = decoded_data['data'].get('transactionId')
            transaction.state = decoded_data['data'].get('state', 'FAILED')
            transaction.response_code = decoded_data['data'].get('responseCode')
            transaction.response_code_description = decoded_data['data'].get('responseCodeDesc')

            # Update payment instrument
            payment_instrument_data = decoded_data['data'].get('paymentInstrument')
            if payment_instrument_data:
                PaymentInstrument.objects.update_or_create(
                    transaction=transaction,
                    defaults={
                        'user': transaction.user,
                        'type': payment_instrument_data['type'],
                        **{k: v for k, v in payment_instrument_data.items() if k != 'type' and hasattr(PaymentInstrument, k)}
                    }
                )
            
            transaction.save()

            # Update subscription if exists
            try:
                subscription = Subscription.objects.get(merchant_transaction_id=merchant_transaction_id)
                if transaction.state == 'COMPLETED':
                    subscription.payment_status = 'SUCCESS'
                elif transaction.state == 'FAILED':
                    subscription.payment_status = 'FAILED'
                else:
                    subscription.payment_status = 'PENDING'
                subscription.save()
            except Subscription.DoesNotExist:
                pass

            return {'success': True, 'transaction': transaction}
        
        except Exception as e:
            return {'success': False, 'error': str(e)}


    @staticmethod
    def check_payment_status(merchant_transaction_id):
        """
        Check payment status via PhonePe API
        
        Args:
            merchant_transaction_id (str): Unique merchant transaction ID
        
        Returns:
            dict: Payment status details
        """
        try:
            # Prepare the URL with merchant ID and transaction ID
            url = f"{settings.PHONEPAY_API_URL}/status/{settings.PHONEPAY_MERCHANT_ID}/{merchant_transaction_id}"
            
            # Generate X-VERIFY header
            checksum_str = f"/pg/v1/status/{settings.PHONEPAY_MERCHANT_ID}/{merchant_transaction_id}{settings.PHONEPAY_SALT_KEY}"
            x_verify = f"{hashlib.sha256(checksum_str.encode()).hexdigest()}###{settings.PHONEPAY_SALT_INDEX}"
            
            # Prepare headers
            headers = {
                "accept": "application/json",
                "Content-Type": "application/json",
                "X-VERIFY": x_verify
            }
            
            # Make the API request
            response = requests.get(url, headers=headers, verify=True)
            response_data = response.json()
            
            # Process the response
            if response_data.get('success'):
                decoded_data = base64.b64decode(response_data['data']['response']).decode()
                payment_data = json.loads(decoded_data)
                
                # Update or create transaction record
                transaction, created = PaymentTransaction.objects.update_or_create(
                    merchant_transaction_id=merchant_transaction_id,
                    defaults={
                        'success': response_data['success'],
                        'code': response_data['code'],
                        'message': response_data['message'],
                        'state': payment_data.get('data', {}).get('state', 'UNKNOWN'),
                        'transaction_id': payment_data.get('data', {}).get('transactionId')
                    }
                )
                
                # Update subscription if exists
                try:
                    subscription = Subscription.objects.get(merchant_transaction_id=merchant_transaction_id)
                    
                    if transaction.state == 'COMPLETED':
                        subscription.payment_status = 'SUCCESS'
                        subscription.is_active = True
                        subscription.save()
                except Subscription.DoesNotExist:
                    pass
                
                return {
                    'success': True, 
                    'transaction_id': transaction.transaction_id,
                    'state': transaction.state,
                    'payment_details': payment_data
                }
            
            return {'success': False, 'error': response_data.get('message', 'Payment status check failed')}
        
        except Exception as e:
            return {'success': False, 'error': str(e)}
        
   