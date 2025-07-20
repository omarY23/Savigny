import os
import asyncio
import logging
from celery_worker import celery
from models import CaseThread, Keyword, CombinationKeywords
import itertools
import re

# Import the core logic functions from your scripts
from keyword_extraction_agent import extract_keywords_util
from ikapi import IKApi
from openai_json_summ import run_summarization
from llama_context_stream import run_refinement,run_chat_refinement

logger = logging.getLogger(__name__)
IK_API_TOKEN = os.getenv("IK_API_TOKEN")

@celery.task(bind=True)
def run_full_case_pipeline(self, case_thread_id):
    """
    This single Celery task orchestrates the entire case processing pipeline.
    """
    from app import app, db
    logger.info(f"PIPELINE START: Starting full case pipeline for thread_id: {case_thread_id}")

    try:
        with app.app_context():
            case_thread = db.session.get(CaseThread, case_thread_id)
            if not case_thread:
                raise Exception(f"CaseThread with ID {case_thread_id} not found.")
            case_thread.status = 'processing'
            db.session.commit()
            case_details_text = case_thread.case_details

        # === Stage 1: Keyword Extraction ===
        self.update_state(state='PROGRESS', meta={'status': 'Extracting legal keywords...'})
        logger.info(f"PIPELINE STAGE 1: Extracting keywords for thread_id: {case_thread_id}")
        
        extracted_keywords_str = asyncio.run(extract_keywords_util(case_details_text))
        keyword_list = [kw.strip() for kw in extracted_keywords_str.split(",") if kw.strip() and re.match(r'^[a-zA-Z\s]+$', kw)]
        
        with app.app_context():
            for keyword in keyword_list:
                db.session.add(Keyword(case_thread_id=case_thread_id, keyword=keyword))
            if keyword_list:
                all_combinations = list(itertools.combinations(keyword_list, 2))
                for combo in all_combinations:
                    combo_str = ", ".join(combo)
                    if len(combo_str) <= 511:
                        db.session.add(CombinationKeywords(case_thread_id=case_thread_id, combination=combo_str))
            db.session.commit()
        logger.info(f"PIPELINE STAGE 1: Saved {len(keyword_list)} keywords.")

        # === Stage 2: Indian Kanoon API Search ===
        self.update_state(state='PROGRESS', meta={'status': 'Searching for relevant case law...'})
        logger.info(f"PIPELINE STAGE 2: Running IKApi search for thread_id: {case_thread_id}")
        
        class MockIkApiArgs:
            def __init__(self):
                self.token = IK_API_TOKEN
                self.numworkers = 1 
                self.maxpages = 1
                self.addedtoday = False
                self.fromdate = None
                self.todate = None
                self.sortby = None
        
        ikapi_instance = IKApi(MockIkApiArgs())
        ikapi_result = ikapi_instance.process(case_thread_id)
        if ikapi_result and ikapi_result.get("error"):
            raise Exception(f"IKApi processing failed: {ikapi_result['error']}")
        logger.info(f"PIPELINE STAGE 2: IKApi search completed.")

        # === Stage 3: Summarization ===
        self.update_state(state='PROGRESS', meta={'status': 'Summarizing retrieved cases...'})
        logger.info(f"PIPELINE STAGE 3: Running summarization for thread_id: {case_thread_id}")
        
        run_summarization(case_thread_id)
        logger.info(f"PIPELINE STAGE 3: Summarization completed.")
        
        # === Stage 4: Refinement and Final Response ===
        self.update_state(state='PROGRESS', meta={'status': 'Generating final legal analysis...'})
        logger.info(f"PIPELINE STAGE 4: Running final refinement for thread_id: {case_thread_id}")

        # <<< --- FIX: Wrap the async function call in asyncio.run() --- >>>
        final_result = asyncio.run(run_refinement(case_thread_id))
        
        if final_result and final_result.get("error"):
            raise Exception(f"Final refinement failed: {final_result['error']}")
        
        logger.info(f"PIPELINE END: Pipeline completed successfully for thread_id: {case_thread_id}")

        return {'status': 'SUCCESS', 'case_thread_id': case_thread_id, 'final_response': final_result}

    except Exception as e:
        from app import app, db
        logger.error(f"PIPELINE FAILED for thread_id {case_thread_id}: {e}", exc_info=True)
        with app.app_context():
            thread = db.session.get(CaseThread, case_thread_id)
            if thread:
                thread.status = 'failed'
                db.session.commit()
        raise e
    
def lincoln_case_chat(case_thread_id, user_message, previous_conversation):
    """
    Handles conversational follow-ups after the main pipeline has completed.
    This is a fast, synchronous function.
    """
    from app import app, db
    logger.info(f"Handling chat for case_thread_id: {case_thread_id}")

    try:
        with app.app_context():
            case_thread = db.session.get(CaseThread, case_thread_id)
            if not case_thread or not case_thread.refined_response:
                return {"error": "Initial case analysis not found or not completed yet."}
            
            # The refined_response is the primary context for the chat
            main_context = case_thread.refined_response
        
        # Call a new, lightweight refinement function for chat
        # This function will live in llama_context_stream.py
        chat_response = asyncio.run(
            run_chat_refinement(
                main_context=main_context,
                user_message=user_message,
                previous_conversation=previous_conversation
            )
        )

        return {"bot_response": chat_response}

    except Exception as e:
        logger.error(f"Error in lincoln_case_chat: {e}", exc_info=True)
        return {"error": str(e)}