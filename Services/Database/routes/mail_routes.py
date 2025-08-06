from flask import Blueprint, jsonify, request, session
import asyncio
import logging
import base64
from email.mime.text import MIMEText
import re

# --- Google API Imports ---
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
import json
import sqlite3

# --- Local Imports ---
from mail_agent import mail_agent

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Blueprint Definition ---
mail_bp = Blueprint('mail', __name__)

# --- Authentication Function (Unchanged) ---
def get_gmail_service():
    creds = None
    user_id = session.get('user_id', 'unknown')
    if 'credentials' in session:
        creds = Credentials(**session['credentials'])
        if creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                session['credentials'] = {
                    'token': creds.token, 'refresh_token': creds.refresh_token,
                    'token_uri': creds.token_uri, 'client_id': creds.client_id,
                    'client_secret': creds.client_secret, 'scopes': creds.scopes
                }
                conn = sqlite3.connect('credentials.db')
                c = conn.cursor()
                c.execute('INSERT OR REPLACE INTO credentials (user_id, credentials) VALUES (?, ?)',
                          (user_id, json.dumps(session['credentials'])))
                conn.commit()
                conn.close()
            except Exception as e:
                logger.error(f"Failed to refresh credentials for user_id {user_id}: {e}")
                return None
    if not creds or not creds.valid:
        conn = sqlite3.connect('credentials.db')
        c = conn.cursor()
        c.execute('SELECT credentials FROM credentials WHERE user_id = ?', (user_id,))
        result = c.fetchone()
        conn.close()
        if result:
            creds_dict = json.loads(result[0])
            creds = Credentials(**creds_dict)
            if creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                    session['credentials'] = {
                        'token': creds.token, 'refresh_token': creds.refresh_token,
                        'token_uri': creds.token_uri, 'client_id': creds.client_id,
                        'client_secret': creds.client_secret, 'scopes': creds.scopes
                    }
                    conn = sqlite3.connect('credentials.db')
                    c = conn.cursor()
                    c.execute('INSERT OR REPLACE INTO credentials (user_id, credentials) VALUES (?, ?)',
                              (user_id, json.dumps(session['credentials'])))
                    conn.commit()
                    conn.close()
                except Exception as e:
                    logger.error(f"Failed to refresh DB credentials for user_id {user_id}: {e}")
                    return None
            session['credentials'] = {
                'token': creds.token, 'refresh_token': creds.refresh_token,
                'token_uri': creds.token_uri, 'client_id': creds.client_id,
                'client_secret': creds.client_secret, 'scopes': creds.scopes
            }
    if creds and creds.valid:
        return build('gmail', 'v1', credentials=creds)
    return None

# ### --- MODIFIED: Added keyword extraction --- ###
async def fetch_email_details_async(service, message_id):
    """Fetches and parses a single email, now including keyword extraction."""
    try:
        message = service.users().messages().get(userId='me', id=message_id, format='full').execute()
        headers = {h['name'].lower(): h['value'] for h in message['payload']['headers']}
        
        body = ''
        if 'parts' in message['payload']:
            for part in message['payload']['parts']:
                if part['mimeType'] == 'text/plain' and 'data' in part['body']:
                    body = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8', errors='ignore')
                    break
        elif 'data' in message['payload']['body']:
            body = base64.urlsafe_b64decode(message['payload']['body']['data']).decode('utf-8', errors='ignore')

        if not body: body = message.get('snippet', '')
            
        # Keyword Extraction Logic
        subject = headers.get('subject', '')
        text_content = (subject + ' ' + body).lower()
        legal_keywords = ['contract', 'agreement', 'dispute', 'litigation', 'nda', 'privacy', 'compliance', 'subpoena', 'clause', 'liability']
        found_keywords = {keyword for keyword in legal_keywords if keyword in text_content}

        return {
            'id': message['id'],
            'threadId': message['threadId'],
            'subject': subject,
            'from': headers.get('from', 'Unknown Sender'),
            'to': headers.get('to', 'Unknown Recipient'),
            'cc': headers.get('cc', ''),
            'bcc': headers.get('bcc', ''),
            'date': headers.get('date'),
            'body': body,
            'keywords': list(found_keywords) # Add keywords to the response
        }
    except Exception as e:
        logger.error(f"API fetch failed for message_id {message_id}: {e}")
        return None

