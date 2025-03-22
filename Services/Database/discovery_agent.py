import os
from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv
from database import db
from models import ChatThread, ChatMessage
import argparse
import json
import logging
import re

logger = logging.getLogger(__name__)

load_dotenv()

cross_question_agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile", temperature=0.6, max_tokens=1000, top_p=0.9)
)

CROSS_QUESTION_PROMPT = """
You are an AI legal assistant designed to act like a human lawyer. Your task is to analyze the latest user question,  and if any information is needed to answer this query which is not already provided in the case detials or previous conversations then and only then generate only 1 concise, targeted, and natural-sounding question to clarify these gaps if they exist; otherwise, return an empty list.
**Context:**
- **Latest User Question:** {latest_user_message}
- **Case Details:** {case_details}
- **Chat History:** 
{chat_history}

**Evaluation Guidelines:**
- Identify missing specifics (e.g., dates, locations, evidence, terms) that enhance the legal analysis for the latest user question.
- Avoid redundant questions if the context (case details or chat history) already provides sufficient information.
- Ensure questions are directly tied to addressing the latest user question effectively.

**Output Format:**
Return ONLY a JSON object: {{"questions": ["Question 1"]}} or {{"questions": []}}. Do not include any explanatory text outside the JSON.
"""

def clean_response(text):
    if not isinstance(text, str):
        return text
    return text.strip()

def extract_assistant_response(response):
    if hasattr(response, "content"):
        return response.content.strip()
    elif isinstance(response, str):
        return response.strip()
    return "No valid response found."

def extract_json_from_text(text):
    """Extract JSON from a string that may contain extra text."""
    json_match = re.search(r'\{.*\}', text, re.DOTALL)
    return json_match.group(0) if json_match else text

def generate_cross_questions(chat_thread_id, app, current_query=None):
    with app.app_context():
        thread = ChatThread.query.get(chat_thread_id)
        if not thread:
            return {"error": "Invalid chat_thread_id"}

        case_details = thread.case_details or "No case details provided yet."
        messages = ChatMessage.query.filter_by(chat_thread_id=chat_thread_id)\
            .order_by(ChatMessage.timestamp.desc())\
            .limit(3)\
            .all()
        messages = messages[::-1]  # Reverse to chronological order
        chat_history = "\n".join([f"User: {msg.user_message}\nAI: {msg.bot_response or 'Processing...'}" 
                                 for msg in messages]) or "No prior chat history."
        
        # Use current_query if provided, otherwise fetch the latest user message
        latest_user_message = current_query or (messages[-1].user_message if messages else "No user message available.")

        try:
            full_prompt = CROSS_QUESTION_PROMPT.format(
                case_details=case_details,
                chat_history=chat_history,
                latest_user_message=latest_user_message
            )
        except KeyError as e:
            logger.error(f"KeyError in prompt formatting: {e}")
            return {"error": f"Prompt formatting error: {str(e)}"}

        response = cross_question_agent.run(full_prompt)
        response_text = clean_response(extract_assistant_response(response))
        logger.debug(f"Raw response from Grok: {response_text}")

        try:
            # Try parsing directly, fall back to extraction if needed
            result = json.loads(response_text)
        except json.JSONDecodeError:
            json_str = extract_json_from_text(response_text)
            try:
                result = json.loads(json_str)
            except json.JSONDecodeError as e:
                logger.error(f"Error parsing response: {e}, raw_response: {response_text}")
                return {"error": f"Failed to process agent response: {str(e)}", "raw_response": response_text}

        if not isinstance(result, dict) or "questions" not in result or not isinstance(result["questions"], list):
            logger.error(f"Invalid response format: {response_text}")
            return {"error": "Invalid response format from agent", "raw_response": response_text}

        questions = result["questions"]
        return {
            "chat_thread_id": chat_thread_id,
            "questions": questions
        }

def main():
    parser = argparse.ArgumentParser(description="Generate cross-questions for a chat thread.")
    parser.add_argument("chat_thread_id", type=int, help="ID of the chat thread to process")
    parser.add_argument("--current_query", type=str, help="Latest user question", default=None)
    args = parser.parse_args()

    from app import app
    result = generate_cross_questions(args.chat_thread_id, app, args.current_query)
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()