from database import db
from models import ChatThread, ChatMessage
from phi.agent import Agent
from phi.model.groq import Groq
import subprocess

# Initialize LLaMA-3 Model
agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile",
               temperature=0.7,
               max_tokens=4000,
               top_p=0.95,
               )
)

# **Updated Prompt for Better Case Detection**
SYSTEM_PROMPT_CASE_VALIDATION = """
You are an AI trained to analyze user input for legal cases. 
Classify the input into one of these:
- `"VALID CASE"` → If the input is a case scenario with details about it**.
- `"INCOMPLETE CASE"` → If it lacks some details but appears to be a case.
- `"LEGAL QUESTION"` → If it's only asking about legal principles **without** case-specific details.

If it's **incomplete**, ask the user to **clarify missing details**.
"""


def validate_case(user_message):
    """Determines if user input is a case scenario or legal question."""
    response = agent.run(SYSTEM_PROMPT_CASE_VALIDATION + f"\nUser Input: {user_message}")
    return response.content.strip()


def process_user_query(chat_thread_id, user_message):
    """Processes user input and decides whether to collect case details or answer a question."""

    chat_thread = ChatThread.query.get(chat_thread_id)

    if not chat_thread:
        return {"error": "Invalid chat_thread_id."}

    validation_result = validate_case(user_message)

    if "LEGAL QUESTION" in validation_result:
        return handle_legal_question(chat_thread_id, user_message)

    if "INCOMPLETE CASE" in validation_result:
        # ✅ Store partial case scenario progressively
        chat_thread.prompt += f"\n{user_message}"  # Append new details
        db.session.commit()

        return {
            "message": "Your case scenario seems incomplete. Can you provide more details?",
            "follow_up": validation_result.replace("INCOMPLETE CASE", "").strip()
        }

    if "VALID CASE" in validation_result:
        return trigger_api_pipeline(chat_thread, user_message)

    return {"error": "Unable to classify input."}


def trigger_api_pipeline(chat_thread, user_message):
    """Triggers API calls when a complete case scenario is detected."""

    print("this is a legal case scenario")
    if chat_thread.api_fetched:
        return {"message": "API already fetched for this case scenario."}

    # ✅ Store the complete case details before running the API
    chat_thread.case_details = user_message
    chat_thread.api_fetched = True
    db.session.commit()
    #
    # # 🔹 Run keyword extraction, IKAPI, and summarization in the background
    # subprocess.Popen(["python", "keyword_extraction_agent.py", "--chat_thread_id", str(chat_thread.id)])
    # subprocess.Popen(["python", "ikapi.py", "--chat_thread_id", str(chat_thread.id)])
    # subprocess.Popen(["python", "openai_json_summ.py"])
    subprocess.run(["python", "keyword_extraction_agent.py"], check=True)

    return {"message": "Case scenario confirmed! Processing API search..."}


def handle_legal_question(chat_thread_id, user_message):
    """Uses LLaMA-3 to answer general legal questions without calling APIs."""

    # Retrieve previous messages for better context
    previous_messages = ChatMessage.query.filter_by(chat_thread_id=chat_thread_id).all()
    history = "\n".join([f"User: {msg.user_message}\nAI: {msg.bot_response}" for msg in previous_messages])

    full_prompt = f"""
    Based on previous conversation, answer the legal query.
    \n\n🔹 **Previous Messages:** \n{history}
    \n\n🔹 **User Asked:** \n{user_message}
    """

    response = agent.run(full_prompt)
    refined_response = response.content.strip()

    # ✅ Store conversation history
    # new_message = ChatMessage(chat_thread_id=chat_thread_id, user_message=user_message, bot_response=refined_response)
    # db.session.add(new_message)
    # db.session.commit()

    return {"chat_thread_id": chat_thread_id, "bot_response": refined_response}