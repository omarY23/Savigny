# models.py
from database import db  # Import db from database.py

class User(db.Model):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    case_threads = db.relationship('CaseThread', backref='user', lazy=True)
    contract_threads = db.relationship('ContractThread', backref='user', lazy=True)

class ChatMessageLincolnChat(db.Model):
    __tablename__ = 'chat_message_lincoln_chat'
    id = db.Column(db.Integer, primary_key=True)
    chat_id = db.Column(db.String(50), nullable=False)
    user_message = db.Column(db.Text, nullable=False)
    bot_response = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())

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

class ContractThread(db.Model):
    __tablename__ = 'contract_thread'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    prompt = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    contract_details = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='pending')
    messages = db.relationship('ContractMessage', backref='contract_thread', lazy=True)
    reference_contracts = db.relationship('ReferenceContract', backref='contract_thread', lazy=True)
    drafted_contracts = db.relationship('DraftedContract', backref='contract_thread', lazy=True)
    drafted_contract_sections = db.relationship('DraftedContractSection', backref='contract_thread', lazy=True)

class ContractMessage(db.Model):
    __tablename__ = 'contract_message'
    id = db.Column(db.Integer, primary_key=True)
    contract_thread_id = db.Column(db.Integer, db.ForeignKey('contract_thread.id'), nullable=False)
    user_message = db.Column(db.Text, nullable=False)
    bot_response = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())

class SampleContract(db.Model):
    __tablename__ = 'sample_contract'
    id = db.Column(db.Integer, primary_key=True)
    contract_type = db.Column(db.String(100), nullable=False)
    industry = db.Column(db.String(100))
    content = db.Column(db.Text, nullable=False)
    contract_metadata = db.Column(db.Text)

class TemplateContract(db.Model):
    __tablename__ = 'template_contract'
    id = db.Column(db.Integer, primary_key=True)
    contract_type = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())

class ReferenceContract(db.Model):
    __tablename__ = 'reference_contract'
    id = db.Column(db.Integer, primary_key=True)
    contract_thread_id = db.Column(db.Integer, db.ForeignKey('contract_thread.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    uploaded_at = db.Column(db.DateTime, default=db.func.current_timestamp())

class DraftedContract(db.Model):
    __tablename__ = 'drafted_contract'
    id = db.Column(db.Integer, primary_key=True)
    contract_thread_id = db.Column(db.Integer, db.ForeignKey('contract_thread.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())

class DraftedContractSection(db.Model):
    __tablename__ = 'drafted_contract_section'
    id = db.Column(db.Integer, primary_key=True)
    contract_thread_id = db.Column(db.Integer, db.ForeignKey('contract_thread.id'), nullable=False)
    drafted_contract_id = db.Column(db.Integer, db.ForeignKey('drafted_contract.id'), nullable=False)  
    section_title = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, nullable=False)
    order_index = db.Column(db.Integer, nullable=False)