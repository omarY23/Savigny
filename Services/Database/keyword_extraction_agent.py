import itertools
import json
import re
import asyncio
import aiohttp
import os
from openai import AsyncOpenAI
from dotenv import load_dotenv
from app import app
from database import db
from models import ChatThread, Keyword, Combination_Keywords

# Import IKApi from ikapi.py
from ikapi import IKApi

# Load environment variables
load_dotenv()

# Initialize OpenAI Agent
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
agent = AsyncOpenAI(api_key=OPENAI_API_KEY)

# Indian Kanoon API token
IK_API_TOKEN = os.getenv("IK_TOKEN", "b8d7b6d0398f68a66fd9fd69bad9f6ae18617706")

def get_latest_chat_thread():
    """Fetch the most recent chat thread."""
    with app.app_context():
        return ChatThread.query.order_by(ChatThread.created_at.desc()).first()

latest_chat = get_latest_chat_thread()
if not latest_chat:
    print(" No user prompt found in the database. Exiting...")
    exit()

case_details = latest_chat.case_details

async def extract_keywords(text):
    SYSTEM_PROMPT = (
        "You are an AI legal assistant specializing in contract law, business disputes, and legal analysis. "
        "Your task is to analyze the provided case details and extract *only legal keywords* directly tied to the specific facts of the case. "
        "Legal keywords are terms or phrases with precise meaning in law, such as 'breach of contract,' 'fiduciary duty,' 'mitigation of damages,' or 'injunction,' "
        "related to contracts, obligations, breaches, liabilities, or financial implications. "
        "Do *not* include non-legal words like 'company,' 'product,' 'delay,' or 'goods' unless they form part of a specific legal phrase (e.g., 'delivery obligation'). "
        "Provide a concise, comma-separated list of 5–8 highly relevant legal keywords, with no explanations or extra text. "
        "For example, if the case involves a supplier failing to deliver goods on time, return: 'breach of contract, delivery obligation, compensatory damages, specific performance, liquidated damages'."
    )

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": f"Extract 4 most important legal keywords from this piece of text:\n{text}"}
                    ],
                    "temperature": 0.2,
                    "max_tokens": 50
                }
            ) as response:
                result = await response.json()
                print("🔍 API Response:", json.dumps(result, indent=4))
                if "choices" not in result:
                    return f"❌ API Error: {result.get('error', 'Unknown error')}"
                return result["choices"][0]["message"]["content"]
    except Exception as e:
        return f"❌ Error extracting keywords: {str(e)}"

async def fetch_ik_api_results(combinations_list, chat_thread_id):
    """Trigger IKApi to fetch results for the given combinations and save to APIResult."""
    class Args:
        token = IK_API_TOKEN
        numworkers = 5
        maxpages = 1
        addedtoday = False
        fromdate = None
        todate = None
        sortby = None
        loglevel = 'debug'  # Set to debug for visibility
        logfile = None

    args = Args()
    ikapi = IKApi(args)
    ikapi.logger.info(f"Fetching Indian Kanoon API results for {len(combinations_list)} combinations for thread {chat_thread_id}")
    ikapi.execute_tasks(combinations_list, chat_thread_id)
    ikapi.logger.info("Finished fetching API results")

async def process_keywords():
    """Handles keyword extraction, combination generation, and API fetching."""
    # Step 1: Extract and save keywords
    extracted_keywords = await extract_keywords(case_details)
    keyword_list = [kw.strip() for kw in extracted_keywords.split(",") if kw.strip()]

    with app.app_context():
        existing_keywords = Keyword.query.filter_by(chat_thread_id=latest_chat.id).all()
        if not existing_keywords:
            for keyword in keyword_list:
                new_keyword = Keyword(chat_thread_id=latest_chat.id, keyword=keyword)
                db.session.add(new_keyword)
            db.session.commit()
            print("✅ Keywords saved to database.")
        else:
            print("⚠️ Keywords already exist for this chat thread. Skipping extraction.")

    # Step 2: Generate and save combinations
    all_combinations = []
    for r in range(1, min(len(keyword_list), 4) + 1):
        all_combinations.extend(itertools.combinations(keyword_list, r))
    combinations_list = [", ".join(combination) for combination in all_combinations]

    with app.app_context():
        existing_combinations = Combination_Keywords.query.filter_by(chat_thread_id=latest_chat.id).all()
        if not existing_combinations:
            for combination in combinations_list:
                if len(combination) <= 511:
                    new_combination = Combination_Keywords(
                        chat_thread_id=latest_chat.id,
                        combination=combination
                    )
                    db.session.add(new_combination)
                else:
                    print(f"⚠️ Skipping combination '{combination}' - exceeds 511 characters.")
            db.session.commit()
            print("✅ Keyword combinations saved to database.")

            # Step 3: Trigger IKApi fetch synchronously within asyncio
            await fetch_ik_api_results(combinations_list, latest_chat.id)
        else:
            print("⚠️ Combinations already exist for this chat thread. Skipping combination storage and API fetch.")

if __name__ == "__main__":
    asyncio.run(process_keywords())