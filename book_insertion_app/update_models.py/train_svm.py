import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.svm import SVC
from sklearn.metrics import recall_score, classification_report,confusion_matrix,accuracy_score


df = pd.read_json('/content/79.json')