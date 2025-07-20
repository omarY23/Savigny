from groq import Groq
from models import EmailMessage
from sqlalchemy import desc
from database import db
import os
from dotenv import load_dotenv
import logging

# Logging setup
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    logger.error("GROQ_API_KEY not found in environment variables")
    raise ValueError("GROQ_API_KEY is required")

def mail_agent(thread_id, user_id, user_prompt=None, use_lincoln_agent=False):
    """
    Generate an email reply either manually or using the Lincoln agent.
    
    Args:
        thread_id (str): The ID of the email thread.
        user_id (str): The authenticated user's email address.
        user_prompt (str): The user's manual reply text or prompt for the Lincoln agent.
        use_lincoln_agent (bool): Whether to use the Lincoln agent for generating the reply.
    
    Returns:
        str: The generated or manual reply text.
    """
    if not user_id:
        logger.error("No user_id provided for mail_agent")
        raise ValueError("User ID is required")

    if not use_lincoln_agent:
        if not user_prompt:
            logger.error("Manual reply requires a non-empty user prompt")
            raise ValueError("Manual reply requires a non-empty user prompt")
        logger.debug(f"Returning manual reply for thread_id {thread_id}: {user_prompt[:50]}...")
        return user_prompt

    # Initialize Groq client
    client = Groq(api_key=GROQ_API_KEY)

    # Fetch the past 10 received email bodies in the thread, ordered by received_at
    messages = db.session.query(EmailMessage).filter(
        EmailMessage.thread_id == thread_id,
        EmailMessage.status == 'received'
    ).order_by(desc(EmailMessage.received_at)).limit(10).all()
    
    if not messages:
        logger.error(f"No received messages found in thread {thread_id} for user_id {user_id}")
        raise ValueError(f"No received messages found in thread {thread_id}")

    # Build context from the past 10 email bodies
    context = "\n\n".join([
        f"From: {msg.sender}\nTo: {msg.recipient}\nSent: {msg.received_at}\nSubject: {msg.subject}\n\n{msg.body or 'No body'}"
        for msg in messages
    ])
    
    # Truncate context to avoid token limit (approx. 4000 tokens for llama-3.1-8b)
    max_context_length = 8000  # Rough character limit for ~4000 tokens
    if len(context) > max_context_length:
        context = context[-max_context_length:]
        logger.warning(f"Context truncated to {max_context_length} characters for thread_id {thread_id}")

    # Create the prompt for the Lincoln agent
    prompt = (
        "You are Lincoln, an AI-powered email assistant. Your task is to generate a professional, concise, and contextually appropriate email reply "
        "based on the provided thread context. The reply should be polite, relevant to the conversation, and maintain the tone of the thread. "
        "If a user prompt is provided, incorporate it into the reply; otherwise, generate a reply based solely on the context. "
        f"Reply as if you are {user_id}.\n\n"
        f"Thread Context:\n{context}\n\n"
        f"User Prompt (if any): {user_prompt or 'Generate a reply based on the context.'}\n\n"
        "Reply:"
    )

    # Call Groq API to generate the reply
    try:
        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,  # Lower temperature for more consistent replies
            max_tokens=512,   # Reduced to ensure response fits
            top_p=1,
            stream=False,
        )
        generated_reply = completion.choices[0].message.content
        logger.debug(f"Generated reply for thread_id {thread_id}: {generated_reply[:50]}...")
        return generated_reply.strip()
    except Exception as e:
        logger.error(f"Failed to generate reply with Lincoln agent for thread_id {thread_id}: {str(e)}")
        raise Exception(f"Failed to generate reply with Lincoln agent: {str(e)}")