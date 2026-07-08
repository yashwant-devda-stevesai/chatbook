# chatbook_version4/views.py

from django.http import HttpResponse, JsonResponse
from django.conf import settings
import psycopg2

def home_view(request):
    return HttpResponse("<h1>Welcome to Steve ai Lab!</h1><p>Your APIs are running fine 🎉</p>")

def health_check(request):
    try:
        conn = psycopg2.connect(settings.PSYCOPG2_CONNECTION_STRING)
        conn.close()
        db_status = "ok"
    except Exception as e:
        db_status = f"failed: {str(e)}"
    
    return JsonResponse({
        "status": "ok" if db_status == "ok" else "error",
        "database": db_status
    }, status=200 if db_status == "ok" else 500)
