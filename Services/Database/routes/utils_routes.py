from flask import Blueprint, request, jsonify
from config import logger
import pdfplumber

utils_bp = Blueprint('utils_bp', __name__)

@utils_bp.route('/summarize_document', methods=['POST'])
def summarize_document():
    try:
        if 'file' not in request.files:
            logger.error("No file part in the request")
            return jsonify({'error': 'No file part in the request'}), 400
        file = request.files['file']
        if file.filename == '':
            logger.error("No selected file")
            return jsonify({'error': 'No selected file'}), 400
        if not file.filename.lower().endswith('.pdf'):
            logger.error("Uploaded file is not a PDF")
            return jsonify({'error': 'File must be a PDF'}), 400
        with pdfplumber.open(file) as pdf:
            text = ''
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + '\n'
        if not text.strip():
            logger.error("No text extracted from the PDF")
            return jsonify({'error': 'No text could be extracted from the PDF'}), 400
        from Services.Database.celery_worker import summarize_text_task  # Lazy import
        task = summarize_text_task.delay(text)
        logger.info(f"Started summarize_text_task with task ID {task.id}")
        return jsonify({'task_id': task.id, 'status': 'pending'}), 202
    except Exception as e:
        logger.error(f"Error in summarize_document: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@utils_bp.route('/extract_timeline', methods=['POST'])
def extract_timeline_endpoint():
    logger.debug("Received POST request to /extract_timeline")
    try:
        if 'file' not in request.files:
            logger.error("No file part in the request")
            return jsonify({'error': 'No file part in the request'}), 400
        file = request.files['file']
        if file.filename == '':
            logger.error("No selected file")
            return jsonify({'error': 'No selected file'}), 400
        if not file.filename.lower().endswith('.pdf'):
            logger.error("Uploaded file is not a PDF")
            return jsonify({'error': 'File must be a PDF'}), 400
        with pdfplumber.open(file) as pdf:
            text = ''
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + '\n'
        if not text.strip():
            logger.error("No text extracted from the PDF")
            return jsonify({'error': 'No text could be extracted from the PDF'}), 400
        from Services.Database.celery_worker import extract_timeline_task  # Lazy import
        task = extract_timeline_task.delay(text)
        logger.info(f"Started extract_timeline_task with task ID {task.id}")
        return jsonify({'task_id': task.id, 'status': 'pending'}), 202
    except Exception as e:
        logger.error(f"Error in extract_timeline: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@utils_bp.route('/check_grammar', methods=['POST'])
def check_grammar_endpoint():
    logger.debug("Received POST request to /check_grammar")
    try:
        if 'file' not in request.files:
            logger.error("No file part in the request")
            return jsonify({'error': 'No file part in the request'}), 400
        file = request.files['file']
        if file.filename == '':
            logger.error("No selected file")
            return jsonify({'error': 'No selected file'}), 400
        if not file.filename.lower().endswith('.pdf'):
            logger.error("Uploaded file is not a PDF")
            return jsonify({'error': 'File must be a PDF'}), 400
        with pdfplumber.open(file) as pdf:
            pages_text = []
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    pages_text.append(page_text)
                else:
                    pages_text.append("")
        if not any(page.strip() for page in pages_text):
            logger.error("No text extracted from the PDF")
            return jsonify({'error': 'No text could be extracted from the PDF'}), 400
        from Services.Database.celery_worker import check_grammar_task  # Lazy import
        task = check_grammar_task.delay(pages_text)
        logger.info(f"Started check_grammar_task with task ID {task.id}")
        return jsonify({'task_id': task.id, 'status': 'pending'}), 202
    except Exception as e:
        logger.error(f"Error in check_grammar: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@utils_bp.route('/task_status/<task_id>', methods=['GET'])
def task_status(task_id):
    try:
        from Services.Database.celery_worker import summarize_text_task, extract_timeline_task, check_grammar_task  # Lazy import
        tasks = [summarize_text_task, extract_timeline_task, check_grammar_task]
        task = None
        for t in tasks:
            task_result = t.AsyncResult(task_id)
            if task_result.state != 'PENDING' or task_result.info is not None:
                task = task_result
                break
        if not task:
            return jsonify({'status': 'pending', 'progress': 0})
        if task.state in ['STARTED', 'PROGRESS']:
            return jsonify({'status': task.state.lower(), 'progress': task.info.get('progress', 0)})
        elif task.state == 'SUCCESS':
            return jsonify({'status': 'completed', 'progress': 100, 'result': task.result})
        else:
            return jsonify({'status': 'failed', 'error': task.info.get('error', 'Unknown error'), 'progress': 0}), 500
    except Exception as e:
        logger.error(f"Error checking task status {task_id}: {str(e)}")
        return jsonify({'error': str(e)}), 500