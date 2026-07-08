from django import forms
from chatbookapp.models import Book


class BookForm(forms.ModelForm):
    DOCUMENT_TYPES = [
        ('theory', 'Theory'),
        ('mcq', 'MCQ'),
    ]

    document_type = forms.ChoiceField(choices=DOCUMENT_TYPES)
    selling_price = forms.FloatField(required=False, widget=forms.NumberInput(attrs={'placeholder': 'Enter price'}))

    class Meta:
        model = Book
        fields = ['book_name', 'author_name',  'pdf', 'selling_price', 'book_genre'] 

    def validate_unique(self):
        # The upload flow can ingest an additional PDF into an existing logical book.
        pass
