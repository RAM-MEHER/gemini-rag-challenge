import os
import google.generativeai as genai

# Configure Gemini
api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    print("Warning: GEMINI_API_KEY not found in environment variables")
else:
    genai.configure(api_key=api_key)

def find_relevant_chunks(question: str, chunks: list, limit: int = 5) -> list:
    """
    Simple Keyword Matching:
    Finds chunks that share the most words with the question.
    """
    question_words = set(question.lower().split())
    scored_chunks = []

    for chunk in chunks:
        text_words = set(chunk["text"].lower().split())
        # Count common words (intersection)
        score = len(question_words.intersection(text_words))
        if score > 0:
            scored_chunks.append((score, chunk))

    # Sort by score (highest match first) and take top 'limit'
    scored_chunks.sort(key=lambda x: x[0], reverse=True)
    
    # Return just the chunk objects
    return [item[1] for item in scored_chunks[:limit]]

def ask_gemini(question: str, context_chunks: list):
    """
    Constructs a prompt with context and sends it to Gemini.
    """
    if not api_key:
        return {"answer": "Error: API Key missing.", "tokens": 0}

    model = genai.GenerativeModel('gemini-pro')

    # Prepare the context text
    context_text = ""
    for i, chunk in enumerate(context_chunks):
        context_text += f"[CHUNK {chunk['chunk_id']}]: {chunk['text']}\n\n"

    # Strict System Prompt
    prompt = f"""
    You are a helpful assistant. Answer the user's question based ONLY on the provided text chunks below. 
    Cite the chunk IDs for each part of your answer (e.g. [Chunk 5]).
    If the answer is not in the provided text, say "I cannot find the answer in the document."

    USER QUESTION: {question}

    CONTEXT CHUNKS:
    {context_text}
    """

    try:
        response = model.generate_content(prompt)
        
        # Calculate usage (Estimate, as the API doesn't always return exact counts in simple mode)
        # We will count words as a rough proxy if metadata is missing, or use response metadata if available.
        # Note: Gemini API standard response object sometimes requires accessing usage_metadata
        
        usage = {
            "prompt_tokens": 0, # Placeholder
            "candidates_tokens": 0,
            "total_tokens": 0
        }
        
        if response.usage_metadata:
             usage["prompt_tokens"] = response.usage_metadata.prompt_token_count
             usage["candidates_tokens"] = response.usage_metadata.candidates_token_count
             usage["total_tokens"] = response.usage_metadata.total_token_count

        return {
            "answer": response.text,
            "tokens_used": usage
        }
    except Exception as e:
        return {"answer": f"Error communicating with Gemini: {str(e)}", "tokens_used": {}}