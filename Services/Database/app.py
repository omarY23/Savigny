import os
import sys
sys.path.append(os.path.dirname(__file__))

from flask import Flask, jsonify, redirect, session, request
from flask_cors import CORS
from flask_migrate import Migrate
from config import db, logger
from routes.chat_routes import chat_bp
from routes.case_routes import case_bp
from routes.mail_routes import mail_bp
from routes.contract_routes import contract_bp
from routes.review_routes import review_bp
from routes.utils_routes import utils_bp
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
import sqlite3
import json
from celery_worker import celery # Import the celery instance

app = Flask(__name__)
app.secret_key = os.urandom(24).hex()  # Secure key for sessions

# CORS configuration
CORS(app, resources={r"/*": {"origins": ["http://92.112.182.57","http://localhost:5173","https://threadc.in"]}}, supports_credentials=True)

# Database configuration
app.config['SQLALCHEMY_DATABASE_URI'] = (
    "postgresql://postgres:MasterVidhan@34.27.161.251:5432/postgres"
)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_size': 10,
    'max_overflow': 20,
    'pool_timeout': 30,
    'pool_recycle': 1800,
    'pool_pre_ping': True
}

# <<<--- START OF NEW CELERY CONFIG --->>>
# Configure Celery. Point it to your Redis server.
# The Broker URL is where tasks are sent.
# The Result Backend is where task results are stored.
celery.conf.update(
    broker_url=app.config.setdefault('CELERY_BROKER_URL', 'redis://localhost:6379/0'),
    result_backend=app.config.setdefault('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')
)
celery.conf.update(app.config)

from celery_worker import ContextTask
celery.Task = ContextTask
# <<<--- END OF NEW CELERY CONFIG --->>>


# Initialize extensions
db.init_app(app)
migrate = Migrate(app, db)

# Google OAuth 2.0 Configuration

def register_blueprints(app_instance):
    from routes.chat_routes import chat_bp
    from routes.case_routes import case_bp
    from routes.mail_routes import mail_bp
    from routes.contract_routes import contract_bp
    from routes.review_routes import review_bp
    from routes.utils_routes import utils_bp

    app_instance.register_blueprint(chat_bp, url_prefix='/')
    app_instance.register_blueprint(case_bp, url_prefix='/')
    app_instance.register_blueprint(mail_bp, url_prefix='/api')
    app_instance.register_blueprint(contract_bp, url_prefix='/')
    app_instance.register_blueprint(review_bp, url_prefix='/')
    app_instance.register_blueprint(utils_bp, url_prefix='/')

register_blueprints(app)


SCOPES = ['https://www.googleapis.com/auth/gmail.modify']
CLIENT_SECRETS_FILE = 'credentials.json'

