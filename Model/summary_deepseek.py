import time
import tiktoken
from dotenv import load_dotenv 
from groq import Groq
import os 
import time

load_dotenv()
client = Groq()
# Read and chunk input.txt
with open("./../API/output_texts/10.txt", "r") as f:
    document_content = f.read()

system_prompt = """You are a legal expert assistant. Summarize documents using this format:
1. **Case Title**: [Name]
2. **Key Issues**: 
   - [Bullet points]
3. **Background**: 
   - [Context]
4. **Legal Provisions**: 
   - [Relevant laws]
5. **Core Findings**: 
   - [Key analysis]
6. **Resolution**: 
   - [Outcome]
7. **Significance**: 
   - [Impact]

Use clear, concise language. Highlight statutory references like GDPR/SOX."""

def chunk_text(text, max_tokens=4000):  # Reduced to stay well below 6000 tokens
    encoder = tiktoken.get_encoding("cl100k_base")
    tokens = encoder.encode(text)
    chunks = []
    for i in range(0, len(tokens), max_tokens):
        chunk = tokens[i:i + max_tokens]
        chunks.append(encoder.decode(chunk))
    return chunks

document_chunks = chunk_text(document_content, max_tokens=4000)

# Process each chunk separately
summaries = []
for chunk in document_chunks:
    try:
        completion = client.chat.completions.create(
            model="deepseek-r1-distill-llama-70b",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Summarize this legal document:\n{chunk}"}
            ],
            temperature=0.4,
            max_tokens=1500,  # Reduced to stay within limits
        )
        summaries.append(completion.choices[0].message.content)
        
        time.sleep(20)  # Increased delay to manage TPM

    except Exception as e:
        print(f"Error processing chunk: {e}")
        time.sleep(30)  # Wait before retrying

# Save final output
with open("summary_010.txt", "w") as f:
    f.write("\n".join(summaries))
