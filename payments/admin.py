from django.contrib import admin

# Register your models here.
from .models import *

admin.site.register(PaymentInitiation)
admin.site.register(PaymentInstrument)
admin.site.register(PaymentTransaction)