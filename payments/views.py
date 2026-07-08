
# views.py
from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
import uuid
import base64
import json
from decimal import Decimal
from .models import PaymentTransaction, PaymentInstrument, PaymentInitiation
from .utils import PhonePeUtils
from django.views.generic import TemplateView
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication

@method_decorator(csrf_exempt, name='dispatch')
class InitiateSubscriptionPaymentView(APIView):
    """View to initiate PhonePe payment for subscription"""
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            # Validate required fields
            required_fields = ['book_id', 'plan_type', 'duration', 'amount']
            for field in required_fields:
                if field not in request.data:
                    return Response({
                        'success': False,
                        'error': f'Missing required field: {field}'
                    }, status=status.HTTP_400_BAD_REQUEST)

            # Validate amount
            try:
                amount = Decimal(request.data.get('amount', '0'))
                if amount <= 0:
                    return Response({
                        'success': False,
                        'error': 'Invalid amount'
                    }, status=status.HTTP_400_BAD_REQUEST)
            except (TypeError, ValueError):
                return Response({
                    'success': False,
                    'error': 'Invalid amount format'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Generate unique transaction ID
            transaction_id = str(uuid.uuid4())

            # Prepare subscription data
            subscription_data = {
                'book_id': request.data['book_id'],
                'plan_type': request.data['plan_type'],
                'duration': request.data['duration']
            }

            # Initialize payment using PhonePeUtils
            payment_result = PhonePeUtils.generate_payment_url(
                user=request.user,
                amount=amount,
                transaction_id=transaction_id,
                subscription_data=subscription_data
            )

            if payment_result['success']:
                return Response({
                    'success': True,
                    'payment_url': payment_result['payment_url'],
                    'transaction_id': transaction_id
                })
            else:
                return Response({
                    'success': False,
                    'error': payment_result['error']
                }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@method_decorator(csrf_exempt, name='dispatch')
class PaymentCallbackView(APIView):
    """View to handle PhonePe payment callbacks"""
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    def post(self, request):
        try:
            callback_result = PhonePeUtils.verify_callback(
                request_data=request.data,
                x_verify_header=request.headers.get('X-VERIFY')
            )
            print("######callback_result",callback_result)
            if not callback_result['success']:
                return Response({
                    'success': False,
                    'error': callback_result['error']
                }, status=status.HTTP_400_BAD_REQUEST)

            return Response({
                'success': True,
                'message': 'Payment callback processed successfully',
                'transaction_details': callback_result['transaction'].__str__()
            })

        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@method_decorator(csrf_exempt, name='dispatch')
class PaymentStatusCheckView(APIView):
    """View to check payment status for a transaction"""
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        Get the payment status for a specific transaction
        
        Query Parameters:
        - merchant_transaction_id: Unique merchant transaction ID
        """
        merchant_transaction_id = request.query_params.get('merchant_transaction_id')
        
        if not merchant_transaction_id:
            return Response({
                'success': False, 
                'error': 'Missing merchant_transaction_id parameter'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Check payment status
            status_result = PhonePeUtils.check_payment_status(merchant_transaction_id)
            
            if status_result['success']:
                return Response({
                    'success': True,
                    'transaction_status': status_result
                })
            else:
                return Response({
                    'success': False,
                    'error': status_result['error']
                }, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# ########################
# class CheckPaymentStatusView(APIView):
#     """View to check payment status with PhonePe"""
#     authentication_classes = [JWTAuthentication]
#     permission_classes = [IsAuthenticated]

#     def get(self, request, transaction_id):
#         try:
#             # First check local database status
#             local_status = PhonePeUtils.check_payment_status(transaction_id, user=request.user)
            
#             # If transaction is not in final state, check with PhonePe API
#             if local_status['success'] and local_status['status'] not in ['COMPLETED', 'FAILED']:
#                 phonepe_status = PhonePeUtils.check_transaction_status(transaction_id)
                
#                 if phonepe_status['success']:
#                     # Return updated status from database
#                     return Response(PhonePeUtils.check_payment_status(transaction_id, user=request.user))
#                 else:
#                     return Response({
#                         'success': False,
#                         'error': phonepe_status['error']
#                     }, status=status.HTTP_400_BAD_REQUEST)
            
#             return Response(local_status)

#         except Exception as e:
#             return Response({
#                 'success': False,
#                 'error': str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#####################




# class PaymentStatusView(APIView):
#     """View to check payment status"""
#     permission_classes = [IsAuthenticated]

#     def get(self, request, transaction_id):
#         try:
#             # Only allow users to check their own transactions
#             result = PhonePeUtils.check_payment_status(transaction_id, request.user)
            
#             if result['success']:
#                 return Response(result)
#             else:
#                 return Response(result, status=status.HTTP_404_NOT_FOUND)
            
#         except Exception as e:
#             return Response({
#                 'success': False,
#                 'error': str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




# @method_decorator(csrf_exempt, name='dispatch')
# class PaymentRedirectView(TemplateView):
#     template_name = 'payment/redirect.html'

#     def get_context_data(self, **kwargs):
#         context = super().get_context_data(**kwargs)
#         transaction_id = self.request.GET.get('transaction_id')
#         if transaction_id:
#             transaction = get_object_or_404(PaymentTransaction, merchant_transaction_id=transaction_id)
#             context['transaction'] = transaction
#         return context

