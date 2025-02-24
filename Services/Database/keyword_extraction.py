import csv
import re
from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv
from app import app
from database import db
from models import ChatThread

# Load environment variables
load_dotenv()

def get_latest_user_prompt():
    """Fetch the most recent user prompt from the database."""
    with app.app_context():
        latest_chat = ChatThread.query.order_by(ChatThread.created_at.desc()).first()
        return latest_chat.prompt if latest_chat else None

case_details = get_latest_user_prompt()

if not case_details:
    print("❌ No user prompt found in the database. Exiting...")
    exit()

def clean_response(text):
    if not isinstance(text, str):
        return text
    text = text.replace("\\n", "\n")
    text = re.sub(r'\s+', ' ', text)  # Normalize excessive spaces
    return text.strip()

def extract_assistant_response(response):
    if isinstance(response, dict):
        for msg in response.get("messages", []):
            if msg.get("role") == "assistant":
                return msg.get("content", "").strip()
    elif hasattr(response, "content"):
        return response.content.strip()
    elif isinstance(response, str):
        return response.strip()
    return "No valid assistant response found."

# Initialize AI agent
agent = Agent(model=Groq(id="deepseek-r1-distill-llama-70b"))

### **Step 1: Extract Legal Keywords**
extract_keywords_prompt = f"""
Extract legal keywords from this case:
"{case_details}"
Provide only a **comma-separated list** of keywords.
"""

extracted_keywords = agent.run(extract_keywords_prompt, temperature=0)
extracted_keywords = clean_response(extract_assistant_response(extracted_keywords))

# Convert comma-separated string into a list
keyword_list = [kw.strip() for kw in extracted_keywords.split(",")]

### **Step 2: Store Keywords in Database**
from models import Keyword

with app.app_context():
    chat_thread = ChatThread.query.order_by(ChatThread.created_at.desc()).first()
    if chat_thread:
        for keyword in keyword_list:
            new_keyword = Keyword(chat_thread_id=chat_thread.id, keyword=keyword)
            db.session.add(new_keyword)
        db.session.commit()
        print("✅ Keywords saved to database.")
    else:
        print("❌ No active chat thread found.")

