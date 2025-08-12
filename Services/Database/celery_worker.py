# celery_worker.py
import os
import sys

# Add the project's root directory to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from celery import Celery

# 1. Create the Celery instance first.
#    It doesn't need the app context at this stage.
celery = Celery(
    __name__,
    broker='redis://localhost:6379/0',
    backend='redis://localhost:6379/0',
    # Add the new chat tasks module to the include list
    include=['lincoln_review', 'lincoln_contract', 'lincoln_case_scenario', 'tasks.chat_tasks',
        'tasks.mail_tasks']
)

# 2. The ContextTask is defined but the app context will be added later.
class ContextTask(celery.Task):
    def __call__(self, *args, **kwargs):
        # The app context will be pushed by the factory in app.py
        from app import app
        with app.app_context():
            return self.run(*args, **kwargs)

celery.Task = ContextTask