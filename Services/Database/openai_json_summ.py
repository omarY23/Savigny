import os
import json
import asyncio
import aiohttp
import logging
from dotenv import load_dotenv
from openai import AsyncOpenAI
from bs4 import BeautifulSoup
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from models import APIResult, Summary, ChatThread

# Load environment variables
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Logging setup
logging.basicConfig(
    filename='summary_errors.log',
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Flask & Database Setup
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///instance/your_database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Initialize OpenAI client
client = AsyncOpenAI(api_key=OPENAI_API_KEY)

# System prompt for summarization
SYSTEM_PROMPT = """You are an AI assistant specializing in summarizing legal and case study documents.
Generate a concise summary of the provided document while preserving key details. Avoid adding extra information."""

# Extract text from JSON response
def extract_text_from_json(json_data):
    extracted_text = []
    for key, value in json_data.items():
        if isinstance(value, str) and key not in ["detail"]:
            extracted_text.append(BeautifulSoup(value, 'html.parser').get_text(separator=' ', strip=True))
        elif isinstance(value, dict):
            extracted_text.append(extract_text_from_json(value))
    return ' '.join([text for text in extracted_text if text.strip()])

# Async function to summarize text
async def summarize_chunk(session, chunk):
    try:
        async with session.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
            json={
                "model": "gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f"Summarize this document:\n{chunk}"}
                ],
                "temperature": 0.6,
                "max_tokens": 500
            }
        ) as response:
            result = await response.json()
            if "choices" not in result:
                logging.error(f"OpenAI API error: {result.get('error', 'Unknown error')}")
                return None
            return result["choices"][0]["message"]["content"]
    except Exception as e:
        logging.error(f"API Error: {e}")
        return None

# Async function to process each APIResult record sequentially
async def process_record(record):
    try:
        json_data = json.loads(record["result"])
        extracted_text = extract_text_from_json(json_data)
        if not extracted_text.strip():
            logging.warning(f"No text extracted from result for record {record['id']}")
            return

        async with aiohttp.ClientSession() as session:
            summary = await summarize_chunk(session, extracted_text)
            if summary:
                print(f"\n📌 **Summary for ChatThread ID {record['chat_thread_id']}:**\n{summary}\n")
                with app.app_context():
                    new_summary = Summary(
                        chat_thread_id=record["chat_thread_id"],
                        summary=summary
                    )
                    db.session.add(new_summary)
                    db.session.commit()
                    logging.debug(f"Saved summary for chat_thread_id {record['chat_thread_id']}: {summary[:100]}...")
            else:
                logging.error(f"Failed to generate summary for record {record['id']}")
    except json.JSONDecodeError as e:
        logging.error(f"Invalid JSON in record {record['id']}: {e}")
    except Exception as e:
        logging.error(f"Error processing record {record['id']}: {e}")

# Process APIResult records for the latest chat_thread_id one by one
async def process_database_records():
    with app.app_context():
        # Get the latest chat_thread_id
        latest_thread = ChatThread.query.order_by(ChatThread.created_at.desc()).first()
        if not latest_thread:
            logging.error("No chat threads found in the database")
            print("No chat threads found to process!")
            return
        latest_chat_thread_id = latest_thread.id

        # Fetch all APIResult records for the latest chat_thread_id
        records = APIResult.query.filter_by(chat_thread_id=latest_chat_thread_id).order_by(APIResult.id).all()
        record_list = [{"id": r.id, "chat_thread_id": r.chat_thread_id, "result": r.result} for r in records]
        logging.info(f"Found {len(record_list)} APIResult records for chat_thread_id {latest_chat_thread_id}")

    if not record_list:
        logging.info(f"No APIResult records found for chat_thread_id {latest_chat_thread_id}")
        print(f"No records found to process for chat_thread_id {latest_chat_thread_id}!")
        return

    # Process records one by one
    for record in record_list:
        await process_record(record)

# Main function
def main():
    print("📌 Starting summary processing from APIResult table for the latest chat_thread_id...")
    asyncio.run(process_database_records())
    print("✅ Processing complete! Summaries stored in the Summary table.")

# Run the script
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        logging.info("Database tables ensured")
    main()