import base64
import logging

# Set up logger for this utility file
logger = logging.getLogger(__name__)

async def fetch_email_details_async(service, message_id):
    """Fetches and parses a single email, including keyword extraction."""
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