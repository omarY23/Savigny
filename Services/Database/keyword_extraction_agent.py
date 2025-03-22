import asyncio
import aiohttp
import os
import re
import itertools
import logging
import sys
import subprocess
from openai import AsyncOpenAI
from dotenv import load_dotenv
from app import app, db
from models import CaseThread, Keyword, CombinationKeywords

# Load environment variables
load_dotenv()

# Logging setup
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# OpenAI API setup
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
IK_API_TOKEN = os.getenv("IK_API_TOKEN")
agent = AsyncOpenAI(api_key=OPENAI_API_KEY)

async def extract_keywords(text):
    SYSTEM_PROMPT = (
        "You are an expert legal assistant with deep knowledge of Indian contract law, business disputes, and civil litigation. "
        "Your task is to extract *only precise legal keywords* from the provided case details, reflecting the specific legal issues, doctrines, or remedies involved. "
        "Legal keywords must be terms with established meaning in Indian law (e.g., 'breach of contract,' 'injunction,' 'specific performance,' 'quantum meruit,' 'force majeure'), "
        "directly tied to the facts of the case. Exclude generic or non-legal terms (e.g., 'company,' 'delay,' 'payment') unless part of a legal phrase (e.g., 'payment obligation'). "
        "Return a concise, comma-separated list of 4-6 highly relevant legal keywords, avoiding repetition or extraneous text. "
        "If no legal keywords can be identified, return an empty string."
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
                        {"role": "user", "content": f"Extract 4-6 key legal keywords from this case:\n{text}"}
                    ],
                    "temperature": 0.2,
                    "max_tokens": 60
                }
            ) as response:
                result = await response.json()
                if "choices" not in result:
                    logger.error(f"OpenAI API Error: {result.get('error', 'Unknown error')}")
                    return ""
                response_text = result["choices"][0]["message"]["content"].strip()
                if "illegal" in response_text.lower() or "cannot assist" in response_text.lower():
                    logger.warning(f"Model flagged content: {response_text}")
                    return ""
                return response_text
    except Exception as e:
        logger.error(f"Error extracting keywords: {str(e)}")
        return ""

async def process_keywords_and_combinations(case_thread_id):
    with app.app_context():
        case_thread = db.session.get(CaseThread, case_thread_id)  # Updated to use Session.get()
        if not case_thread or not case_thread.case_details:
            logger.error(f"No case thread or case details found for ID {case_thread_id}. Exiting...")
            return {"error": f"No case thread or case details found for ID {case_thread_id}"}

    extracted_keywords = await extract_keywords(case_thread.case_details)
    keyword_list = [kw.strip() for kw in extracted_keywords.split(",") if kw.strip() and re.match(r'^[a-zA-Z\s]+$', kw)]

    # Log if no keywords are found, but continue the process
    if not keyword_list:
        message = "No keywords found as per legal scenario. Please enter new case details with some legal keywords in it."
        logger.warning(message)
        print(message)  # Output to console for the user
        # Continue without keywords
        keyword_list = []  # Empty list to indicate no keywords
    else:
        logger.info(f"Extracted Legal Keywords for case_thread_id {case_thread_id}: {', '.join(keyword_list)}")

    with app.app_context():
        # Save keywords to the database (even if empty)
        existing_keywords = Keyword.query.filter_by(case_thread_id=case_thread_id).all()
        if not existing_keywords:
            for keyword in keyword_list:
                new_keyword = Keyword(case_thread_id=case_thread_id, keyword=keyword)
                db.session.add(new_keyword)
            db.session.commit()
            logger.info("Keywords (or empty list) saved to database.")

        # Generate combinations (limited to pairs, r=2) if keywords exist
        combinations_list = []
        if keyword_list:
            all_combinations = list(itertools.combinations(keyword_list, 2))  # Only pairs
            combinations_list = [", ".join(combination) for combination in all_combinations]

        # Save combinations to the database (even if empty)
        existing_combinations = CombinationKeywords.query.filter_by(case_thread_id=case_thread_id).all()
        if not existing_combinations:
            for combination in combinations_list:
                if len(combination) <= 511:
                    new_combination = CombinationKeywords(case_thread_id=case_thread_id, combination=combination)
                    db.session.add(new_combination)
            db.session.commit()
            logger.info("Keyword combinations (or empty list) saved to database.")

        # Trigger ikapi.py exactly once, regardless of keywords
        try:
            subprocess.run(
                ["python", "ikapi.py", "-s", IK_API_TOKEN, str(case_thread_id)],
                check=True
            )
            logger.info("IKApi processing completed successfully")
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to run ikapi.py: {e}")
            sys.exit(1)

        return {
            "status": "success",
            "keywords": keyword_list,
            "combinations": combinations_list,
            "message": "No keywords found as per legal scenario. Please enter new case details with some legal keywords in it." if not keyword_list else None
        }

if __name__ == "__main__":
    if len(sys.argv) < 2:
        logger.error("Usage: python keyword_extraction_agent.py <case_thread_id>")
        sys.exit(1)
    case_thread_id = int(sys.argv[1])
    result = asyncio.run(process_keywords_and_combinations(case_thread_id))
    print(result)