from database import db

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    chat_threads = db.relationship('ChatThread', backref='user', lazy=True)

class ChatThread(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    prompt = db.Column(db.Text, nullable=False) 
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    keywords = db.relationship('Keyword', backref='chat_thread', lazy=True)
    api_results = db.relationship('APIResult', backref='chat_thread', lazy=True)
    summaries = db.relationship('Summary', backref='chat_thread', lazy=True)
    messages = db.relationship('ChatMessage', backref='chat_thread', lazy=True)

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    chat_thread_id = db.Column(db.Integer, db.ForeignKey('chat_thread.id'), nullable=False)
    user_message = db.Column(db.Text, nullable=False)
    bot_response = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())

class Keyword(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    chat_thread_id = db.Column(db.Integer, db.ForeignKey('chat_thread.id'), nullable=False)
    chat_message_id = db.Column(db.Integer, db.ForeignKey('chat_message.id'), nullable=True)
    keyword = db.Column(db.String(255), nullable=False)

class APIResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    chat_thread_id = db.Column(db.Integer, db.ForeignKey('chat_thread.id'), nullable=False)
    result = db.Column(db.Text, nullable=False)

class Summary(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    chat_thread_id = db.Column(db.Integer, db.ForeignKey('chat_thread.id'), nullable=False)
    summary = db.Column(db.Text, nullable=False)

class CaseStudy(db.Model):
    id = db.Column(db.Integer, primary_key=True)  # case_study_id
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    chat_thread_id = db.Column(db.Integer, db.ForeignKey('chat_thread.id'), nullable=False)
    chat_message_id = db.Column(db.Integer, db.ForeignKey('chat_message.id'), nullable=True)  # Nullable for initial prompt
    case_study = db.Column(db.Text, nullable=False)  # The actual case study text
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())