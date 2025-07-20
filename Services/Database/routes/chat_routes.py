from flask import Blueprint, jsonify, request
from models import ChatMessageLincolnChat
from config import db, logger
from legal_chat_agent import handle_legal_chat
import uuid

chat_bp = Blueprint('chat_bp', __name__)

@chat_bp.route('/get_chat_threads', methods=['GET'])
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

@chat_bp.route('/start_chat', methods=['POST'])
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

@chat_bp.route('/get_chat_history/<chat_id>', methods=['GET'])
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

@chat_bp.route('/send_chat_message', methods=['POST'])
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

@chat_bp.route('/legal_chat', methods=['POST'])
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