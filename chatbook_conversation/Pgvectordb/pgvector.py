import os
import time
import hashlib
from langchain_postgres.vectorstores import PGVector
from django.conf import settings
from django.core.cache import cache
from langchain_openai import OpenAIEmbeddings
from langchain_core.documents import Document
import psycopg2
from tenacity import retry, wait_exponential, stop_after_attempt
from logger import get_app_logger

CACHE_TTL_SECONDS = 60 * 60 * 24
LOG = get_app_logger("conversation")

class PGVectorStore:
    def __init__(self):
        """
        Initializes a PGVectorStore instance.

        :param embeddings: The embeddings object to use.
        :param connection_string: The database connection string.
        :param collection_name: The name of the collection to store vectors. Default is 'exclusive_book'.
        :param use_jsonb: Whether to use JSONB for storage. Default is True.
        """
        self.OPENAI_API_KEY = settings.OPENAI_API_KEY
        self.embeddings = OpenAIEmbeddings(
            model="text-embedding-3-small",
            openai_api_key=settings.OPENAI_API_KEY,
        )
        print(f"Embedding model: {self.embeddings.model}")
        self.connection_string = settings.CONNECTION_STRING        
        self.vector_store = PGVector(
            embeddings=self.embeddings,
            embedding_length=1536,
            collection_name='exclusive_book',
            connection=self.connection_string,
            use_jsonb=True,
        )
        self.psycopg2_connection = settings.PSYCOPG2_CONNECTION_STRING

    def bm25_search(self, query, book_name, k=10):
        try:
            conn = psycopg2.connect(self.psycopg2_connection)
            cursor = conn.cursor()
            search_query = """
                SELECT document, cmetadata
                FROM public.langchain_pg_embedding
                WHERE cmetadata->>'filename' = %s 
                AND to_tsvector('english', document) @@ plainto_tsquery('english', %s)
                LIMIT %s;
            """
            cursor.execute(search_query, (book_name, query, k))
            rows = cursor.fetchall()
            docs = []
            for row in rows:
                docs.append(Document(page_content=row[0], metadata=row[1]))
            cursor.close()
            conn.close()
            return docs
        except Exception as e:
            print(f"BM25 Search failed: {e}")
            return []
        
    @retry(wait=wait_exponential(multiplier=1, min=2, max=10), stop=stop_after_attempt(3))
    def similarity_search(self, query, book_name, k=10, page=None, filter_query=None, query_vector=None):
        """
        Performs a similarity search on the vector store.

        :param query: The query string or vector to search for.
        :param k: The number of similar results to retrieve. Default is 10.
        :param filter_query: An optional filter for the search.
        :param query_vector: Optional pre-computed embedding vector to avoid re-embedding.
        :return: List of similar items and their metadata.
        """
        retrieval_start = time.perf_counter()
        LOG.info(f"QUERY_FOR_RETRIEVAL: {query!r}")
        
        # Determine filter_query first so it can be used in cache key
        if filter_query is None:
            if isinstance(page, list):
                filter_query = {
                    "$and": [
                        {"filename":book_name},
                        { "page": { "$in": page }}
                    ]
                }
            elif page:
                filter_query = {
                    "$and": [
                        {"filename":book_name},
                        { "page": { "$in": [ int(page), int(page)+1,int(page)-1] }}
                    ]
                }
            elif page == 0:
                filter_query = {
                    "$and": [
                        {"filename":book_name},
                        { "page": { "$in": [int(page)] }},
                    ]
                }
            else:        
                filter_query = {
                    "$or": [
                        {"filename":book_name},
                    ]
                }

        normalized = f"{book_name}:{query}:{filter_query}".lower().strip()
        cache_key = "retrieval:" + hashlib.md5(
            normalized.encode("utf-8")
        ).hexdigest()
        print("CACHE_KEY:", cache_key)
        cache_lookup_start = time.perf_counter()
        cached_docs = cache.get(cache_key)
        cache_lookup_ms = (time.perf_counter() - cache_lookup_start) * 1000
        print("CACHE_LOOKUP_MS:", round(cache_lookup_ms, 2))
        print("CACHE_LATENCY_MS:", round(cache_lookup_ms, 2))
        if cached_docs is not None:
            print("CACHE_HIT")
            print("BOOK:", book_name)
            print("QUERY:", repr(query))
            print("RETRIEVED_DOCS:", len(cached_docs))
            print("VECTOR_SEARCH_MS:", 0)
            print("TOTAL_RETRIEVAL_MS:", round((time.perf_counter() - retrieval_start) * 1000, 2))
            return cached_docs

        print("CACHE_MISS")
        print("BOOK:", book_name)
        print("QUERY:", repr(query))
        print("FILTER:", filter_query)
        print("K:", k)
        
        vector_search_start = time.perf_counter()
        
        vector_docs = []
        docs_with_scores = []
        try:
            if query_vector:
                docs_with_scores = self.vector_store.similarity_search_with_score_by_vector(query_vector, k=k, filter=filter_query)
            else:
                docs_with_scores = self.vector_store.similarity_search_with_score(query, k=k, filter=filter_query)
            vector_docs = [d for d, s in docs_with_scores]
            vector_search_ms = (time.perf_counter() - vector_search_start) * 1000
            print("VECTOR_SEARCH_MS:", round(vector_search_ms, 2))
        except Exception as e:
            print(f"VECTOR_SEARCH_FAILED (Fallback to BM25): {e}")

        
        # Perform BM25 Search
        bm25_docs = self.bm25_search(query, book_name, k=5)
        
        # Merge results by interleaving to prioritize BM25 exact matches
        from itertools import zip_longest
        merged_docs = []
        for v, b in zip_longest(vector_docs, bm25_docs):
            if v: merged_docs.append(v)
            if b: merged_docs.append(b)
        
        # Deduplicate
        seen_pages_content = set()
        docs = []
        for d in merged_docs:
            key = f"{d.metadata.get('page')}_{d.page_content[:50]}"
            if key not in seen_pages_content:
                seen_pages_content.add(key)
                docs.append(d)
                
        cache.set(cache_key, docs, CACHE_TTL_SECONDS)
        print("RETRIEVED_DOCS:", len(docs))
        for i, (doc, score) in enumerate(docs_with_scores[:8]):
            print(f"DOC_SCORE {i}:", score)
            print(f"PAGE {i}:", doc.metadata.get('page'))
            print(f"CHUNK {i}:", doc.page_content[:500])
        print("TOTAL_RETRIEVAL_MS:", round((time.perf_counter() - retrieval_start) * 1000, 2))
        return docs
        
    
