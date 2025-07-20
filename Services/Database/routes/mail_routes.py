from flask import Blueprint, jsonify, request, session, redirect
from datetime import datetime
from sqlalchemy import desc
from config import db, logger
from models import EmailThread, EmailMessage
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from psycopg2 import OperationalError
import asyncio
import aiohttp
import os
from openai import AsyncOpenAI
from dotenv import load_dotenv
import re
import logging
import base64
from email.mime.text import MIMEText
from email.utils import parsedate_to_datetime
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
import json
import sqlite3
from uuid import uuid4
from mail_agent import mail_agent

# Logging setup
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
agent = AsyncOpenAI(api_key=OPENAI_API_KEY)

# Google OAuth 2.0 Configuration
SCOPES = ['https://www.googleapis.com/auth/gmail.modify']
CLIENT_SECRETS_FILE = 'credentials.json'

# Create a Blueprint for mail routes
mail_bp = Blueprint('mail', __name__)

# Simple keyword extraction function (placeholder)
def sync_extract_keywords(text):
    try:
        words = re.findall(r'\b\w+\b', text.lower())
        common_words = {'the', 'is', 'and', 'to', 'a', 'in', 'of', 'for'}
        keywords = [word for word in words if word not in common_words and len(word) > 3]
        return ", ".join(keywords[:5])
    except Exception as e:
        logger.error(f"Failed to extract keywords: {e}")
        return ""

