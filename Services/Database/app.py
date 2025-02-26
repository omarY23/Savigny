from flask import Flask, request, jsonify
from flask_cors import CORS
from database import db
from models import ChatThread, ChatMessage, User
from query_handler_agent import process_user_query, validate_case
import logging

app = Flask(__name__)
CORS(app)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///instance/your_database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

db.init_app(app)

# Create tables if they don’t exist
with app.app_context():
    try:
        db.create_all()
        logger.info("Database tables created or verified.")
    except Exception as e:
        logger.error(f"Error creating database tables: {e}")

@app.route('/get_chat_threads', methods=['GET'])
def get_chat_threads():
    try:
        threads = ChatThread.query.all()
        thread_list = [{"id": thread.id, "prompt": thread.prompt, "case_details": thread.case_details, "created_at": thread.created_at} for thread in threads]
        logger.info("Fetched chat threads successfully.")
        return jsonify({'threads': thread_list})
    except Exception as e:
        logger.error(f"Error in get_chat_threads: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/start-chat', methods=['POST'])
def start_chat():
    data = request.json
    prompt = data.get('prompt')
    user_id = 1  # Replace with real user authentication

    if not prompt:
        logger.warning("Prompt is required but missing.")
        return jsonify({'error': 'Prompt is required'}), 400

    try:
        # Create new chat thread
        new_chat = ChatThread(user_id=user_id, prompt=prompt)
        db.session.add(new_chat)
        db.session.commit()

        # Add the prompt as the first message in ChatMessage
        first_message = ChatMessage(chat_thread_id=new_chat.id, user_message=prompt)
        db.session.add(first_message)
        db.session.commit()

        # Process the prompt with query_handler_agent
        agent_response = process_user_query(new_chat.id, prompt)

        # Handle the agent response (could be dict or string)
        if isinstance(agent_response, dict):
            bot_response = agent_response.get('message', agent_response.get('bot_response', 'Processing...'))
        else:
            bot_response = agent_response

        # Save the bot response
        first_message.bot_response = bot_response
        db.session.commit()

        # Check if it's a valid case study and update case_details
        validation_result = validate_case(prompt)
        if "VALID CASE" in validation_result:
            new_chat.case_details = prompt
            db.session.commit()
            logger.info(f"Set case_details for thread {new_chat.id}")

        logger.info(f"Started chat thread {new_chat.id}")
        return jsonify({
            'chat_thread_id': new_chat.id,
            'user_message': prompt,
            'bot_response': bot_response
        })
    except Exception as e:
        logger.error(f"Error in start-chat: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/get_chat_history/<chat_thread_id>', methods=['GET'])
def get_chat_history(chat_thread_id):
    try:
        chat_messages = ChatMessage.query.filter_by(chat_thread_id=chat_thread_id).order_by(ChatMessage.timestamp).all()
        history = [{'user_message': msg.user_message, 'bot_response': msg.bot_response, 'timestamp': msg.timestamp} for msg in chat_messages]
        logger.info(f"Fetched chat history for thread {chat_thread_id}")
        return jsonify({'chat_thread_id': chat_thread_id, 'messages': history})
    except Exception as e:
        logger.error(f"Error in get_chat_history: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/send_message', methods=['POST'])
def send_message():
    data = request.json
    chat_thread_id = data.get('chat_thread_id')
    user_message = data.get('user_message')

    if not chat_thread_id or not user_message:
        logger.warning("Missing chat_thread_id or user_message.")
        return jsonify({'error': 'Missing chat_thread_id or user_message'}), 400

    try:
        chat_thread = ChatThread.query.get(chat_thread_id)
        if not chat_thread:
            logger.warning(f"Invalid chat_thread_id: {chat_thread_id}")
            return jsonify({'error': 'Invalid chat_thread_id'}), 404

        # Create and save the new message
        new_message = ChatMessage(chat_thread_id=chat_thread_id, user_message=user_message)
        db.session.add(new_message)
        db.session.commit()

        # Process the message with query_handler_agent
        agent_response = process_user_query(chat_thread_id, user_message)

        # Handle the agent response
        if isinstance(agent_response, dict):
            bot_response = agent_response.get('message', agent_response.get('bot_response', 'Processing...'))
        else:
            bot_response = agent_response

        # Save the bot response
        new_message.bot_response = bot_response
        db.session.commit()

        # Check if it's a valid case study and update case_details if not set
        validation_result = validate_case(user_message)
        if "VALID CASE" in validation_result and not chat_thread.case_details:
            chat_thread.case_details = user_message
            db.session.commit()
            logger.info(f"Updated case_details for thread {chat_thread_id}")

        logger.info(f"Processed message for thread {chat_thread_id}")
        return jsonify({
            'chat_thread_id': chat_thread_id,
            'user_message': user_message,
            'bot_response': bot_response
        })
    except Exception as e:
        logger.error(f"Error in send_message: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')  # Bind to all interfaces for broader accessibility