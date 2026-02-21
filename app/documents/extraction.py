import os
from pathlib import Path
from PyPDF2 import PdfReader
from app.logger import get_logger

logger = get_logger(__name__)


def extract_text(file_path: str, file_type: str) -> str:
    """
    Extract text from a given file path based on its type.
    Handles 'txt' and 'pdf' exactly as required by the CHECK constraint.
    """
    path = Path(file_path)
    
    if not path.exists():
        logger.error(f"File not found for extraction: {file_path}")
        raise FileNotFoundError(f"File not found: {file_path}")

    logger.debug(f"Extracting text from {file_type} file: {file_path}")
    text = ""

    if file_type == "txt":
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()

    elif file_type == "pdf":
        try:
            reader = PdfReader(str(path))
            for i, page in enumerate(reader.pages):
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        except Exception as e:
            logger.error(f"PDF extraction failed for {file_path}: {str(e)}")
            raise ValueError(f"Failed to read PDF file: {str(e)}")

    else:
        logger.error(f"Unsupported extraction file type: {file_type}")
        raise ValueError(f"Unsupported file type: {file_type}")

    if not text.strip():
        logger.warning(f"No text could be extracted from {file_path}")
        
    return text.strip()
