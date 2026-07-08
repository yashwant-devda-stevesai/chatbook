import json
import hashlib
import requests
from django.core.management.base import BaseCommand
from django.utils import timezone
from dateutil.relativedelta import relativedelta
from chatbookapp.models import PaymentTransactionp2, Subscription
from django.contrib.auth import get_user_model
from logger import get_app_logger
import os
LOG = get_app_logger("check_pending_transactions")

class Command(BaseCommand):
    help = 'Check PhonePe status for all Pending transactions and update database'

    def handle(self, *args, **options):
        LOG.info("Running check_pending_transactions command")
        max_retries = int(os.getenv("MAX_RETRIES", "24"))  # default = 24  # 24 hours / 1 hour per retry
        PHONEPE_STATUS_API_URL = "https://api.phonepe.com/apis/hermes/pg/v1/status/{merchant_id}/{merchant_transaction_id}"
        MERCHANT_ID = os.getenv("MERCHANT_ID")
        SALT_KEY= os.getenv("SALT_KEY")
        SALT_INDEX=os.getenv("SALT_INDEX")

        # Get all Pending transactions
        pending_transactions = PaymentTransactionp2.objects.filter(status="Pending")
        LOG.info(f"Found {pending_transactions.count()} Pending transactions")

        for payment_transaction in pending_transactions:
            merchant_transaction_id = payment_transaction.merchant_transaction_id
            user_id = payment_transaction.user.id
            retry = payment_transaction.retry
            LOG.debug(f"Checking PhonePe status for {merchant_transaction_id}, retry {retry}/{max_retries}")

            # Prepare API request
            endpoint_path = f"/pg/v1/status/{MERCHANT_ID}/{merchant_transaction_id}"
            try:
                checksum = hashlib.sha256((endpoint_path + SALT_KEY).encode('utf-8')).hexdigest() + f"###{SALT_INDEX}"
            except Exception as e:
                LOG.error(f"Checksum calculation failed for {merchant_transaction_id}: {str(e)}", exc_info=True)
                continue

            headers = {
                "Content-Type": "application/json",
                "X-VERIFY": checksum,
                "X-MERCHANT-ID": MERCHANT_ID
            }
            url = PHONEPE_STATUS_API_URL.format(merchant_id=MERCHANT_ID, merchant_transaction_id=merchant_transaction_id)

            LOG.debug(f"Request URL: {url}")
            LOG.debug(f"Checksum: {checksum}")

            # Make API request
            try:
                response = requests.get(url, headers=headers, timeout=10)
                LOG.debug(f"PhonePe response status: {response.status_code}")
                LOG.debug(f"PhonePe response data: {response.text}")
            except requests.RequestException as e:
                LOG.error(f"PhonePe API request failed for {merchant_transaction_id}: {str(e)}", exc_info=True)
                if retry < max_retries:
                    payment_transaction.retry += 1
                    payment_transaction.save()
                    LOG.debug(f"API request failed, incremented retry to {payment_transaction.retry}")
                else:
                    LOG.warning(f"Max retries reached for {merchant_transaction_id}, stopping")
                continue

            # Handle 204 No Content response
            if response.status_code == 204:
                LOG.debug(f"PhonePe returned 204 No Content for {merchant_transaction_id}")
                if retry < max_retries:
                    payment_transaction.retry += 1
                    payment_transaction.save()
                    LOG.debug(f"204 response, incremented retry to {payment_transaction.retry}")
                else:
                    LOG.warning(f"Max retries reached for {merchant_transaction_id}, stopping")
                continue

            # Parse response
            try:
                response_data = response.json()
            except json.JSONDecodeError as e:
                LOG.error(f"Failed to parse PhonePe response for {merchant_transaction_id}: {response.text}", exc_info=True)
                if retry < max_retries:
                    payment_transaction.retry += 1
                    payment_transaction.save()
                    LOG.debug(f"JSON parsing failed, incremented retry to {payment_transaction.retry}")
                else:
                    LOG.warning(f"Max retries reached for {merchant_transaction_id}, stopping")
                continue

            if response.status_code == 200 and response_data.get("success", False):
                status_from_phonepe = response_data.get("data", {}).get("state", "UNKNOWN")
                status_mapping = {
                    "COMPLETED": "Successful",
                    "FAILED": "Failed",
                    "PENDING": "Pending",
                    "CANCELLED": "Failed"
                }
                internal_status = status_mapping.get(status_from_phonepe.upper(), "Unknown")
                LOG.debug(f"PhonePe status: {status_from_phonepe}, Mapped status: {internal_status}")

                # Update transaction
                try:
                    User = get_user_model()
                    user = User.objects.get(id=user_id)
                    payment_transaction.status = internal_status
                    payment_transaction.amount = response_data.get("data", {}).get("amount", 0) 
                    payment_transaction.merchant_user_id = response_data.get("data", {}).get("merchantUserId") or f"MUID{user_id}"
                    payment_transaction.retry += 1
                    payment_transaction.save()
                    LOG.info(f"Updated transaction {merchant_transaction_id} with status {internal_status}, retry={payment_transaction.retry}")
                except Exception as e:
                    LOG.error(f"Database update failed for {merchant_transaction_id}: {str(e)}", exc_info=True)
                    if retry < max_retries:
                        payment_transaction.retry += 1
                        payment_transaction.save()
                        LOG.debug(f"Database update failed, incremented retry to {payment_transaction.retry}")
                    else:
                        LOG.warning(f"Max retries reached for {merchant_transaction_id}, stopping")
                    continue

                # Create subscription if payment is successful
                if internal_status == "Successful":
                    if not payment_transaction.user or not payment_transaction.book:
                        LOG.error(f"Missing user or book for {merchant_transaction_id}; skipping subscription creation")
                        continue
                    LOG.debug(f"Creating subscription for user: {payment_transaction.user.email}, book_id: {payment_transaction.book.id}")
                    duration = payment_transaction.duration or "MONTHLY"
                    start_date = timezone.now().date()

                    try:
                        if duration.upper() == "MONTHLY":
                            end_date = start_date + relativedelta(months=1)
                        elif duration.upper() == "QUARTERLY":
                            end_date = start_date + relativedelta(months=3)
                        elif duration.upper() == "YEARLY":
                            end_date = start_date + relativedelta(years=1)
                        else:
                            LOG.warning(f"Invalid duration: {duration}; defaulting to start_date")
                            end_date = start_date

                        price = payment_transaction.amount
                        plan = payment_transaction.plan or "PREMIUM"

                        # Delete existing subscriptions and create new one
                        try:
                            # Delete existing subscriptions for this profile and book
                            deleted_count = Subscription.objects.filter(
                                profile=payment_transaction.user,
                                book=payment_transaction.book
                            ).delete()[0]
                            if deleted_count > 0:
                                LOG.debug(f"Deleted {deleted_count} existing subscription(s) for profile {payment_transaction.user.id}, book_id {payment_transaction.book.id}")

                            # Create new subscription
                            subscription = Subscription.objects.create(
                                profile=payment_transaction.user,
                                book=payment_transaction.book,
                                duration=duration.upper(),
                                start_date=start_date,
                                end_date=end_date,
                                price=price,
                                merchant_transaction_id=merchant_transaction_id,
                                payment_status="SUCCESS",
                                plan_type=plan
                            )
                            LOG.info(f"Created subscription ID {subscription.id} for profile {payment_transaction.user.id}, book_id {payment_transaction.book.id}, plan {plan}")
                        except Exception as e:
                            LOG.error(f"Subscription creation failed for profile {payment_transaction.user.id}, book_id {payment_transaction.book.id}: {str(e)}", exc_info=True)
                            continue
                    except Exception as e:
                        LOG.error(f"Error processing subscription duration for {merchant_transaction_id}: {str(e)}", exc_info=True)
                        continue
            else:
                error_message = response_data.get("message", f"Unexpected status code: {response.status_code}")
                LOG.error(f"PhonePe API failed for {merchant_transaction_id}: {error_message}")
                if retry < max_retries:
                    payment_transaction.retry += 1
                    payment_transaction.save()
                    LOG.debug(f"API request failed, incremented retry to {payment_transaction.retry}")
                else:
                    LOG.warning(f"Max retries reached for {merchant_transaction_id}, stopping")