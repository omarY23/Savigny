import asyncio
import json
import sqlite3
import logging
from celery_worker import celery
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# --- Local Imports (CLEANED UP) ---
from mail_agent import mail_agent 
from mail_utils import fetch_email_details_async

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO)
# ... (The rest of the file is correct and does not need to be changed)

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- IMPORTANT: Credential Handling for Celery Tasks ---
def get_gmail_service_for_task(user_id):
    """
    Retrieves and refreshes Google Credentials from the database for a background task.
    This function does NOT rely on the Flask session.
    """
    conn = sqlite3.connect('credentials.db')
    c = conn.cursor()
    c.execute('SELECT credentials FROM credentials WHERE user_id = ?', (user_id,))
    result = c.fetchone()
    conn.close()

    if not result:
        logger.error(f"No credentials found in DB for user_id {user_id}")
        return None

    creds_dict = json.loads(result[0])
    creds = Credentials(**creds_dict)

    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            # Persist the refreshed credentials back to the database
            refreshed_creds_dict = {
                'token': creds.token, 'refresh_token': creds.refresh_token,
                'token_uri': creds.token_uri, 'client_id': creds.client_id,
                'client_secret': creds.client_secret, 'scopes': creds.scopes
            }
            conn = sqlite3.connect('credentials.db')
            c = conn.cursor()
            c.execute('INSERT OR REPLACE INTO credentials (user_id, credentials) VALUES (?, ?)',
                      (user_id, json.dumps(refreshed_creds_dict)))
            conn.commit()
            conn.close()
            logger.info(f"Refreshed token for user {user_id} in background task.")
        except Exception as e:
            logger.error(f"Failed to refresh DB credentials for user_id {user_id} in task: {e}")
            return None
    
    if creds and creds.valid:
        return build('gmail', 'v1', credentials=creds)
    
    logger.error(f"Could not create valid Gmail service for user {user_id} in task.")
    return None

@celery.task(bind=True)
def fetch_all_emails_task(self, user_id):
    """
    Celery task to fetch all emails asynchronously.
    """
    service = get_gmail_service_for_task(user_id)
    if not service:
        raise ValueError("Failed to get Gmail service for task.")
    
    try:
        results = service.users().messages().list(userId='me', maxResults=50).execute()
        messages = results.get('messages', [])
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        tasks = [fetch_email_details_async(service, msg['id']) for msg in messages]
        emails = loop.run_until_complete(asyncio.gather(*tasks))
        loop.close()
        
        valid_emails = [email for email in emails if email]
        return {'emails': valid_emails}
    except Exception as e:
        logger.error(f"Celery task failed to fetch emails for {user_id}: {e}", exc_info=True)
        # Propagate the exception to be handled by Celery
        raise

@celery.task(bind=True)
def generate_lincoln_preview_task(self, user_id, thread_id, user_prompt):
    """
    Celery task to generate a Lincoln AI reply.
    """
    service = get_gmail_service_for_task(user_id)
    if not service:
        raise ValueError("Failed to get Gmail service for task.")
        
    try:
        reply_body = mail_agent(
            service=service, 
            thread_id=thread_id, 
            user_id=user_id, 
            user_prompt=user_prompt, 
            use_lincoln_agent=True
        )
        return {'body': reply_body}
    except Exception as e:
        logger.error(f"Celery task failed to generate Lincoln preview for {user_id}: {e}", exc_info=True)
        # Propagate the exception
        raise