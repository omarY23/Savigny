import os
import json
import asyncio
import aiohttp
import logging
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from openai import AsyncOpenAI

# Load environment variables
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Logging for debugging
logging.basicConfig(
    filename='summary_errors.log',
    level=logging.ERROR,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Initialize OpenAI client
client = AsyncOpenAI(api_key=OPENAI_API_KEY)

# System prompt
SYSTEM_PROMPT = """Prompt for Summarizing Legal Documents:

You are an AI assistant specializing in summarizing legal documents and case studies.

Your task is to generate a precise summary of the provided document in no more than 500 words. Follow these instructions:

Key Information: Identify and extract the most relevant points, including but not limited to:

Case name, involved parties, and court details.
Legal issues or questions being addressed.
Key facts of the case or legal situation.
Relevant laws or statutes cited.
Findings or conclusions from the case study or legal analysis.
Any important judgments, rulings, or recommendations.
Preserve Meaning: Ensure that the summary preserves the original meaning and context of the legal document. Avoid introducing or inventing details that are not supported by the text.

Clear and Structured Format:

Use bullet points or numbered lists to organize the summary where appropriate.
Focus on conciseness while retaining the essential information.
Clarity and Precision: Avoid redundancy or unnecessary explanations. Aim for clarity in presenting the summarized information.

Avoid Hallucinations: Do not add any information not supported by the document. Only present facts and direct conclusions from the case study or legal document. If an interpretation or opinion is required, clearly indicate it as such.

Target Audience: The summary should be easily understood by someone with basic legal knowledge but should also cater to someone unfamiliar with the specifics of the case or document."""

# Extract text from JSON files
def extract_text_from_json(json_file):
    with open(json_file, 'r', encoding='utf-8') as file:
        data = json.load(file)

    extracted_text = []
    for key, value in data.items():
        if isinstance(value, str):  
            extracted_text.append(BeautifulSoup(value, 'html.parser').get_text(separator=' ', strip=True))

    return ' '.join(extracted_text)

# Split text into chunks for API limits
def chunk_text(text, max_chars=150000):
    return [text[i:i + max_chars] for i in range(0, len(text), max_chars)]

# Async function to summarize a chunk
async def summarize_chunk(session, chunk):
    try:
        async with session.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
            json={
                "model": "gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f"Summarize this legal document:\n{chunk}"}
                ],
                "temperature": 0.6,
                "max_tokens": 1000
            }
        ) as response:
            result = await response.json()
            return result["choices"][0]["message"]["content"]
    except Exception as e:
        logging.error(f"API Error: {e}")
        return None

# Async function to process a single JSON file
async def process_json_file(json_file_path, output_dir, semaphore):
    async with semaphore:  # Limit concurrent requests
        print(f"Processing: {json_file_path}")

        extracted_text = extract_text_from_json(json_file_path)
        chunks = chunk_text(extracted_text)

        async with aiohttp.ClientSession() as session:
            summaries = await asyncio.gather(*[summarize_chunk(session, chunk) for chunk in chunks])

        final_summary = "\n".join(filter(None, summaries))

        summary_file_path = os.path.join(output_dir, f"summary_{os.path.basename(json_file_path)}.txt")
        with open(summary_file_path, "w", encoding="utf-8") as summary_file:
            summary_file.write(final_summary)

        print(f"Summary saved: {summary_file_path}")

# Function to process all JSON files asynchronously
async def process_json_directory(input_dir, output_dir, max_concurrent=5):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    json_files = [os.path.join(root, file) for root, _, files in os.walk(input_dir) for file in files if file.endswith(".json")]
    semaphore = asyncio.Semaphore(max_concurrent)  # Limit concurrency

    await asyncio.gather(*[process_json_file(json_file, output_dir, semaphore) for json_file in json_files])

# Main function
def main(input_dir, output_dir):
    print(f"Starting processing for JSON files in {input_dir}...")
    asyncio.run(process_json_directory(input_dir, output_dir))
    print(f"\nProcessing complete! Summaries saved in {output_dir}.")

# Run the script
if __name__ == "__main__":
    input_directory = "./data"
    output_directory = "./output_summaries"
    main(input_directory, output_directory)
