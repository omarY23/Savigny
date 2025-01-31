from groq import Groq
from dotenv import load_dotenv
import tiktoken
import time
import os

load_dotenv()
client = Groq()

# Read and chunk input.txt
with open("/home/vidhan/Desktop/172553.txt", "r") as f:
    document_content = f.read()

def chunk_text(text, max_tokens=5000):
    # Use a specific tokenizer
    encoder = tiktoken.get_encoding("cl100k_base")  # Replace with the appropriate tokenizer
    tokens = encoder.encode(text)
    chunks = []
    for i in range(0, len(tokens), max_tokens):
        chunk = tokens[i:i + max_tokens]
        chunks.append(encoder.decode(chunk))
    return chunks

document_chunks = chunk_text(document_content)

# System prompt
system_prompt = "Summarize this legal document in 5 bullet points focusing on laws cited and penalties."

# Process chunks
summaries = []
for chunk in document_chunks:
    completion = client.chat.completions.create(
        model="deepseek-r1-distill-llama-70b",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Summarize this legal document:\n{chunk}"}
        ],
        temperature=0.4,
        max_tokens=2000,
    )
    summaries.append(completion.choices[0].message.content)
    time.sleep(15)  # Stay under TPM limits

# Save final output
with open("summary.txt", "w") as f:
    f.write("\n".join(summaries))