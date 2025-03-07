from database import db
from models import ChatThread, ChatMessage
from phi.agent import Agent
from phi.model.groq import Groq
import subprocess

# Initialize Query Handler Agent (for normal conversation)
query_handler_agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile",
               temperature=0.7,
               max_tokens=4000,
               top_p=0.95,
               )
)

# Initialize Memory Agent (for post-refined_response queries)
memory_agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile",
               temperature=0.7,
               max_tokens=4000,
               top_p=0.95,
               )
)

# Updated Prompt for Better Case Detection
SYSTEM_PROMPT_CASE_VALIDATION = """
You are an AI trained to analyze user input for legal cases. 
Classify the input into one of these:
"VALID CASE" → If the input is a case scenario with details about it**.
"INCOMPLETE CASE" → If it lacks some details but appears to be a case.
"LEGAL QUESTION" → If it's only asking about legal principles without case-specific details.

If it's incomplete, ask the user to clarify missing details.
"""

# Prompt for Memory Agent
MEMORY_AGENT_PROMPT = """
You are an AI assistant with memory capabilities. Use the following context to respond to the user's query:
1. The refined response from a previous case scenario.
2. The last two chat interactions from the conversation history.

**Context:**
- **Refined Response:** {refined_response}
- **Chat History:** 
{chat_history}

**User Query:** {user_message}

Provide a response that incorporates the context where relevant, or simply answer the query if no context applies.
"""

def validate_case(user_message):
    """Determines if user input is a case scenario or legal question."""
    response = query_handler_agent.run(SYSTEM_PROMPT_CASE_VALIDATION + f"\nUser Input: {user_message}")
    return response.content.strip()

def process_user_query(chat_thread_id, user_message):
    """Processes user input and decides whether to collect case details or answer a question."""
    chat_thread = ChatThread.query.get(chat_thread_id)

    if not chat_thread:
        return {"error": "Invalid chat_thread_id."}

    # If refined_response exists, use memory_agent for all responses
    if chat_thread.refined_response:
        return respond_with_memory(chat_thread_id, user_message)

    # Otherwise, use query_handler_agent for normal conversation
    validation_result = validate_case(user_message)

    if "LEGAL QUESTION" in validation_result:
        return handle_legal_question(chat_thread_id, user_message)

    if "INCOMPLETE CASE" in validation_result:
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
        if chat_thread.refined_response:
            # Switch to memory_agent once refined_response is available
            return respond_with_memory(chat_thread.id, user_message)
        return {"message": "API already fetched for this case scenario. Awaiting refined response..."}

    chat_thread.case_details = user_message
    chat_thread.api_fetched = True
    db.session.commit()

    subprocess.Popen(["python", "keyword_extraction_agent.py", "--chat_thread_id", str(chat_thread.id)])
    # subprocess.Popen(["python", "ikapi.py", "--chat_thread_id", str(chat_thread.id)])
    # subprocess.Popen(["python", "openai_json_summ.py"])

    return {"message": "Case scenario confirmed! Processing API search..."}

def handle_legal_question(chat_thread_id, user_message):
    """Uses query_handler_agent to answer general legal questions without calling APIs."""
    previous_messages = ChatMessage.query.filter_by(chat_thread_id=chat_thread_id).all()
    history = "\n".join([f"User: {msg.user_message}\nAI: {msg.bot_response}" for msg in previous_messages])

    full_prompt = f"""
    Based on previous conversation, answer the legal query.
    \n\n🔹 **Previous Messages:** \n{history}
    \n\n🔹 **User Asked:** \n{user_message}
    """

    response = query_handler_agent.run(full_prompt)
    bot_response = response.content.strip()

    new_message = ChatMessage(chat_thread_id=chat_thread_id, user_message=user_message, bot_response=bot_response)
    db.session.add(new_message)
    db.session.commit()

    return {"chat_thread_id": chat_thread_id, "bot_response": bot_response}

def respond_with_memory(chat_thread_id, user_message):
    """Uses memory_agent to respond based on refined_response and last two chats."""
    chat_thread = ChatThread.query.get(chat_thread_id)
    if not chat_thread:
        return {"error": "Invalid chat_thread_id."}

    # Get refined_response
    refined_response = chat_thread.refined_response if chat_thread.refined_response else "No refined response available yet."

    # Get last two chat messages
    last_two_messages = ChatMessage.query.filter_by(chat_thread_id=chat_thread_id)\
        .order_by(ChatMessage.id.desc())\
        .limit(2)\
        .all()
    
    # Reverse the order to show oldest first
    last_two_messages = last_two_messages[::-1]
    chat_history = "\n".join([f"User: {msg.user_message}\nAI: {msg.bot_response}" for msg in last_two_messages]) \
        if last_two_messages else "No previous chat history available."

    # Construct the full prompt for memory_agent
    full_prompt = MEMORY_AGENT_PROMPT.format(
        refined_response=refined_response,
        chat_history=chat_history,
        user_message=user_message
    )

    # Get response from memory_agent
    response = memory_agent.run(full_prompt)
    bot_response = response.content.strip()

    # Store the new interaction
    new_message = ChatMessage(chat_thread_id=chat_thread_id, user_message=user_message, bot_response=bot_response)
    db.session.add(new_message)
    db.session.commit()

    return {"chat_thread_id": chat_thread_id, "bot_response": bot_response}