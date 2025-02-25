from flask import Flask, request, jsonify
from flask_cors import CORS
from database import db
from models import ChatThread, ChatMessage, User, CaseStudy
import subprocess

app = Flask(__name__)
CORS(app)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///instance/your_database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# Global variable (optional, can be removed if not needed elsewhere)
latest_case_study_prompt = None

def is_legal_case_study(message):
    legal_keywords = {"court", "law", "case", "judge", "legal", "attorney", "plaintiff", "defendant"}
    message_words = set(message.lower().split())
    return bool(message_words & legal_keywords)

with app.app_context():
    db.create_all()

@app.route('/get_chat_threads', methods=['GET'])
def get_chat_threads():
    threads = ChatThread.query.all()
    thread_list = [{"id": thread.id, "prompt": thread.prompt, "case_study": thread.case_study, "created_at": thread.created_at} for thread in threads]
    return jsonify({'threads': thread_list})

@app.route('/start-chat', methods=['POST'])
def start_chat():
    global latest_case_study_prompt

    data = request.json
    prompt = data.get('prompt')
    user_id = 1  # Replace with real user authentication

    if not prompt:
        return jsonify({'error': 'Prompt is required'}), 400

    is_case_study = is_legal_case_study(prompt)
    new_chat = ChatThread(user_id=user_id, prompt=prompt, case_study=is_case_study)
    db.session.add(new_chat)
    db.session.commit()

    first_message = ChatMessage(chat_thread_id=new_chat.id, user_message=prompt, case_study=is_case_study)
    db.session.add(first_message)
    db.session.commit()

    if is_case_study:
        case_study_entry = CaseStudy(
            user_id=user_id,
            chat_thread_id=new_chat.id,
            chat_message_id=first_message.id,
            case_study=prompt
        )
        db.session.add(case_study_entry)
        db.session.commit()
        latest_case_study_prompt = prompt  # Optional
        # Trigger your_script.py
        subprocess.Popen(['python', 'your_script.py'])

    return jsonify({'chat_thread_id': new_chat.id})

@app.route('/get_chat_history/<chat_thread_id>', methods=['GET'])
def get_chat_history(chat_thread_id):
    chat_messages = ChatMessage.query.filter_by(chat_thread_id=chat_thread_id).order_by(ChatMessage.timestamp).all()
    history = [{'user_message': msg.user_message, 'bot_response': msg.bot_response, 'case_study': msg.case_study, 'timestamp': msg.timestamp} for msg in chat_messages]
    return jsonify({'chat_thread_id': chat_thread_id, 'messages': history})

@app.route('/send_message', methods=['POST'])
def send_message():
    global latest_case_study_prompt

    data = request.json
    chat_thread_id = data.get('chat_thread_id')
    user_message = data.get('user_message')

    if not chat_thread_id or not user_message:
        return jsonify({'error': 'Missing chat_thread_id or user_message'}), 400

    chat_thread = ChatThread.query.get(chat_thread_id)
    if not chat_thread:
        return jsonify({'error': 'Invalid chat_thread_id'}), 404

    is_new_message_case_study = is_legal_case_study(user_message)
    if is_new_message_case_study:
        if chat_thread.case_study:
            message_case_study = False
            checksum = "Only one case study is allowed per chat thread. This message is not marked as a case study."
        else:
            message_case_study = True
            chat_thread.case_study = True
            new_message = ChatMessage(chat_thread_id=chat_thread_id, user_message=user_message, case_study=message_case_study)
            db.session.add(new_message)
            db.session.commit()
            case_study_entry = CaseStudy(
                user_id=chat_thread.user_id,
                chat_thread_id=chat_thread_id,
                chat_message_id=new_message.id,
                case_study=user_message
            )
            db.session.add(case_study_entry)
            db.session.commit()
            latest_case_study_prompt = chat_thread.prompt  # Optional
            # Trigger your_script.py
            subprocess.Popen(['python', 'your_script.py'])
            checksum = None
    else:
        message_case_study = False
        checksum = None

    new_message = ChatMessage(chat_thread_id=chat_thread_id, user_message=user_message, case_study=message_case_study)
    db.session.add(new_message)
    db.session.commit()

    bot_response = f"AI Response to: {user_message}"
    new_message.bot_response = bot_response
    db.session.commit()

    response = {
        'chat_thread_id': chat_thread_id,
        'user_message': user_message,
        'bot_response': bot_response,
        'case_study': new_message.case_study
    }
    if checksum:
        response['checksum'] = checksum
    return jsonify(response)

if __name__ == '__main__':
    app.run(debug=True)