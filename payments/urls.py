from django.urls import path
from .views import *


urlpatterns = [

 path('initiate', InitiateSubscriptionPaymentView.as_view(), name='initiate_subscription_payment'),
 path('callback', PaymentCallbackView.as_view(), name='payment-callback'),
 path('status/', PaymentStatusCheckView.as_view(), name='payment_status_check'),
#  path('payment/status/<str:transaction_id>/', PaymentStatusView.as_view(), name='payment-status'),

]



