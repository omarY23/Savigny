from flask import Blueprint, request, jsonify, send_file, url_for
from config import db, logger
from models import ReviewThread, ReviewSection, ReviewIssue
# from lincoln_review import start_review, apply_modification
from datetime import datetime
import asyncio
import io
from io import BytesIO
# Import the new async task and the Celery app instance
from lincoln_review import apply_modification, async_start_review
from celery_worker import celery

review_bp = Blueprint('review_bp', __name__)

@review_bp.route('/start_review', methods=['POST'])
def start_review_endpoint():
    logger.debug("Received request at /start_review")
    if 'file' not in request.files:
        logger.error("No file part in the request")
        return jsonify({'error': 'No file part'}), 400
    
    file = request.files['file']
    if file.filename == '':
        logger.error("No selected file")
        return jsonify({'error': 'No selected file'}), 400
    
    pdf_data = file.read()
    logger.debug(f"Received file with size: {len(pdf_data)} bytes")
    user_id = 1 # Replace with your actual user management logic

    # 1. Create the database record with a 'pending' status
    review_thread = ReviewThread(
        user_id=user_id,
        created_at=datetime.utcnow(),
        pdf_data=pdf_data,
        docx_data=None,
        status='pending' # IMPORTANT: Add a 'status' column to your ReviewThread model
    )
    db.session.add(review_thread)
    db.session.commit()
    review_thread_id = review_thread.id
    logger.debug(f"Created review thread {review_thread_id} with pending status")

    # 2. Start the background task using .delay()
    #    This sends the task to the message broker (Redis) and returns immediately.
    task = async_start_review.delay(pdf_data, user_id, review_thread_id)

    logger.info(f"Dispatched Celery task {task.id} for review thread {review_thread_id}")

    # 3. Respond immediately to the client with a 202 Accepted status.
    #    Provide the task ID and a URL to check for the result.
    return jsonify({
        'status': 'processing',
        'task_id': task.id,
        'status_url': url_for('review_bp.get_review_status', task_id=task.id, _external=True)
    }), 202

@review_bp.route('/review_status/<string:task_id>', methods=['GET'])
def get_review_status(task_id):
    """
    Endpoint for the client to poll to check the status of a background task.
    """
    task = celery.AsyncResult(task_id)
    
    response = {
        'state': task.state
    }
    
    if task.state == 'PENDING':
        response['status'] = 'Task is waiting to be processed.'
    elif task.state == 'PROGRESS':
        response['status'] = 'Task is currently in progress.'
        response['info'] = task.info # You can send progress updates here
    elif task.state == 'SUCCESS':
        response['status'] = 'Task completed successfully.'
        response['result'] = task.result # The return value from your task
    elif task.state == 'FAILURE':
        response['status'] = 'Task failed.'
        response['error'] = str(task.info)  # Contains the exception
    
    return jsonify(response)

@review_bp.route('/get_pdf/<int:thread_id>')
def get_pdf(thread_id):
    # This route remains the same
    logger.debug(f"Fetching PDF for thread ID: {thread_id}")
    review_thread = db.session.query(ReviewThread).filter(ReviewThread.id == thread_id).first()
    if not review_thread or not review_thread.pdf_data:
        logger.error(f"No PDF data found for thread ID: {thread_id}")
        return jsonify({'error': 'PDF data not found for this thread'}), 404
    pdf_buffer = io.BytesIO(review_thread.pdf_data)
    return send_file(
        pdf_buffer,
        mimetype='application/pdf',
        as_attachment=False
    )

@review_bp.route('/issues/<int:thread_id>', methods=['GET'])
def get_issues(thread_id):
    logger.debug(f"Fetching issues for thread {thread_id}")
    issues = db.session.query(ReviewIssue).filter(ReviewIssue.review_thread_id == thread_id).all()
    result = [
        {
            'id': issue.id,
            'review_section_id': issue.review_section_id,
            'issue_type': issue.issue_type,
            'description': issue.description,
            'suggested_action': issue.suggested_action,
            'suggested_text': issue.suggested_text,
            'severity': issue.severity,
            'level': issue.level,
            'status': issue.status
        }
        for issue in issues
    ]
    return jsonify(result)

@review_bp.route('/get_review_threads', methods=['GET'])
def get_review_threads():
    user_id = request.args.get('user_id', type=int)
    if not user_id:
        logger.warning("User ID not provided, defaulting to user_id=1 for debugging")
        user_id = 1
    review_threads = db.session.query(ReviewThread).filter(ReviewThread.user_id == user_id).order_by(ReviewThread.created_at.asc()).all()
    result = [
        {
            'id': thread.id,
            'user_id': thread.user_id,
            'created_at': thread.created_at.isoformat(),
            'doc_type': thread.doc_type,
        }
        for thread in review_threads
    ]
    logger.info(f"Fetched review threads successfully for user {user_id}")
    return jsonify({'review_threads': result})

