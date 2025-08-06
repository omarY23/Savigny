from flask import Blueprint, jsonify, request
from models import ChatMessageLincolnChat, User
from config import db, logger
from tasks.chat_tasks import process_legal_chat  # Import the new Celery task
import uuid
from flask_jwt_extended import jwt_required, get_jwt_identity

chat_bp = Blueprint('chat_bp', __name__)

# --- START OF EDITED SECTION ---
# All routes are modified to use the asynchronous Celery workflow.

@chat_bp.route('/get_chat_threads', methods=['GET'])
@jwt_required()
def get_chat_threads():
    """
    Fetches chat threads only for the currently authenticated user.
    (No changes needed for this route)
    """
    try:
        current_user_id = get_jwt_identity()
        chat_ids = db.session.query(ChatMessageLincolnChat.chat_id).filter_by(user_id=current_user_id).distinct().all()
        
        thread_list = []
        for chat_id_tuple in chat_ids:
            chat_id = chat_id_tuple[0]
            first_message = ChatMessageLincolnChat.query.filter_by(chat_id=chat_id).order_by(ChatMessageLincolnChat.timestamp).first()
            if first_message:
                thread_list.append({
                    "id": chat_id,
                    "prompt": first_message.user_message,
                    "created_at": first_message.timestamp.isoformat()
                })
        
        logger.info(f"Fetched chat threads for user_id {current_user_id}.")
        return jsonify({'threads': thread_list})
    except Exception as e:
        logger.error(f"Error in get_chat_threads for user_id {get_jwt_identity()}: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@chat_bp.route('/start_chat', methods=['POST'])
@jwt_required()
def start_chat():
    """
    Starts a new chat, saves the initial message with a 'Processing...' state,
    and triggers an asynchronous task to get the actual bot response.
    """
    data = request.json
    prompt = data.get('prompt')
    current_user_id = get_jwt_identity()

    if not prompt:
        logger.warning("Prompt is required but missing.")
        return jsonify({'error': 'Prompt is required'}), 400
    try:
        chat_id = str(uuid.uuid4())
        
        # Create a new message with a placeholder for the bot's response
        new_message = ChatMessageLincolnChat(
            chat_id=chat_id, 
            user_message=prompt, 
            bot_response='Processing...',  # Placeholder status
            user_id=current_user_id 
        )
        db.session.add(new_message)
        db.session.commit()
        
        # Dispatch the background task, passing the ID of the new message
        process_legal_chat.delay(new_message.id)
        
        logger.info(f"Started chat {chat_id} for user {current_user_id}. Dispatched task for message {new_message.id}")
        
        # Immediately return the initial state to the frontend
        return jsonify({
            'chat_id': chat_id,
            'user_message': prompt,
            'bot_response': 'Processing...'
        })
    except Exception as e:
        logger.error(f"Error in start_chat for user_id {current_user_id}: {e}", exc_info=True)
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@chat_bp.route('/get_chat_history/<chat_id>', methods=['GET'])
@jwt_required()
def get_chat_history(chat_id):
    """
    Fetches chat history. The frontend will poll this endpoint to get the
    final bot response after it has been processed by the Celery task.
    (No changes needed for this route)
    """
    try:
        current_user_id = get_jwt_identity()
        first_message = ChatMessageLincolnChat.query.filter_by(chat_id=chat_id).first()
        if not first_message or str(first_message.user_id) != str(current_user_id):
             logger.warning(f"User {current_user_id} attempted to access unauthorized chat {chat_id}")
             return jsonify({'error': 'Unauthorized'}), 403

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
        logger.error(f"Error in get_chat_history for user_id {current_user_id}: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@chat_bp.route('/send_chat_message', methods=['POST'])
@jwt_required()
def send_chat_message():
    """
    Sends a message in an existing chat, saves it with a 'Processing...' state,
    and triggers an asynchronous task.
    """
    data = request.json
    chat_id = data.get('chat_id')
    user_message = data.get('user_message')
    current_user_id = get_jwt_identity()

    if not chat_id or not user_message:
        return jsonify({'error': 'Missing chat_id or user_message'}), 400
    
    try:
        # Verify ownership before proceeding
        first_message = ChatMessageLincolnChat.query.filter_by(chat_id=chat_id, user_id=current_user_id).first()
        if not first_message:
             logger.warning(f"User {current_user_id} attempted to send message to unauthorized chat {chat_id}")
             return jsonify({'error': 'Unauthorized'}), 403

        # Create the new message with a placeholder
        new_message = ChatMessageLincolnChat(
            chat_id=chat_id, 
            user_message=user_message, 
            bot_response='Processing...', # Placeholder
            user_id=current_user_id
        )
        db.session.add(new_message)
        db.session.commit()

        # Dispatch the background task
        process_legal_chat.delay(new_message.id)

        return jsonify({
            'chat_id': chat_id,
            'user_message': user_message,
            'bot_response': 'Processing...'
        })
    except Exception as e:
        logger.error(f"Error in send_chat_message for user_id {current_user_id}: {e}", exc_info=True)
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# This route is redundant but is updated to also use the async workflow.
@chat_bp.route('/legal_chat', methods=['POST'])
@jwt_required()
def legal_chat():
    data = request.json
    chat_id = data.get('chat_id', str(uuid.uuid4()))
    user_message = data.get('user_message')
    current_user_id = get_jwt_identity()
    if not user_message:
        return jsonify({'error': 'Missing user_message'}), 400
    try:
        new_message = ChatMessageLincolnChat(
            chat_id=chat_id, 
            user_message=user_message, 
            bot_response='Processing...',
            user_id=current_user_id
        )
        db.session.add(new_message)
        db.session.commit()

        process_legal_chat.delay(new_message.id)

        return jsonify({'chat_id': chat_id, 'message': 'Processing...'})
    except Exception as e:
        logger.error(f"Error in legal_chat for user_id {current_user_id}: {e}", exc_info=True)
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# --- END OF EDITED SECTION ---