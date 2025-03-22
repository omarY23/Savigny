# test_db_access.py
from app import app, db
from models import CaseThread

with app.app_context():
    case_thread = CaseThread.query.get(23)
    if case_thread:
        print(f"Before: api_fetched = {case_thread.api_fetched}")
        case_thread.api_fetched = True
        try:
            db.session.commit()
            print(f"After: api_fetched = {CaseThread.query.get(23).api_fetched}")
        except Exception as e:
            print(f"Error: {e}")
    else:
        print("Case thread 23 not found")