@review_bp.route('/get_review_issues/<int:thread_id>', methods=['GET'])
def get_review_issues(thread_id):
    logger.debug(f"Fetching review issues for thread {thread_id}")
    issues = db.session.query(ReviewIssue).filter(ReviewIssue.review_thread_id == thread_id).all()
    result = [
        {
            'id': issue.id,
            'section_id': issue.review_section_id,
            'issue_type': issue.issue_type,
            'description': issue.description,
            'suggested_action': issue.suggested_action,
            'suggested_text': issue.suggested_text,
            'severity': issue.severity,
            'status': issue.status
        }
        for issue in issues
    ]
    return jsonify(result)

@review_bp.route('/get_section_details/<int:section_id>', methods=['GET'])
def get_section_details(section_id):
    section = db.session.query(ReviewSection).filter(ReviewSection.id == section_id).first()
    if not section:
        return jsonify({'error': 'Section not found'}), 404
    return jsonify({
        'id': section.id,
        'section_title': section.section_title,
        'content': section.content,
        'page_number': section.page_number,
        'order_index': section.order_index
    })

@review_bp.route('/get_review_history/<int:thread_id>', methods=['GET'])
def get_review_history(thread_id):
    logger.debug(f"Fetching review history for thread {thread_id}")
    review_thread = db.session.query(ReviewThread).filter(ReviewThread.id == thread_id).first()
    if not review_thread:
        logger.error(f"Thread {thread_id} not found")
        return jsonify({'error': 'Thread not found'}), 404
    sections = db.session.query(ReviewSection).filter(
        ReviewSection.review_thread_id == thread_id
    ).order_by(
        ReviewSection.page_number.asc(),
        ReviewSection.order_index.asc()
    ).all()
    section_data = []
    for section in sections:
        issues = db.session.query(ReviewIssue).filter(ReviewIssue.review_section_id == section.id).all()
        if issues:
            section_data.append({
                'section_id': section.id,
                'section_title': section.section_title,
                'clause': section.content,
                'page_number': section.page_number,
                'vulnerabilities': [
                    {
                        'id': issue.id,
                        'type': issue.issue_type,
                        'description': issue.description,
                        'suggested_action': issue.suggested_action,
                        'suggested_text': issue.suggested_text,
                        'severity': issue.severity,
                        'status': issue.status
                    }
                    for issue in issues
                ]
            })
    return jsonify({
        'review_thread_id': review_thread.id,
        'doc_type': review_thread.doc_type,
        'sections': section_data
    })

@review_bp.route('/apply_modification/<int:thread_id>/<int:issue_id>', methods=['POST'])
def apply_modification_endpoint(thread_id, issue_id):
    data = request.get_json()
    action = data.get('action')
    custom_text = data.get('custom_text')
    if not action:
        return jsonify({'error': 'Missing action'}), 400
    try:
        result, status = apply_modification(thread_id, issue_id, action, custom_text, db)
        if status == 200:
            db.session.commit()
            logger.debug(f"Applied modification for issue ID {issue_id} in thread {thread_id}")
            return jsonify(result), status
        else:
            logger.error(f"Failed to apply modification: {result['error']}")
            return jsonify(result), status
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error applying modification: {str(e)}")
        return jsonify({'error': str(e)}), 500

@review_bp.route('/lincoln_review/apply_action', methods=['POST'])
def apply_action():
    data = request.get_json()
    review_issue_id = data.get('review_issue_id')
    action = data.get('action')
    custom_text = data.get('custom_text')
    if not review_issue_id or not action:
        return jsonify({'error': 'Missing review_issue_id or action'}), 400
    issue = db.session.query(ReviewIssue).filter(ReviewIssue.id == review_issue_id).first()
    if not issue:
        return jsonify({'error': 'Issue not found'}), 404
    section = db.session.query(ReviewSection).filter(ReviewSection.id == issue.review_section_id).first()
    if not section:
        return jsonify({'error': 'Section not found'}), 404
    review_thread = db.session.query(ReviewThread).filter(ReviewThread.id == issue.review_thread_id).first()
    if not review_thread:
        return jsonify({'error': 'Review thread not found'}), 404
    try:
        if action in ['modify', 'delete', 'add']:
            result, status = apply_modification(review_thread.id, issue.id, action, custom_text, db)
            if status != 200:
                return jsonify({'error': result['error']}), status
            issue.status = 'resolved'
        elif action == 'review':
            issue.status = 'resolved'
        else:
            return jsonify({'error': 'Invalid action'}), 400
        db.session.commit()
        logger.debug(f"Committed changes for action '{action}' on issue ID {review_issue_id}")
        return jsonify({'status': 'success', 'message': 'Action applied successfully'})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error applying action: {str(e)}")
        return jsonify({'status': 'error', 'error': str(e)}), 500

