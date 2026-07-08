import os
from celery import Celery
from celery.schedules import crontab

# Set the default Django settings module
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'chatbook_version4.settings')

# Create Celery app
app = Celery('chatbook_version4')

# Load celery configuration from Django settings
app.config_from_object('django.conf:settings', namespace='CELERY')

# Discover and load task modules from all registered Django apps
app.autodiscover_tasks()

# Periodic Tasks Configuration
app.conf.beat_schedule = {
    'check_pending_payments_every_5_hours': {
        'task': 'payments.tasks.check_pending_payments',
        'schedule': crontab(minute=0, hour='*/5'),  # Run every 5 hours
    },
}