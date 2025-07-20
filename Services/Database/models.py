from sqlalchemy import Column, String, DateTime, ARRAY, Text
from sqlalchemy.dialects.postgresql import UUID
from config import db
from datetime import datetime
import uuid

class User(db.Model):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    case_threads = db.relationship('CaseThread', backref='user', lazy=True)
    contract_threads = db.relationship('ContractThread', backref='user', lazy=True)

class ChatMessageLincolnChat(db.Model):
    __tablename__ = 'chat_message_lincoln_chat'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    chat_id = db.Column(db.String(50), nullable=False)
    user_message = db.Column(db.Text, nullable=False)
    bot_response = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, server_default=db.func.current_timestamp())

class CaseThread(db.Model):
    __tablename__ = 'case_thread'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    prompt = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())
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
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    case_thread_id = db.Column(db.Integer, db.ForeignKey('case_thread.id'), nullable=False)
    user_message = db.Column(db.Text, nullable=False)
    bot_response = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, server_default=db.func.current_timestamp())

class Keyword(db.Model):
    __tablename__ = 'keyword'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    case_thread_id = db.Column(db.Integer, db.ForeignKey('case_thread.id'), nullable=False)
    keyword = db.Column(db.String(255), nullable=False)
    __table_args__ = (
        db.UniqueConstraint('case_thread_id', 'keyword', name='unique_case_keyword'),
    )

class APIResult(db.Model):
    __tablename__ = 'api_result'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    case_thread_id = db.Column(db.Integer, db.ForeignKey('case_thread.id'), nullable=False)
    tid = db.Column(db.Integer)
    result = db.Column(db.Text, nullable=False)

class Summary(db.Model):
    __tablename__ = 'summary'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    case_thread_id = db.Column(db.Integer, db.ForeignKey('case_thread.id'), nullable=False)
    summary = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())

class CombinationKeywords(db.Model):
    __tablename__ = 'combination_keywords'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    case_thread_id = db.Column(db.Integer, db.ForeignKey('case_thread.id'), nullable=False)
    combination = db.Column(db.String(511), nullable=False)
    __table_args__ = (
        db.UniqueConstraint('case_thread_id', 'combination', name='unique_case_combination'),
    )

class ContractThread(db.Model):
    __tablename__ = 'contract_thread'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    prompt = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())
    contract_details = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='pending')
    messages = db.relationship('ContractMessage', backref='contract_thread', lazy=True)
    reference_contracts = db.relationship('ReferenceContract', backref='contract_thread', lazy=True)
    drafted_contracts = db.relationship('DraftedContract', backref='contract_thread', lazy=True)
    drafted_contract_sections = db.relationship('DraftedContractSection', backref='contract_thread', lazy=True)

class ContractMessage(db.Model):
    __tablename__ = 'contract_message'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    contract_thread_id = db.Column(db.Integer, db.ForeignKey('contract_thread.id'), nullable=False)
    user_message = db.Column(db.Text, nullable=False)
    bot_response = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, server_default=db.func.current_timestamp())

class SampleContract(db.Model):
    __tablename__ = 'sample_contract'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    contract_type = db.Column(db.String(100), nullable=False)
    industry = db.Column(db.String(100))
    content = db.Column(db.Text, nullable=False)
    contract_metadata = db.Column(db.Text)

class TemplateContract(db.Model):
    __tablename__ = 'template_contract'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    contract_type = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())

class ReferenceContract(db.Model):
    __tablename__ = 'reference_contract'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    contract_thread_id = db.Column(db.Integer, db.ForeignKey('contract_thread.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())

class DraftedContract(db.Model):
    __tablename__ = 'drafted_contract'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    contract_thread_id = db.Column(db.Integer, db.ForeignKey('contract_thread.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())

class DraftedContractSection(db.Model):
    __tablename__ = 'drafted_contract_section'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    contract_thread_id = db.Column(db.Integer, db.ForeignKey('contract_thread.id'), nullable=False)
    drafted_contract_id = db.Column(db.Integer, db.ForeignKey('drafted_contract.id'), nullable=False)
    section_title = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, nullable=False)
    order_index = db.Column(db.Integer, nullable=False)

class ReviewThread(db.Model):
    __tablename__ = 'review_thread'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.current_timestamp())
    doc_type = db.Column(db.String(100), nullable=True)
    pdf_data = db.Column(db.LargeBinary)
    docx_data = db.Column(db.LargeBinary, nullable=True)
    status = db.Column(db.String(50), default='pending')

class DocSection(db.Model):
    __tablename__ = 'doc_section'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title = db.Column(db.Text, nullable=False)
    level = db.Column(db.Integer, nullable=False)
    order_index = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.current_timestamp())
    review_thread_id = db.Column(db.Integer, db.ForeignKey('review_thread.id'), nullable=False)

class ReviewSection(db.Model):
    __tablename__ = 'review_section'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    section_title = db.Column(db.Text, nullable=False)
    content = db.Column(db.Text, nullable=False)
    page_number = db.Column(db.Integer, nullable=False)
    order_index = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.current_timestamp())
    status = db.Column(db.String(50), default='open')
    review_thread_id = db.Column(db.Integer, db.ForeignKey('review_thread.id'), nullable=False)
    paragraph_index = db.Column(db.Integer, nullable=True)

class ReviewIssue(db.Model):
    __tablename__ = 'review_issue'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    review_section_id = db.Column(db.Integer, db.ForeignKey('review_section.id'), nullable=True)
    issue_type = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    suggested_action = db.Column(db.Text)
    suggested_text = db.Column(db.Text)
    severity = db.Column(db.String(50), nullable=False)
    level = db.Column(db.String(50), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.current_timestamp())
    status = db.Column(db.String(50), default='open')
    review_thread_id = db.Column(db.Integer, db.ForeignKey('review_thread.id'), nullable=False)
    target_text = db.Column(db.Text, nullable=True)
    start_pos = db.Column(db.Integer, nullable=True)
    end_pos = db.Column(db.Integer, nullable=True)

class CompanyPolicy(db.Model):
    __tablename__ = 'company_policy'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    title = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, nullable=False)
    is_global = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())

class EmailThread(db.Model):
    __tablename__ = 'email_thread'
    id = Column(String(50), primary_key=True)
    subject = Column(String(255), nullable=False)
    sender_email = Column(String(255), nullable=False)
    receiver_email = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    keywords = Column(ARRAY(String), nullable=True)
    status = Column(String(50), nullable=True)

class EmailMessage(db.Model):
    __tablename__ = 'email_message'
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    thread_id = Column(String(50), db.ForeignKey('email_thread.id'), nullable=False)
    message_id = Column(String(50), nullable=False, unique=True)
    sender = Column(String(255), nullable=False)
    recipient = Column(String(255), nullable=False)
    cc = Column(ARRAY(String), nullable=True)  # Added to store CC recipients
    bcc = Column(ARRAY(String), nullable=True)  # Added to store BCC recipients
    subject = Column(String(255), nullable=False)
    body = Column(Text, nullable=True)
    received_at = Column(DateTime, nullable=False)
    attachments = Column(ARRAY(String), nullable=True)
    status = Column(String(50), nullable=True)