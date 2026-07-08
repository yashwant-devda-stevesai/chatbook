import os
import joblib
from langchain.schema import Document

# Load the saved model and vectorizer using joblib
model_path = 'xgboost_model.pkl'
vectorizer_path = 'tfidf_vectorizer.pkl'

loaded_model = joblib.load(model_path)
loaded_vectorizer = joblib.load(vectorizer_path)

# Folder containing the extracted books
books_folder = 'extracted_books'
output_file = 'processed_books/results.txt'  # File to save all results

# Make sure the output file is created (we'll append content to it)
os.makedirs(os.path.dirname(output_file), exist_ok=True)

# Initialize a list to hold all processed documents
text_with_metadata = []

# Function to process each page file
def process_page(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        text = f.read().strip()  # Read text file content

    # Vectorize the text
    example_vectorized = loaded_vectorizer.transform([text])

    # Make prediction
    prediction = loaded_model.predict(example_vectorized)[0]
    print(f"Prediction for {file_path}: {prediction}")

    # Prepare metadata if the prediction is 1
    metadata_dict = {}
    if prediction == 1:
        metadata_dict["answerkey"] = text

    # Create a Document with the text and metadata
    text_with_metadata.append(Document(
        page_content=text,
        metadata=metadata_dict
    ))

# Iterate over all folders and files in the extracted_books directory
for root, dirs, files in os.walk(books_folder):
    for file in files:
        if file.endswith('.txt'):
            # Process each page file
            file_path = os.path.join(root, file)
            process_page(file_path)

# Now save all documents with metadata to a single file
with open(output_file, 'w', encoding='utf-8') as f:
    for doc in text_with_metadata:
        # Write the document's content and metadata
        f.write(f"Text: {doc.page_content}\n")
        f.write(f"Metadata: {doc.metadata}\n\n")

print(f"Processing completed. Results saved to {output_file}.")