@mail_bp.route('/emails', methods=['GET'])
def get_emails():
    service = get_gmail_service()
    if not service: return jsonify({'error': 'User not authenticated'}), 401
    try:
        results = service.users().messages().list(userId='me', maxResults=50).execute()
        messages = results.get('messages', [])
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        tasks = [fetch_email_details_async(service, msg['id']) for msg in messages]
        emails = loop.run_until_complete(asyncio.gather(*tasks))
        loop.close()
        
        valid_emails = [email for email in emails if email]
        return jsonify({'emails': valid_emails})
    except Exception as e:
        logger.error(f"Failed to fetch emails: {e}", exc_info=True)
        return jsonify({'error': 'Failed to fetch emails'}), 500

# ### --- MODIFIED: Added CC and BCC handling --- ###
@mail_bp.route('/emails', methods=['POST'])
def send_email():
    service = get_gmail_service()
    if not service: return jsonify({'error': 'Not authenticated'}), 401

    data = request.get_json()
    user_id = session.get('user_id', 'unknown')

    message = MIMEText(data['body'])
    message['to'] = data['to']
    message['from'] = user_id
    message['subject'] = data['subject']
    if data.get('cc'): message['cc'] = data['cc']
    if data.get('bcc'): message['bcc'] = data['bcc']
    raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
    
    try:
        sent_message = service.users().messages().send(userId='me', body={'raw': raw_message}).execute()
        new_email_data = asyncio.run(fetch_email_details_async(service, sent_message['id']))
        return jsonify(new_email_data), 201
    except Exception as e:
        logger.error(f"Failed to send email: {e}", exc_info=True)
        return jsonify({'error': 'Failed to send email'}), 500

# ### --- MODIFIED: Added CC and BCC handling --- ###
@mail_bp.route('/emails/reply', methods=['POST'])
def reply_email():
    service = get_gmail_service()
    if not service: return jsonify({'error': 'Not authenticated'}), 401

    data = request.get_json()
    user_id = session.get('user_id', 'unknown')
    
    try:
        original_message = service.users().messages().get(userId='me', id=data['message_id'], format='metadata', metadataHeaders=['Message-ID', 'Subject', 'References']).execute()
        headers = {h['name'].lower(): h['value'] for h in original_message['payload']['headers']}
        
        recipient_header = data.get('to', '')
        match = re.search(r'<(.+?)>', recipient_header)
        recipient_email = match.group(1) if match else recipient_header

        message = MIMEText(data['body'])
        message['to'] = recipient_email
        message['from'] = user_id
        message['subject'] = data.get('subject', 'Re: No Subject')
        if data.get('cc'): message['cc'] = data['cc']
        if data.get('bcc'): message['bcc'] = data['bcc']
        message['In-Reply-To'] = headers.get('message-id')
        message['References'] = headers.get('references')
        
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        body = {'raw': raw_message, 'threadId': data['thread_id']}
        
        sent_message = service.users().messages().send(userId='me', body=body).execute()
        new_email_data = asyncio.run(fetch_email_details_async(service, sent_message['id']))
        return jsonify(new_email_data), 201
    except Exception as e:
        logger.error(f"Failed to send reply: {e}", exc_info=True)
        return jsonify({'error': 'Failed to send reply'}), 500

@mail_bp.route('/emails/lincoln/preview', methods=['POST'])
def preview_lincoln_reply():
    service = get_gmail_service()
    if not service: return jsonify({'error': 'Not authenticated'}), 401
    data = request.get_json()
    user_id = session.get('user_id', 'unknown')
    try:
        reply_body = mail_agent(service=service, thread_id=data['thread_id'], user_id=user_id, user_prompt=data.get('body', ''), use_lincoln_agent=True)
        return jsonify({'body': reply_body}), 200
    except Exception as e:
        logger.error(f"Failed to generate Lincoln preview: {e}", exc_info=True)
        return jsonify({'error': 'Failed to generate Lincoln preview'}), 500

@mail_bp.route('/emails/<email_id>', methods=['DELETE'])
def delete_email(email_id):
    service = get_gmail_service()
    if not service: return jsonify({'error': 'Not authenticated'}), 401
    try:
        service.users().messages().trash(userId='me', id=email_id).execute()
        return jsonify({'status': f'Email {email_id} moved to trash'}), 200
    except Exception as e:
        logger.error(f"Failed to delete email {email_id}: {e}", exc_info=True)
        return jsonify({'error': 'Failed to delete email'}), 500