# Database for credentials
def init_db():
    try:
        conn = sqlite3.connect('credentials.db')
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS credentials
                     (user_id TEXT PRIMARY KEY, credentials TEXT)''')
        conn.commit()
        logger.debug("Initialized credentials.db")
    except Exception as e:
        logger.error(f"Failed to initialize credentials.db: {e}")
    finally:
        conn.close()

init_db()

def get_gmail_service():
    creds = None
    user_id = session.get('user_id', 'unknown')
    if 'credentials' in session:
        logger.debug(f"Credentials found in session for user_id: {user_id}")
        creds = Credentials(**session['credentials'])
        if creds.expired and creds.refresh_token:
            logger.debug("Refreshing expired credentials")
            try:
                creds.refresh(Request())
                session['credentials'] = {
                    'token': creds.token,
                    'refresh_token': creds.refresh_token,
                    'token_uri': creds.token_uri,
                    'client_id': creds.client_id,
                    'client_secret': creds.client_secret,
                    'scopes': creds.scopes
                }
                conn = sqlite3.connect('credentials.db')
                c = conn.cursor()
                c.execute('INSERT OR REPLACE INTO credentials (user_id, credentials) VALUES (?, ?)',
                          (user_id, json.dumps(session['credentials'])))
                conn.commit()
                conn.close()
                logger.debug(f"Refreshed credentials saved for user_id: {user_id}")
            except Exception as e:
                logger.error(f"Failed to refresh credentials for user_id {user_id}: {e}")
                return None
    else:
        logger.debug(f"No credentials in session for user_id: {user_id}, checking database")
        conn = sqlite3.connect('credentials.db')
        c = conn.cursor()
        c.execute('SELECT credentials FROM credentials WHERE user_id = ?', (user_id,))
        result = c.fetchone()
        conn.close()
        if result:
            logger.debug(f"Credentials found in database for user_id: {user_id}")
            creds_dict = json.loads(result[0])
            creds = Credentials(**creds_dict)
            if creds.expired and creds.refresh_token:
                logger.debug("Refreshing expired database credentials")
                try:
                    creds.refresh(Request())
                    session['credentials'] = creds_dict
                    conn = sqlite3.connect('credentials.db')
                    c = conn.cursor()
                    c.execute('INSERT OR REPLACE INTO credentials (user_id, credentials) VALUES (?, ?)',
                              (user_id, json.dumps(creds_dict)))
                    conn.commit()
                    conn.close()
                    logger.debug(f"Refreshed database credentials saved for user_id: {user_id}")
                except Exception as e:
                    logger.error(f"Failed to refresh database credentials for user_id {user_id}: {e}")
                    return None
            session['credentials'] = creds_dict
        else:
            logger.debug(f"No credentials found in database for user_id: {user_id}")
            return None
    if not creds or not creds.valid:
        logger.debug(f"No valid credentials for user_id: {user_id}")
        return None
    return build('gmail', 'v1', credentials=creds)

@retry(
    retry=retry_if_exception_type((OperationalError, aiohttp.ClientError)),
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=4, max=60)
)
async def fetch_email_details(aio_session, service, message_id, user_id):
    try:
        message = service.users().messages().get(userId='me', id=message_id, format='full').execute()
        headers = {h['name'].lower(): h['value'] for h in message['payload']['headers']}
        subject = headers.get('subject', 'No Subject')
        sender = headers.get('from', 'Unknown Sender')
        recipient = headers.get('to', 'Unknown Recipient')
        cc = headers.get('cc', '').split(',') if headers.get('cc') else []
        bcc = headers.get('bcc', '').split(',') if headers.get('bcc') else []
        date_str = headers.get('date', '')
        received_at = parsedate_to_datetime(date_str) if date_str else datetime.utcnow()

        body = ''
        if 'parts' in message['payload']:
            for part in message['payload']['parts']:
                if part['mimeType'] == 'text/plain':
                    body = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8', errors='ignore')
                    break
                elif part['mimeType'] == 'text/html' and not body:
                    body = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8', errors='ignore')
        else:
            body = base64.urlsafe_b64decode(message['payload']['body']['data']).decode('utf-8', errors='ignore')

        thread_id = message['threadId']

        # Check if the email already exists in the database
        existing_message = db.session.query(EmailMessage).filter_by(message_id=message_id).first()
        if not existing_message:
            # Store in database
            thread = db.session.query(EmailThread).filter_by(id=thread_id).first()
            if not thread:
                thread = EmailThread(
                    id=thread_id,
                    subject=subject,
                    sender_email=sender,
                    receiver_email=recipient,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                    keywords=[],
                    status='new'
                )
                db.session.add(thread)

            message_entry = EmailMessage(
                id=str(uuid4()),
                thread_id=thread_id,
                message_id=message_id,
                sender=sender,
                recipient=recipient,
                cc=cc,
                bcc=bcc,
                subject=subject,
                body=body,
                received_at=received_at,
                attachments=[],
                status='received'
            )
            db.session.add(message_entry)
            try:
                db.session.commit()
                logger.debug(f"Saved new email message {message_id} to database for user_id: {user_id}")
            except Exception as e:
                db.session.rollback()
                logger.error(f"Failed to commit email message {message_id} to database: {e}")
                raise
        else:
            logger.debug(f"Email message {message_id} already exists in database, skipping")

        return {
            'id': message_id,
            'threadId': thread_id,
            'subject': subject,
            'from': sender,
            'to': recipient,
            'cc': cc,
            'bcc': bcc,
            'date': received_at.isoformat(),
            'body': body
        }
    except Exception as e:
        logger.error(f"Failed to fetch email details for message_id {message_id}: {e}")
        raise

async def fetch_emails_async(service, user_id):
    try:
        # Fetch recent emails (e.g., last 50)
        results = service.users().messages().list(userId='me', maxResults=50).execute()
        messages = results.get('messages', [])
        emails = []

        async with aiohttp.ClientSession() as aio_session:
            tasks = [fetch_email_details(aio_session, service, message['id'], user_id) for message in messages]
            emails = await asyncio.gather(*tasks, return_exceptions=True)

        emails = [email for email in emails if not isinstance(email, Exception)]
        logger.debug(f"Fetched {len(emails)} emails for user_id: {user_id}")
        return emails
    except Exception as e:
        logger.error(f"Failed to fetch emails: {e}", exc_info=True)
        raise

@mail_bp.route('/emails', methods=['GET'])
def get_emails():
    try:
        user_id = session.get('user_id', 'unknown')
        service = get_gmail_service()
        if not service:
            logger.debug("No Gmail service available, user not authenticated")
            return jsonify({'error': 'User not authenticated'}), 401

        logger.debug(f"Fetching emails for user_id: {user_id}")

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            emails = loop.run_until_complete(fetch_emails_async(service, user_id))
        finally:
            loop.close()

        return jsonify({'emails': emails}), 200
    except Exception as e:
        logger.error(f"Failed to fetch emails: {e}", exc_info=True)
        return jsonify({'error': f'Failed to fetch emails: {str(e)}'}), 500

@mail_bp.route('/emails/db', methods=['GET'])
def get_emails_from_db():
    try:
        user_id = session.get('user_id', 'unknown')
        if not user_id or user_id == 'unknown':
            logger.debug("No user_id in session, user not authenticated")
            return jsonify({'error': 'User not authenticated'}), 401

        logger.debug(f"Fetching emails from database for user_id: {user_id}")

        # Fetch top 50 emails from email_message table
        emails = db.session.query(EmailMessage).filter(
            (EmailMessage.sender == user_id) | (EmailMessage.recipient == user_id)
        ).order_by(desc(EmailMessage.received_at)).limit(50).all()

        email_list = [{
            'id': email.message_id,
            'threadId': email.thread_id,
            'subject': email.subject,
            'from': email.sender,
            'to': email.recipient,
            'cc': email.cc or [],
            'bcc': email.bcc or [],
            'date': email.received_at.isoformat(),
            'body': email.body or ''
        } for email in emails]

        logger.debug(f"Fetched {len(email_list)} emails from database for user_id: {user_id}")
        return jsonify({'emails': email_list}), 200
    except Exception as e:
        logger.error(f"Failed to fetch emails from database: {e}", exc_info=True)
        return jsonify({'error': f'Failed to fetch emails from database: {str(e)}'}), 500

@mail_bp.route('/emails', methods=['POST'])
def send_email():
    try:
        service = get_gmail_service()
        if not service:
            logger.debug("Not authenticated in /api/emails POST")
            return jsonify({'error': 'Not authenticated'}), 401

        data = request.get_json()
        if not data or not data.get('to') or not data.get('subject') or not data.get('body'):
            return jsonify({'error': 'Missing required fields: to, subject, body'}), 400

        user_id = session.get('user_id', 'unknown')
        message = MIMEText(data['body'])
        message['to'] = data['to']
        message['from'] = user_id
        message['subject'] = data['subject']
        if data.get('cc'):
            message['cc'] = data['cc']
        if data.get('bcc'):
            message['bcc'] = data['bcc']
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        sent_message = service.users().messages().send(userId='me', body={'raw': raw}).execute()

        extracted_keywords = sync_extract_keywords(data['body'])
        keyword_list = [kw.strip() for kw in extracted_keywords.split(",") if kw.strip() and re.match(r'^[a-zA-Z\s]+$', kw)]
        top_keywords = keyword_list[:2]
        keywords_str = ", ".join(top_keywords) if top_keywords else ""

        thread_id = sent_message['threadId']
        thread = EmailThread.query.get(thread_id)
        if not thread:
            thread = EmailThread(
                id=thread_id,
                subject=data['subject'],
                sender_email=user_id,
                receiver_email=data['to'],
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                keywords=keywords_str,
                status='active'
            )
            db.session.add(thread)

        new_message = EmailMessage(
            id=str(uuid4()),
            thread_id=thread_id,
            message_id=sent_message['id'],
            sender=user_id,
            recipient=data['to'],
            cc=data.get('cc', '').split(',') if data.get('cc') else [],
            bcc=data.get('bcc', '').split(',') if data.get('bcc') else [],
            subject=data['subject'],
            body=data['body'],
            received_at=datetime.utcnow(),
            attachments=[],
            status='sent'
        )
        db.session.add(new_message)
        try:
            db.session.commit()
            logger.debug(f"Saved sent email {sent_message['id']} to database")
        except Exception as e:
            db.session.rollback()
            logger.error(f"Failed to commit sent email to database: {e}")
            return jsonify({'error': f'Failed to save sent email: {str(e)}'}), 500

        logger.debug("Email sent successfully")
        return jsonify({'status': 'Email sent', 'message_id': sent_message['id']}), 201
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to send email: {e}", exc_info=True)
        return jsonify({'error': f'Failed to send email: {str(e)}'}), 500

@mail_bp.route('/emails/reply', methods=['POST'])
def reply_email():
    try:
        service = get_gmail_service()
        if not service:
            logger.debug("Not authenticated in /api/emails/reply POST")
            return jsonify({'error': 'Not authenticated'}), 401

        data = request.get_json()
        if not data or not data.get('message_id') or not data.get('thread_id') or not data.get('to') or not data.get('body'):
            return jsonify({'error': 'Missing required fields: message_id, thread_id, to, body'}), 400

        user_id = session.get('user_id', 'unknown')
        original_message = service.users().messages().get(userId='me', id=data['message_id'], format='full').execute()
        headers = {h['name'].lower(): h['value'] for h in original_message['payload']['headers']}
        subject = headers.get('subject', 'No Subject')
        if not subject.lower().startswith('re:'):
            subject = f"Re: {subject}"

        message = MIMEText(data['body'] + "\n\n> " + headers.get('from', '') + " wrote:\n> " + data.get('original_body', ''))
        message['to'] = data['to']
        message['from'] = user_id
        message['subject'] = subject
        if data.get('cc'):
            message['cc'] = data['cc']
        if data.get('bcc'):
            message['bcc'] = data['bcc']
        message['In-Reply-To'] = data['message_id']
        message['References'] = data['message_id']
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        sent_message = service.users().messages().send(userId='me', body={'raw': raw, 'threadId': data['thread_id']}).execute()

        extracted_keywords = sync_extract_keywords(data['body'])
        keyword_list = [kw.strip() for kw in extracted_keywords.split(",") if kw.strip() and re.match(r'^[a-zA-Z\s]+$', kw)]
        top_keywords = keyword_list[:2]
        keywords_str = ", ".join(top_keywords) if top_keywords else ""

        thread_id = data['thread_id']
        thread = EmailThread.query.get(thread_id)
        if not thread:
            thread = EmailThread(
                id=thread_id,
                subject=subject,
                sender_email=user_id,
                receiver_email=data['to'],
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                keywords=keywords_str,
                status='active'
            )
            db.session.add(thread)

        new_message = EmailMessage(
            id=str(uuid4()),
            thread_id=thread_id,
            message_id=sent_message['id'],
            sender=user_id,
            recipient=data['to'],
            cc=data.get('cc', '').split(',') if data.get('cc') else [],
            bcc=data.get('bcc', '').split(',') if data.get('bcc') else [],
            subject=subject,
            body=data['body'],
            received_at=datetime.utcnow(),
            attachments=[],
            status='sent'
        )
        db.session.add(new_message)
        try:
            db.session.commit()
            logger.debug(f"Saved reply email {sent_message['id']} to database")
        except Exception as e:
            db.session.rollback()
            logger.error(f"Failed to commit reply email to database: {e}")
            return jsonify({'error': f'Failed to save reply email: {str(e)}'}), 500

        logger.debug("Reply email sent successfully")
        return jsonify({'status': 'Reply sent', 'message_id': sent_message['id']}), 201
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to send reply email: {e}", exc_info=True)
        return jsonify({'error': f'Failed to send reply email: {str(e)}'}), 500

@mail_bp.route('/emails/reply/lincoln', methods=['POST'])
def reply_email_lincoln():
    try:
        service = get_gmail_service()
        if not service:
            logger.debug("Not authenticated in /api/emails/reply/lincoln POST")
            return jsonify({'error': 'Not authenticated'}), 401

        data = request.get_json()
        if not data or not data.get('message_id') or not data.get('thread_id') or not data.get('to'):
            return jsonify({'error': 'Missing required fields: message_id, thread_id, to'}), 400

        user_id = session.get('user_id', 'unknown')
        original_message = service.users().messages().get(userId='me', id=data['message_id'], format='full').execute()
        headers = {h['name'].lower(): h['value'] for h in original_message['payload']['headers']}
        subject = headers.get('subject', 'No Subject')
        if not subject.lower().startswith('re:'):
            subject = f"Re: {subject}"

        # Generate reply using Lincoln agent
        user_prompt = data.get('body', '')  # Optional user prompt
        reply_body = mail_agent(
            thread_id=data['thread_id'],
            user_id=user_id,
            user_prompt=user_prompt,
            use_lincoln_agent=True
        )

        # Send the reply via Gmail API
        message = MIMEText(reply_body + "\n\n> " + headers.get('from', '') + " wrote:\n> " + data.get('original_body', ''))
        message['to'] = data['to']
        message['from'] = user_id
        message['subject'] = subject
        if data.get('cc'):
            message['cc'] = data['cc']
        if data.get('bcc'):
            message['bcc'] = data['bcc']
        message['In-Reply-To'] = data['message_id']
        message['References'] = data['message_id']
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        sent_message = service.users().messages().send(userId='me', body={'raw': raw, 'threadId': data['thread_id']}).execute()

        extracted_keywords = sync_extract_keywords(reply_body)
        keyword_list = [kw.strip() for kw in extracted_keywords.split(",") if kw.strip() and re.match(r'^[a-zA-Z\s]+$', kw)]
        top_keywords = keyword_list[:2]
        keywords_str = ", ".join(top_keywords) if top_keywords else ""

        thread_id = data['thread_id']
        thread = EmailThread.query.get(thread_id)
        if not thread:
            thread = EmailThread(
                id=thread_id,
                subject=subject,
                sender_email=user_id,
                receiver_email=data['to'],
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                keywords=keywords_str,
                status='active'
            )
            db.session.add(thread)

        new_message = EmailMessage(
            id=str(uuid4()),
            thread_id=thread_id,
            message_id=sent_message['id'],
            sender=user_id,
            recipient=data['to'],
            cc=data.get('cc', '').split(',') if data.get('cc') else [],
            bcc=data.get('bcc', '').split(',') if data.get('bcc') else [],
            subject=subject,
            body=reply_body,
            received_at=datetime.utcnow(),
            attachments=[],
            status='sent'
        )
        db.session.add(new_message)
        try:
            db.session.commit()
            logger.debug(f"Saved Lincoln reply email {sent_message['id']} to database")
        except Exception as e:
            db.session.rollback()
            logger.error(f"Failed to commit Lincoln reply email to database: {e}")
            return jsonify({'error': f'Failed to save Lincoln reply email: {str(e)}'}), 500

        logger.debug("Lincoln reply email sent successfully")
        return jsonify({'status': 'Lincoln reply sent', 'message_id': sent_message['id'], 'body': reply_body}), 201
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to send Lincoln reply email: {e}", exc_info=True)
        return jsonify({'error': f'Failed to send Lincoln reply email: {str(e)}'}), 500

@mail_bp.route('/emails/lincoln/preview', methods=['POST'])
def preview_lincoln_reply():
    try:
        user_id = session.get('user_id', 'unknown')
        if not user_id or user_id == 'unknown':
            logger.debug("Not authenticated in /api/emails/lincoln/preview POST")
            return jsonify({'error': 'Not authenticated'}), 401

        data = request.get_json()
        if not data or not data.get('thread_id') or not data.get('to'):
            return jsonify({'error': 'Missing required fields: thread_id, to'}), 400

        # Generate reply using Lincoln agent
        user_prompt = data.get('body', '')  # Optional user prompt
        reply_body = mail_agent(
            thread_id=data['thread_id'],
            user_id=user_id,
            user_prompt=user_prompt,
            use_lincoln_agent=True
        )

        logger.debug(f"Generated Lincoln reply preview for thread_id {data['thread_id']}")
        return jsonify({'status': 'Preview generated', 'body': reply_body}), 200
    except Exception as e:
        logger.error(f"Failed to generate Lincoln reply preview: {e}", exc_info=True)
        return jsonify({'error': f'Failed to generate Lincoln reply preview: {str(e)}'}), 500

@mail_bp.route('/emails/draft', methods=['POST'])
def draft_email():
    try:
        service = get_gmail_service()
        if not service:
            logger.debug("Not authenticated in /api/emails/draft")
            return jsonify({'error': 'Not authenticated'}), 401

        data = request.get_json()
        if not data or not data.get('to') or not data.get('subject') or not data.get('body'):
            return jsonify({'error': 'Missing required fields: to, subject, body'}), 400

        user_id = session.get('user_id', 'unknown')
        message = MIMEText(data['body'])
        message['to'] = data['to']
        message['from'] = user_id
        message['subject'] = data['subject']
        if data.get('cc'):
            message['cc'] = data['cc']
        if data.get('bcc'):
            message['bcc'] = data['bcc']
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        draft = service.users().drafts().create(userId='me', body={'message': {'raw': raw}}).execute()

        extracted_keywords = sync_extract_keywords(data['body'])
        keyword_list = [kw.strip() for kw in extracted_keywords.split(",") if kw.strip() and re.match(r'^[a-zA-Z\s]+$', kw)]
        top_keywords = keyword_list[:2]
        keywords_str = ", ".join(top_keywords) if top_keywords else ""

        thread_id = draft['message']['threadId']
        thread = EmailThread.query.get(thread_id)
        if not thread:
            thread = EmailThread(
                id=thread_id,
                subject=data['subject'],
                sender_email=user_id,
                receiver_email=data['to'],
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                keywords=keywords_str,
                status='draft'
            )
            db.session.add(thread)

        new_message = EmailMessage(
            id=str(uuid4()),
            thread_id=thread_id,
            message_id=draft['message']['id'],
            sender=user_id,
            recipient=data['to'],
            cc=data.get('cc', '').split(',') if data.get('cc') else [],
            bcc=data.get('bcc', '').split(',') if data.get('bcc') else [],
            subject=data['subject'],
            body=data['body'],
            received_at=datetime.utcnow(),
            attachments=[],
            status='draft'
        )
        db.session.add(new_message)
        try:
            db.session.commit()
            logger.debug(f"Saved draft email {draft['message']['id']} to database")
        except Exception as e:
            db.session.rollback()
            logger.error(f"Failed to commit draft email to database: {e}")
            return jsonify({'error': f'Failed to save draft email: {str(e)}'}), 500

        logger.debug(f"Draft created with ID: {draft['id']}")
        return jsonify({'status': 'Draft created', 'draft_id': draft['id']}), 201
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to create draft: {e}", exc_info=True)
        return jsonify({'error': 'Failed to create draft'}), 500

@mail_bp.route('/emails/<email_id>', methods=['DELETE'])
def delete_email():
    try:
        service = get_gmail_service()
        if not service:
            logger.debug("Not authenticated in /api/emails DELETE")
            return jsonify({'error': 'Not authenticated'}), 401

        service.users().messages().delete(userId='me', id=email_id).execute()

        message = EmailMessage.query.filter_by(message_id=email_id).first()
        if message:
            db.session.delete(message)
            thread = EmailThread.query.get(message.thread_id)
            if thread and not EmailMessage.query.filter_by(thread_id=thread.id).first():
                db.session.delete(thread)
            try:
                db.session.commit()
                logger.debug(f"Deleted email {email_id} from database")
            except Exception as e:
                db.session.rollback()
                logger.error(f"Failed to commit deletion of email {email_id}: {e}")
                return jsonify({'error': f'Failed to delete email from database: {str(e)}'}), 500

        logger.debug(f"Email {email_id} deleted")
        return jsonify({'status': 'Email deleted'}), 200
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to delete email: {e}", exc_info=True)
        return jsonify({'error': 'Failed to delete email'}), 500

@mail_bp.route('/oauth2callback', methods=['GET'])
def oauth2callback():
    from config import oauth
    state = request.args.get('state')
    if state != session.get('state'):
        logger.error("State mismatch in OAuth callback")
        return jsonify({'error': 'State mismatch'}), 400

    code = request.args.get('code')
    logger.debug(f"Fetching token with code: {code}")
    try:
        token = oauth.google.fetch_token(
            token_url='https://oauth2.googleapis.com/token',
            authorization_response=request.url,
            code=code
        )
        session['credentials'] = {
            'token': token['access_token'],
            'refresh_token': token.get('refresh_token'),
            'token_uri': 'https://oauth2.googleapis.com/token',
            'client_id': oauth.google.client_id,
            'client_secret': oauth.google.client_secret,
            'scopes': SCOPES
        }
        service = build('gmail', 'v1', credentials=Credentials(**session['credentials']))
        profile = service.users().getProfile(userId='me').execute()
        user_id = profile['emailAddress']
        session['user_id'] = user_id
        logger.debug(f"Authenticated user email: {user_id}")

        conn = sqlite3.connect('credentials.db')
        c = conn.cursor()
        c.execute('INSERT OR REPLACE INTO credentials (user_id, credentials) VALUES (?, ?)',
                  (user_id, json.dumps(session['credentials'])))
        conn.commit()
        conn.close()
        logger.debug(f"Credentials saved to database for user_id: {user_id}")

        # Fetch and save top 50 emails after login
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            emails = loop.run_until_complete(fetch_emails_async(service, user_id))
            logger.debug(f"Fetched and saved {len(emails)} emails after login for user_id: {user_id}")
        except Exception as e:
            logger.error(f"Failed to fetch emails after login: {e}")
        finally:
            loop.close()

        logger.debug("OAuth callback successful, redirecting to frontend emails")
        return redirect('http://localhost:5173/emails')
    except Exception as e:
        logger.error(f"Failed to complete OAuth callback: {e}")
        return jsonify({'error': f'Authentication failed: {str(e)}'}), 500