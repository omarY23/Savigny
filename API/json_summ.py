import os
import json
import time
import tiktoken
import logging
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from groq import Groq
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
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
    with open(json_file, 'r', encoding='utf-8') as file:
        data = json.load(file)

    extracted_text = []
    for key, value in data.items():
        if isinstance(value, str):  # If value is a string, extract text
            extracted_text.append(extract_text_from_html(value))

    return ' '.join(extracted_text)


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
                {"role": "user", "content": f"Summarize this legal document:\n{chunk}"}
            ],
            temperature=0.4,
            max_tokens=1500,  # Adjust as per API token limits
        )
        return completion.choices[0].message.content
    except Exception as e:
        logging.error(f"API Error: {str(e)}")
        raise  # Re-raise exception for tenacity to handle retries


# Process and summarize a single JSON file
def process_json_file(json_file_path, output_dir, index, processed_files):
    if json_file_path in processed_files:
        print(f"Skipping already processed file: {json_file_path}")
        return  # Skip already processed files

    print(f"Processing: {json_file_path}")

    try:
        # Extract text from JSON file
        extracted_text = extract_text_from_json(json_file_path)

        # Chunk the extracted text for summarization (parallelized)
        with ProcessPoolExecutor() as executor:
            document_chunks = list(executor.map(chunk_text, [extracted_text]))

        # Flatten nested list of chunks (if necessary)
        document_chunks = sum(document_chunks, [])

        # Summarize each chunk in parallel using ThreadPoolExecutor
        summaries = []
        with ThreadPoolExecutor(max_workers=5) as executor:
            future_to_chunk = {executor.submit(summarize_chunk, chunk): chunk for chunk in document_chunks}
            for future in as_completed(future_to_chunk):
                try:
                    summaries.append(future.result())
                except Exception as e:
                    logging.error(f"Error processing chunk: {e}")

        # Combine all summaries
        final_summary = "\n".join(summaries)

        # Save the final summary to the output directory with unique filename
        summary_file_name = f"summary_{index}.txt"
        summary_file_path = os.path.join(output_dir, summary_file_name)

        with open(summary_file_path, "w", encoding="utf-8") as summary_file:
            summary_file.write(final_summary)

        print(f"Summary saved: {summary_file_path}")

        # Mark file as processed (thread-safe)
        processed_files.add(json_file_path)

    except Exception as e:
        logging.error(f"Critical error processing {json_file_path}: {str(e)}")


# Function to collect all JSON file paths
def collect_json_files(input_dir):
    """Recursively collect all JSON files in input_dir"""
    json_files = []
    index = 1
    # Walk through all directories and subdirectories inside the input directory
    for root, _, files in os.walk(input_dir):
        for file in files:
            if file.endswith(".json"):
                json_file_path = os.path.join(root, file)
                json_files.append((json_file_path, index))
                index += 1
    return json_files


# Process all JSON files using parallel processing
def process_json_directory(input_dir, output_dir):
    """Process JSON files and summarize in parallel"""
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    # Collect all JSON file paths
    json_files = collect_json_files(input_dir)

    # Keep track of processed files using a shared Manager object (thread-safe)
    with Manager() as manager:
        processed_files = manager.list()

        # Use ThreadPoolExecutor to handle I/O bound tasks (JSON file reading and writing)
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(process_json_file, json_file, output_dir, idx, processed_files) for
                       json_file, idx in json_files]
            for future in as_completed(futures):
                future.result()


# Main function to execute the entire workflow
def main(input_dir, output_dir):
    print(f"Starting the processing of JSON files in {input_dir}...")
    process_json_directory(input_dir, output_dir)
    print(f"\nProcessing complete! All summaries are saved in {output_dir}.")


if __name__ == "__main__":
    input_directory = "./data"  # Path to your main data folder containing subdirectories with JSON files
    output_directory = "./output_summaries"  # Path to the directory where summaries will be saved
    main(input_directory, output_directory)
