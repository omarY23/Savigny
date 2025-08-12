from flask import Blueprint, jsonify, request
from models import User, CaseThread, ChatMessageLincolnCase, Summary
from config import db, logger, count_tokens, truncate_text, COMPANY_POLICIES
from lincoln_case_scenario import run_full_case_pipeline, lincoln_case_chat
import uuid
from celery.result import AsyncResult
from celery_worker import celery
from flask_jwt_extended import jwt_required, get_jwt_identity

case_bp = Blueprint('case_bp', __name__)

# --- START OF EDITED SECTION ---
# All routes are now protected and user-specific.

@case_bp.route('/get_case_threads', methods=['GET'])
@jwt_required()
def get_case_threads():
    """
    Fetches case threads only for the currently authenticated user.
    """
    try:
        current_user_id = get_jwt_identity()
        threads = CaseThread.query.filter_by(user_id=current_user_id).all()
        thread_list = [
            {
                "id": thread.id,
                "prompt": thread.prompt,
                "case_details": thread.case_details,
                "created_at": thread.created_at.isoformat(),
                "status": thread.status
            } for thread in threads
        ]
        logger.info(f"Fetched case threads for user_id {current_user_id}.")
        return jsonify({'threads': thread_list})
    except Exception as e:
        logger.error(f"Error in get_case_threads for user {current_user_id}: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@case_bp.route('/start_case', methods=['POST'])
@jwt_required()
def start_case():
    """
    Starts a new case analysis associated with the authenticated user.
    """
    data = request.json
    prompt = data.get('prompt')
    current_user_id = get_jwt_identity()
    
    if not prompt:
        logger.warning("Prompt is required but missing.")
        return jsonify({'error': 'Prompt is required'}), 400
        
    try:
        # The user must exist to start a case.
        user = db.session.get(User, current_user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        new_case = CaseThread(user_id=user.id, prompt=prompt, case_details=prompt, status='queued')
        db.session.add(new_case)
        db.session.commit()
        
        logger.info(f"Created CaseThread {new_case.id} for user {current_user_id}, queueing pipeline task.")

        task = run_full_case_pipeline.delay(case_thread_id=new_case.id)

        return jsonify({
            'message': 'Case processing has been initiated.',
            'case_thread_id': new_case.id,
            'task_id': task.id
        }), 202

    except Exception as e:
        logger.error(f"Error in start_case for user {current_user_id}: {e}", exc_info=True)
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@case_bp.route('/case/task_status/<task_id>', methods=['GET'])
@jwt_required() # Protected so only logged-in users can check status
def get_task_status(task_id):
    """
    Allows the frontend to poll for the status of the background task.
    Ownership is implicitly checked when the frontend gets the task_id.
    """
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

@case_bp.route('/send_case_message', methods=['POST'])
@jwt_required()
def send_case_message():
    """
    Sends a message to a case, verifying user ownership.
    """
    data = request.json
    case_thread_id = data.get('case_thread_id')
    user_message = data.get('user_message')
    current_user_id = get_jwt_identity()

    if not case_thread_id or not user_message:
        return jsonify({'error': 'Missing case_thread_id or user_message'}), 400
    try:
        # Verify ownership
        thread = db.session.get(CaseThread, case_thread_id)
        if not thread or str(thread.user_id) != str(current_user_id):
            logger.warning(f"User {current_user_id} attempted to access unauthorized case {case_thread_id}")
            return jsonify({'error': 'Unauthorized'}), 403

        previous_messages = ChatMessageLincolnCase.query.filter_by(
            case_thread_id=case_thread_id
        ).order_by(ChatMessageLincolnCase.timestamp.desc()).limit(5).all()
        previous_messages.reverse()
        
        previous_conversation = "\n".join(
            [f"User: {msg.user_message}\nAI: {msg.bot_response}" for msg in previous_messages]
        )
        
        result = lincoln_case_chat(
            case_thread_id=case_thread_id,
            user_message=user_message,
            previous_conversation=previous_conversation
        )
        
        bot_response = result.get('bot_response', 'Sorry, I encountered an error.')
        
        new_message = ChatMessageLincolnCase(
            case_thread_id=case_thread_id,
            user_message=user_message,
            bot_response=bot_response
        )
        db.session.add(new_message)
        db.session.commit()
        
        logger.info(f"Sent chat message for case_thread_id {case_thread_id} by user {current_user_id}")
        return jsonify({
            'case_thread_id': case_thread_id,
            'user_message': user_message,
            'bot_response': bot_response,
        })
    except Exception as e:
        logger.error(f"Error in send_case_message for user {current_user_id}: {e}", exc_info=True)
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@case_bp.route('/get_case_history/<case_thread_id>', methods=['GET'])
@jwt_required()
def get_case_history(case_thread_id):
    """
    Fetches case history, verifying user ownership.
    """
    try:
        current_user_id = get_jwt_identity()
        thread = db.session.get(CaseThread, case_thread_id)

        if not thread or str(thread.user_id) != str(current_user_id):
            logger.warning(f"User {current_user_id} attempted to access unauthorized case history {case_thread_id}")
            return jsonify({'error': 'Unauthorized'}), 403

        case_messages = ChatMessageLincolnCase.query.filter_by(case_thread_id=case_thread_id).order_by(ChatMessageLincolnCase.timestamp).all()
        history = [
            {
                'user_message': msg.user_message,
                'bot_response': msg.bot_response,
                'timestamp': msg.timestamp.isoformat()
            } for msg in case_messages
        ]
            
        summaries = Summary.query.filter_by(case_thread_id=case_thread_id).all()
        summaries_data = [
            {
                'id': summary.id,
                'content': summary.summary,
                'created_at': summary.created_at.isoformat() if summary.created_at else None
            } for summary in summaries
        ]
        logger.info(f"Fetched case history for thread {case_thread_id} by user {current_user_id}")
        return jsonify({
            'case_thread_id': case_thread_id,
            'messages': history,
            'summaries': summaries_data,
            'refined_response': thread.refined_response,
            'status': thread.status
        })
    except Exception as e:
        logger.error(f"Error in get_case_history for user {current_user_id}: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

# This older route is also protected now.
@case_bp.route('/lincoln_case_scenario', methods=['POST'])
@jwt_required()
def lincoln_case():
    data = request.json
    case_thread_id = data.get('case_thread_id')
    user_message = data.get('user_message')
    current_user_id = get_jwt_identity()

    if not case_thread_id or not user_message:
        return jsonify({'error': 'Missing case_thread_id or user_message'}), 400
    try:
        # Verify ownership
        thread = db.session.get(CaseThread, case_thread_id)
        if not thread or str(thread.user_id) != str(current_user_id):
            return jsonify({'error': 'Unauthorized'}), 403

        previous_messages = ChatMessageLincolnCase.query.filter_by(
            case_thread_id=case_thread_id
        ).order_by(ChatMessageLincolnCase.timestamp.desc()).limit(6).all()
        previous_messages = list(reversed(previous_messages))
        previous_conversation = "\n".join(
            [f"User: {msg.user_message}\nAI: {msg.bot_response or 'Processing...'}" for msg in previous_messages]
        )
        previous_conversation = truncate_text(previous_conversation, 1500)
        
        result = lincoln_case_chat(
            case_thread_id=case_thread_id,
            user_message=user_message,
            previous_conversation=previous_conversation
        )
        bot_response = result.get('bot_response', 'Processing...')
        new_message = ChatMessageLincolnCase(
            case_thread_id=case_thread_id,
            user_message=user_message,
            bot_response=bot_response
        )
        db.session.add(new_message)
        db.session.commit()
        return jsonify({
            'case_thread_id': case_thread_id,
            'message': bot_response,
            'follow_up': result.get('follow_up')
        })
    except Exception as e:
        logger.error(f"Error in lincoln_case for user {current_user_id}: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500
# --- END OF EDITED SECTION ---
