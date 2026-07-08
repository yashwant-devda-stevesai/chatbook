from django.shortcuts import render,redirect
from book_insertion_app.forms import BookForm
import tempfile
import fitz
from PIL import Image
from io import BytesIO
from django.core.files import File
import os
from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import get_object_or_404
from book_insertion_app.insert_pdf_vectore import PDFProcessor
from chatbookapp.models import Book
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from rest_framework.response import Response
from django.conf import settings
from botocore.exceptions import ClientError
import boto3
from rest_framework import status
from django.contrib import messages

def is_admin(user):
    return user.is_staff




def upload_file_function(request):
    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                book_name = form.cleaned_data['book_name']
                document_type = form.cleaned_data['document_type']
                pdf_file = form.cleaned_data['pdf']
                
                if not pdf_file.name.endswith('.pdf'):
                    messages.error(request, 'Error: Uploaded file must be a PDF.')
                    return render(request, 'upload_book.html', {'form': form})

                # Create temporary file for PDF
                with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_file:
                    for chunk in pdf_file.chunks():
                        temp_file.write(chunk)
                    pdf_path = temp_file.name

                doc = None
                try:
                    book = Book.objects.filter(book_name=book_name).first()
                    is_new_book = book is None
                    if is_new_book:
                        book = Book(
                            book_name=book_name,
                            author_name=form.cleaned_data.get('author_name') or '',
                            selling_price=form.cleaned_data.get('selling_price'),
                            book_genre=form.cleaned_data.get('book_genre') or '',
                        )

                    # Process the PDF
                    doc = fitz.open(pdf_path)
                    if len(doc) == 0:
                        raise ValueError("PDF file is empty")
                    
                    page = doc.load_page(0)  # Load the first page
                    pix = page.get_pixmap()  # Render page to an image
                    img_data = pix.tobytes('png')
                    img = Image.open(BytesIO(img_data))

                    # Save image to a BytesIO object
                    img_io = BytesIO()
                    img.save(img_io, format='PNG')
                    img_io.seek(0)

                    if is_new_book:
                        # Save display assets only for the first PDF of the logical book.
                        book.image.save(f"{book.book_name}.png", File(img_io), save=False)
                        with open(pdf_path, 'rb') as saved_pdf:
                            book.pdf.save(pdf_file.name, File(saved_pdf), save=False)
                        book.save()

                    # Process PDF with processor
                    processor = PDFProcessor(pdf_file)
                    processor.process_pdf(pdf_path, book.book_name, document_type=document_type)

                    messages.success(request, f'Successfully uploaded {document_type} PDF for book: {book.book_name}')
                    return redirect('upload')

                except Exception as e:
                    messages.error(request, f'Error processing PDF: {str(e)}')
                    return render(request, 'upload_book.html', {'form': form})

                finally:
                    if doc is not None:
                        doc.close()
                    if os.path.exists(pdf_path):
                        os.unlink(pdf_path)

            except Exception as e:
                messages.error(request, f'Error uploading file: {str(e)}')
                return render(request, 'upload_book.html', {'form': form})

        else:
            messages.error(request, 'Error: Invalid form data. Please check the input fields.')
            return render(request, 'upload_book.html', {'form': form})

    else:
        form = BookForm()
    return render(request, 'upload_book.html', {'form': form})


# @login_required(redirect_field_name="")
# @user_passes_test(is_admin)
# def delete_book_api(request, book_id):
#     book = get_object_or_404(Book, id=book_id)

#     # Initialize the PDFProcessor
#     processor = PDFProcessor(book.book_name)

#     s3_client = boto3.client(
#         's3',
#         aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
#         aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
#         region_name=settings.AWS_S3_REGION_NAME
#     )

#     # Delete the book's PDF file from S3
#     if book.pdf:
#         pdf_key = book.pdf.name  # Get the S3 key (file path) from the book model
#         try:
#             s3_client.delete_object(Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=pdf_key)
#         except ClientError as e:
#             return Response({"detail": f"Error deleting PDF from S3: {e}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#     # Delete the book's image from S3
#     if book.image:
#         image_key = book.image.name  # Get the S3 key (file path) from the book model
#         try:
#             s3_client.delete_object(Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=image_key)
#         except ClientError as e:
#             return Response({"detail": f"Error deleting image from S3: {e}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#     # Delete from vector database
#     processor.delete_vectors_by_filename_sql(book.book_name)

#     # Delete the book record from the RDS database
#     book.delete()

#     # Delete the book's PDF file and image from storage
#     # if book.pdf and book.pdf.path:
#     #     if os.path.isfile(book.pdf.path):
#     #         os.remove(book.pdf.path)
#     # if book.image and book.image.path:
#     #     if os.path.isfile(book.image.path):
#     #         os.remove(book.image.path)

#     # Delete from vector database
#     # processor.delete_vectors_by_filename_sql(book.book_name)

#     # Delete the book record from the database
#     book.delete()

#     # Return a success response
#     return HttpResponse({"detail": "Book deleted successfully."})
from django.views.decorators.csrf import csrf_exempt

@csrf_exempt
def delete_book_view(request, book_id):
    if request.method == 'DELETE':
        book = get_object_or_404(Book, id=book_id)

        if book.pdf:
            book.pdf.delete(save=False)
        if book.image:
            book.image.delete(save=False)
        
        book.delete()
        return JsonResponse({'message': 'Book deleted successfully'}, status=200)
    return JsonResponse({'error': 'Invalid request'}, status=400)
