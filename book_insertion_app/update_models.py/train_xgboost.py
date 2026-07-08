import os
import re
import fitz
import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score
from xgboost import XGBClassifier
import nltk
from nltk.corpus import stopwords

nltk.download('stopwords')
stop_words = set(stopwords.words('english'))

class TextClassifierXGBoost:
    def __init__(self, data_dir, model_path="xgboost_model.pkl", vectorizer_path="tfidf_vectorizer.pkl"):
        self.data_dir = data_dir
        self.model_path = os.path.join(data_dir, model_path)
        self.vectorizer_path = os.path.join(data_dir, vectorizer_path)
        self.vectorizer = None
        self.model = None

    def preprocess_text(self, text):
        # Lowercase
        text = text.lower()
        # Remove special characters and numbers
        text = re.sub(r'[^a-zA-Z\s]', '', text)
        # Remove stopwords
        text = ' '.join(word for word in text.split() if word not in stop_words)
        return text

    def train_model(self, csv_file, max_features=500, test_size=0.1, random_state=42):
        print("Loading data...")
        df = pd.read_csv(os.path.join(self.data_dir, csv_file))
        df['page_content'] = df['page_content'].apply(self.preprocess_text)

        # Feature Extraction
        print("Vectorizing text data...")
        self.vectorizer = TfidfVectorizer(max_features=max_features)
        X = self.vectorizer.fit_transform(df['page_content'])
        y = df['actual_label']

        # Train-Test Split
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size, random_state=random_state)

        # Model Initialization and Training
        print("Training XGBoost model...")
        self.model = XGBClassifier(use_label_encoder=False, eval_metric='logloss', scale_pos_weight=10)
        self.model.fit(X_train, y_train)

        # Evaluation
        print("Evaluating model...")
        y_pred = self.model.predict(X_test)
        print("Accuracy:", accuracy_score(y_test, y_pred))
        print("\nClassification Report:\n", classification_report(y_test, y_pred))

        # Save model and vectorizer
        print("Saving model and vectorizer...")
        joblib.dump(self.model, self.model_path)
        joblib.dump(self.vectorizer, self.vectorizer_path)
        print("Model and vectorizer saved!")

    def load_model(self):
        if os.path.exists(self.model_path) and os.path.exists(self.vectorizer_path):
            print("Loading model and vectorizer...")
            self.model = joblib.load(self.model_path)
            self.vectorizer = joblib.load(self.vectorizer_path)
        else:
            raise FileNotFoundError("Model or vectorizer file not found. Please train the model first.")

    def predict_pdf(self, pdf_path):
        if self.model is None or self.vectorizer is None:
            self.load_model()

        print(f"Extracting text from {pdf_path}...")
        extracted_texts = []
        predictions = []
        predicted_df = pd.DataFrame(columns=['text', 'predicted_label'])

        try:
            doc = fitz.open(pdf_path)
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text("text").strip()
                if not text:
                    blocks = page.get_text("blocks")
                    text = "\n".join([block[4] for block in blocks if block[4].strip()]).strip()
                text = text if text else "No content on this page"
                text = self.preprocess_text(text)
                extracted_texts.append(text)

                # Predict label
                example_vectorized = self.vectorizer.transform([text])
                label = self.model.predict(example_vectorized)[0]
                predictions.append(label)
                predicted_df.loc[page_num] = [text, label]

            doc.close()
        except Exception as e:
            print(f"Error processing PDF: {e}")

        return predicted_df

# Example Usage:
if __name__ == "__main__":
    # Initialize the classifier with the data directory
    classifier = TextClassifierXGBoost(DATA_DIR)

    # Train the model
    classifier.train_model("hcv.csv")

    # Predict from a PDF
    pdf_predictions = classifier.predict_pdf(os.path.join(DATA_DIR, "New-HCV__Volume_1.pdf"))
    print(pdf_predictions)
