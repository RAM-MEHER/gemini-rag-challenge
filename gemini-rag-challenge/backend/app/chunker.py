def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 100) -> list:
    """
    Splits text into overlapping chunks.
    """
    chunks = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        # Move forward, but step back by 'overlap' to keep context
        start += (chunk_size - overlap)
    
    return chunks