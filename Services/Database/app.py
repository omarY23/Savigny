from flask import Flask, request, jsonify
from flask_cors import CORS
from database import db
from models import ChatThread, ChatMessage, User

app = Flask(__name__)
CORS(app)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///your_database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# ✅ Ensure tables exist
with app.app_context():
    db.create_all()

# 📌 Get all chat threads
@app.route('/get_chat_threads', methods=['GET'])
def get_chat_threads():
    threads = ChatThread.query.all()
    thread_list = [{"id": thread.id, "prompt": thread.prompt, "created_at": thread.created_at} for thread in threads]
    return jsonify({'threads': thread_list})

# 📌 Start a new chat thread
@app.route('/start-chat', methods=['POST'])
def start_chat():
    data = request.json
    prompt = data.get('prompt')
    user_id = 1  # Replace with real user authentication

    if not prompt:
        return jsonify({'error': 'Prompt is required'}), 400

    new_chat = ChatThread(user_id=user_id, prompt=prompt)
    db.session.add(new_chat)
    db.session.commit()

    return jsonify({'chat_thread_id': new_chat.id})

# 📌 Get chat history for a thread
@app.route('/get_chat_history/<chat_thread_id>', methods=['GET'])
def get_chat_history(chat_thread_id):
    chat_messages = ChatMessage.query.filter_by(chat_thread_id=chat_thread_id).order_by(ChatMessage.timestamp).all()
    history = [{'user_message': msg.user_message, 'bot_response': msg.bot_response, 'timestamp': msg.timestamp} for msg in chat_messages]
    return jsonify({'chat_thread_id': chat_thread_id, 'messages': history})

# 📌 Send message in a thread
@app.route('/send_message', methods=['POST'])
def send_message():
    data = request.json
    chat_thread_id = data.get('chat_thread_id')
    user_message = data.get('user_message')

    if not chat_thread_id or not user_message:
        return jsonify({'error': 'Missing chat_thread_id or user_message'}), 400

    new_message = ChatMessage(chat_thread_id=chat_thread_id, user_message=user_message)
    db.session.add(new_message)
    db.session.commit()

    # Simulating AI response (replace with actual model call)
    bot_response = f"AI Response to: {user_message}"
    new_message.bot_response = bot_response
    db.session.commit()

    return jsonify({'chat_thread_id': chat_thread_id, 'user_message': user_message, 'bot_response': bot_response})

if __name__ == '__main__':
    app.run(debug=True)
