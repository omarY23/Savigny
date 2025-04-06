# app.py
import os
import sys
sys.path.append(os.path.dirname(__file__))  # Ensure current directory is in path

from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_migrate import Migrate
from database import db  # Import db from database.py
import logging
import uuid
import tiktoken
from lincoln_contract import lincoln_contract_scenario, edit_section_endpoint, edit_whole_contract_endpoint
import threading

app = Flask(__name__)
CORS(app)

RDS_CA_CERT_PATH = os.path.join(os.path.dirname(__file__), 'certs/eu-north-1-bundle.pem')
app.config['SQLALCHEMY_DATABASE_URI'] = (
    f"postgresql://postgres:MasterVidhan@database-1.c5e2wq02c0o5.eu-north-1.rds.amazonaws.com:5432/postgres"
    f"?sslmode=verify-ca&sslrootcert={RDS_CA_CERT_PATH}"
)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_size': 10,
    'max_overflow': 20,
    'pool_timeout': 30,
    'pool_recycle': 1800,
    'pool_pre_ping': True
}

db.init_app(app)
migrate = Migrate(app, db)

# Import models and dependent modules after db is initialized
from models import User, CaseThread, ChatMessageLincolnChat, ChatMessageLincolnCase, \
    ContractThread, ContractMessage, SampleContract, ReferenceContract, \
    DraftedContract, DraftedContractSection, TemplateContract
from legal_chat_agent import handle_legal_chat
from lincoln_contract import lincoln_contract_scenario, edit_section_endpoint, edit_whole_contract_endpoint, parse_initial_details

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def count_tokens(text):
    try:
        encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")
        return len(encoding.encode(text))
    except Exception as e:
        logger.error(f"Error counting tokens: {e}")
        return 0

def truncate_text(text, max_tokens):
    encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")
    tokens = encoding.encode(text)
    if len(tokens) <= max_tokens:
        return text
    truncated_tokens = tokens[:max_tokens]
    return encoding.decode(truncated_tokens)

COMPANY_POLICIES = """
[Your Firm Name] Policies:
1. Prioritize client defense against liability claims.
2. Avoid settlements unless evidence is weak or damages are minimal.
3. Ensure compliance with workplace safety regulations.
4. Document all incidents and responses for legal protection.
"""
COMPANY_POLICIES = truncate_text(COMPANY_POLICIES, 500)
logger.debug(f"Company policies token count: {count_tokens(COMPANY_POLICIES)}")

