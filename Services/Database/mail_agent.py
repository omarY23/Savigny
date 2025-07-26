import os
import base64
import logging
from groq import Groq
from dotenv import load_dotenv

# --- Logging and Environment Setup ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY environment variable not set")

# --- Helper Function to Parse Email Body ---
def parse_message_body(message_payload):
    """Recursively extracts the plain text body from a message payload."""
    body = ''
    if 'parts' in message_payload:
        for part in message_payload['parts']:
            if part['mimeType'] == 'text/plain' and 'data' in part['body']:
                body = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8', errors='ignore')
                return body
            elif part.get('parts'):
                body = parse_message_body(part)
                if body:
                    return body
    elif 'data' in message_payload['body']:
        body = base64.urlsafe_b64decode(message_payload['body']['data']).decode('utf-8', errors='ignore')
    return body

# --- API-Based Mail Agent ---
def mail_agent(service, thread_id, user_id, user_prompt=None, use_lincoln_agent=False):
    """Generates an email reply using the Lincoln agent by fetching context directly from the Gmail API."""
    if not service:
        raise ValueError("Gmail service object is required")
    if not use_lincoln_agent:
        return user_prompt or ""

    # 1. Fetch the entire thread from the Gmail API
    try:
        thread_data = service.users().threads().get(userId='me', id=thread_id).execute()
        messages = thread_data.get('messages', [])
    except Exception as e:
        logger.error(f"Failed to fetch thread {thread_id} from Gmail API: {e}")
        raise ValueError(f"Could not retrieve email thread: {thread_id}")
    
    if not messages:
        return "Could not find any messages in this thread to generate a reply."

    # 2. Build context from the last few messages
    context = ""
    for msg in reversed(messages[-5:]): # Use last 5 for concise context
        headers = {h['name'].lower(): h['value'] for h in msg['payload']['headers']}
        body = parse_message_body(msg['payload']) or msg.get('snippet', '')

        context += f"From: {headers.get('from')}\nSubject: {headers.get('subject')}\n\n{body}\n--------------------\n"

    # 3. Call the Groq API to generate a reply
    try:
        client = Groq(api_key=GROQ_API_KEY)
        prompt = (
            f"You are Lincoln, an AI assistant. Based on the following conversation, generate a professional reply as '{user_id}'. "
            f"Incorporate this user instruction if provided: '{user_prompt or 'N/A'}'.\n\n"
            f"--- Conversation History ---\n{context}"
            f"--- Your Reply ---\n"
        )
        
        completion = client.chat.completions.create(
            model="llama3-8b-8192",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=1024,
        )
        return completion.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Failed to generate reply with Lincoln agent: {e}")
        raise