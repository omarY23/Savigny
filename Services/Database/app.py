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
from routes.auth_routes import auth_bp
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
import sqlite3
import json
from celery_worker import celery # Import the celery instance
from flask_jwt_extended import JWTManager, jwt_required, get_jwt_identity # Import JWT tools

app = Flask(__name__)
app.secret_key = os.urandom(24).hex()

# Setup the Flask-JWT-Extended extension
app.config["JWT_SECRET_KEY"] = "a-very-secret-and-secure-key-that-you-should-change" 
jwt = JWTManager(app)

# --- START OF EDITED SECTION ---
# Add custom error handlers for more detailed JWT error feedback
@jwt.invalid_token_loader
def invalid_token_callback(error):
    """
    Handles cases where the token is invalid (e.g., malformed).
    """
    logger.error(f"Invalid JWT provided: {error}")
    return jsonify({"msg": "The provided token is invalid.", "error": "invalid_token"}), 422

@jwt.expired_token_loader
def expired_token_callback(jwt_header, jwt_payload):
    """
    Handles cases where the token has expired.
    """
    logger.warning("Expired JWT token received.")
    return jsonify({"msg": "Your session has expired. Please log in again.", "error": "token_expired"}), 401

@jwt.unauthorized_loader
def missing_token_callback(error):
    """
    Handles cases where no token is provided in the Authorization header.
    """
    logger.warning(f"Request made to a protected endpoint without a JWT: {error}")
    return jsonify({"msg": "Authorization token is missing.", "error": "authorization_required"}), 401
# --- END OF EDITED SECTION ---


# CORS configuration updated to allow the 'Authorization' header
CORS(app, 
     resources={r"/*": {"origins": ["http://92.112.182.57","http://localhost:5173","https://threadc.in"]}}, 
     supports_credentials=True,
     allow_headers=['Content-Type', 'Authorization'])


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

# Celery configuration
celery.conf.update(
    broker_url=app.config.setdefault('CELERY_BROKER_URL', 'redis://localhost:6379/0'),
    result_backend=app.config.setdefault('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')
)
celery.conf.update(app.config)

from celery_worker import ContextTask
celery.Task = ContextTask

# Initialize extensions
db.init_app(app)
migrate = Migrate(app, db)

# Register blueprints
def register_blueprints(app_instance):
    from routes.chat_routes import chat_bp
    from routes.case_routes import case_bp
    from routes.mail_routes import mail_bp
    from routes.contract_routes import contract_bp
    from routes.review_routes import review_bp
    from routes.utils_routes import utils_bp
    from routes.auth_routes import auth_bp

    app_instance.register_blueprint(chat_bp, url_prefix='/')
    app_instance.register_blueprint(case_bp, url_prefix='/')
    app_instance.register_blueprint(mail_bp, url_prefix='/api')
    app_instance.register_blueprint(contract_bp, url_prefix='/')
    app_instance.register_blueprint(review_bp, url_prefix='/')
    app_instance.register_blueprint(utils_bp, url_prefix='/')
    app_instance.register_blueprint(auth_bp, url_prefix='/auth')

register_blueprints(app)

# --- Google OAuth 2.0 Configuration ---
SCOPES = ['https://www.googleapis.com/auth/gmail.modify']
CLIENT_SECRETS_FILE = 'credentials.json'

def init_sqlite_db():
    try:
        conn = sqlite3.connect('credentials.db')
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS credentials
                     (user_id TEXT PRIMARY KEY, credentials TEXT)''')
        conn.commit()
        logger.debug("Initialized credentials.db for Google OAuth")
    except Exception as e:
        logger.error(f"Failed to initialize credentials.db: {e}")
    finally:
        if conn:
            conn.close()

init_sqlite_db()

@app.route('/')
def index():
    return jsonify({'message': 'Welcome to the Legal AI Chatbot API'})

# This route now checks for a valid JWT token in the Authorization header.
@app.route('/check-auth', methods=['GET'])
@jwt_required() # This decorator protects the route
def check_auth_jwt():
    """
    Checks for a valid JWT. This is called by the frontend's ProtectedRoute
    to verify user authentication after login.
    """
    try:
        # get_jwt_identity() retrieves the identity (user.id) stored in the token
        current_user_id = get_jwt_identity()
        logger.info(f"JWT authentication successful for user_id: {current_user_id}")
        return jsonify({'isAuthenticated': True, 'user_id': current_user_id}), 200
    except Exception as e:
        logger.error(f"An error occurred during JWT auth check: {e}", exc_info=True)
        # The @jwt_required decorator will handle invalid/expired tokens automatically
        # by returning a 401 or 422 error, so this is a fallback.
        return jsonify({'isAuthenticated': False, 'error': 'Authentication check failed'}), 500


# The old /login route is for Google OAuth, let's keep it separate
@app.route('/google-login')
def google_login():
    try:
        logger.debug("Initiating Google OAuth login")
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
        return jsonify({'auth_url': auth_url}), 200
    except Exception as e:
        logger.error(f"Failed to generate Google auth URL: {e}", exc_info=True)
        return jsonify({'error': f'Failed to initiate login: {str(e)}'}), 500

@app.route('/oauth2callback')
def oauth2callback():
    try:
        state = session.get('state')
        if not state or state != request.args.get('state'):
            logger.error("State mismatch in OAuth callback")
            return jsonify({'error': 'State mismatch'}), 400

        flow = Flow.from_client_secrets_file(
            CLIENT_SECRETS_FILE,
            scopes=SCOPES,
            state=state,
            redirect_uri='http://localhost:5000/oauth2callback'
        )
        flow.fetch_token(code=request.args.get('code'))

        credentials = flow.credentials
        service = build('gmail', 'v1', credentials=credentials)
        profile = service.users().getProfile(userId='me').execute()
        user_id = profile['emailAddress']

        session['user_id'] = user_id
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

        return redirect('http://localhost:5173/emails')
    except Exception as e:
        logger.error(f"OAuth callback failed: {str(e)}", exc_info=True)
        return jsonify({'error': f'Authentication failed: {str(e)}'}), 500

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0')
