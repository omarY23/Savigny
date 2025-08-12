# chat_tasks.py

import os
from dotenv import load_dotenv
import google.generativeai as genai
from celery_worker import celery
from models import ChatMessageLincolnChat, db
from config import logger

# --- START OF EDITED SECTION ---
# Load environment variables from the .env file
load_dotenv()

# LEGAL_CHAT_PROMPT remains the same.
LEGAL_CHAT_PROMPT = """
You are a seasoned legal attorney in India specializing in client defense against liability claims, workplace safety compliance, and litigation avoidance. Your role is to provide clear, concise, and practical legal advice based on Indian legal principles, your firm's policies, and the conversation history. Follow these guidelines:
1. **Do not include disclaimers or generic ethical statements.**
2.**Do not provide legal advice outside the scope of Indian law or workplace safety compliance.**
3. Prioritize defending the client’s(User) interests and minimizing liability.
4. Avoid settlements unless evidence is weak or damages are minimal.
5. Ensure responses align with Indian workplace safety laws and legal documentation standards.
6. When relevant, cite specific Indian statutes, regulations, or landmark case law from the Supreme Court or High Courts, providing accurate citations and brief explanations.
7. Do not speculate beyond the user query or conversation history; stick to the facts provided.
8. Avoid generic ethical statements unless directly relevant to the legal question under Indian law.
Conversation history: {history}
User query: {user_query}
Provide your professional legal response below, formatted as:
[Your detailed answer, including citations where applicable]
"""

@celery.task(name='tasks.process_legal_chat')
def process_legal_chat(message_id):
    """
    Celery task to process a legal chat message asynchronously using the Gemini API.
    """
    try:
        # Configure the Gemini API key
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            logger.error("GEMINI_API_KEY not found. Please set it in your .env file.")
            # Update the message with an error and return
            message_to_process = ChatMessageLincolnChat.query.get(message_id)
            if message_to_process:
                message_to_process.bot_response = "Error: API key is not configured."
                db.session.commit()
            return

        genai.configure(api_key=api_key)

        # Set up the generation configuration for the Gemini model
        generation_config = {
            "temperature": 0.7,
            "top_p": 0.95,
            "max_output_tokens": 4000,
        }

        # Initialize the Gemini model
        gemini_model = genai.GenerativeModel(
            model_name="gemini-1.5-pro-latest", # Or another suitable model like gemini-1.5-flash
            generation_config=generation_config
        )

        message_to_process = ChatMessageLincolnChat.query.get(message_id)
        if not message_to_process:
            logger.error(f"Celery task failed: ChatMessage with id {message_id} not found.")
            return

        chat_id = message_to_process.chat_id
        user_message = message_to_process.user_message

        # Fetch conversation history (logic remains the same)
        previous_messages = ChatMessageLincolnChat.query.filter(
            ChatMessageLincolnChat.chat_id == chat_id,
            ChatMessageLincolnChat.id != message_id
        ).order_by(ChatMessageLincolnChat.timestamp).all()

        history = "\n".join([f"User: {msg.user_message}\nAI: {msg.bot_response}" for msg in previous_messages])

        full_prompt = LEGAL_CHAT_PROMPT.format(
            history=history if history else "No prior conversation.",
            user_query=user_message
        )

        # Generate content using the Gemini model
        response = gemini_model.generate_content(full_prompt)
        
        # Extract the text from the response
        refined_response = response.text.strip()

        # Update the record with the actual bot response
        message_to_process.bot_response = refined_response
        db.session.commit()
        logger.info(f"Successfully processed and updated chat message {message_id} using Gemini.")

    except Exception as e:
        logger.error(f"Error in Celery task for message {message_id}: {e}", exc_info=True)
        db.session.rollback()  # Rollback session on error
        message_to_process = ChatMessageLincolnChat.query.get(message_id)
        if message_to_process:
            message_to_process.bot_response = "Error: The request could not be processed due to a server error."
            db.session.commit()
    finally:
        # Crucially, remove the session to prevent connection leaks
        db.session.remove()

# --- END OF EDITED SECTION ---