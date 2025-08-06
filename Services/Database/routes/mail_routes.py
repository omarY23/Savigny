from flask import Blueprint, jsonify, request, session, url_for # Added url_for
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
# ### --- MODIFIED: Import Celery and new tasks --- ###
from celery_worker import celery
from tasks.mail_tasks import fetch_all_emails_task, generate_lincoln_preview_task
# ### --- ADDED: Import the moved function from utils --- ###
from mail_utils import fetch_email_details_async

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Blueprint Definition ---
mail_bp = Blueprint('mail', __name__)

# --- Authentication Function (Unchanged) ---
def get_gmail_service():
    # ... (This function remains unchanged as it's used for immediate actions)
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

# ### --- MODIFIED: Offloaded to Celery --- ###
@mail_bp.route('/emails', methods=['GET'])
def get_emails():
    service = get_gmail_service()
    if not service: return jsonify({'error': 'User not authenticated'}), 401
    
    user_id = session.get('user_id')
    if not user_id: return jsonify({'error': 'User session not found'}), 401

    try:
        # Start the background task
        task = fetch_all_emails_task.delay(user_id=user_id)
        # Return the task ID and a URL to check for status
        return jsonify({
            'task_id': task.id,
            'status_url': url_for('mail.get_task_status', task_id=task.id, _external=True)
        }), 202 # 202 Accepted
    except Exception as e:
        logger.error(f"Failed to start fetch_all_emails_task: {e}", exc_info=True)
        return jsonify({'error': 'Failed to start email fetching task'}), 500

# ### --- NEW: Endpoint to check task status --- ###
@mail_bp.route('/task-status/<task_id>', methods=['GET'])
def get_task_status(task_id):
    task = celery.AsyncResult(task_id)
    response = {
        'state': task.state,
        'result': None
    }
    if task.state == 'PENDING':
        response['result'] = 'Task is still processing.'
    elif task.state == 'SUCCESS':
        response['result'] = task.info # task.info or task.get()
    elif task.state != 'FAILURE':
        response['result'] = task.info
    else: # FAILURE
        response['result'] = str(task.info) # Get the exception message
        return jsonify(response), 500
        
    return jsonify(response), 200


# ### --- MODIFIED: Offloaded to Celery --- ###
@mail_bp.route('/emails/lincoln/preview', methods=['POST'])
def preview_lincoln_reply():
    if not get_gmail_service(): return jsonify({'error': 'Not authenticated'}), 401
    
    data = request.get_json()
    user_id = session.get('user_id')
    if not user_id: return jsonify({'error': 'User session not found'}), 401

    try:
        task = generate_lincoln_preview_task.delay(
            user_id=user_id,
            thread_id=data['thread_id'],
            user_prompt=data.get('body', '')
        )
        return jsonify({
            'task_id': task.id,
            'status_url': url_for('mail.get_task_status', task_id=task.id, _external=True)
        }), 202 # 202 Accepted
    except Exception as e:
        logger.error(f"Failed to start Lincoln preview task: {e}", exc_info=True)
        return jsonify({'error': 'Failed to generate Lincoln preview'}), 500


#
# --- The following routes (send, reply, delete) remain unchanged ---
# ... as they are quick operations.
#

@mail_bp.route('/emails', methods=['POST'])
def send_email():
    # ... (function is unchanged)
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


@mail_bp.route('/emails/reply', methods=['POST'])
def reply_email():
    # ... (function is unchanged)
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


@mail_bp.route('/emails/<email_id>', methods=['DELETE'])
def delete_email(email_id):
    # ... (function is unchanged)
    service = get_gmail_service()
    if not service: return jsonify({'error': 'Not authenticated'}), 401
    try:
        service.users().messages().trash(userId='me', id=email_id).execute()
        return jsonify({'status': f'Email {email_id} moved to trash'}), 200
    except Exception as e:
        logger.error(f"Failed to delete email {email_id}: {e}", exc_info=True)
        return jsonify({'error': 'Failed to delete email'}), 500