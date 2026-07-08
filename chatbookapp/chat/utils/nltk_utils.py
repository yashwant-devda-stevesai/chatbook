import nltk

from django.http import JsonResponse


def download_stopwords():
    """
    Used to download the stopword from the nltk
    """
    try:
        nltk.download('stopwords')
        return JsonResponse({'status': 'Stopwords downloaded successfully.'})
    except Exception as e:
        return JsonResponse({'status': 'Error downloading stopwords.', 'error': str(e)})
