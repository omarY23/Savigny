from app import app
from database import db
from models import ChatThread, ChatMessage, APIResult

with app.app_context():
    db.create_all()
    print("✅ Tables created successfully!")
