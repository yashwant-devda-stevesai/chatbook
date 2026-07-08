# Chatbook Backend

## Overview
Chatbook is a powerful AI-driven platform that allows users to interact with, search, and chat with books (PDFs) using large language models. The backend is built with Django and Django REST Framework, integrating seamlessly with LangChain, OpenAI, and vector databases (Pinecone and pgvector) for intelligent document retrieval and conversational AI.

This repository contains the backend API services for user authentication, book management, document embedding, chat history, and payments processing using background tasks.

## Key Features
- **AI-Powered Chat:** Chat with books using LangChain and OpenAI models (RAG architecture).
- **Document Processing:** Ingests PDFs, extracts text, and generates embeddings.
- **Vector Search:** Uses pgvector and Pinecone for efficient similarity search across book contents.
- **Machine Learning Integration:** Uses SVM and XGBoost models for specialized data classification/embeddings.
- **Authentication & Security:** Robust JWT-based authentication, Google Sign-In, and OTP verification.
- **Asynchronous Tasks:** Uses Celery and Redis to handle heavy processing (e.g., payments, document ingestion) in the background.
- **Storage:** Integrates with AWS S3 via `django-storages` for secure document and media storage.

## Tech Stack
- **Framework:** Python, Django, Django REST Framework
- **AI/ML:** LangChain, OpenAI API, Scikit-Learn, XGBoost, NLTK
- **Vector Databases:** pgvector (PostgreSQL), Pinecone
- **Database:** PostgreSQL (with `psycopg` and `SQLAlchemy`)
- **Task Queue:** Celery, Redis, APScheduler
- **PDF Processing:** PyMuPDF, pdfplumber, pdfminer, PyPDF2
- **Testing:** Pytest, Locust (Load Testing)

## Project Structure
- `chatbookapp`: Core app handling auth, profiles, and API views.
- `chatbook_version4`: Project configuration and settings.
- `book_insertion_app`: Handles book ingestion and vector embedding.
- `payments`: Handles subscription and transaction management.
- `chatbook_conversation`: Manages user-book chat history and context.

## Installation & Setup

### Prerequisites
- Python 3.9+
- PostgreSQL (with `pgvector` extension)
- Redis (for Celery)

### Local Development Setup

1. **Clone the repository:**
   ```bash
   git clone <your-repository-url>
   cd chatbook-backend-main
   ```

2. **Create a virtual environment & activate it:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Environment Variables:**
   Create a `.env` file in the root directory based on the project requirements. You will need keys for:
   - Django `SECRET_KEY`
   - Database credentials (URL)
   - OpenAI `OPENAI_API_KEY`
   - Pinecone API keys
   - AWS S3 credentials
   - Google OAuth credentials

5. **Apply database migrations:**
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

6. **Start Redis Server (Required for Celery):**
   Make sure your Redis server is running locally on port 6379.

7. **Run Celery Worker:**
   ```bash
   celery -A chatbook_version4 worker -l info
   ```

8. **Run the Django Development Server:**
   ```bash
   python manage.py runserver
   ```

The API will be accessible at `http://127.0.0.1:8000/`.

## Core API Endpoints

### Authentication Routes
- `POST /api/auth/register/` - Register User
- `POST /api/auth/verify-otp/` - Verify OTP
- `POST /api/auth/login/` - Login User
- `POST /api/auth/google-signin/` - Google Sign-In
- `POST /api/token/` - Obtain JWT Token
- `POST /api/token/refresh/` - Refresh JWT Token

### Book & Search Routes
- `GET /api/get-books/` - Get available books
- `GET /api/search-books/` - Search book list
- `GET /api/books/genres/` - List book genres

*Refer to the Postman collection (`chatpdf.postman_collection.json`) included in the repository for detailed request/response payloads.*
