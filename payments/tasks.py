# tasks.py
from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from .models import PaymentTransaction, Subscription
from .utils import PhonePeUtils
import logging

logger = logging.getLogger(__name__)

@shared_task(bind=True)
def check_pending_payment_status(self, merchant_transaction_id):
    """
    Automated task to check pending payment status
    
    Args:
        merchant_transaction_id (str): Unique merchant transaction ID
    """
    try:
        # Retrieve the original transaction
        try:
            transaction = PaymentTransaction.objects.get(
                merchant_transaction_id=merchant_transaction_id,
                state='PENDING'
            )
        except PaymentTransaction.DoesNotExist:
            logger.warning(f"Transaction not found: {merchant_transaction_id}")
            return

        # Check maximum retry limit
        max_retries = 10
        if transaction.status_check_attempts >= max_retries:
            transaction.state = 'EXPIRED'
            transaction.save()
            
            # Update subscription if exists
            try:
                subscription = Subscription.objects.get(
                    merchant_transaction_id=merchant_transaction_id
                )
                subscription.payment_status = 'FAILED'
                subscription.is_active = False
                subscription.save()
            except Subscription.DoesNotExist:
                pass
            
            logger.error(f"Max retries reached for transaction: {merchant_transaction_id}")
            return

        # Perform status check
        status_result = PhonePeUtils.check_payment_status(merchant_transaction_id)
        
        # Update transaction attempts
        transaction.status_check_attempts += 1
        
        if status_result['success']:
            # Process based on transaction state
            state = status_result.get('state', 'PENDING')
            
            if state == 'COMPLETED':
                handle_successful_payment(transaction)
            elif state == 'FAILED':
                handle_failed_payment(transaction)
            else:
                # Still pending, reschedule next check
                self.retry(countdown=5 * 60 * 60)  # 5 hours
        else:
            # Reschedule next check
            self.retry(countdown=5 * 60 * 60)  # 5 hours
    
    except Exception as e:
        logger.error(f"Error in pending payment check: {e}")
        # Retry with exponential backoff
        raise self.retry(exc=e, countdown=5 * 60 * 60)

def handle_successful_payment(transaction):
    """
    Process successful payment
    
    Args:
        transaction (PaymentTransaction): Payment transaction object
    """
    try:
        # Update transaction
        transaction.state = 'COMPLETED'
        transaction.success = True
        transaction.save()
        
        # Update subscription
        try:
            subscription = Subscription.objects.get(
                merchant_transaction_id=transaction.merchant_transaction_id
            )
            subscription.payment_status = 'SUCCESS'
            subscription.is_active = True
            subscription.save()
            
            # Send success notification
            # send_payment_success_notification(transaction.user)
        except Subscription.DoesNotExist:
            logger.warning(f"No subscription found for transaction: {transaction.merchant_transaction_id}")
    
    except Exception as e:
        logger.error(f"Error in successful payment handling: {e}")

def handle_failed_payment(transaction):
    """
    Process failed payment
    
    Args:
        transaction (PaymentTransaction): Payment transaction object
    """
    try:
        # Update transaction
        transaction.state = 'FAILED'
        transaction.success = False
        transaction.save()
        
        # Update subscription
        try:
            subscription = Subscription.objects.get(
                merchant_transaction_id=transaction.merchant_transaction_id
            )
            subscription.payment_status = 'FAILED'
            subscription.is_active = False
            subscription.save()
            
            # Send failure notification
            # send_payment_failure_notification(transaction.user)
        except Subscription.DoesNotExist:
            logger.warning(f"No subscription found for transaction: {transaction.merchant_transaction_id}")
    
    except Exception as e:
        logger.error(f"Error in failed payment handling: {e}")

# Periodic task scheduler
@shared_task
def schedule_pending_payment_checks():
    """
    Identify and schedule checks for pending transactions
    """
    # Find pending transactions older than 30 minutes
    pending_transactions = PaymentTransaction.objects.filter(
        state='PENDING',
        created_at__lt=timezone.now() - timedelta(minutes=30)
    )
    
    for transaction in pending_transactions:
        # Trigger async task for each pending transaction
        check_pending_payment_status.delay(transaction.merchant_transaction_id)