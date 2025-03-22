import os
import json
import asyncio
import aiohttp
import logging
import sys
import subprocess
from dotenv import load_dotenv
from openai import AsyncOpenAI
from bs4 import BeautifulSoup
from app import app, db
from models import APIResult, Summary, CaseThread

load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")


logging.basicConfig(filename='summary_errors.log', level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')
client = AsyncOpenAI(api_key=OPENAI_API_KEY)

SYSTEM_PROMPT = """You are an AI assistant designed to summarize legal and case study documents for informational purposes only. 
Your task is to provide a concise, neutral summary of the provided text, focusing on key details without offering legal advice, 
interpretation beyond the text, or additional assumptions. Stick strictly to the content given."""

def extract_text_from_json(json_data):
    extracted_text = []
    for key, value in json_data.items():
        if isinstance(value, str) and key not in ["detail"]:
            cleaned_text = BeautifulSoup(value, 'html.parser').get_text(separator=' ', strip=True)
            extracted_text.append(cleaned_text)
        elif isinstance(value, dict):
            extracted_text.append(extract_text_from_json(value))
    return ' '.join([text for text in extracted_text if text.strip()])

async def summarize_chunk(session, chunk, record_id):
    logging.debug(f"Starting summarization for record {record_id}")
    try:
        async with session.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
            json={
                "model": "gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f"Summarize the following text:\n{chunk}"}
                ],
                "temperature": 0.6,
                "max_tokens": 500
            }
        ) as response:
            result = await response.json()
            if "choices" not in result:
                logging.error(f"OpenAI API error for record {record_id}: {result.get('error', 'Unknown error')}")
                return "Summary unavailable due to processing error.", record_id
            summary = result["choices"][0]["message"]["content"].strip()
            if "illegal" in summary.lower() or "cannot assist" in summary.lower():
                logging.warning(f"LLM flagged content for record {record_id}: {summary}")
                return "Summary skipped due to content restrictions.", record_id
            logging.debug(f"Completed summarization for record {record_id}")
            return summary, record_id
    except Exception as e:
        logging.error(f"API Error for record {record_id}: {e}")
        return "Summary unavailable due to technical error.", record_id

async def process_record(record):
    try:
        logging.debug(f"Processing record {record['id']}")
        json_data = json.loads(record["result"])
        extracted_text = extract_text_from_json(json_data)
        if not extracted_text.strip():
            logging.warning(f"No text extracted from result for record {record['id']}")
            return None, record["id"]

        if len(extracted_text) > 6000:  # Reduced to 6000 characters
            extracted_text = extracted_text[:6000] + " [Text truncated]"

        async with aiohttp.ClientSession() as session:
            summary, record_id = await summarize_chunk(session, extracted_text, record["id"])
            if summary and "unavailable" not in summary and "skipped" not in summary:
                print(f"[INFO] Summary for CaseThread ID {record['case_thread_id']}:\n{summary}\n")
                with app.app_context():
                    new_summary = Summary(case_thread_id=record["case_thread_id"], summary=summary)
                    db.session.add(new_summary)
                    db.session.commit()
                    logging.debug(f"Saved summary for record {record_id}: {summary[:100]}...")
            else:
                logging.error(f"Failed to generate summary for record {record['id']}: {summary}")
            return summary, record["id"]
    except json.JSONDecodeError as e:
        logging.error(f"Invalid JSON in record {record['id']}: {e}")
        return None, record["id"]
    except Exception as e:
        logging.error(f"Error processing record {record['id']}: {e}")
        return None, record["id"]

async def process_database_records(case_thread_id):
    with app.app_context():
        records = APIResult.query.filter_by(case_thread_id=case_thread_id).order_by(APIResult.id).all()
        record_list = [{"id": r.id, "case_thread_id": r.case_thread_id, "result": r.result} for r in records]
        logging.info(f"Found {len(record_list)} APIResult records for case_thread_id {case_thread_id}")

    if not record_list:
        logging.info(f"No APIResult records found for case_thread_id {case_thread_id}")
        print(f"[INFO] No records found to process!")
        return

    # Process records in parallel
    tasks = [process_record(record) for record in record_list]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for result in results:
        if isinstance(result, Exception):
            logging.error(f"Error in parallel processing: {result}")

def main(case_thread_id):
    print(f"[INFO] Starting summary processing for case_thread_id {case_thread_id}...")
    asyncio.run(process_database_records(case_thread_id))
    print("[INFO] Processing complete! Summaries stored in the Summary table.")

    # Trigger llama_context_stream.py
    print(f"[INFO] Triggering llama_context_stream.py for case_thread_id {case_thread_id}...")
    try:
        result = subprocess.run(
            ["python", "llama_context_stream.py", str(case_thread_id)],
            check=True,
            timeout=600,  # Increased timeout to 600 seconds
            capture_output=True,
            text=True
        )
        print(f"[INFO] llama_context_stream.py completed successfully: {result.stdout}")
    except subprocess.TimeoutExpired as e:
        print(f"[ERROR] llama_context_stream.py timed out: {e}")
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] llama_context_stream.py failed: {e}\nStderr: {e.stderr}")
        sys.exit(1)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        logging.error("Usage: python openai_json_summ.py <case_thread_id>")
        sys.exit(1)
    case_thread_id = int(sys.argv[1])
    main(case_thread_id)