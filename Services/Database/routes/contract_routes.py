from flask import Blueprint, request, jsonify
from celery.result import AsyncResult
from config import logger
from models import ContractThread, DraftedContract, DraftedContractSection, User
from lincoln_contract import lincoln_contract_scenario, edit_section, edit_whole_contract, parse_initial_details
from celery_worker import celery
import pdfplumber
from flask_jwt_extended import jwt_required, get_jwt_identity

contract_bp = Blueprint('contract_bp', __name__)

@contract_bp.route('/lincoln_contract', methods=['POST'])
@jwt_required()
def lincoln_contract():
    """
    Starts a new contract generation task, associated with the authenticated user.
    """
    current_user_id = get_jwt_identity()
    try:
        if 'doc_type' not in request.form or 'initial_details' not in request.form:
            return jsonify({'error': 'Document type and initial details are required'}), 400
        if 'reference_contract' not in request.files:
            return jsonify({'error': 'Reference contract PDF is required'}), 400
        
        doc_type = request.form.get('doc_type')
        initial_details = request.form.get('initial_details')
        file = request.files['reference_contract']

        if file.filename == '' or not (file and file.mimetype == 'application/pdf'):
            return jsonify({'error': 'A valid PDF file is required'}), 400

        reference_contract_text = ""
        with pdfplumber.open(file) as pdf:
            reference_contract_text = "".join(page.extract_text() or "" for page in pdf.pages)
        
        logger.debug(f"Extracted PDF text, starting Celery task for doc_type: {doc_type} by user {current_user_id}")

        task = lincoln_contract_scenario.delay(
            doc_type=doc_type,
            initial_details=initial_details,
            reference_contract=reference_contract_text,
            user_id=current_user_id
        )
        
        return jsonify({'task_id': task.id}), 202

    except Exception as e:
        logger.error(f"Error in /lincoln_contract endpoint for user {current_user_id}: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@contract_bp.route('/lincoln_contract/edit_section', methods=['POST'])
@jwt_required()
def edit_contract_section():
    """
    Edits a section of a contract, verifying user ownership.
    """
    current_user_id = get_jwt_identity()
    try:
        data = request.json
        logger.debug(f"Received payload for edit_section from user {current_user_id}: {data}")

        required_fields = ['index', 'sections', 'details', 'doc_type', 'company_name', 'contract_thread_id']
        if not all(field in data for field in required_fields):
            return jsonify({'error': f'Missing required fields. Required: {required_fields}'}), 400

        thread = ContractThread.query.get(data['contract_thread_id'])
        if not thread or str(thread.user_id) != str(current_user_id):
            return jsonify({'error': 'Unauthorized'}), 403

        task = edit_section.delay(
            index=data['index'],
            sections=data['sections'],
            contract_details=data['details'],
            doc_type=data['doc_type'],
            company_name=data['company_name'],
            changes=data.get('changes', 'none'),
            contract_thread_id=data['contract_thread_id'],
            user_id=current_user_id
        )

        return jsonify({'task_id': task.id}), 202
    
    except Exception as e:
        logger.error(f"Error in /edit_section endpoint for user {current_user_id}: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@contract_bp.route('/lincoln_contract/edit_whole', methods=['POST'])
@jwt_required()
def edit_whole():
    """
    Edits the whole contract, verifying user ownership.
    """
    current_user_id = get_jwt_identity()
    try:
        data = request.get_json()
        logger.debug(f"Received payload for edit_whole from user {current_user_id}: {data}")
        
        required_fields = ['sections', 'details', 'doc_type', 'company_name', 'contract_thread_id', 'global_changes']
        if not all(field in data for field in required_fields):
            return jsonify({'error': f'Missing required fields. Required: {required_fields}'}), 400

        thread = ContractThread.query.get(data['contract_thread_id'])
        if not thread or str(thread.user_id) != str(current_user_id):
            return jsonify({'error': 'Unauthorized'}), 403

        task = edit_whole_contract.delay(
            sections=data['sections'],
            contract_details=data['details'],
            doc_type=data['doc_type'],
            company_name=data['company_name'],
            global_changes=data['global_changes'],
            contract_thread_id=data['contract_thread_id'],
            user_id=current_user_id
        )
        
        return jsonify({'task_id': task.id}), 202
    
    except Exception as e:
        logger.error(f"Error in /edit_whole endpoint for user {current_user_id}: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@contract_bp.route('/contracts/task_status/<task_id>', methods=['GET'])
@jwt_required()
def get_task_status(task_id):
    """Checks the status of a Celery task."""
    task_result = AsyncResult(task_id, app=celery)
    
    response = {
        'task_id': task_id,
        'state': task_result.state,
        'details': task_result.info,
    }

    if task_result.successful():
        response['result'] = task_result.get()
    elif task_result.failed():
        response['result'] = str(task_result.info)

    return jsonify(response)

@contract_bp.route('/get_contract_history/<int:threadId>', methods=['GET'])
@jwt_required()
def get_contract_history(threadId):
    """
    Fetches the history of a specific contract, verifying user ownership.
    """
    current_user_id = get_jwt_identity()
    logger.debug(f"Fetching contract history for threadId: {threadId} by user {current_user_id}")
    try:
        contract_thread = ContractThread.query.get(threadId)
        if not contract_thread or str(contract_thread.user_id) != str(current_user_id):
            return jsonify({"error": "Contract thread not found or unauthorized"}), 404

        drafted_contracts = DraftedContract.query.filter_by(contract_thread_id=threadId).order_by(DraftedContract.created_at.asc()).all()
        
        drafts = []
        for idx, draft in enumerate(drafted_contracts):
            sections = DraftedContractSection.query.filter_by(drafted_contract_id=draft.id).order_by(DraftedContractSection.order_index).all()
            sections_data = [{"section": sec.section_title, "content": sec.content} for sec in sections]
            drafts.append({
                "sections": sections_data,
                "created_at": draft.created_at.isoformat(),
                "isEdited": idx > 0
            })

        details = parse_initial_details(contract_thread.contract_details or "")
        company_name = details.get("parties", ["Unknown"])[0] if details.get("parties") else "Unknown"
        doc_type = details.get("doc_type", "Unknown")

        return jsonify({
            "drafts": drafts,
            "details": details,
            "doc_type": doc_type,
            "company_name": company_name,
            "contract_thread_id": threadId,
            "prompt": contract_thread.prompt or ""
        }), 200
    except Exception as e:
        logger.error(f"Error fetching contract history for thread {threadId}: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500

@contract_bp.route('/get_contract_threads', methods=['GET'])
@jwt_required()
def get_contract_threads():
    """
    Fetches all contract threads for the authenticated user.
    """
    current_user_id = get_jwt_identity()
    try:
        threads = ContractThread.query.filter_by(user_id=current_user_id).order_by(ContractThread.created_at.desc()).all()
        thread_list = [
            {
                "id": thread.id,
                "prompt": thread.prompt or "",
                "created_at": thread.created_at.isoformat(),
                "status": thread.status
            } for thread in threads
        ]
        return jsonify({'threads': thread_list}), 200
    except Exception as e:
        logger.error(f"Error in get_contract_threads for user {current_user_id}: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500
