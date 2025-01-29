import re
from transformers import pipeline
from PyPDF2 import PdfReader

# Load an AI model for summarization
summarizer = pipeline("summarization", model="facebook/bart-large-cnn", framework="pt")

def extract_text_from_pdf(file_path):
    """Extract text from a PDF file."""
    reader = PdfReader(file_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text()
    return text

def split_into_chunks(text, chunk_size=500):
    """
    Split the text into chunks of approximately `chunk_size` words.
    Returns chunks and the section heading (if possible) for context.
    """
    chunks = []
    current_chunk = []
    word_count = 0
    
    for paragraph in text.split("\n"):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        
        words = paragraph.split()
        if word_count + len(words) > chunk_size:
            chunks.append(" ".join(current_chunk))
            current_chunk = []
            word_count = 0
        
        current_chunk.append(paragraph)
        word_count += len(words)
    
    if current_chunk:
        chunks.append(" ".join(current_chunk))
    
    return chunks

def generate_prompt_completion_pairs(chunks):
    """
    Generate prompt-completion pairs using an AI model for summarization.
    """
    prompt_completion_pairs = []
    for chunk in chunks:
        # Summarize the chunk to create a relevant prompt
        try:
            prompt = summarizer(chunk, max_length=50, min_length=10, do_sample=False)[0]["summary_text"]
        except Exception as e:
            print(f"Error summarizing chunk: {e}")
            continue

        # Ensure the completion is under 512 tokens
        completion = chunk[:min(len(chunk), 512)]
        prompt_completion_pairs.append({"prompt": prompt, "completion": completion})
    
    return prompt_completion_pairs

def save_to_json(pairs, output_file):
    """Save the prompt-completion pairs to a JSON file."""
    import json
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(pairs, f, indent=4)

# Main workflow
if __name__ == "__main__":
    # Path to your legal PDF document
    pdf_path = "legal_document.pdf"
    
    # Extract text from the document
    text = extract_text_from_pdf(pdf_path)

    # Split text into chunks of 500 words each
    chunks = split_into_chunks(text, chunk_size=500)

    # Generate prompt-completion pairs
    pairs = generate_prompt_completion_pairs(chunks)

    # Save the pairs to a JSON file
    save_to_json(pairs, "prompt_completion_pairs.json")

    print("Prompt-completion pairs generated and saved to 'prompt_completion_pairs.json'")
