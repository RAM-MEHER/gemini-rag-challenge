import io
from pypdf import PdfReader
import docx

def parse_document(filename: str, file_bytes: bytes) -> str:
    """
    Extracts text from PDF, DOCX, or TXT files.
    """
    text = ""
    
    if filename.endswith(".pdf"):
        pdf_reader = PdfReader(io.BytesIO(file_bytes))
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
            
    elif filename.endswith(".docx"):
        doc = docx.Document(io.BytesIO(file_bytes))
        for para in doc.paragraphs:
            text += para.text + "\n"
            
    elif filename.endswith(".txt"):
        text = file_bytes.decode("utf-8")
        
    else:
        raise ValueError("Unsupported file format")
        
    return text.strip()