@review_bp.route('/lincoln_review/revert_action', methods=['POST'])
def revert_action():
    data = request.get_json()
    review_issue_id = data.get('review_issue_id')
    if not review_issue_id:
        return jsonify({'error': 'Missing review_issue_id'}), 400
    issue = db.session.query(ReviewIssue).filter(ReviewIssue.id == review_issue_id).first()
    if not issue:
        return jsonify({'error': 'Issue not found'}), 404
    if issue.status != 'resolved':
        return jsonify({'error': 'Issue is not resolved'}), 400
    issue.status = 'open'
    db.session.commit()
    return jsonify({'status': 'success', 'message': 'Action reverted successfully'})

@review_bp.route('/lincoln_review/save_edits/<int:thread_id>', methods=['POST'])
def save_edits(thread_id):
    logger.debug(f"Received request to save edits for thread ID {thread_id}")
    data = request.get_json()
    html_content = data.get('html_content')
    if not html_content:
        logger.error("No HTML content provided")
        return jsonify({'error': 'No HTML content provided'}), 400
    review_thread = db.session.query(ReviewThread).filter(ReviewThread.id == thread_id).first()
    if not review_thread:
        logger.error(f"Review thread ID {thread_id} not found")
        return jsonify({'error': 'Review thread not found'}), 404
    try:
        import pypandoc
        docx_data = pypandoc.convert_text(
            html_content,
            'docx',
            format='html',
            outputfile=None,
            extra_args=['--standalone']
        )
        if not docx_data:
            logger.error("Failed to convert HTML to DOCX")
            return jsonify({'error': 'Failed to convert HTML to DOCX'}), 500
        review_thread.docx_data = docx_data
        db.session.commit()
        logger.debug(f"Successfully saved edits for thread ID {thread_id}, DOCX data size: {len(docx_data)} bytes")
        return jsonify({'status': 'success', 'message': 'Edits saved successfully'}), 200
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error saving edits: {str(e)}")
        return jsonify({'error': f"Error saving edits: {str(e)}"}), 500

@review_bp.route('/get_latest_review_threads', methods=['GET'])
def get_latest_review_threads():
    try:
        total_threads = ReviewThread.query.count()
        logger.debug(f"Total review threads in database: {total_threads}")
        all_threads = ReviewThread.query.order_by(ReviewThread.created_at.desc()).limit(5).all()
        logger.debug(f"Fetched {len(all_threads)} latest review threads (with or without PDF)")
        for thread in all_threads:
            logger.debug(f"Thread ID: {thread.id}, Doc Type: {thread.doc_type}, Created: {thread.created_at}, Has PDF: {thread.pdf_data is not None}, PDF Length: {len(thread.pdf_data) if thread.pdf_data else 0}")
        review_threads = ReviewThread.query.filter(ReviewThread.pdf_data.isnot(None)).order_by(ReviewThread.created_at.desc()).limit(5).all()
        logger.debug(f"Fetched {len(review_threads)} review threads with non-null PDF data")
        threads_data = [
            {
                "id": thread.id,
                "doc_type": thread.doc_type or "Unknown",
                "created_at": thread.created_at.isoformat(),
                "has_pdf": bool(thread.pdf_data is not None),
                "pdf_length": len(thread.pdf_data) if thread.pdf_data else 0
            } for thread in review_threads
        ]
        if not review_threads and all_threads:
            logger.debug("No threads with PDF found, returning all threads for debugging")
            threads_data = [
                {
                    "id": thread.id,
                    "doc_type": thread.doc_type or "Unknown",
                    "created_at": thread.created_at.isoformat(),
                    "has_pdf": bool(thread.pdf_data is not None),
                    "pdf_length": len(thread.pdf_data) if thread.pdf_data else 0
                } for thread in all_threads
            ]
        logger.debug(f"Response payload: {threads_data}")
        logger.info(f"Returning {len(threads_data)} review threads")
        return jsonify({'review_threads': threads_data}), 200
    except Exception as e:
        logger.error(f"Error fetching latest review threads: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@review_bp.route('/view_review_thread_pdf/<int:thread_id>', methods=['GET'])
def view_review_thread_pdf(thread_id):
    try:
        thread = ReviewThread.query.get(thread_id)
        if not thread or not thread.pdf_data:
            logger.warning(f"Review thread {thread_id} not found or no PDF data")
            return jsonify({"error": "Review thread or PDF data not found"}), 404
        pdf_buffer = BytesIO(thread.pdf_data)
        pdf_buffer.seek(0)
        logger.info(f"Serving PDF for review thread {thread_id} for inline viewing")
        return send_file(
            pdf_buffer,
            mimetype='application/pdf',
            as_attachment=False,
            download_name=f'review_thread_{thread_id}.pdf'
        )
    except Exception as e:
        logger.error(f"Error serving PDF for review thread {thread_id}: {e}")
        return jsonify({'error': str(e)}), 500