# Lincoln Chat Routes
@app.route('/get_chat_threads', methods=['GET'])
def get_chat_threads():
    try:
        chat_ids = db.session.query(ChatMessageLincolnChat.chat_id).distinct().all()
        thread_list = []
        for chat_id in chat_ids:
            chat_id = chat_id[0]
            messages = ChatMessageLincolnChat.query.filter_by(chat_id=chat_id).order_by(ChatMessageLincolnChat.timestamp).all()
            if messages:
                thread_list.append({
                    "id": chat_id,
                    "prompt": messages[0].user_message,
                    "created_at": messages[0].timestamp.isoformat()
                })
        logger.info("Fetched chat threads successfully.")
        return jsonify({'threads': thread_list})
    except Exception as e:
        logger.error(f"Error in get_chat_threads: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/start_chat', methods=['POST'])
def start_chat():
    data = request.json
    prompt = data.get('prompt')
    if not prompt:
        logger.warning("Prompt is required but missing.")
        return jsonify({'error': 'Prompt is required'}), 400
    try:
        chat_id = str(uuid.uuid4())
        result = handle_legal_chat(chat_id, prompt)
        new_message = ChatMessageLincolnChat(chat_id=chat_id, user_message=prompt, bot_response=result['message'])
        db.session.add(new_message)
        db.session.commit()
        logger.info(f"Started chat with ID {chat_id}")
        return jsonify({
            'chat_id': chat_id,
            'user_message': prompt,
            'bot_response': result['message']
        })
    except Exception as e:
        logger.error(f"Error in start_chat: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/get_chat_history/<chat_id>', methods=['GET'])
def get_chat_history(chat_id):
    try:
        chat_messages = ChatMessageLincolnChat.query.filter_by(chat_id=chat_id).order_by(ChatMessageLincolnChat.timestamp).all()
        history = [
            {
                'user_message': msg.user_message,
                'bot_response': msg.bot_response,
                'timestamp': msg.timestamp.isoformat()
            } for msg in chat_messages
        ]
        logger.info(f"Fetched chat history for chat_id {chat_id}")
        return jsonify({
            'chat_id': chat_id,
            'messages': history
        })
    except Exception as e:
        logger.error(f"Error in get_chat_history: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/send_chat_message', methods=['POST'])
def send_chat_message():
    data = request.json
    chat_id = data.get('chat_id')
    user_message = data.get('user_message')
    if not chat_id or not user_message:
        return jsonify({'error': 'Missing chat_id or user_message'}), 400
    try:
        result = handle_legal_chat(chat_id, user_message)
        new_message = ChatMessageLincolnChat(chat_id=chat_id, user_message=user_message, bot_response=result['message'])
        db.session.add(new_message)
        db.session.commit()
        return jsonify({
            'chat_id': chat_id,
            'user_message': user_message,
            'bot_response': result['message']
        })
    except Exception as e:
        logger.error(f"Error in send_chat_message: {e}")
        return jsonify({'error': str(e)}), 500

# Lincoln Case Scenario Routes
@app.route('/get_case_threads', methods=['GET'])
def get_case_threads():
    try:
        threads = CaseThread.query.all()
        thread_list = [
            {
                "id": thread.id,
                "prompt": thread.prompt,
                "case_details": thread.case_details,
                "created_at": thread.created_at.isoformat(),
                "status": thread.status
            } for thread in threads
        ]
        logger.info("Fetched case threads successfully.")
        return jsonify({'threads': thread_list})
    except Exception as e:
        logger.error(f"Error in get_case_threads: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/start_case', methods=['POST'])
def start_case():
    from lincoln_case_scenario import lincoln_case_scenario
    data = request.json
    prompt = data.get('prompt')
    user_id = 1  # Replace with real authentication later

    if not prompt:
        logger.warning("Prompt is required but missing.")
        return jsonify({'error': 'Prompt is required'}), 400

    try:
        user = db.session.get(User, user_id)
        if not user:
            user = User(username=f"user_{user_id}")
            db.session.add(user)
            db.session.commit()
            logger.info(f"Created new user with ID {user_id}")

        new_case = CaseThread(user_id=user.id, prompt=prompt, case_details=prompt)
        db.session.add(new_case)
        db.session.commit()

        result = lincoln_case_scenario(
            case_thread_id=new_case.id,
            user_message=prompt,
            previous_conversation="",  # Initial message has no prior context
            company_policies=COMPANY_POLICIES
        )
        bot_response = result.get('message', 'Processing...')
        logger.info(f"Started case thread {new_case.id}")
        return jsonify({
            'case_thread_id': new_case.id,
            'user_message': prompt,
            'bot_response': bot_response,
            'follow_up': result.get('follow_up')
        })
    except Exception as e:
        logger.error(f"Error in start_case: {e}")
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/send_case_message', methods=['POST'])
def send_case_message():
    from lincoln_case_scenario import lincoln_case_scenario
    data = request.json
    case_thread_id = data.get('case_thread_id')
    user_message = data.get('user_message')
    if not case_thread_id or not user_message:
        return jsonify({'error': 'Missing case_thread_id or user_message'}), 400

    try:
        case_thread = db.session.get(CaseThread, case_thread_id)
        if not case_thread:
            return jsonify({'error': 'Invalid case_thread_id'}), 404

        # Fetch previous conversation (last 6 messages)
        previous_messages = ChatMessageLincolnCase.query.filter_by(
            case_thread_id=case_thread_id
        ).order_by(ChatMessageLincolnCase.timestamp.desc()).limit(6).all()
        previous_messages = list(reversed(previous_messages))  # Chronological order
        previous_conversation = "\n".join(
            [f"User: {msg.user_message}\nAI: {msg.bot_response or 'Processing...'}" for msg in previous_messages]
        )
        previous_conversation = truncate_text(previous_conversation, 1500)  # Increased limit
        logger.debug(f"Previous conversation token count: {count_tokens(previous_conversation)}")

        # Call lincoln_case_scenario with enriched context
        result = lincoln_case_scenario(
            case_thread_id=case_thread_id,
            user_message=user_message,
            previous_conversation=previous_conversation,
            company_policies=COMPANY_POLICIES
        )
        bot_response = result.get('message', 'Processing...')

        logger.info(f"Sent message for case_thread_id {case_thread_id}")
        return jsonify({
            'case_thread_id': case_thread_id,
            'user_message': user_message,
            'bot_response': bot_response,
            'follow_up': result.get('follow_up')
        })
    except Exception as e:
        logger.error(f"Error in send_case_message: {e}")
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/get_case_history/<case_thread_id>', methods=['GET'])
def get_case_history(case_thread_id):
    try:
        case_messages = ChatMessageLincolnCase.query.filter_by(case_thread_id=case_thread_id).order_by(ChatMessageLincolnCase.timestamp).all()
        history = [
            {
                'user_message': msg.user_message,
                'bot_response': msg.bot_response,
                'timestamp': msg.timestamp.isoformat()
            } for msg in case_messages
        ]
        thread = db.session.get(CaseThread, case_thread_id)
        if not thread:
            return jsonify({'error': 'Invalid case_thread_id'}), 404
        logger.info(f"Fetched case history for thread {case_thread_id}")
        return jsonify({
            'case_thread_id': case_thread_id,
            'messages': history,
            'refined_response': thread.refined_response,
            'status': thread.status
        })
    except Exception as e:
        logger.error(f"Error in get_case_history: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/legal_chat', methods=['POST'])
def legal_chat():
    data = request.json
    chat_id = data.get('chat_id', str(uuid.uuid4()))
    user_message = data.get('user_message')
    if not user_message:
        return jsonify({'error': 'Missing user_message'}), 400
    try:
        result = handle_legal_chat(chat_id, user_message)
        new_message = ChatMessageLincolnChat(chat_id=chat_id, user_message=user_message, bot_response=result['message'])
        db.session.add(new_message)
        db.session.commit()
        return jsonify({'chat_id': chat_id, 'message': result['message']})
    except Exception as e:
        logger.error(f"Error in legal_chat: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/lincoln_case_scenario', methods=['POST'])
def lincoln_case():
    from lincoln_case_scenario import lincoln_case_scenario
    data = request.json
    case_thread_id = data.get('case_thread_id')
    user_message = data.get('user_message')
    if not case_thread_id or not user_message:
        return jsonify({'error': 'Missing case_thread_id or user_message'}), 400
    try:
        previous_messages = ChatMessageLincolnCase.query.filter_by(
            case_thread_id=case_thread_id
        ).order_by(ChatMessageLincolnCase.timestamp.desc()).limit(6).all()
        previous_messages = list(reversed(previous_messages))
        previous_conversation = "\n".join(
            [f"User: {msg.user_message}\nAI: {msg.bot_response or 'Processing...'}" for msg in previous_messages]
        )
        previous_conversation = truncate_text(previous_conversation, 1500)
        logger.debug(f"Previous conversation token count: {count_tokens(previous_conversation)}")

        result = lincoln_case_scenario(
            case_thread_id=case_thread_id,
            user_message=user_message,
            previous_conversation=previous_conversation,
            company_policies=COMPANY_POLICIES
        )
        bot_response = result.get('message', 'Processing...')
        return jsonify({
            'case_thread_id': case_thread_id,
            'message': bot_response,
            'follow_up': result.get('follow_up')
        })
    except Exception as e:
        logger.error(f"Error in lincoln_case: {e}")
        return jsonify({'error': str(e)}), 500

async def save_contract_to_db(contract_thread_id, sections, content, user_id=1, is_edited=False):
    try:
        # Fetch or create the ContractThread
        contract_thread = ContractThread.query.filter_by(id=contract_thread_id).first()
        if not contract_thread:
            contract_thread = ContractThread(
                id=contract_thread_id,
                user_id=user_id,
                prompt="Generated contract",
                status="completed",
                created_at=db.func.current_timestamp()
            )
            db.session.add(contract_thread)
            db.session.commit()  # Commit to ensure contract_thread.id is available

        # Create and flush DraftedContract to get its ID
        drafted_contract = DraftedContract(
            contract_thread_id=contract_thread_id,
            content=content
        )
        db.session.add(drafted_contract)
        db.session.flush()  # Flush to generate drafted_contract.id

        # Save sections with the correct drafted_contract_id
        for order_index, section in enumerate(sections):
            section_title = section.get('title') or section.get('section')
            section_content = section.get('content')
            new_section = DraftedContractSection(
                contract_thread_id=contract_thread_id,
                drafted_contract_id=drafted_contract.id,  # Use the generated ID
                section_title=section_title,
                content=section_content,
                order_index=order_index
            )
            db.session.add(new_section)

        db.session.commit()
        return drafted_contract.id
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error saving contract to DB: {e}")
        raise

@app.route('/lincoln_contract', methods=['POST'])
async def lincoln_contract():
    try:
        data = request.json
        doc_type = data.get('doc_type')
        initial_details = data.get('initial_details')
        reference_contract = data.get('reference_contract')
        user_id = data.get('user_id', 1)  # Replace with actual user_id from auth
        
        if not doc_type or not initial_details or not reference_contract:
            logger.warning("Missing doc_type, initial_details, or reference_contract")
            return jsonify({'error': 'Document type, initial details, and reference contract are required'}), 400
        
        result = lincoln_contract_scenario(
            doc_type=doc_type,
            initial_details=initial_details,
            reference_contract=reference_contract
        )
        
        # Save the contract and sections to the database
        contract_thread_id = result['contract_thread_id']
        sections = result['sections']
        content = "\n".join([f"{sec['section']}\n{sec['content']}" for sec in sections])
        draft_id = await save_contract_to_db(
            contract_thread_id=contract_thread_id,
            sections=sections,
            content=content,
            user_id=user_id,
            is_edited=False
        )
        
        logger.info(f"Generated and saved initial contract for doc_type: {doc_type}, contract_thread_id: {contract_thread_id}")
        return jsonify({
            'message': result['message'],
            'sections': result['sections'],
            'details': result['details'],
            'doc_type': result['doc_type'],
            'company_name': result['company_name'],
            'contract_thread_id': contract_thread_id,
            'draft_id': draft_id
        })
    except Exception as e:
        logger.error(f"Error in lincoln_contract: {e}")
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/lincoln_contract/edit_section', methods=['POST'])
async def edit_contract_section():
    try:
        data = request.json
        logger.debug(f"Received payload: {data}")
        index = data.get('index')
        sections = data.get('sections')
        contract_details = data.get('details')
        doc_type = data.get('doc_type')
        company_name = data.get('company_name')
        changes = data.get('changes', 'none')
        contract_thread_id = data.get('contract_thread_id')
        user_id = data.get('user_id', 1)  # Replace with actual user_id from auth
        
        if index is None or not sections or not contract_details or not doc_type or not company_name or not contract_thread_id:
            logger.warning("Missing required fields for editing section")
            return jsonify({'error': 'All fields (index, sections, details, doc_type, company_name, contract_thread_id) are required'}), 400
        
        revised_sections = edit_section_endpoint(index, sections, contract_details, doc_type, company_name, changes, contract_thread_id)
        
        # Save the revised sections as a new draft
        content = "\n".join([f"{sec['section']}\n{sec['content']}" for sec in revised_sections])
        draft_id = await save_contract_to_db(
            contract_thread_id=contract_thread_id,
            sections=revised_sections,
            content=content,
            user_id=user_id,
            is_edited=True
        )
        
        logger.info(f"Edited section {index} for {doc_type}, contract_thread_id: {contract_thread_id}")
        return jsonify({
            'message': f"Section {index} edited successfully.",
            'sections': revised_sections,
            'draft_id': draft_id
        })
    except Exception as e:
        logger.error(f"Error in edit_section: {e}")
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    
@app.route('/lincoln_contract/edit_whole', methods=['POST'])
async def edit_whole():
    data = request.get_json()
    sections = data.get('sections')
    details = data.get('details')
    doc_type = data.get('doc_type')
    company_name = data.get('company_name')
    contract_thread_id = data.get('contract_thread_id')
    global_changes = data.get('global_changes')
    user_id = data.get('user_id', 1)  # Replace with actual user_id from auth

    try:
        # Generate the edited contract (synchronous)
        result = edit_whole_contract_endpoint(sections, details, doc_type, company_name, global_changes, contract_thread_id)

        # Save the revised sections to the database
        revised_sections = result['revised_sections']
        content = "\n".join([f"{sec['section']}\n{sec['content']}" for sec in revised_sections])
        draft_id = await save_contract_to_db(
            contract_thread_id=contract_thread_id,
            sections=revised_sections,
            content=content,
            user_id=user_id,
            is_edited=True
        )

        # Return the result with the draft_id
        result['draft_id'] = draft_id
        logger.info(f"Edited whole contract for contract_thread_id: {contract_thread_id}")
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error in edit_whole: {e}")
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    
@app.route('/get_contract_history/<int:threadId>', methods=['GET'])
def get_contract_history(threadId):
    logger.debug(f"Fetching contract history for threadId: {threadId}")
    try:
        contract_thread = ContractThread.query.get(threadId)
        logger.debug(f"Contract thread: {contract_thread}")
        if not contract_thread:
            logger.warning(f"Contract thread {threadId} not found")
            return jsonify({"error": "Contract thread not found"}), 404

        drafted_contracts = DraftedContract.query.filter_by(contract_thread_id=threadId).order_by(DraftedContract.created_at.asc()).all()
        logger.debug(f"Drafted contracts found: {len(drafted_contracts)}")
        if not drafted_contracts:
            logger.warning(f"No drafted contracts found for thread {threadId}")
            return jsonify({"error": "No drafted contracts found"}), 404

        drafts = []
        for idx, draft in enumerate(drafted_contracts):
            logger.debug(f"Processing draft ID {draft.id}")
            sections = DraftedContractSection.query.filter_by(drafted_contract_id=draft.id).order_by(DraftedContractSection.order_index).all()
            logger.debug(f"Sections for draft {draft.id}: {len(sections)}")
            sections_data = [{"section": sec.section_title, "content": sec.content} for sec in sections]
            drafts.append({
                "sections": sections_data,
                "created_at": draft.created_at.isoformat(),
                "isEdited": idx > 0
            })

        # Parse contract_details (a string) into a dictionary
        details = parse_initial_details(contract_thread.contract_details or "")
        logger.debug(f"Parsed details: {details}")
        company_name = details.get("parties", ["Unknown"])[0]
        
        # Extract doc_type from the parsed details, not directly from contract_details
        doc_type = details.get("doc_type", "Unknown")
        if not doc_type:  # Fallback: parse manually from the string if not in details
            if contract_thread.contract_details:
                for pair in contract_thread.contract_details.split(","):
                    if "doc_type=" in pair.lower():
                        doc_type = pair.split("=", 1)[1].strip()
                        break

        logger.info(f"Successfully fetched contract history for thread {threadId}")
        return jsonify({
            "drafts": drafts,
            "details": details,
            "doc_type": doc_type,
            "company_name": company_name,
            "contract_thread_id": threadId
        }), 200
    except Exception as e:
        logger.error(f"Error fetching contract history for thread {threadId}: {str(e)}", exc_info=True)
        return jsonify({"error": str(e)}), 500

@app.route('/get_contract_threads', methods=['GET'])
def get_contract_threads():
    try:
        threads = ContractThread.query.all()
        thread_list = [
            {
                "id": thread.id,
                "prompt": thread.prompt,
                "created_at": thread.created_at.isoformat(),
                "status": thread.status
            } for thread in threads
        ]
        logger.info("Fetched contract threads successfully.")
        return jsonify({'threads': thread_list})
    except Exception as e:
        logger.error(f"Error in get_contract_threads: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')