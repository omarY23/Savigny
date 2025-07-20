# /tasks/review_tasks.py

import base64
import asyncio
from celery import current_task
from Services.Database.celery_worker import celery
from datetime import datetime

from config import db
from lincoln_review import start_review
from models import ReviewThread


@celery.task(bind=True, name="lincoln.start_review_task")
def start_review_task(self, pdf_b64: str, user_id: int):
    """
    Background task that wraps the long running `start_review`.
    """
    # ✅ DEFERRED IMPORT to avoid circular import
    from app import app

    pdf_data = base64.b64decode(pdf_b64)

    with app.app_context():  # ✅ Push Flask app context
        current_task.update_state(state="PROGRESS", meta={"current": 0, "total": 100})

        review_thread = ReviewThread(
            user_id=user_id,
            created_at=datetime.utcnow(),
            pdf_data=pdf_data,
            docx_data=None
        )
        db.session.add(review_thread)
        db.session.commit()

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(
                start_review(pdf_data, user_id, db, review_thread.id)
            )
        finally:
            loop.close()

        return {
            "status": "completed",
            "review_thread_id": review_thread.id,
            "sections": result.get("sections", [])
        }
