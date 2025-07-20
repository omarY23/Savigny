# gmail_service.py

import os
import pickle
import base64
from email.mime.text import MIMEText

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.auth.transport.requests import Request

# Scopes define the level of access requested
SCOPES = [
    'https://www.googleapis.com/auth/gmail.modify',  # Read, send, delete, and modify emails
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/userinfo.email',
    'openid',
    'https://www.googleapis.com/auth/userinfo.profile'
]

CREDENTIALS_FILE = 'credentials.json'  # Path to OAuth2 credentials
TOKEN_FILE = 'token.pkl'               # Token storage (avoid re-auth every time)

def get_gmail_service():
    """Authenticate and return Gmail API service."""
    creds = None

    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, 'rb') as token:
            creds = pickle.load(token)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, 'wb') as token:
            pickle.dump(creds, token)

    service = build('gmail', 'v1', credentials=creds)
    return service

def send_email(service, to, subject, body_text):
    """Send an email using the Gmail API."""
    message = MIMEText(body_text)
    message['to'] = to
    message['subject'] = subject
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    body = {'raw': raw}
    sent_message = service.users().messages().send(userId='me', body=body).execute()
    return sent_message

def list_threads(service, query='', max_results=10):
    """Fetch Gmail threads based on a search query."""
    response = service.users().threads().list(userId='me', q=query, maxResults=max_results).execute()
    return response.get('threads', [])

def get_thread_messages(service, thread_id):
    """Get all messages from a Gmail thread."""
    thread = service.users().threads().get(userId='me', id=thread_id).execute()
    return thread.get('messages', [])

def extract_email_body(message):
    """Extract plain text from message payload."""
    try:
        parts = message['payload'].get('parts')
        if parts:
            for part in parts:
                if part['mimeType'] == 'text/plain':
                    return base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')
        return base64.urlsafe_b64decode(message['payload']['body']['data']).decode('utf-8')
    except Exception:
        return ''

def extract_sender_email(message):
    """Extract sender's email from headers."""
    headers = message['payload'].get('headers', [])
    for h in headers:
        if h['name'].lower() == 'from':
            return h['value']
    return 'unknown@unknown.com'

def extract_subject(message):
    headers = message['payload'].get('headers', [])
    for h in headers:
        if h['name'].lower() == 'subject':
            return h['value']
    return '(No Subject)'
