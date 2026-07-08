from django.urls import path
from book_insertion_app.views import upload_file_function,delete_book_view
urlpatterns = [
    path('upload-book/', upload_file_function, name='upload'),
    path('delete-book/<int:book_id>/', delete_book_view, name='delete-book'),
]
