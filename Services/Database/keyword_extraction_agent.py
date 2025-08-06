import os
import logging
import aiohttp
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Logging setup
logger = logging.getLogger(__name__)

# OpenAI API setup
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

async def extract_keywords_util(text):
    """
    A utility function that takes text and returns a comma-separated string of keywords.
    This is imported and used by the main Celery pipeline task.
    """
    SYSTEM_PROMPT = (
        "You are an expert legal assistant with deep knowledge of Indian contract law, business disputes, and civil litigation. "
        "Your task is to extract *only precise legal keywords* from the provided case details, reflecting the specific legal issues, doctrines, or remedies involved. "
        "Legal keywords must be terms with established meaning in Indian law (e.g., 'breach of contract,' 'injunction,' 'specific performance,' 'quantum meruit,' 'force majeure'), "
        "directly tied to the facts of the case. Exclude generic or non-legal terms (e.g., 'company,' 'delay,' 'payment') unless part of a legal phrase (e.g., 'payment obligation'). "
        "Return a concise, comma-separated list of 4-6 highly relevant legal keywords, avoiding repetition or extraneous text. "
        "If no legal keywords can be identified, return 4 most relevant legal words from the user prompt."
    )
    if not OPENAI_API_KEY:
        logger.error("OPENAI_API_KEY environment variable not set!")
        return ""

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
                if "choices" not in result or not result["choices"]:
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