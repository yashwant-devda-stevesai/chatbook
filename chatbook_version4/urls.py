
from django.contrib import admin
from django.urls import path ,include
from django.conf import settings
from django.conf.urls.static import static
from chatbook_version4.views import home_view, health_check
admin.site.site_header = "Read My Book"
admin.site.site_title = "Read My Book Portal"
admin.site.index_title = "Welcome to Read My Book Portal"

urlpatterns = [
    path('', home_view),
    path('health/', health_check),
    path('admin/', admin.site.urls),
    path('askpdf/', include('chatbookapp.urls')),
    path('api/payment/', include('payments.urls')),
    path('books/', include('books.urls')),
    path('api/', include('chatbook_conversation.urls')),
    path('book-insert/', include('book_insertion_app.urls')),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)