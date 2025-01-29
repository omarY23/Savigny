import imaplib
import email
from email.header import decode_header
from flask import Flask, jsonify
from flask_cors import CORS

# Gmail account credentials
EMAIL_ACCOUNT = "legalai78@gmail.com"  # Replace with the agent's email
PASSWORD = "yiny mrae eelj bbiv"  # Replace with the generated app password
IMAP_SERVER = "imap.gmail.com"

app = Flask(__name__)
CORS(app)

def fetch_emails():
    """Fetch unread emails from Gmail."""
    try:
        # Connect to Gmail's IMAP server
        mail = imaplib.IMAP4_SSL(IMAP_SERVER)
        mail.login(EMAIL_ACCOUNT, PASSWORD)
        mail.select("inbox")

        # Search for unread emails
        status, messages = mail.search(None, "UNSEEN")
        email_ids = messages[0].split()

        emails = []

        for email_id in email_ids:
            # Fetch the email by ID
            status, msg_data = mail.fetch(email_id, "(RFC822)")
            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    # Parse the email
                    msg = email.message_from_bytes(response_part[1])

                    # Decode the email subject
                    subject, encoding = decode_header(msg["Subject"])[0]
                    if isinstance(subject, bytes):
                        subject = subject.decode(encoding if encoding else "utf-8")

                    # Get the sender's email
                    from_ = msg.get("From")

                    # Extract the email body
                    if msg.is_multipart():
                        for part in msg.walk():
                            content_type = part.get_content_type()
                            if content_type == "text/plain":
                                body = part.get_payload(decode=True).decode()
                                break
                    else:
                        body = msg.get_payload(decode=True).decode()

                    # Append email details
                    emails.append({"from": from_, "subject": subject, "body": body})

                    # Mark the email as read (optional)
                    mail.store(email_id, "+FLAGS", "\\Seen")

        # Close the connection and logout
        mail.close()
        mail.logout()

        return emails

    except Exception as e:
        print(f"Error fetching emails: {e}")
        return []

@app.route("/emails", methods=["GET"])
def get_emails():
    """API to fetch emails."""
    emails = fetch_emails()
    return jsonify(emails)

if __name__ == "__main__":
    app.run(debug=True)