# SQLite database for credentials
def init_db():
    try:
        conn = sqlite3.connect('credentials.db')
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS credentials
                     (user_id TEXT PRIMARY KEY, credentials TEXT)''')
        conn.commit()
        logger.debug("Initialized credentials.db")
    except Exception as e:
        logger.error(f"Failed to initialize credentials.db: {e}")
    finally:
        conn.close()

init_db()

@app.route('/')
def index():
    return jsonify({'message': 'Welcome to the Legal AI Chatbot API'})

@app.route('/check-auth')
def check_auth():
    try:
        user_id = session.get('user_id', 'unknown')
        credentials = None
        logger.debug(f"Checking auth for user_id: {user_id}, session: {session}")
        if 'credentials' in session:
            logger.debug(f"Credentials found in session for user_id: {user_id}")
            credentials = Credentials(**session['credentials'])
        else:
            logger.debug(f"No credentials in session for user_id: {user_id}, checking database")
            conn = sqlite3.connect('credentials.db')
            c = conn.cursor()
            c.execute('SELECT credentials FROM credentials WHERE user_id = ?', (user_id,))
            result = c.fetchone()
            conn.close()
            if result:
                logger.debug(f"Credentials found in database for user_id: {user_id}: {result[0]}")
                credentials = Credentials(**json.loads(result[0]))

        if credentials and credentials.valid:
            logger.debug(f"Valid credentials for user_id: {user_id}")
            return jsonify({'isAuthenticated': True, 'user_id': user_id}), 200
        elif credentials and credentials.expired and credentials.refresh_token:
            try:
                credentials.refresh(Request())
                session['credentials'] = {
                    'token': credentials.token,
                    'refresh_token': credentials.refresh_token,
                    'token_uri': credentials.token_uri,
                    'client_id': credentials.client_id,
                    'client_secret': credentials.client_secret,
                    'scopes': credentials.scopes
                }
                conn = sqlite3.connect('credentials.db')
                c = conn.cursor()
                c.execute('INSERT OR REPLACE INTO credentials (user_id, credentials) VALUES (?, ?)',
                          (user_id, json.dumps(session['credentials'])))
                conn.commit()
                conn.close()
                logger.debug(f"Refreshed and saved credentials for user_id: {user_id}")
                return jsonify({'isAuthenticated': True, 'user_id': user_id}), 200
            except Exception as e:
                logger.error(f"Failed to refresh credentials for user_id {user_id}: {e}")
                return jsonify({'isAuthenticated': False, 'error': f'Failed to refresh credentials: {str(e)}'}), 401
        else:
            logger.debug(f"No valid credentials for user_id: {user_id}")
            return jsonify({'isAuthenticated': False, 'error': 'No valid credentials'}), 401
    except Exception as e:
        logger.error(f"Error checking auth for user_id {user_id}: {e}", exc_info=True)
        return jsonify({'isAuthenticated': False, 'error': f'Authentication check failed: {str(e)}'}), 500

@app.route('/login')
def login():
    try:
        logger.debug("Initiating OAuth login")
        flow = Flow.from_client_secrets_file(
            CLIENT_SECRETS_FILE,
            scopes=SCOPES,
            redirect_uri='http://localhost:5000/oauth2callback'
        )
        auth_url, state = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            prompt='consent'
        )
        session['state'] = state
        logger.debug(f"Generated auth URL: {auth_url}, state: {state}")
        return jsonify({'auth_url': auth_url}), 200
    except Exception as e:
        logger.error(f"Failed to generate auth URL: {e}", exc_info=True)
        return jsonify({'error': f'Failed to initiate login: {str(e)}'}), 500

@app.route('/oauth2callback')
def oauth2callback():
    try:
        logger.debug(f"OAuth callback triggered with args: {request.args}")
        state = session.get('state')
        logger.debug(f"Session state: {state}, Request state: {request.args.get('state')}")
        if not state or state != request.args.get('state'):
            logger.error("State mismatch in OAuth callback")
            return jsonify({'error': 'State mismatch'}), 400

        flow = Flow.from_client_secrets_file(
            CLIENT_SECRETS_FILE,
            scopes=SCOPES,
            state=state,
            redirect_uri='http://localhost:5000/oauth2callback'
        )
        logger.debug(f"Fetching token with code: {request.args.get('code')}")
        flow.fetch_token(code=request.args.get('code'))

        credentials = flow.credentials
        service = build('gmail', 'v1', credentials=credentials)
        profile = service.users().getProfile(userId='me').execute()
        user_id = profile['emailAddress']
        logger.debug(f"Authenticated user email: {user_id}")

        session['user_id'] = user_id
        session['credentials'] = {
            'token': credentials.token,
            'refresh_token': credentials.refresh_token,
            'token_uri': credentials.token_uri,
            'client_id': credentials.client_id,
            'client_secret': credentials.client_secret,
            'scopes': credentials.scopes
        }
        logger.debug(f"Credentials saved to session for user_id: {user_id}: {session['credentials']}")

        conn = sqlite3.connect('credentials.db')
        c = conn.cursor()
        c.execute('INSERT OR REPLACE INTO credentials (user_id, credentials) VALUES (?, ?)',
                  (user_id, json.dumps(session['credentials'])))
        conn.commit()
        logger.debug(f"Credentials saved to database for user_id: {user_id}")
        conn.close()

        logger.debug("OAuth callback successful, redirecting to frontend emails")
        return redirect('http://localhost:5173/emails')
    except Exception as e:
        logger.error(f"OAuth callback failed: {str(e)}", exc_info=True)
        return jsonify({'error': f'Authentication failed: {str(e)}'}), 500

# @app.route('/get_review_threads')
# def get_review_threads():
#     logger.debug("Mock endpoint: /get_review_threads")
#     return jsonify([]), 200

# @app.route('/get_contract_threads')
# def get_contract_threads():
#     logger.debug("Mock endpoint: /get_contract_threads")
#     return jsonify([]), 200

# @app.route('/get_latest_review_threads', methods=['GET', 'OPTIONS'])
# def get_latest_review_threads():
#     logger.debug("Mock endpoint: /get_latest_review_threads")
#     return jsonify([]), 200

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0')