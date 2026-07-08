from langchain_core.documents import Document
from langchain_postgres import PGVector
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
import os
from dotenv import load_dotenv
import PyPDF2
import fitz  # PyMuPDF
import uuid
from openai import OpenAI
import re
import pickle
import psycopg2
import numpy as np
import json
from PIL import Image
import ast
#import pytesseract
import io
# from pdf2image import convert_from_path
from django.conf import settings
import joblib
from chatbook_version4.settings import BASE_DIR

load_dotenv()


class PDFProcessor:
    EXTRACTED_DOCUMENTS = []
    PG_EMBEDDINGS = []

    def __init__(self, pdf_path):
        self.OPENAI_API_KEY = settings.OPENAI_API_KEY
        self.PDF_PATH = pdf_path
        # Initialize OpenAI Embeddings
        self.embeddings = OpenAIEmbeddings(
            model="text-embedding-3-small",
            openai_api_key=settings.OPENAI_API_KEY,
        )
        print(f"Embedding model: {self.embeddings.model}")
        # Database connection
        # self.connection = "postgresql+psycopg2://linuxbean:linux123@127.0.0.1:5432/harry"
        # self.sqlalchemy_connection = "postgresql+psycopg2://linuxbean:linux123@127.0.0.1:5432/harry"
        # self.psycopg2_connection = "dbname=harry user=linuxbean password=linux123 host=127.0.0.1 port=5432"
        self.connection = settings.CONNECTION_STRING
        self.sqlalchemy_connection = settings.CONNECTION_STRING
        self.psycopg2_connection = settings.PSYCOPG2_CONNECTION_STRING
        # Initialize PGVector
        self.collection_name = "exclusive_book"
        self.vectorstore = PGVector(
            embeddings=self.embeddings,
            embedding_length=1536,
            collection_name=self.collection_name,
            connection=self.connection,
            use_jsonb=True,
        )

        with open(os.path.join(BASE_DIR, 'svm_model_embeddings.pkl'), 'rb') as f:
            self.svm_model = pickle.load(f)

        with open(os.path.join(BASE_DIR, 'xgboost_model.pkl'), 'rb') as f:
            self.xgboost_model = pickle.load(f)

        with open(os.path.join(BASE_DIR, 'tfidf_vectorizer.pkl'), 'rb') as f:
            self.loaded_vectorizer = joblib.load(f)

        # Set up OpenAI API key
        self.client = OpenAI(api_key=self.OPENAI_API_KEY)
        self.metadata_dict = {}

    def fetch_pg_embeddings(self, book_name, document_type=None):
        document_type_filter = ""
        params = [book_name]
        if document_type:
            document_type_filter = "AND cmetadata->>'document_type' = %s"
            params.append(document_type)

        fetch_query = """
    SELECT id,embedding,document, cmetadata
    FROM public.langchain_pg_embedding
    WHERE cmetadata->>'filename' = %s 
    {document_type_filter}
    ORDER BY (cmetadata->>'page')::INTEGER ASC, (cmetadata->>'chunk_index')::INTEGER ASC;
        """.format(document_type_filter=document_type_filter)

        conn = psycopg2.connect(self.psycopg2_connection)
        cursor = conn.cursor()
        cursor.execute(fetch_query, params)
        pdf_embeddings = cursor.fetchall()

        conn.commit()
        cursor.close()
        conn.close()
        documents = []
        for row in pdf_embeddings:
            # documents.append({'record_id': row[0],
            #                   'document': {'page_content':row[2], 'metadata':row[3]}})
            # open(f'{book_name}_embeddings.json', 'w').write(json.dumps(documents))
            documents.append({'record_id': row[0],
                              'document': Document(page_content=row[2], metadata=row[3])})
        self.PG_EMBEDDINGS = documents
        open('PG_EMBEDDINGS.txt', 'w', encoding='utf-8').write(str(self.PG_EMBEDDINGS))
        print(f"Successfully feteched the embeddings,saved in memory. Length of docs: {len(documents)}")

    def read_pdf(self, file_path, num_pages=10):
        # Read content from PDF file
        content = ""
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in range(min(num_pages, len(pdf_reader.pages))):
                content += pdf_reader.pages[page].extract_text() or ""
        return content

    def create_meaningful_chunks(self, content):
        # Create meaningful chunks using OpenAI API
        prompt = """You are a helpful assistant that creates meaningful chunks from text and provides the metadata like this:
        Summary:
        ..........
        Metadata:
        Title: [Insert Title]
        Author: [Insert Author]
        Publication Year: [Insert Year]
        Publisher: [Insert Publisher]
        Subject: [Insert Subject]
        .............
        ("The summary must begin with the keyword 'Summary', and the metadata must begin with the keyword 'Metadata'.")
        Note: Summary will be 150 - 250 words
        """
        response = self.client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": f"Please create a meaningful summary from the following text:\n\n{content}"}
            ]
        )
        return response.choices[0].message.content

    def split_content(self, content):
        # Split content into summary and metadata
        summary_pattern = re.compile(r'Summary:(.*?)Metadata:', re.DOTALL)
        metadata_pattern = re.compile(r'Metadata:(.*)', re.DOTALL)

        summary_match = summary_pattern.search(content)
        metadata_match = metadata_pattern.search(content)

        if summary_match and metadata_match:
            summary = summary_match.group(1).strip()
            metadata = metadata_match.group(1).strip()
            return summary, metadata
        else:
            return None, None

    def extract_metadata(self, metadata):
        # Extract metadata into a dictionary
        if metadata is None:
            print("Warning: Metadata is None")
            return {}
        self.metadata_dict = {"id": str(uuid.uuid4())}
        lines = metadata.split('\n')
        for line in lines:
            if ': ' in line:
                key, value = line.split(': ', 1)
                self.metadata_dict[key.strip()] = value.strip()
        return self.metadata_dict

    def remove_null_characters(self, text):
        # Remove null characters from text
        return text.replace('\x00', '')

    def _extract_page_text(self, page):
        text = page.get_text("text") or ""
        if text.strip():
            return self.remove_null_characters(text).strip()

        blocks = page.get_text("blocks") or []
        block_text = "\n".join(
            str(block[4]).strip()
            for block in blocks
            if len(block) > 4 and str(block[4]).strip()
        )
        if block_text.strip():
            return self.remove_null_characters(block_text).strip()

        words = page.get_text("words") or []
        word_text = " ".join(
            str(word[4]).strip()
            for word in words
            if len(word) > 4 and str(word[4]).strip()
        )
        if word_text.strip():
            return self.remove_null_characters(word_text).strip()

        return "No content on this page"

    def extract_text_from_pdf(self, pdf_path, bookname, document_type="theory"):
        # Extract text from PDF and create documents with metadata
        doc = fitz.open(pdf_path)
        text_with_metadata = []
        base_metadata = self.metadata_dict.copy()

        try:
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                text = self._extract_page_text(page)
                metadata = {
                    **base_metadata,
                    "page": page_num + 1,
                    "filename": bookname,
                    "document_type": document_type,
                    "source_type": "page",
                }

                print(f"Page {page_num + 1} extracted. Characters: {len(text)}")

                text_with_metadata.append(Document(
                    page_content=text,
                    metadata=metadata,
                ))
        finally:
            doc.close()

        summary = self.summary or "No summary available"
        summary_metadata = {
            **base_metadata,
            "page": 0,
            "filename": bookname,
            "document_type": document_type,
            "source_type": "summary",
        }
        text_with_metadata.append(Document(
            page_content=summary,
            metadata=summary_metadata,
        ))

        print(f"Total docs created: {len(text_with_metadata)}")
        self.EXTRACTED_DOCUMENTS.extend(text_with_metadata)
        return text_with_metadata

    def chunk_documents(self, documents):
        custom_separators = [
            "\n\nExercise", 
            "\n\nQuestion", 
            "\n\nExample", 
            "\n\nQ.", 
            "\n\n\d+\.", # Numbered lists
            "\n\n", 
            "\n", 
            ". ", 
            " ", 
            ""
        ]
        
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=600,
            chunk_overlap=150,
            separators=custom_separators,
            keep_separator=True
        )

        chunked_documents = []
        page_documents = [
            document for document in documents
            if document.metadata.get("source_type") != "summary"
        ]

        for document in documents:
            metadata = document.metadata.copy()

            if metadata.get("source_type") == "summary":
                summary_metadata = {
                    **metadata,
                    "chunk_index": 0,
                    "chunk_count": 1,
                }
                chunked_documents.append(Document(
                    page_content=document.page_content,
                    metadata=summary_metadata,
                ))
                continue

            chunks = splitter.split_text(document.page_content)
            chunk_count = len(chunks)

            for chunk_index, chunk_text in enumerate(chunks):
                chunk_metadata = {
                    **metadata,
                    "chunk_index": chunk_index,
                    "chunk_count": chunk_count,
                }
                chunked_documents.append(Document(
                    page_content=chunk_text,
                    metadata=chunk_metadata,
                ))

        chunk_lengths = [
            len(document.page_content)
            for document in chunked_documents
            if document.metadata.get("source_type") != "summary"
        ]
        page_count = len(page_documents)
        page_chunk_count = len(chunk_lengths)
        average_chunks_per_page = page_chunk_count / page_count if page_count else 0
        average_chunk_length = sum(chunk_lengths) / page_chunk_count if page_chunk_count else 0

        print(f"Pages extracted: {page_count}")
        print(f"Chunks created: {len(chunked_documents)}")
        print(f"Average chunks per page: {average_chunks_per_page:.2f}")
        print(f"Average chunk length: {average_chunk_length:.2f}")

        return chunked_documents


    def delete_vectors_by_filename_sql(self, filename):
        # Establish a direct connection to the database
        conn = psycopg2.connect(self.psycopg2_connection)
        cursor = conn.cursor()

        # Count how many rows will be affected
        count_query = """
        SELECT COUNT(*) FROM public.langchain_pg_embedding
        WHERE cmetadata->>'filename' = %s
        """
        cursor.execute(count_query, (filename,))
        count = cursor.fetchone()[0]

        # Delete the rows
        delete_query = """
        DELETE FROM public.langchain_pg_embedding
        WHERE cmetadata->>'filename' = %s
        """
        cursor.execute(delete_query, (filename,))

        # Commit the transaction and close the connection
        conn.commit()
        cursor.close()
        conn.close()
        print(f"Deleted {count} vectors with filename: {filename}")

    def get_vectors_by_filename(self, filename, document_type=None):
        conn = psycopg2.connect(self.psycopg2_connection)
        cursor = conn.cursor()

        document_type_filter = ""
        params = [filename]
        if document_type:
            document_type_filter = "AND cmetadata->>'document_type' = %s"
            params.append(document_type)

        fetch_query = """
        SELECT id, embedding, document, cmetadata FROM public.langchain_pg_embedding
        WHERE cmetadata->>'filename' = %s
        {document_type_filter}
        """.format(document_type_filter=document_type_filter)
        cursor.execute(fetch_query, params)
        rows = cursor.fetchall()

        conn.commit()
        cursor.close()
        conn.close()

        return rows

    def update_metadata_with_label_and_answer(self, filename, document_type=None):
        vectors = self.get_vectors_by_filename(filename, document_type=document_type)

        if not vectors:
            print(f"No vectors found with filename: {filename}")
            return

        conn = psycopg2.connect(self.psycopg2_connection)
        cursor = conn.cursor()
        updated_count = 0

        for row in vectors:
            record_id, embedding, document, metadata = row

            if isinstance(metadata, str):
                metadata_dict = json.loads(metadata)
            else:
                metadata_dict = metadata

            try:
                embedding_np = np.array(ast.literal_eval(embedding))
                embedding_reshaped = embedding_np.reshape(1, -1)

                predicted_label = self.svm_model.predict(embedding_reshaped)[0]
                metadata_dict['label'] = predicted_label

                metadata_dict['answer_is_required'] = predicted_label in ['objectives', 'exercises']

                text_content = document if document else metadata_dict.get('content', '')
                if text_content:
                    text_features = self.loaded_vectorizer.transform([text_content])
                    is_answer = bool(self.xgboost_model.predict(text_features)[0])
                    metadata_dict['is_answer'] = is_answer

                # Update the database
                update_query = """
                UPDATE public.langchain_pg_embedding
                SET cmetadata = %s
                WHERE id = %s
                """
                cursor.execute(update_query, (json.dumps(metadata_dict), record_id))
                updated_count += 1

            except Exception as e:
                print(f"Error processing record {record_id}: {str(e)}")
                continue

        conn.commit()
        cursor.close()
        conn.close()

        print(f"Successfully updated {updated_count} records with label and answer predictions")

    def find_answer_context(self, page_number):
        answer_context = ''
        start_flag = False
        for record in self.PG_EMBEDDINGS:
            answer_page: Document = record['document']
            answer_page_number = answer_page.metadata.get('page')
            if answer_page_number is None or int(answer_page_number) <= int(page_number):
                continue

            print(answer_page.metadata)
            if answer_page.metadata.get('is_answer'):
                start_flag = True
                print(f"is answer is true, page_number: {page_number} answer_page: {answer_page.metadata.get('page')}")
                answer_context += answer_page.page_content
                continue

            if start_flag:
                break

        return answer_context

    def update_metadata(self, db_cursor, record_id, new_metadata: dict):
        update_sql = """
                UPDATE public.langchain_pg_embedding
                SET cmetadata = %s
                WHERE id = %s
                """
        db_cursor.execute(update_sql, (json.dumps(new_metadata), record_id))

    def ingest_answers_as_metadata(self):
        conn = psycopg2.connect(self.psycopg2_connection)
        cursor = conn.cursor()
        for record in self.PG_EMBEDDINGS:
            metadata_dict = record['document'].metadata
            record_id = record['record_id']
            if metadata_dict.get('answer_is_required', False):
                page_number = metadata_dict.get('page')
                print(record_id, page_number)
                answer_context = self.find_answer_context(page_number)
                metadata_dict['answer_context'] = answer_context
                self.update_metadata(db_cursor=cursor, record_id=record_id, new_metadata=metadata_dict)
                continue
        print(f"Vectors for the book updated successfully.")
        conn.commit()
        conn.close()

    def process_pdf(self, pdf_path, bookname, document_type="theory"):
        # Main execution flow
        pdf_content = self.read_pdf(pdf_path)
        meaningful_chunks = self.create_meaningful_chunks(pdf_content)

        # Split the content
        self.summary, metadata = self.split_content(meaningful_chunks)
        self.metadata_dict = self.extract_metadata(metadata)
        pdf_text_with_metadata = self.extract_text_from_pdf(
            pdf_path,
            bookname,
            document_type=document_type,
        )
        chunked_documents = self.chunk_documents(pdf_text_with_metadata)

        doc_ids = [str(uuid.uuid4()) for _ in chunked_documents]

        # Data insertion
        print("Started data insertion")
        self.vectorstore.add_documents(chunked_documents, ids=doc_ids)
        print("Data insertion complete")
        print("Data lablling start.....")
        self.update_metadata_with_label_and_answer(bookname, document_type=document_type)
        print("Data lablling end")
        self.fetch_pg_embeddings(book_name=bookname, document_type=document_type)
        print("ingest answer as metadata start.....")
        self.ingest_answers_as_metadata()
        print("book insert successfully....")
# Usage
# if __name__ == "__main__":
#     filename = "HCV _Volume 2"
#     book_processor = PDFProcessor(pdf_path=filename)
#     book_processor.fetch_pg_embeddings(book_name=filename)
#     book_processor.ingest_answers_as_metadata()
