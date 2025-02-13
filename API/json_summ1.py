import os
import json
import time
import tiktoken
import logging
import asyncio
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from groq import Groq  # ✅ Import Groq SDK (correct method)
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type
from concurrent.futures import ThreadPoolExecutor

# Load environment variables (for API keys and configurations)
load_dotenv()

# Configure logging for errors
logging.basicConfig(
    filename='summary_errors.log',
    level=logging.ERROR,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# ✅ Initialize the Groq API client correctly
client = Groq(api_key=os.getenv("GROQ_API_KEY"))  # ✅ Correctly set API key from .env

# Define system prompt for summarization
system_prompt = """You are a legal expert assistant. Summarize documents using this format:
1. Case Title: [Name]
2. Key Issues:
   - [Bullet points]
3. Background:
   - [Context]
4. Legal Provisions:
   - [Relevant laws]
5. Core Findings:
   - [Key analysis]
6. Resolution:
   - [Outcome]
7. Significance:
   - [Impact]

Use clear, concise language. Highlight statutory references like GDPR/SOX."""

# Extract readable text from HTML content using BeautifulSoup
def extract_text_from_html(html_content):
    soup = BeautifulSoup(html_content, 'html.parser')
    return soup.get_text(separator=' ', strip=True)

# Extract text from JSON files
def extract_text_from_json(json_file):
    """Extract all text from a JSON file that contains HTML content."""
    try:
        with open(json_file, 'r', encoding='utf-8') as file:
            data = json.load(file)

        extracted_text = []
        for key, value in data.items():
            if isinstance(value, str):  # If value is a string, extract text
                extracted_text.append(extract_text_from_html(value))

        return ' '.join(extracted_text)
    except Exception as e:
        logging.error(f"Error extracting text from JSON file {json_file}: {e}")
        return ""  # Return empty string to continue processing

# Function to chunk the text for summarization
def chunk_text(text, max_tokens=2000):  # Reduce max_tokens for faster summaries
    encoder = tiktoken.get_encoding("cl100k_base")
    tokens = encoder.encode(text)
    return [encoder.decode(tokens[i:i + max_tokens]) for i in range(0, len(tokens), max_tokens)]

# ✅ Corrected async function to call Groq API
async def summarize_chunk(chunk):
    """Call Groq's DeepSeek model to summarize a text chunk."""
    try:
        response = await asyncio.to_thread(
            client.chat.completions.create,
            model="deepseek-r1-distill-llama-70b",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Summarize this legal document:\n{chunk}"}
            ],
            temperature=0.4,
            max_tokens=1200  # Reduce max_tokens for speed
        )

        summary_text = response.choices[0].message.content.strip()

        if not summary_text:  # If the summary is empty, retry
            logging.error("Received empty summary response. Retrying...")
            raise Exception("Empty summary response")  # Force retry

        return summary_text

    except Exception as e:
        logging.error(f"Groq API Error: {str(e)}")
        return ""  # Return empty string if API fails

# Async function to process a single JSON file
async def process_json_file(json_file_path, output_dir, index):
    try:
        print(f"Processing: {json_file_path}")

        # Extract text from JSON file
        extracted_text = extract_text_from_json(json_file_path)

        if not extracted_text.strip():  # Skip if extraction failed
            logging.warning(f"Skipping {json_file_path} due to empty extracted text.")
            return

        # Chunk the extracted text for summarization
        document_chunks = chunk_text(extracted_text, max_tokens=2000)

        # Summarize each chunk in parallel using asyncio.gather()
        summaries = await asyncio.gather(*(summarize_chunk(chunk) for chunk in document_chunks))

        # Combine all summaries
        final_summary = "\n".join(filter(None, summaries))  # Remove empty responses

        if not final_summary.strip():  # Ensure summary is not empty before saving
            logging.warning(f"Skipping saving summary for {json_file_path} due to empty summary.")
            return

        # Save the final summary to the output directory with unique filename
        summary_file_name = f"summary_{index}.txt"
        summary_file_path = os.path.join(output_dir, summary_file_name)

        os.makedirs(output_dir, exist_ok=True)  # Ensure output directory exists

        with open(summary_file_path, "w", encoding="utf-8") as summary_file:
            summary_file.write(final_summary)

        print(f"Summary saved: {summary_file_path}")

    except Exception as e:
        logging.error(f"Critical error processing {json_file_path}: {str(e)}")

# Async function to process all JSON files
async def process_json_directory(input_dir, output_dir):
    json_files = [(os.path.join(root, file), index)
                  for index, (root, _, files) in enumerate(os.walk(input_dir), start=1)
                  for file in files if file.endswith(".json")]

    # Process files concurrently with a limit of 5 at a time
    concurrency_limit = 5
    for i in range(0, len(json_files), concurrency_limit):
        await asyncio.gather(*(process_json_file(json_file, output_dir, index) for json_file, index in json_files[i:i + concurrency_limit]))

# Main function to execute the entire workflow
def main(input_dir, output_dir):
    print(f"Starting processing of JSON files in {input_dir}...")
    asyncio.run(process_json_directory(input_dir, output_dir))
    print(f"\nProcessing complete! All summaries are saved in {output_dir}.")

if __name__ == "__main__":
    input_directory = "./data"  # Path to your main data folder containing subdirectories with JSON files
    output_directory = "./output_summaries2"  # Path to the directory where summaries will be saved
    main(input_directory, output_directory)
