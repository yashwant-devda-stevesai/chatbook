import os
import logging
import traceback
from typing import Dict, List, Optional

import fitz  # PyMuPDF
import pikepdf

def setup_logging():
    """Configure logging for the PDF extraction process."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s: %(message)s',
        handlers=[
            logging.FileHandler('pdf_extraction.log'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

def create_extraction_directory(pdf_path: str) -> str:
    """
    Create directories for PDF extraction.
    
    Args:
        pdf_path (str): Path to the input PDF file
    
    Returns:
        str: Path to the created extraction directory
    """
    base_dir = 'extracted_books'
    os.makedirs(base_dir, exist_ok=True)
    
    pdf_filename = os.path.splitext(os.path.basename(pdf_path))[0]
    extraction_dir = os.path.join(base_dir, pdf_filename)
    os.makedirs(extraction_dir, exist_ok=True)
    
    return extraction_dir

def extract_pdf_metadata(pdf_path: str) -> Dict[str, str]:
    """
    Extract metadata from PDF using PyMuPDF and pikepdf.
    
    Args:
        pdf_path (str): Path to the PDF file
    
    Returns:
        Dict[str, str]: Extracted metadata
    """
    metadata = {}
    
    try:
        # PyMuPDF metadata extraction
        doc = fitz.open(pdf_path)
        doc_metadata = doc.metadata
        if doc_metadata:
            metadata.update({k: str(v) for k, v in doc_metadata.items() if v})
        doc.close()
        
        # Additional metadata from pikepdf
        with pikepdf.Pdf.open(pdf_path) as pdf:
            docinfo = pdf.docinfo
            for key, value in docinfo.items():
                if value is not None:
                    metadata[str(key)] = str(value)
    
    except Exception as e:
        logging.error(f"Metadata extraction error: {e}")
        logging.error(traceback.format_exc())
    
    return metadata

def extract_text_from_pdf(pdf_path: str, extraction_dir: str) -> List[str]:
    """
    Extract text from each page of PDF using PyMuPDF.
    
    Args:
        pdf_path (str): Path to the PDF file
        extraction_dir (str): Directory to save extracted text files
    
    Returns:
        List[str]: Extracted text for each page
    """
    extracted_texts = []
    
    try:
        # Open PDF with PyMuPDF
        doc = fitz.open(pdf_path)
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            
            # Extract text with various methods
            text = page.get_text("text")  # Plain text extraction
            
            # Fallback for complex layouts
            if not text.strip():
                # Try block-level text extraction
                blocks = page.get_text("blocks")
                text = "\n".join([block[4] for block in blocks if block[4].strip()])
            
            # Use default message if no content
            text = text.strip() if text.strip() else "No content on this page"
            
            # Save page text to file
            text_filename = os.path.join(extraction_dir, f'page_{page_num}.txt')
            with open(text_filename, 'w', encoding='utf-8') as text_file:
                text_file.write(text)
            
            extracted_texts.append(text)
        
        doc.close()
    
    except Exception as e:
        logging.error(f"Text extraction error: {e}")
        logging.error(traceback.format_exc())
    
    return extracted_texts

def process_pdf(pdf_path: str) -> Optional[Dict]:
    """
    Main function to process PDF and extract text and metadata.
    
    Args:
        pdf_path (str): Path to the PDF file
    
    Returns:
        Optional[Dict]: Extracted information or None if error occurs
    """
    logger = setup_logging()
    
    try:
        # Validate PDF path
        if not os.path.exists(pdf_path):
            logger.error(f"PDF file not found: {pdf_path}")
            return None
        
        # Create extraction directory
        extraction_dir = create_extraction_directory(pdf_path)
        
        # Extract metadata
        metadata = extract_pdf_metadata(pdf_path)
        
        # Extract text
        extracted_texts = extract_text_from_pdf(pdf_path, extraction_dir)
        
        return {
            'metadata': metadata,
            'extracted_texts': extracted_texts,
            'extraction_dir': extraction_dir
        }
    
    except Exception as e:
        logger.error(f"PDF processing error: {e}")
        logger.error(traceback.format_exc())
        return None

# Example usage
def main():
    pdf_path = 'hc-verma-concepts-of-physics-2-.pdf'  
    result = process_pdf(pdf_path)
    
    if result:
        print("Metadata:", result['metadata'])
        print(f"Extracted {len(result['extracted_texts'])} pages")
        print(f"Extraction directory: {result['extraction_dir']}")

if __name__ == "__main__":
    main()

# Required dependencies (install via pip):
# pip install PyMuPDF pikepdf