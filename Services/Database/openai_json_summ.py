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
# Load environment variables
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
# Logging setup
logging.basicConfig(
    filename='summary_errors.log',
    level=logging.ERROR,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
# Flask & Database Setup
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///instance/your_database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)
# Models
class APIResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    chat_thread_id = db.Column(db.Integer, db.ForeignKey('chat_thread.id'), nullable=False)
    result = db.Column(db.Text, nullable=False)  # JSON response stored as text
class Summary(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    chat_thread_id = db.Column(db.Integer, unique=False, nullable=False)
    summary = db.Column(db.Text, nullable=False)
# Initialize OpenAI client
client = AsyncOpenAI(api_key=OPENAI_API_KEY)
# System prompt
SYSTEM_PROMPT = """You are an AI assistant specializing in summarizing legal and case study documents.
Generate a concise summary of the provided document while preserving key details. Avoid adding extra information."""
# Extract text from JSON response
def extract_text_from_json(json_data):
    extracted_text = []
    for key, value in json_data.items():
        if isinstance(value, str):
            extracted_text.append(BeautifulSoup(value, 'html.parser').get_text(separator=' ', strip=True))
    return ' '.join(extracted_text)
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
                    {"role": "user", "content": f"Summarize this document:\n{chunk}"}
                ],
                "temperature": 0.6,
                "max_tokens": 500
            }
        ) as response:
            result = await response.json()
            return result["choices"][0]["message"]["content"]
    except Exception as e:
        logging.error(f"API Error: {e}")
        return None
# Async function to process each APIResult record
async def process_record(record):
    try:
        json_data = json.loads(record["result"])  # :white_check_mark: Safe access from dict
        extracted_text = extract_text_from_json(json_data)
        async with aiohttp.ClientSession() as session:
            summary = await summarize_chunk(session, extracted_text)
        if summary:
            print(f"\n:pushpin: **Summary for ChatThread ID {record['chat_thread_id']}:**\n{summary}\n")
            with app.app_context():
                new_summary = Summary(chat_thread_id=record["chat_thread_id"], summary=summary)
                db.session.add(new_summary)
                db.session.commit()
    except Exception as e:
        logging.error(f"Error processing record {record['id']}: {e}")
# Process all APIResult records asynchronously
async def process_database_records():
    with app.app_context():
        # :white_check_mark: Fetch only needed data before session closes
        records = db.session.query(APIResult.id, APIResult.chat_thread_id, APIResult.result).all()
        # :white_check_mark: Convert into a dictionary list (to avoid detached errors)
        record_list = [{"id": r[0], "chat_thread_id": r[1], "result": r[2]} for r in records]
    # Process records asynchronously
    await asyncio.gather(*[process_record(record) for record in record_list])
# Main function
def main():
    print(f":pushpin: Starting summary processing from database...")
    asyncio.run(process_database_records())
    print(f":white_check_mark: Processing complete! Summaries stored in the database.")
# Run the script
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    main()





