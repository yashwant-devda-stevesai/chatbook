from chatbookapp.chat.insert_pdf_vectore import PDFProcessor

filename = "New-HCV _Volume 1"


def test_update_metadata():
    book_processor = PDFProcessor(filename)
    book_processor.fetch_pg_embeddings(filename)
    book_processor.ingest_answers_as_metadata()


def test_update_metadata_with_label_and_answer():
    book_processor = PDFProcessor(pdf_path=filename)
    book_processor.update_metadata_with_label_and_answer(filename)
