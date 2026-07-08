from django.db import migrations


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("chatbookapp", "0026_document_remove_paymenttransactionp2_retry_number"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            ALTER TABLE public.langchain_pg_embedding
            ALTER COLUMN embedding TYPE vector(1536)
            USING embedding::vector(1536);

            CREATE INDEX IF NOT EXISTS langchain_pg_embedding_hnsw_cosine_idx
            ON public.langchain_pg_embedding
            USING hnsw (embedding vector_cosine_ops);
            """,
            reverse_sql="""
            DROP INDEX IF EXISTS public.langchain_pg_embedding_hnsw_cosine_idx;

            ALTER TABLE public.langchain_pg_embedding
            ALTER COLUMN embedding TYPE vector
            USING embedding::vector;
            """,
        ),
    ]
