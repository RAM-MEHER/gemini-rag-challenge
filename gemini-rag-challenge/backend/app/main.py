from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional
import uuid
import io
from fpdf import FPDF

# Import our helper modules
from app.parser import parse_document
from app.chunker import chunk_text
from app.rag import find_relevant_chunks, ask_gemini

app = FastAPI()

# --- In-Memory Database ---
# Documents: Stores status and chunks
db = {}
# Sessions: Stores conversation history
sessions = {}

# --- Data Models ---
class AskRequest(BaseModel):
    document_id: str
    question: str
    session_id: Optional[str] = None

# --- Background Tasks ---
def process_file_task(doc_id: str, filename: str, file_bytes: bytes):
    try:
        # 1. Parse Text
        text = parse_document(filename, file_bytes)
        
        # 2. Chunk Text
        text_chunks = chunk_text(text, chunk_size=1000, overlap=100)
        
        # 3. Store structured chunks
        formatted_chunks = [
            {"chunk_id": i, "text": chunk} 
            for i, chunk in enumerate(text_chunks)
        ]
        
        db[doc_id]["chunks"] = formatted_chunks
        db[doc_id]["status"] = "completed"
        
    except Exception as e:
        print(f"Error processing {doc_id}: {e}")
        db[doc_id]["status"] = "failed"

# --- API Endpoints ---

@app.get("/")
def read_root():
    return {"message": "Backend is running!"}

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.post("/upload", status_code=202)
async def upload_document(
    background_tasks: BackgroundTasks, 
    file: UploadFile = File(...)
):
    allowed_extensions = [".pdf", ".docx", ".txt"]
    filename = file.filename.lower()
    
    if not any(filename.endswith(ext) for ext in allowed_extensions):
        raise HTTPException(status_code=400, detail="Unsupported file type")

    # Generate ID
    doc_id = str(len(db) + 1)
    
    # Initialize DB entry
    db[doc_id] = {
        "filename": file.filename,
        "status": "processing",
        "chunks": []
    }
    
    # Read file content
    content = await file.read()
    
    # Start Background Task
    background_tasks.add_task(process_file_task, doc_id, file.filename, content)
    
    return {
        "document_id": doc_id,
        "filename": file.filename,
        "message": "Document accepted for processing."
    }

@app.get("/documents/{doc_id}/status")
def get_document_status(doc_id: str):
    if doc_id not in db:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "document_id": doc_id, 
        "status": db[doc_id]["status"]
    }

@app.get("/documents/{doc_id}/chunks")
def get_document_chunks(doc_id: str):
    if doc_id not in db:
        raise HTTPException(status_code=404, detail="Document not found")
        
    if db[doc_id]["status"] != "completed":
        raise HTTPException(status_code=400, detail="Document not yet processed")
        
    return {
        "document_id": doc_id,
        "chunks": db[doc_id]["chunks"]
    }

@app.post("/ask")
def ask_question(request: AskRequest):
    # 1. Validate Document
    if request.document_id not in db:
        raise HTTPException(status_code=404, detail="Document not found")
    
    doc = db[request.document_id]
    if doc["status"] != "completed":
        raise HTTPException(status_code=400, detail="Document processing not finished")

    # 2. Setup Session
    session_id = request.session_id or str(uuid.uuid4())
    if session_id not in sessions:
        sessions[session_id] = []

    # 3. Retrieve Relevant Chunks
    relevant_chunks = find_relevant_chunks(request.question, doc["chunks"])
    
    # 4. Call Gemini (or Mock)
    result = ask_gemini(request.question, relevant_chunks)
    
    # 5. Update History
    sessions[session_id].append({"role": "user", "content": request.question})
    sessions[session_id].append({"role": "assistant", "content": result["answer"]})

    return {
        "answer": result["answer"],
        "session_id": session_id,
        "source_chunks": relevant_chunks,
        "batch_size": len(relevant_chunks),
        "tokens_used": result["tokens_used"]
    }

@app.get("/session/{session_id}")
def get_session_history(session_id: str):
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session_id": session_id, "history": sessions[session_id]}

@app.get("/session/{session_id}/export")
def export_session_pdf(session_id: str):
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
        
    history = sessions[session_id]
    
    # Create PDF
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_font("Arial", size=12)
    
    # Title
    pdf.set_font("Arial", 'B', 16)
    pdf.cell(0, 10, f"Conversation Log: {session_id}", ln=True, align='C')
    pdf.ln(10)
    
    for msg in history:
        role = "User" if msg['role'] == 'user' else "Gemini Assistant"
        content = msg['content']
        
        # Header (Role)
        pdf.set_font("Arial", 'B', 12)
        # Blue for User, Green for AI
        pdf.set_text_color(0, 0, 128) if role == "User" else pdf.set_text_color(0, 128, 0)
        pdf.cell(0, 10, role + ":", ln=True)
        
        # Body (Content)
        pdf.set_font("Arial", size=10)
        pdf.set_text_color(0, 0, 0)
        
        # Use multi_cell for text wrapping
        # Encode latin-1 to handle basic special characters in FPDF
        safe_content = content.encode('latin-1', 'replace').decode('latin-1')
        pdf.multi_cell(0, 6, safe_content)
        pdf.ln(5)
        
    # Output to buffer
    pdf_output = io.BytesIO()
    pdf.output(pdf_output)
    pdf_output.seek(0)
    
    # Return as download
    headers = {
        'Content-Disposition': f'attachment; filename="session_{session_id}.pdf"'
    }
    return StreamingResponse(pdf_output, media_type="application/pdf", headers=headers)