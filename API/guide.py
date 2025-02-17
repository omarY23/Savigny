from groq import Groq
from dotenv import load_dotenv
# Initialize the Groq client
load_dotenv()
client = Groq()

# Read the content of the uploaded file
file_path = "extracted_summaries.txt"
with open(file_path, "r", encoding="utf-8") as file:
    file_content = file.read()

# Define the prompt for summarization
messages = [
    {"role": "system", "content": "You are an AI assistant that summarizes legal documents concisely."},
    {"role": "user", "content": f"Summarize the following legal cases and key findings:\n\n{file_content}"}
]

# Call the Groq API to generate the summary
completion = client.chat.completions.create(
    model="llama-3.3-70b-versatile",
    messages=messages,
    temperature=0.7,
    max_completion_tokens=2048,
    top_p=1,
    stream=True,
    stop=None,
)

# Print the summary output
for chunk in completion:
    print(chunk.choices[0].delta.content or "", end="")
