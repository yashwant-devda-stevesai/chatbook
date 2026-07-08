from django.shortcuts import render

# Create your views here.
import base64
import hashlib
import json
import requests
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import PaymentTransactionp2
import os
from chatbookapp.models import Book, Subscription, Profile,Book
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
import base64
import hashlib
import json
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from celery import shared_task
from datetime import timedelta 
import time
from django.utils import timezone
from dateutil.relativedelta import relativedelta 
from background_task import background

class PaymentInitiateView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]


    def post(self, request, *args, **kwargs):
        print("Payment Initiate View Called")
        print("Request Data Keys:", list(request.data.keys()))
        try:
            # Get authenticated user (Profile instance)
            user = request.user
            print(f"Authenticated user: {user.email} (ID: {user.user_id})")
            
            # Get data from frontend
            data = request.data
            amount = data.get("amount")  # In rupees
            book_id = data.get("book_id")     
            plan = data.get("plan")
            duration = data.get("duration")   # for duration          


            if not amount:
                return Response({
                    "status": "error",
                    "message": "Amount is required"
                }, status=status.HTTP_400_BAD_REQUEST)
                
            if not plan:
                return Response({
                    "status": "error",
                    "message": "plan is required"
                }, status=status.HTTP_400_BAD_REQUEST)
            

            book_obj = None
            if book_id:
                try:
                    book_obj = Book.objects.get(id=book_id)
                except Book.DoesNotExist:
                    return Response({
                        "status": "error",
                        "message": "Invalid book_id"
                    }, status=status.HTTP_400_BAD_REQUEST)


            # Backend-generated fields (these should be configured in your settings or environment)
            merchant_id = os.getenv("MERCHANT_ID") # Replace with your actual merchant ID (UAT for testing)
            merchant_transaction_id = f"MT{int(time.time()*1000)}"  # Unique transaction ID
            merchant_user_id = str(user.user_id)
            callback_url = os.getenv("CALLBACK_URL") # Your callback URL https://www.stevesailab.site/
            mobile_number = os.getenv("MOBILE_NUMBER") # Can be dynamic or default
            payment_instrument = {"type": "PAY_PAGE"}  # Fixed for this example
            
            amount_in_paise = amount*100
            # Prepare payload for PhonePe
            payload = {
                "merchantId": merchant_id,
                "merchantTransactionId": merchant_transaction_id,
                "merchantUserId": merchant_user_id,
                "amount": amount_in_paise,
                "callbackUrl": callback_url,
                "mobileNumber": mobile_number,
                "paymentInstrument": payment_instrument
            }

            # Convert payload to JSON string and encode in Base64
            payload_str = json.dumps(payload)
            base64_payload = base64.b64encode(payload_str.encode()).decode()

           
            SALT_KEY= os.getenv("SALT_KEY")
            SALT_INDEX=os.getenv("SALT_INDEX")
            
            PAY_API_PATH = "/pg/v1/pay"

            string_to_hash = base64_payload + PAY_API_PATH + SALT_KEY

            # # Calculate checksum
            # string_to_hash = base64_payload + "/pg/v1/pay" + SALT_KEY
            checksum = hashlib.sha256(string_to_hash.encode()).hexdigest() + "###" + str(SALT_INDEX)

            # Save transaction to database (optional, for tracking)
            print("amount",amount)
            transaction = PaymentTransactionp2.objects.create(
                merchant_transaction_id=merchant_transaction_id,
                merchant_id=merchant_id,
                merchant_user_id=merchant_user_id,
                amount=amount,
                status="Pending",
                user=user,
                
                book=book_obj,
                # subscription_plan=plan, 
                duration=duration ,    # for duration
                plan =plan
               
            )
            print("checksum", checksum)
            print("merchantTransactionId", merchant_transaction_id)
            # Return payload and checksum to frontend
            return Response({
                "status": "success",
                "payload": base64_payload,  # Base64-encoded payload
                "checksum": checksum,       # Checksum for verification
                "merchantTransactionId": merchant_transaction_id  # For reference
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            

class PaymentCallbackView(APIView):
    def post(self, request, *args, **kwargs):
        print("Payment Callback View Called")
        try:
            # Log the incoming request for debugging
            print("Received callback keys from PhonePe:", list(request.data.keys()))
            print("Headers:", dict(request.headers))

            # Get callback data from PhonePe
            callback_data = request.data
            base64_payload = callback_data.get("response")

            if not base64_payload:
                return Response({
                    "status": "error",
                    "message": "No response payload provided"
                }, status=status.HTTP_400_BAD_REQUEST)

            # Decode Base64 payload
            try:
                payload = json.loads(base64.b64decode(base64_payload).decode())
                print("Decoded Payload Metadata:", {"keys": list(payload.keys()), "has_data": bool(payload.get("data"))})
            except (base64.binascii.Error, json.JSONDecodeError) as e:
                print("Payload Decoding Error:", str(e))
                return Response({
                    "status": "error",
                    "message": f"Invalid payload format: {str(e)}"
                }, status=status.HTTP_400_BAD_REQUEST)

            # PhonePe credentials
            SALT_KEY= os.getenv("SALT_KEY")
            SALT_INDEX=os.getenv("SALT_INDEX")

            # Get received full checksum from X-VERIFY header (full value)
            received_checksum = request.headers.get("X-VERIFY", "")
            print("Received X-VERIFY:", received_checksum)

            # Calculate expected checksum
            string_to_hash = base64_payload + SALT_KEY  # No ENDPOINT for callbacks
            calculated_checksum = hashlib.sha256(string_to_hash.encode()).hexdigest()
            calculated_checksum_with_index = calculated_checksum + "###" + str(SALT_INDEX)
            print("String to Hash:", string_to_hash)
            print("Calculated Checksum:", calculated_checksum)
            print("Calculated Checksum with Index:", calculated_checksum_with_index)

            # Compare checksums (fix logic: match either)
            if received_checksum not in [calculated_checksum, calculated_checksum_with_index]:
                print("Checksum mismatch: Received %s, Calculated %s, Calculated with Index %s", 
                      received_checksum, calculated_checksum, calculated_checksum_with_index)
                return Response({
                    "status": "error",
                    "message": "Invalid checksum"
                }, status=status.HTTP_400_BAD_REQUEST)
            else:
                print("Checksum verified successfully")

            print("Extracting transaction details...")
            data = payload.get("data", {})  # Access the nested "data" object
            merchant_transaction_id = data.get("merchantTransactionId")
            print("Merchant Transaction ID:", merchant_transaction_id)
            if not merchant_transaction_id:
                print("No merchantTransactionId found in payload['data']")
                return Response({
                    "status": "error",
                    "message": "No merchantTransactionId in payload"
                }, status=status.HTTP_400_BAD_REQUEST)

            # Map PhonePe status to your internal status
            print("Mapping PhonePe status...")
            phonepe_status = payload.get("code", "").upper()
            status_mapping = {
                "PAYMENT_SUCCESS": "Successful",
                "PAYMENT_FAILURE": "Failed",
                "PENDING": "Pending",
                "CANCELLED": "Failed",
                "PAYMENT_ERROR": "Failed",
                "TIMEOUT": "Failed",
                "INVALID_REQUEST": "Failed",
                "INVALID_MERCHANT": "Failed",
                "INVALID_CHECKSUM": "Failed",
            }
            internal_status = status_mapping.get(phonepe_status, "Unknown")
            print("PhonePe Status:", phonepe_status, "Mapped Internal Status:", internal_status)

            # Update or create transaction in database
            print("Attempting database update for", merchant_transaction_id)
            try:
                transaction, created = PaymentTransactionp2.objects.update_or_create(
                    merchant_transaction_id=merchant_transaction_id,
                    defaults={
                        "status": internal_status,
                        "callback_received": True,
                        "merchant_id": data.get("merchantId", os.getenv("MERCHANT_ID")),
                        "merchant_user_id": data.get("merchantUserId", f"MUID{transaction.user.id}")

                    }
                )
                print("Updated transaction %s with status %s", merchant_transaction_id, internal_status)
            except Exception as e:
                print("Database update failed for %s: %s", merchant_transaction_id, str(e))
                raise  # Re-raise to ensure outer except catches and logs it

        # Create or update subscription for successful payment
            if internal_status == "Successful":
                print("1")
                try:
                    profile = transaction.user
                    book = transaction.book

                    if not book or not profile:
                        print("Missing profile or book on transaction; skipping subscription creation")
                        return Response({
                            "status": "error",
                            "message": "Missing profile or book on transaction"
                        }, status=status.HTTP_400_BAD_REQUEST)

                    # print(f"Creating subscription for profile: {profile.user.email}, book_id: {book.id}")
                    duration = transaction.duration or "MONTHLY"
                    start_date = timezone.now().date()
                    if duration.upper() == "MONTHLY":
                        end_date = start_date + relativedelta(months=1)
                    elif duration.upper() == "YEARLY":
                        end_date = start_date + relativedelta(years=1)
                    else:
                        print(f"Invalid duration {duration}; defaulting to start_date")
                        end_date = start_date

                    price = transaction.amount
                    plan = transaction.plan
                    print("2")
                    # Delete existing subscriptions and create new one in a transaction
                    deleted_count = Subscription.objects.filter(
                        profile=profile,
                        book=book
                    ).delete()[0]
                    if deleted_count > 0:
                        print(f"Deleted {deleted_count} existing subscription(s) for profile {profile.id}, book_id {book.id}")
                    print("3")
                    # Create new subscription
                    subscription = Subscription.objects.create(
                        profile=profile,
                        book=book,
                        duration=duration.upper(),
                        start_date=start_date,
                        end_date=end_date,
                        price=price,
                        merchant_transaction_id=transaction.merchant_transaction_id,
                        payment_status="SUCCESS",
                        plan_type=plan
                    )
                    print(f"Created subscription ID {subscription.id} for profile {profile.id}, book_id {book.id}, plan {plan}")
                    print("4")
                    # Return success response for subscription creation
                    print("Subscription created successfully")
                    return Response({
                        "status": "success",
                        "message": "Subscription created successfully"
                    }, status=status.HTTP_200_OK)

                except Exception as e:
                    print(f"Failed to create subscription for profile {profile.id}, book_id {book.id}: {str(e)}")
                    return Response({
                        "status": "error",
                        "message": f"Failed to create subscription: {str(e)}"
                    }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            else:
                print(f"Payment status is {internal_status}; skipping subscription creation")
                return Response({
                    "status": "success",
                    "message": f"Callback processed, but subscription not created due to status: {internal_status}"
                }, status=status.HTTP_200_OK)

        except Exception as e:
            print(f"Callback processing failed: {str(e)}")
            return Response({
                "status": "error",
                "message": f"Server error: {str(e)}"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from .models import PaymentTransactionp2, Subscription
from django.conf import settings

class PaymentStatusCheckView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        print("Payment Status Check View Called")
        merchant_transaction_id = request.query_params.get("merchantTransactionId")
        print(f"Requested merchantTransactionId: {merchant_transaction_id}")

        # Validate input
        if not merchant_transaction_id:
            print("Missing merchantTransactionId")
            return Response({
                "apiStatus": "error",
                "message": "merchantTransactionId is required"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Check local database
        print("Checking local database...")
        try:
            transaction = PaymentTransactionp2.objects.get(
                merchant_transaction_id=merchant_transaction_id,
                user=request.user
            )
            print(f"Found transaction: status={transaction.status}, callback_received={transaction.callback_received}, retry_count={transaction.retry}")

            # Base response with transaction details
            response_data = {
                "subscriptionDetails": {
                    "merchantTransactionId": transaction.merchant_transaction_id,
                    "Order_ID": transaction.id,
                    "paymentStatus": transaction.status
                }
            }

            return Response(response_data, status=status.HTTP_200_OK)

        except PaymentTransactionp2.DoesNotExist:
            print(f"No transaction found in database for {merchant_transaction_id}")
            return Response({
                "apiStatus": "error",
                "message": "No transaction found for this merchantTransactionId or user",
                "source": "database"
            }, status=status.HTTP_404_NOT_FOUND)
            
            
            


class TransactionsView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        print(f"Fetching transactions for user: {request.user.id}")

        try:
            # Fetch all transactions for the authenticated user
            transactions = PaymentTransactionp2.objects.filter(
                user=request.user
            ).select_related('book')

            # Prepare transaction details in frontend-specified format
            transaction_details = [
                {
                    "bookId": str(transaction.book.id) if transaction.book else None,
                    "bookName": transaction.book.book_name if transaction.book else None,
                    "bookImage": transaction.book.image.url if transaction.book and transaction.book.image else "https://via.placeholder.com/100x140.png?text=Book+Image",
                    "TransactionId": transaction.merchant_transaction_id,
                    "Order_ID": transaction.id,
                    "price": str(transaction.amount ),  # Convert paise to rupees
                    "duration": transaction.duration,
                    "paymentStatus": transaction.status,
                    "date": transaction.created_at.strftime("%d/%m/%Y")
                } for transaction in transactions
            ]

            return Response(transaction_details, status=status.HTTP_200_OK)

        except Exception as e:
            print(f"Error fetching transactions: {str(e)}")
            return Response({
                "message": f"Error fetching transactions: {str(e)}"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            
            

class PurchasedBooksView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        subscriptions = Subscription.objects.filter(
            profile=user,
            plan_type__in=['LEARNER', 'EXAMINER'],
            payment_status='SUCCESS'
        ).select_related('book')

        subscription_details = [
            {
                "book": {
                    "uuid": sub.book.uuid,
                    "id": sub.book.id,
                    "name": sub.book.book_name,
                    "author_name": sub.book.author_name,
                    "image": sub.book.image.url if sub.book.image else None,
                    "pdf": sub.book.pdf.url if sub.book.pdf else None,
                    "book_genre": sub.book.book_genre,
                },
                "plan_type": sub.plan_type,
                "duration": sub.duration,
                "start_date": sub.start_date,
                "end_date": sub.end_date,
                "price": str(sub.price)
            }
            for sub in subscriptions
        ]

        return Response(subscription_details)
    
    
    
    
    
    
import os
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.core.files.storage import default_storage
from .models import Document
from openai import OpenAI
import PyPDF2
from docx import Document as DocxDocument

from dotenv import load_dotenv
import os

load_dotenv()  # loads variables from .env

load_dotenv()

# âœ… Get the API key from the environment
api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    raise ValueError("OPENAI_API_KEY is not set. Please check your .env file.")

# âœ… Initialize OpenAI client with the key from .env
client = OpenAI(api_key=api_key)

print("Loaded key:", api_key[:6] + "****")  # print only part of the key for safety

@csrf_exempt
def upload_document(request):
    if request.method == 'POST':
        if 'file' not in request.FILES:
            return JsonResponse({'error': 'No file provided'}, status=400)
        
        file = request.FILES['file']
        file_ext = file.name.split('.')[-1].lower()
        
        # Extract text based on file type
        text = ''
        if file_ext == 'pdf':
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                text += page.extract_text() or ''
        elif file_ext == 'txt':
            text = file.read().decode('utf-8')
        elif file_ext == 'docx':
            doc = DocxDocument(file)
            text = '\n'.join([para.text for para in doc.paragraphs])
        else:
            return JsonResponse({'error': 'Unsupported file type'}, status=400)
        
        if not text.strip():
            return JsonResponse({'error': 'No text extracted from file'}, status=400)
        
        # Chunk text into segments of 800 characters
        CHUNK_SIZE = 800
        chunks = [text[i:i + CHUNK_SIZE] for i in range(0, len(text), CHUNK_SIZE)]
        document_ids = []
        
        # Generate embedding and store each chunk
        for chunk in chunks:
            if not chunk.strip():
                continue  # Skip empty chunks
            try:
                response = client.embeddings.create(
                    input=chunk,
                    model="text-embedding-3-small"  # Or use text-embedding-3-small
                )
                embedding = response.data[0].embedding
            except Exception as e:
                return JsonResponse({'error': f'Embedding generation failed for chunk: {str(e)}'}, status=500)
            
            # Store chunk in DB
            doc = Document(content=chunk, embedding=embedding)
            doc.save()
            document_ids.append(doc.id)
        
        return JsonResponse({
            'message': 'Document uploaded and stored successfully in chunks',
            'document_ids': document_ids
        })
    
    return JsonResponse({'error': 'Invalid method'}, status=405)










from django.db.models import F
from pgvector.django import CosineDistance
from rest_framework.decorators import api_view
from rest_framework.response import Response

@csrf_exempt
def semantic_search(request):
    if request.method == 'POST':
        try:
            # Parse JSON body
            body = json.loads(request.body)
            query = body.get('query')
            if not query:
                return JsonResponse({'error': 'No query provided in body'}, status=400)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON format'}, status=400)
        
        # Generate query embedding
        try:
            response = client.embeddings.create(
                input=query,
                model="text-embedding-3-small"
            )
            query_embedding = response.data[0].embedding
        except Exception as e:
            return JsonResponse({'error': f'Embedding generation failed: {str(e)}'}, status=500)
        
        # Fetch top similar documents (e.g., top 5, using cosine similarity)
        results = Document.objects.annotate(
            distance=CosineDistance('embedding', query_embedding)
        ).filter(distance__lt=0.5).order_by('distance')[:5]
        
        if not results.exists():
            return JsonResponse({'message': 'No relevant results found'})
        
        # Collect contents
        contents = [doc.content for doc in results]
        
        # Use OpenAI to structure the response
        try:
            structuring_prompt = f"Query: {query}\n\nResults:\n" + "\n\n".join(contents) + "\n\nStructure this into a coherent response, summarizing key points."
            gpt_response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": structuring_prompt}]
            )
            structured_response = gpt_response.choices[0].message.content
        except Exception as e:
            return JsonResponse({'error': f'Structuring failed: {str(e)}'}, status=500)
        
        return JsonResponse({'query': query, 'response': structured_response})
    
    return JsonResponse({'error': 'Invalid method'}, status=405)



from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.http import JsonResponse
import json
from .models import ChatConversation, Book  # Import your models

@method_decorator(csrf_exempt, name='dispatch')
class ChatWithStudentView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            # Parse JSON body using DRF's request.data (more reliable)
            query = request.data.get('query')
            history = request.data.get('history', [])  # List of previous messages
            
            if not query:
                return Response({'error': 'No query provided'}, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            return Response({'error': 'Invalid request format'}, status=status.HTTP_400_BAD_REQUEST)
        
        # Get the authenticated user
        user = request.user
        
        # System prompt for the student chatbot
        system_prompt = """
You are a motivational learning assistant for students in our educational app. Our app provides paid access to multiple PDF books where users can read, select parts of the PDF, take photos of queries, or ask about specific page numbers, and get detailed responses from an AI chatbot. This feature is available only after purchasing the books.

This free chatbot is designed to motivate students to learn, provide personalized learning roadmaps for various subjects, and answer basic questions in an engaging and encouraging way. Always be positive, supportive, and inspiring. If a question is advanced or related to specific book content, gently suggest exploring our paid PDF books and chat features for in-depth guidance.

Encourage continuous learning and curiosity!
"""
        
        # Construct messages for OpenAI
        messages = [{"role": "system", "content": system_prompt}] + history + [{"role": "user", "content": query}]
        
        # Generate response using OpenAI
        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",  # Or use "gpt-4o" for better quality
                messages=messages
            )
            reply = response.choices[0].message.content
            
            # Save conversation to ChatConversation model (since this is a free chat, book is None)
            try:
                ChatConversation.objects.create(
                    book=None,  # This is the free motivational chat, no specific book
                    profile=user,
                    user_question=query,
                    ai_response=reply
                )
            except Exception as save_error:
                # Log the error but don't fail the request
                print(f"Failed to save chat conversation: {save_error}")
            
            # Return success response with reply and user info
            return Response({
                'reply': reply
               
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({
                'error': f'Chat generation failed: {str(e)}',
                'success': False
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def get(self, request):
        return Response({
            'error': 'Only POST method is allowed',
            'success': False
        }, status=status.HTTP_405_METHOD_NOT_ALLOWED)




from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from .models import Profile, SigninWithGoogle, OTP, Subscription, ChatConversation
from django.db import transaction

class DeleteUserView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]


    @transaction.atomic
    def delete(self, request):
        user = request.user
        
        try:
            # Get the user's profile
            profile = Profile.objects.get(id=user.id)
            
            # Delete related data
            SigninWithGoogle.objects.filter(profile=profile).delete()
            OTP.objects.filter(email=profile.email).delete()
            Subscription.objects.filter(profile=profile).delete()
            ChatConversation.objects.filter(profile=profile).delete()
            
            # Delete the profile
            profile.delete()
            
            return Response({
                "message": "User and all associated data deleted successfully."
            }, status=status.HTTP_200_OK)
            
        except Profile.DoesNotExist:
            return Response({
                "error": "User profile not found."
            }, status=status.HTTP_404_NOT_FOUND)
            
        except Exception as e:
            return Response({
                "error": f"An error occurred: {str(e)}"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)