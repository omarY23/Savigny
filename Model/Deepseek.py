from groq import Groq
from dotenv import load_dotenv
import os

load_dotenv()

# Initialize Groq client
client = Groq()

# 1. Read input.txt
with open("/home/vidhan/Desktop/172553.txt", "r") as f:
    document_content = f.read()

# 2. Create structured prompt template
system_prompt = """You are a legal expert assistant. Summarize documents using this format:
S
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

# 3. Generate summary
completion = client.chat.completions.create(
    model="deepseek-r1-distill-llama-70b",
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Summarize this legal document:\n{document_content}"}
    ],
    temperature=0.3,  # Lower for factual accuracy
    max_tokens=2000,
    top_p=0.9,
    stream=False
)

# 4. Save output
summary = completion.choices[0].message.content
print("Generated Summary:\n")
print(summary)

# Optional: Save to file
with open("summary_output.txt", "w") as f:
    f.write(summary)