import streamlit as st
import requests
import time

API_URL = "http://api:8000"

st.title("Gemini RAG System")

# 1. Upload Section
st.header("1. Upload Document")
uploaded_file = st.file_uploader("Choose a file", type=["pdf", "docx", "txt"])

if uploaded_file is not None:
    if st.button("Upload and Process"):
        with st.spinner("Uploading..."):
            files = {"file": (uploaded_file.name, uploaded_file, uploaded_file.type)}
            response = requests.post(f"{API_URL}/upload", files=files)
            
            if response.status_code == 202:
                data = response.json()
                doc_id = data['document_id']
                st.success(f"Upload Accepted! Processing ID: {doc_id}")
                
                # Polling for completion
                status_placeholder = st.empty()
                while True:
                    status_res = requests.get(f"{API_URL}/documents/{doc_id}/status")
                    status = status_res.json()['status']
                    
                    status_placeholder.info(f"Status: {status}...")
                    
                    if status == "completed":
                        status_placeholder.success("Processing Complete!")
                        
                        # Fetch and show chunks
                        chunks_res = requests.get(f"{API_URL}/documents/{doc_id}/chunks")
                        chunks = chunks_res.json()['chunks']
                        
                        st.write(f"**Total Chunks Created:** {len(chunks)}")
                        with st.expander("View First 3 Chunks"):
                            for chunk in chunks[:3]:
                                st.text(f"Chunk {chunk['chunk_id']}:\n{chunk['text'][:200]}...")
                        break
                    elif status == "failed":
                        status_placeholder.error("Processing Failed.")
                        break
                    
                    time.sleep(1) # Wait 1 second before checking again
            else:
                st.error(f"Error: {response.text}")

st.divider()

st.header("2. Ask a Question")

# We need a document ID to ask questions
if "doc_id" not in st.session_state:
    st.session_state.doc_id = None
    
# If the user just uploaded a file, save the ID to session state
if 'doc_id' in locals() and doc_id: # Check if doc_id variable exists from previous step
     st.session_state.doc_id = doc_id

doc_id_input = st.text_input("Document ID", value=st.session_state.doc_id if st.session_state.doc_id else "")

question = st.text_input("Your Question:")

if st.button("Ask Gemini"):
    if not doc_id_input or not question:
        st.warning("Please upload a document and type a question.")
    else:
        payload = {
            "document_id": doc_id_input,
            "question": question,
            "session_id": st.session_state.get("session_id", None)
        }
        
        with st.spinner("Thinking..."):
            res = requests.post(f"{API_URL}/ask", json=payload)
            
            if res.status_code == 200:
                data = res.json()
                st.session_state.session_id = data["session_id"]
                
                st.markdown(f"**Answer:** {data['answer']}")
                
                # Show Sources
                with st.expander("View Source Chunks Used"):
                    for chunk in data['source_chunks']:
                        st.info(f"Chunk {chunk['chunk_id']}: {chunk['text']}")
                
                # Show Stats
                st.caption(f"Tokens Used: {data['tokens_used']} | Batch Size: {data['batch_size']}")
                
            else:
                st.error(f"Error: {res.text}")

# Show History & Export
if st.session_state.get("session_id"):
    st.divider()
    st.header("3. Conversation History")
    
    col1, col2 = st.columns([1, 4])
    
    with col1:
        if st.button("Refresh History"):
            pass # Just triggers a re-run
            
    with col2:
        # Download Button
        # We need to fetch the PDF bytes from the backend
        pdf_res = requests.get(f"{API_URL}/session/{st.session_state.session_id}/export")
        if pdf_res.status_code == 200:
            st.download_button(
                label="📄 Download Conversation PDF",
                data=pdf_res.content,
                file_name=f"chat_history.pdf",
                mime="application/pdf"
            )
    
    # Display Chat
    hist_res = requests.get(f"{API_URL}/session/{st.session_state.session_id}")
    if hist_res.status_code == 200:
        history = hist_res.json()['history']
        for msg in history:
            role = "👤 You" if msg['role'] == 'user' else "🤖 Gemini"
            st.markdown(f"**{role}:** {msg['content']}")
            st.markdown("---")  