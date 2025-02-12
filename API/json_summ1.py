import os
import json
import time
import tiktoken
import logging
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from groq import Groq
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type
from concurrent.futures import ThreadPoolExecutor, as_completed
from multiprocessing import Manager

# Load environment variables (for API keys and other configurations)
load_dotenv()

# Configure logging for errors
logging.basicConfig(
    filename='summary_errors.log',
    level=logging.ERROR,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Initialize the client for API calls (assuming Groq or another service)
client = Groq()  # Adjust this to your specific API client initialization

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
        return "" # Return empty string to continue processing

# Function to chunk the text for summarization
def chunk_text(text, max_tokens=4000):  # Adjust max_tokens based on the API limits
    encoder = tiktoken.get_encoding("cl100k_base")
    tokens = encoder.encode(text)
    return [encoder.decode(tokens[i:i + max_tokens]) for i in range(0, len(tokens), max_tokens)]

# Summarize a chunk of text using the API
@retry(
    wait=wait_exponential(multiplier=20, min=20, max=300),  # Retry logic with exponential backoff
    stop=stop_after_attempt(3),
    retry=retry_if_exception_type((Exception,)),  # Retry on all exceptions
)
def summarize_chunk(chunk):
    try:
        completion = client.chat.completions.create(
            model="deepseek-r1-distill-llama-70b",  # Specify your model
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Summarize this legal document quickly without thinking twice:\n{chunk}"}
            ],
            temperature=0.4,
            max_tokens=1500,  # Adjust as per API token limits
        )
        return completion.choices[0].message.content
    except Exception as e:
        logging.error(f"API Error: {str(e)}")
        raise  # Re-raise exception for tenacity to handle retries

# Process and summarize a single JSON file
def process_json_file(json_file_path, input_dir, output_dir, index, processed_files):
    try:
        # Skip already processed files
        if json_file_path in processed_files:
            print(f"Skipping already processed file: {json_file_path}")
            return

        print(f"Processing: {json_file_path}")

        # Extract text from JSON file
        extracted_text = extract_text_from_json(json_file_path)

        if not extracted_text:  # Skip if extraction failed
            logging.warning(f"Skipping {json_file_path} due to empty extracted text.")
            return

        # Chunk the extracted text for summarization
        document_chunks = chunk_text(extracted_text, max_tokens=4000)

        # Summarize each chunk in parallel
        with ThreadPoolExecutor(max_workers=5) as executor:  # Adjust max_workers as needed
            futures = [executor.submit(summarize_chunk, chunk) for chunk in document_chunks]
            summaries = [future.result() for future in as_completed(futures)]  # Collect summaries as they complete

        # Combine all summaries into one final summary
        final_summary = "\n".join(summaries)

        # Create output directory structure mirroring input directory structure
        relative_path = os.path.relpath(os.path.dirname(json_file_path), start=input_dir)
        output_subdir = os.path.join(output_dir, relative_path)
        os.makedirs(output_subdir, exist_ok=True)

        # Save the final summary to the output directory with unique filename
        summary_file_name = f"summary_{index}.txt"
        summary_file_path = os.path.join(output_subdir, summary_file_name)

        with open(summary_file_path, "w", encoding="utf-8") as summary_file:
            summary_file.write(final_summary)

        print(f"Summary saved: {summary_file_path}")

        # Mark file as processed
        processed_files.add(json_file_path) # Add the file to processed_files

    except Exception as e:
        logging.error(f"Critical error processing {json_file_path}: {str(e)}")

# Function to collect all JSON file paths with a limit of 3 per directory
def collect_json_files(input_dir):
    """Recursively collect up to 3 JSON files per directory in input_dir"""
    json_files = []
    index = 1

    for root, _, files in os.walk(input_dir):
        count_per_directory = 0  # Track how many files have been added per directory

        for file in files:
            if file.endswith(".json"):
                if count_per_directory < 3:  # Limit to 3 files per directory
                    json_files.append((os.path.join(root, file), index))
                    index += 1
                    count_per_directory += 1

                else:
                    break  # Stop adding files once the limit is reached

    return json_files

# Process all JSON files using parallel processing
def process_json_directory(input_dir, output_dir):
    """Process JSON files and summarize them"""
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    json_files = collect_json_files(input_dir)

    # Use a Manager to share the processed_files set across processes
    manager = Manager()
    processed_files = manager.list()

    with ThreadPoolExecutor(max_workers=5) as executor:  # Adjust max_workers as needed
        futures = [
            executor.submit(process_json_file, json_file_path, input_dir, output_dir, index, processed_files)
            for json_file_path, index in json_files
        ]
        for future in as_completed(futures):
            future.result()

# Main function to execute the entire workflow
def main(input_dir, output_dir):
    print(f"Starting processing of JSON files in {input_dir}...")
    process_json_directory(input_dir, output_dir)
    print(f"\nProcessing complete! All summaries are saved in {output_dir}.")

if __name__ == "__main__":
    input_directory = "./data"  # Path to your main data folder containing subdirectories with JSON files
    output_directory = "./output_summaries"  # Path to the directory where summaries will be saved
    main(input_directory, output_directory)
