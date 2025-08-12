from flask import Blueprint, request, jsonify
from models import User
from config import db, logger
from flask_jwt_extended import create_access_token

auth_bp = Blueprint('auth_bp', __name__)

@auth_bp.route('/signup', methods=['POST'])
def signup():
    """
    Handles new user registration.
    """
    data = request.get_json()
    logger.info(f"Signup attempt for email: {data.get('email')}")

    if not data or not data.get('email') or not data.get('password') or not data.get('username'):
        return jsonify({"msg": "Missing username, email, or password"}), 400

    # Check if user already exists
    if User.query.filter_by(email=data['email']).first() is not None:
        logger.warning(f"Signup failed: Email {data['email']} already exists.")
        return jsonify({"msg": "An account with this email already exists"}), 409
    
    if User.query.filter_by(username=data['username']).first() is not None:
        logger.warning(f"Signup failed: Username {data['username']} is already taken.")
        return jsonify({"msg": "This username is already taken"}), 409

    # Create new user
    new_user = User(
        username=data['username'],
        email=data['email']
    )
    new_user.set_password(data['password'])
    
    try:
        db.session.add(new_user)
        db.session.commit()
        logger.info(f"User {new_user.username} created successfully.")
        return jsonify({"msg": "User created successfully. Please log in."}), 201
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error creating user: {e}", exc_info=True)
        return jsonify({"msg": "An error occurred while creating the user."}), 500


@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    logger.info(f"Login attempt for email: {data.get('email')}")

    if not data or not data.get('email') or not data.get('password'):
        return jsonify({"msg": "Missing email or password"}), 400

    user = User.query.filter_by(email=data['email']).first()

    if user and user.check_password(data['password']):
        # The user ID must be converted to a string to be used as a JWT identity.
        access_token = create_access_token(identity=str(user.id))
        
        logger.info(f"User {user.email} logged in successfully")
        return jsonify(access_token=access_token)

    logger.warning(f"Invalid credentials for email: {data.get('email')}")
    return jsonify({"msg": "Bad email or password"}), 401
