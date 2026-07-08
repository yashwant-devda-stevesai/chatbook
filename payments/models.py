
from django.db import models
from django.contrib.auth.models import User
from chatbookapp.models import *
from django.utils import timezone

class PaymentTransaction(models.Model):
    """Base model for storing common payment transaction details"""
    
    STATE_CHOICES = [
    ('COMPLETED', 'Completed'),
    ('FAILED', 'Failed'),
    ('PENDING', 'Pending'),
    ]
    user = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='payment_transactions')

    # Common fields across all responses
    success = models.BooleanField(default=False)
    code = models.CharField(max_length=50)
    message = models.CharField(max_length=255)
    merchant_id = models.CharField(max_length=50)
    merchant_transaction_id = models.CharField(max_length=100, unique=True)
    transaction_id = models.CharField(max_length=100, null=True, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    state = models.CharField(max_length=20, choices=STATE_CHOICES)
    response_code = models.CharField(max_length=20, null=True, blank=True)
    response_code_description = models.CharField(max_length=255, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    status_check_attempts = models.IntegerField(default=0,null=True, blank=True)


    def __str__(self):
        return f"{self.merchant_transaction_id} - {self.state}"

class PaymentInstrument(models.Model):
    """Model for storing payment instrument details"""
    
    INSTRUMENT_TYPES = [
    ('UPI', 'UPI'),
    ('CARD', 'Card'),
    ('NETBANKING', 'Net Banking'),
    ]
    
    transaction = models.OneToOneField(
    PaymentTransaction,
    on_delete=models.CASCADE,
    related_name='payment_instrument'
    )
    user = models.ForeignKey(Profile, on_delete=models.CASCADE)
    type = models.CharField(max_length=20, choices=INSTRUMENT_TYPES)
    
    # UPI specific fields
    utr = models.CharField(max_length=50, null=True, blank=True)
    
    # Card specific fields
    card_type = models.CharField(max_length=20, null=True, blank=True)
    pg_transaction_id = models.CharField(max_length=50, null=True, blank=True)
    bank_transaction_id = models.CharField(max_length=50, null=True, blank=True)
    pg_authorization_code = models.CharField(max_length=20, null=True, blank=True)
    arn = models.CharField(max_length=50, null=True, blank=True)
    bank_id = models.CharField(max_length=20, null=True, blank=True)
    brn = models.CharField(max_length=50, null=True, blank=True)
    
    # Netbanking specific fields
    pg_service_transaction_id = models.CharField(max_length=100, null=True, blank=True)

    def __str__(self):
        return f"{self.type} - {self.transaction.merchant_transaction_id}"

class PaymentInitiation(models.Model):
    """Model for storing payment initiation details"""
    user = models.ForeignKey(Profile, on_delete=models.CASCADE)
    merchant_id = models.CharField(max_length=50)
    merchant_transaction_id = models.CharField(max_length=100, unique=True)
    redirect_url = models.URLField(max_length=500)
    redirect_method = models.CharField(max_length=10)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(default=timezone.now)
    
    def __str__(self):
        return f"Initiation - {self.merchant_transaction_id}"
