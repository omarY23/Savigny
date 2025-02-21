from app import app
from database import db
from models import APIResult

with app.app_context():
    db.create_all()  # ✅ Ensures the database has all necessary tables
    print("✅ Tables created successfully!")
