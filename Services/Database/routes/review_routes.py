from flask import Blueprint, request, jsonify, send_file, url_for
from config import db, logger
from models import ReviewThread, ReviewSection, ReviewIssue
from datetime import datetime
import io
from io import BytesIO
from lincoln_review import apply_modification, async_start_review
from celery_worker import celery
from flask_jwt_extended import jwt_required, get_jwt_identity

review_bp = Blueprint('review_bp', __name__)

@review_bp.route('/start_review', methods=['POST'])
@jwt_required()
def start_review_endpoint():
    """
    Starts a new review task, associated with the authenticated user.
    """
    current_user_id = get_jwt_identity()
    logger.debug(f"Received request at /start_review for user {current_user_id}")
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
    
    pdf_data = file.read()
    
    review_thread = ReviewThread(
        user_id=current_user_id,
        created_at=datetime.utcnow(),
        pdf_data=pdf_data,
        status='pending'
    )
    db.session.add(review_thread)
    db.session.commit()
    
    task = async_start_review.delay(pdf_data, current_user_id, review_thread.id)
    logger.info(f"Dispatched Celery task {task.id} for review thread {review_thread.id}")

    return jsonify({
        'status': 'processing',
        'task_id': task.id,
        'status_url': url_for('review_bp.get_review_status', task_id=task.id, _external=True)
    }), 202

@review_bp.route('/review_status/<string:task_id>', methods=['GET'])
@jwt_required()
def get_review_status(task_id):
    """
    Checks the status of a Celery task. User ownership is implicit.
    """
    task = celery.AsyncResult(task_id)
    response = {'state': task.state}
    
    if task.state == 'PROGRESS':
        response['info'] = task.info
    elif task.state == 'SUCCESS':
        response['result'] = task.result
    elif task.state == 'FAILURE':
        response['error'] = str(task.info)
    
    return jsonify(response)

@review_bp.route('/get_pdf/<int:thread_id>')
@jwt_required()
def get_pdf(thread_id):
    """
    Fetches the PDF for a review, verifying user ownership.
    """
    current_user_id = get_jwt_identity()
    review_thread = db.session.query(ReviewThread).filter_by(id=thread_id, user_id=current_user_id).first()
    if not review_thread or not review_thread.pdf_data:
        return jsonify({'error': 'PDF not found or unauthorized'}), 404
    
    return send_file(io.BytesIO(review_thread.pdf_data), mimetype='application/pdf')

@review_bp.route('/get_review_threads', methods=['GET'])
@jwt_required()
def get_review_threads():
    """
    Fetches all review threads for the authenticated user.
    """
    current_user_id = get_jwt_identity()
    review_threads = db.session.query(ReviewThread).filter_by(user_id=current_user_id).order_by(ReviewThread.created_at.asc()).all()
    result = [
        {'id': thread.id, 'user_id': thread.user_id, 'created_at': thread.created_at.isoformat(), 'doc_type': thread.doc_type}
        for thread in review_threads
    ]
    return jsonify({'review_threads': result})

@review_bp.route('/get_review_history/<int:thread_id>', methods=['GET'])
@jwt_required()
def get_review_history(thread_id):
    """
    Fetches the history for a specific review, verifying user ownership.
    """
    current_user_id = get_jwt_identity()
    review_thread = db.session.query(ReviewThread).filter_by(id=thread_id, user_id=current_user_id).first()
    if not review_thread:
        return jsonify({'error': 'Thread not found or unauthorized'}), 404

    sections = db.session.query(ReviewSection).filter_by(review_thread_id=thread_id).order_by(ReviewSection.page_number.asc(), ReviewSection.order_index.asc()).all()
    section_data = []
    for section in sections:
        issues = db.session.query(ReviewIssue).filter_by(review_section_id=section.id).all()
        if issues:
            section_data.append({
                'section_id': section.id,
                'section_title': section.section_title,
                'clause': section.content,
                'page_number': section.page_number,
                'vulnerabilities': [{'id': issue.id, 'type': issue.issue_type, 'description': issue.description, 'suggested_action': issue.suggested_action, 'suggested_text': issue.suggested_text, 'severity': issue.severity, 'status': issue.status} for issue in issues]
            })
    return jsonify({'review_thread_id': review_thread.id, 'doc_type': review_thread.doc_type, 'sections': section_data})

@review_bp.route('/lincoln_review/apply_action', methods=['POST'])
@jwt_required()
def apply_action():
    """
    Applies an action to a review issue, verifying user ownership.
    """
    current_user_id = get_jwt_identity()
    data = request.get_json()
    review_issue_id = data.get('review_issue_id')
    action = data.get('action')
    
    issue = db.session.query(ReviewIssue).get(review_issue_id)
    if not issue:
        return jsonify({'error': 'Issue not found'}), 404

    review_thread = db.session.query(ReviewThread).get(issue.review_thread_id)
    if not review_thread or str(review_thread.user_id) != str(current_user_id):
        return jsonify({'error': 'Unauthorized'}), 403

    # The rest of your logic for applying the action...
    try:
        if action in ['modify', 'delete', 'add']:
            result, status = apply_modification(review_thread.id, issue.id, action, data.get('custom_text'), db)
            if status != 200:
                return jsonify({'error': result['error']}), status
            issue.status = 'resolved'
        elif action == 'review':
            issue.status = 'resolved'
        else:
            return jsonify({'error': 'Invalid action'}), 400
        db.session.commit()
        return jsonify({'status': 'success', 'message': 'Action applied successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'error', 'error': str(e)}), 500

@review_bp.route('/lincoln_review/revert_action', methods=['POST'])
@jwt_required()
def revert_action():
    """
    Reverts an action on a review issue, verifying user ownership.
    """
    current_user_id = get_jwt_identity()
    data = request.get_json()
    review_issue_id = data.get('review_issue_id')
    
    issue = db.session.query(ReviewIssue).get(review_issue_id)
    if not issue:
        return jsonify({'error': 'Issue not found'}), 404

    review_thread = db.session.query(ReviewThread).get(issue.review_thread_id)
    if not review_thread or str(review_thread.user_id) != str(current_user_id):
        return jsonify({'error': 'Unauthorized'}), 403

    issue.status = 'open'
    db.session.commit()
    return jsonify({'status': 'success', 'message': 'Action reverted successfully'})

@review_bp.route('/get_latest_review_threads', methods=['GET'])
@jwt_required()
def get_latest_review_threads():
    """
    Fetches the latest review threads for the authenticated user.
    """
    current_user_id = get_jwt_identity()
    try:
        review_threads = ReviewThread.query.filter_by(user_id=current_user_id).order_by(ReviewThread.created_at.desc()).limit(5).all()
        threads_data = [
            {"id": thread.id, "doc_type": thread.doc_type or "Unknown", "created_at": thread.created_at.isoformat()}
            for thread in review_threads
        ]
        return jsonify({'review_threads': threads_data}), 200
    except Exception as e:
        logger.error(f"Error fetching latest review threads for user {current_user_id}: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500

# Other routes like get_issues, get_section_details can be similarly protected if needed.
