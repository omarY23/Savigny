# models.py
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# Shared User table (used by Lincoln Case Scenario)
class User(db.Model):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    case_threads = db.relationship('CaseThread', backref='user', lazy=True)

# Lincoln Chat: Only ChatMessage table
class ChatMessageLincolnChat(db.Model):
    __tablename__ = 'chat_message_lincoln_chat'
    id = db.Column(db.Integer, primary_key=True)
    chat_id = db.Column(db.String(50), nullable=False)  # Unique chat identifier (e.g., UUID)
    user_message = db.Column(db.Text, nullable=False)
    bot_response = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())

# Lincoln Case Scenario: Full set of tables
class CaseThread(db.Model):
    __tablename__ = 'case_thread'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    prompt = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    case_details = db.Column(db.Text, nullable=True)
    api_fetched = db.Column(db.Boolean, default=False)
    keywords = db.relationship('Keyword', backref='case_thread', lazy=True)
    api_results = db.relationship('APIResult', backref='case_thread', lazy=True)
    summaries = db.relationship('Summary', backref='case_thread', lazy=True)
    messages = db.relationship('ChatMessageLincolnCase', backref='case_thread', lazy=True)
    refined_response = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='pending')

class ChatMessageLincolnCase(db.Model):
    __tablename__ = 'chat_message_lincoln_case'
    id = db.Column(db.Integer, primary_key=True)
    case_thread_id = db.Column(db.Integer, db.ForeignKey('case_thread.id'), nullable=False)
    user_message = db.Column(db.Text, nullable=False)
    bot_response = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())

class Keyword(db.Model):
    __tablename__ = 'keyword'
    id = db.Column(db.Integer, primary_key=True)
    case_thread_id = db.Column(db.Integer, db.ForeignKey('case_thread.id'), nullable=False)
    keyword = db.Column(db.String(255), nullable=False)

class APIResult(db.Model):
    __tablename__ = 'api_result'
    id = db.Column(db.Integer, primary_key=True)
    case_thread_id = db.Column(db.Integer, db.ForeignKey('case_thread.id'), nullable=False)
    tid = db.Column(db.Integer)
    result = db.Column(db.Text, nullable=False)

class Summary(db.Model):
    __tablename__ = 'summary'
    id = db.Column(db.Integer, primary_key=True)
    case_thread_id = db.Column(db.Integer, db.ForeignKey('case_thread.id'), nullable=False)
    summary = db.Column(db.Text, nullable=False)

class CombinationKeywords(db.Model):
    __tablename__ = 'combination_keywords'
    id = db.Column(db.Integer, primary_key=True)
    case_thread_id = db.Column(db.Integer, db.ForeignKey('case_thread.id'), nullable=False)
    combination = db.Column(db.String(511), nullable=False)