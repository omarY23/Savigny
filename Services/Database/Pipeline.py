from database import db
from models import ChatThread, Keyword, APIResult, Summary
import subprocess
import logging
import os
import time

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def run_pipeline(chat_thread_id, max_retries=3, timeout=300):
    """
    Runs the pipeline of scripts in sequence for a given chat_thread_id with retry and timeout support.
    
    Args:
        chat_thread_id (int): The ID of the chat thread to process.
        max_retries (int): Maximum number of retries for failed script executions.
        timeout (int): Maximum execution time in seconds for each script.
    
    Raises:
        Exception: If the pipeline fails after all retries.
    """
    retries = 0
    while retries < max_retries:
        try:
            # Step 1: Run keyword extraction
            logger.info(f"Starting keyword extraction for thread {chat_thread_id}")
            keyword_process = subprocess.run(
                ['python', 'keyword_extraction_agent.py', '--chat_thread_id', str(chat_thread_id)],
                check=True,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            logger.info(f"Keyword extraction completed: {keyword_process.stdout}")

            # Step 2: Run IKAPI (assuming it uses keywords from the database)
            logger.info(f"Starting IKAPI for thread {chat_thread_id}")
            ikapi_process = subprocess.run(
                ['python', 'ikapi.py', '--chat_thread_id', str(chat_thread_id)],
                check=True,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            logger.info(f"IKAPI completed: {ikapi_process.stdout}")

            # Step 3: Run OpenAI JSON summarization
            logger.info(f"Starting summarization for thread {chat_thread_id}")
            summary_process = subprocess.run(
                ['python', 'openai_json_summ.py', '--chat_thread_id', str(chat_thread_id)],
                check=True,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            logger.info(f"Summarization completed: {summary_process.stdout}")

            # Mark pipeline as completed in ChatThread
            with db.session as session:
                chat_thread = session.query(ChatThread).get(chat_thread_id)
                if chat_thread:
                    chat_thread.api_fetched = True
                    session.commit()
                    logger.info(f"Pipeline completed for thread {chat_thread_id}")
            return  # Success, exit the loop

        except subprocess.CalledProcessError as e:
            logger.error(f"Pipeline error for thread {chat_thread_id} (attempt {retries + 1}/{max_retries}): {e.stderr}")
            retries += 1
            if retries < max_retries:
                logger.info(f"Retrying pipeline for thread {chat_thread_id} in 5 seconds...")
                time.sleep(5)
            else:
                raise Exception(f"Pipeline failed after {max_retries} retries: {e.stderr}")
        except subprocess.TimeoutExpired as e:
            logger.error(f"Pipeline timeout for thread {chat_thread_id} (attempt {retries + 1}/{max_retries}): {e}")
            retries += 1
            if retries < max_retries:
                logger.info(f"Retrying pipeline for thread {chat_thread_id} in 5 seconds...")
                time.sleep(5)
            else:
                raise Exception(f"Pipeline timed out after {max_retries} retries: {e}")
        except Exception as e:
            logger.error(f"Unexpected error in pipeline for thread {chat_thread_id}: {e}")
            raise

def validate_pipeline_scripts():
    """
    Validates the existence and accessibility of pipeline scripts.
    """
    scripts = [
        'keyword_extraction_agent.py',
        'ikapi.py',
        'openai_json_summ.py'
    ]
    for script in scripts:
        if not os.path.exists(script):
            raise FileNotFoundError(f"Pipeline script not found: {script}")

if __name__ == "__main__":
    # Example usage for testing (remove or adjust for production)
    import argparse
    parser = argparse.ArgumentParser(description="Run the pipeline for a chat thread.")
    parser.add_argument("--chat_thread_id", type=int, required=True)
    args = parser.parse_args()
    validate_pipeline_scripts()
    run_pipeline(args.chat_thread_id)