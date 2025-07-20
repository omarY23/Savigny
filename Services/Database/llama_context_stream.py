# llama_context_stream.py
import os
from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv
import numpy as np
import re
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import asyncio
import json
import subprocess
import argparse
from datetime import datetime
import tiktoken  # For token counting
import logging  # For better logging

# Import Flask app and db from app.py
# from app import app, db
from models import CaseThread, ChatMessageLincolnCase, Summary

# Configure logging
logging.basicConfig(level=logging.DEBUG)

# Load environment variables
load_dotenv()

# Initialize Primary LLaMA-3 model
primary_agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile", temperature=0.5, max_tokens=4000, top_p=0.9)
)

# Load embedding model
embedder = SentenceTransformer("all-mpnet-base-v2")

# Similarity threshold
SIMILARITY_THRESHOLD = 0.35

# Token limit for internal processing
TOKEN_LIMIT = 4000

def count_tokens(text):
    """Estimate the token count of a text string using tiktoken (approximation for LLaMA)."""
    try:
        encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")  # Approximation for LLaMA
        return len(encoding.encode(text))
    except Exception as e:
        logging.error(f"Error counting tokens: {e}")
        return 0

def truncate_text(text, max_tokens):
    """Truncate text to fit within a specified token limit."""
    encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")
    tokens = encoding.encode(text)
    if len(tokens) <= max_tokens:
        return text
    truncated_tokens = tokens[:max_tokens]
    return encoding.decode(truncated_tokens)

def clean_response(text):
    if not isinstance(text, str):
        return text
    text = text.replace("\\n", "\n")
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def extract_assistant_response(response):
    if isinstance(response, dict):
        for msg in response.get("messages", []):
            if msg.get("role") == "assistant":
                return msg.get("content", "").strip()
    elif hasattr(response, "content"):
        return response.content.strip()
    elif isinstance(response, str):
        return response.strip()
    return "⚠️ No valid assistant response found."

def fetch_case_data(case_thread_id):
    """Fetches existing summaries from the database for the given case_thread_id."""
    from app import app, db
    with app.app_context():
        with db.session.no_autoflush:  # Avoid session conflicts
            case_thread = db.session.get(CaseThread, case_thread_id)
            if not case_thread:
                return {"error": "Invalid case_thread_id"}

            # Fetch summaries
            summaries = Summary.query.filter_by(case_thread_id=case_thread_id).all()
            summaries_list = [s.summary for s in summaries if s.summary and isinstance(s.summary, str)] if summaries else []

            return {
                "summaries": summaries_list,
                "case_thread": case_thread
            }

def fetch_case_summaries(case_thread_id):
    """Fetches existing summaries from the database without rerunning the pipeline."""
    case_data = fetch_case_data(case_thread_id)
    if "error" in case_data:
        return case_data

    summaries = case_data["summaries"]
    if not summaries:
        return {"error": f"No summaries found for case_thread_id {case_thread_id}. Please ensure the pipeline has been run."}

    print(f"Fetched {len(summaries)} summaries for case_thread_id {case_thread_id} from database")
    # Truncate each summary to 50 words to reduce token count
    summaries = [' '.join(s.split()[:50]) for s in summaries]
    return summaries

def generate_initial_response(case_details):
    full_prompt = (
        f"{case_details}\n\n"
        "Provide a detailed legal analysis of this case, addressing any questions posed, "
        "and offering reasoned insights based on general legal principles. "
        "Focus primarily on the specifics of the case provided."
    )
    # Check token count of the prompt
    token_count = count_tokens(full_prompt)
    logging.debug(f"Initial response prompt token count: {token_count}")
    if token_count > TOKEN_LIMIT:
        logging.warning("Initial response prompt exceeds token limit. Truncating...")
        full_prompt = truncate_text(full_prompt, TOKEN_LIMIT)

    print("\n Generating Initial Response...")
    try:
        response = primary_agent.run(full_prompt)
        return clean_response(extract_assistant_response(response))
    except Exception as e:
        logging.error(f"Error generating initial response: {e}")
        raise

def validate_response(case_details, response_text):
    case_details_json = json.dumps(case_details)
    response_json = json.dumps(response_text)

    try:
        result = subprocess.run(
            ["python", os.path.join(os.path.dirname(__file__), "validate_response_agent.py"),
             "--case_details", case_details_json, "--response", response_json],
            capture_output=True, text=True, check=True
        )
        feedback = json.loads(result.stdout)["feedback"]
        print(f"\n Validation Feedback: {feedback}")
        return feedback
    except subprocess.CalledProcessError as e:
        print(f"Error calling validate_response_agent.py: {e.stderr}")
        return "Validation failed due to script error."

def save_response(case_thread_id, response_text, user_message):
    from app import app, db
    with app.app_context():
        # Fetch the CaseThread to get case_details
        thread = db.session.get(CaseThread, case_thread_id)
        if not thread:
            print(f"No CaseThread found for ID {case_thread_id}")
            return {"error": f"No CaseThread found for ID {case_thread_id}"}

        case_details = thread.case_details
        if not case_details:
            print(f"No case details found for CaseThread ID {case_thread_id}")
            return {"error": f"No case details for CaseThread ID {case_thread_id}"}

        # Update the refined_response in CaseThread
        thread.refined_response = truncate_text(response_text, 1500)  # Ensure token-safe
        db.session.commit()

        # Find the latest ChatMessageLincolnCase entry for this case_thread_id
        message = ChatMessageLincolnCase.query.filter_by(
            case_thread_id=case_thread_id
        ).order_by(ChatMessageLincolnCase.timestamp.desc()).first()

        if message:
            message.bot_response = response_text
            db.session.commit()
            print(f"Updated bot_response for ChatMessageLincolnCase ID {message.id} with case_thread_id {case_thread_id}")
        else:
            print(f"No matching ChatMessageLincolnCase found for case_thread_id {case_thread_id}")
            # Create a new message if no match is found
            new_message = ChatMessageLincolnCase(
                case_thread_id=case_thread_id,
                user_message=user_message,
                bot_response=response_text,
                timestamp=datetime.utcnow()
            )
            db.session.add(new_message)
            db.session.commit()
            print(f"Created and saved new ChatMessageLincolnCase with bot_response for CaseThread ID {case_thread_id}")

        return {
            "case_thread_id": case_thread_id,
            "user_message": user_message,
            "bot_response": response_text
        }

def calculate_similarity(case_details, summary):
    # Ensure summary is a string; if it's a Summary object, extract the summary attribute
    if isinstance(summary, Summary):
        summary_text = summary.summary
    else:
        summary_text = summary

    # Ensure summary_text is a string and not empty
    if not isinstance(summary_text, str) or not summary_text.strip():
        print(f"Warning: Invalid summary content for similarity calculation: {summary_text}")
        return 0.0

    # Extract the first 50 words from the summary to reduce token count
    short_summary = ' '.join(summary_text.split()[:50])
    embeddings = embedder.encode([case_details, short_summary], normalize_embeddings=True)
    return cosine_similarity([embeddings[0]], [embeddings[1]])[0][0]

def refine_response_with_context(case_thread_id, case_details, user_message, previous_conversation, company_policies, initial_response, summaries, max_iterations=2):
    print(f"\n Initial Response:\n{initial_response}")
    response = initial_response
    iteration = 0

    while iteration < max_iterations:
        print("\n Evaluating Summaries for Relevance...")
        # Ensure summaries are strings before passing to calculate_similarity
        summary_scores = []
        for summary in summaries:
            try:
                score = calculate_similarity(case_details, summary)
                # Log the similarity score for debugging
                print(f"Summary: {' '.join(summary.split()[:20])}, Similarity Score: {score:.3f}")
                summary_scores.append((summary, score))
            except Exception as e:
                print(f"Error calculating similarity for summary: {summary}. Error: {e}")
                continue

        # Sort summaries by relevance and select the top 2 above the threshold
        summary_scores.sort(key=lambda x: x[1], reverse=True)
        top_summaries = [(summary, score) for summary, score in summary_scores[:2] if score > SIMILARITY_THRESHOLD]

        if not top_summaries:
            print("\n No summaries met threshold. Proceeding with validation.")
            summaries_text = "No relevant summaries found."
        else:
            # Limit each summary to 50 words to reduce token count
            summaries_text = "\n\n".join(
                [f"Summary {i + 1} (Similarity: {score:.3f}): {' '.join(summary.split()[:50])}"
                 for i, (summary, score) in enumerate(top_summaries)]
            )
        # Truncate summaries to 1000 tokens
        summaries_text = truncate_text(summaries_text, 1000)
        logging.debug(f"Summaries token count: {count_tokens(summaries_text)}")

        # Construct the refinement prompt
        refinement_prompt = (
            f"[INSTRUCTION] Refine the following legal analysis by deeply integrating statutory provisions, "
            f"judicial trends, or general legal principles derived from the provided case summaries. "
            f"Do NOT directly cite, quote, or reproduce specific case details unless they strongly align "
            f"with the current case. Focus on adapting the reasoning with broader legal concepts that "
            f"significantly enhance the analysis, prioritizing the specifics of the provided case details. "
            f"Ensure the response is coherent, authoritative, and enriched with legal depth.\n\n"
            f"🔹 **Previous Conversation:**\n{previous_conversation}\n\n"
            f"🔹 **User Message:**\n{user_message}\n\n"
            f"🔹 **Initial Analysis:**\n{response}\n\n"
            f"🔹 **Company Policies:**\n{company_policies}\n\n"
            f"🔹 **Case Summaries for Legal Principles:**\n{summaries_text}\n\n"
            f"🔹 **Refined Analysis:**"
        )

        # Check token count of the refinement prompt
        token_count = count_tokens(refinement_prompt)
        logging.debug(f"Refinement prompt token count: {token_count}")
        if token_count > TOKEN_LIMIT:
            logging.warning("Refinement prompt exceeds token limit. Truncating...")
            # Truncate the components to fit within the limit
            max_previous_tokens = 800
            max_user_message_tokens = 500
            max_analysis_tokens = 1200
            max_summaries_tokens = 800
            previous_conversation = truncate_text(previous_conversation, max_previous_tokens)
            user_message = truncate_text(user_message, max_user_message_tokens)
            response = truncate_text(response, max_analysis_tokens)
            summaries_text = truncate_text(summaries_text, max_summaries_tokens)
            refinement_prompt = (
                f"[INSTRUCTION] Refine the following legal analysis by deeply integrating statutory provisions, "
                f"judicial trends, or general legal principles derived from the provided case summaries. "
                f"Do NOT directly cite, quote, or reproduce specific case details unless they strongly align "
                f"with the current case. Focus on adapting the reasoning with broader legal concepts that "
                f"significantly enhance the analysis, prioritizing the specifics of the provided case details. "
                f"Ensure the response is coherent, authoritative, and enriched with legal depth.\n\n"
                f"🔹 **Previous Conversation:**\n{previous_conversation}\n\n"
                f"🔹 **User Message:**\n{user_message}\n\n"
                f"🔹 **Initial Analysis:**\n{response}\n\n"
                f"🔹 **Company Policies:**\n{company_policies}\n\n"
                f"🔹 **Case Summaries for Legal Principles:**\n{summaries_text}\n\n"
                f"🔹 **Refined Analysis:**"
            )
            token_count = count_tokens(refinement_prompt)
            logging.debug(f"Truncated refinement prompt token count: {token_count}")

        print("\n Refining Response with Summaries...")
        try:
            response = clean_response(extract_assistant_response(primary_agent.run(refinement_prompt)))
        except Exception as e:
            logging.error(f"Error refining response: {e}")
            raise

        # Truncate the response to ensure it doesn't contribute to token limit issues
        response = truncate_text(response, 1500)

        feedback = validate_response(case_details, response)
        if "Response is sufficient" in feedback:
            print("\n  Response is sufficient after validation. Saving response...")
            return save_response(case_thread_id, response, user_message)
        else:
            re_refine_prompt = (
                f"[INSTRUCTION] Review the following legal analysis and validation feedback. Internally assess each insight "
                f"from the feedback, deciding whether to accept or reject it based on its relevance to the case. "
                f"Do NOT include your acceptance/rejection reasoning or the phrase 'Acceptance and rejection of insights' "
                f"in the final output—log it separately if needed. Provide an updated analysis incorporating only the "
                f"accepted insights, ensuring the response remains a clean, coherent legal analysis without meta-discussion.\n\n"
                f"🔹 **Current Analysis:**\n{response}\n\n"
                f"🔹 **Validation Feedback:**\n{feedback}\n\n"
                f"🔹 **Updated Analysis:**"
            )

            # Check token count of the re-refinement prompt
            token_count = count_tokens(re_refine_prompt)
            logging.debug(f"Re-refinement prompt token count: {token_count}")
            if token_count > TOKEN_LIMIT:
                logging.warning("Re-refinement prompt exceeds token limit. Truncating...")
                truncated_response = truncate_text(response, TOKEN_LIMIT // 2)
                truncated_feedback = truncate_text(feedback, TOKEN_LIMIT // 4)
                re_refine_prompt = (
                    f"[INSTRUCTION] Review the following legal analysis and validation feedback. Internally assess each insight "
                    f"from the feedback, deciding whether to accept or reject it based on its relevance to the case. "
                    f"Do NOT include your acceptance/rejection reasoning or the phrase 'Acceptance and rejection of insights' "
                    f"in the final output—log it separately if needed. Provide an updated analysis incorporating only the "
                    f"accepted insights, ensuring the response remains a clean, coherent legal analysis without meta-discussion.\n\n"
                    f"🔹 **Current Analysis:**\n{truncated_response}\n\n"
                    f"🔹 **Validation Feedback:**\n{truncated_feedback}\n\n"
                    f"🔹 **Updated Analysis:**"
                )
                token_count = count_tokens(re_refine_prompt)
                logging.debug(f"Truncated re-refinement prompt token count: {token_count}")

            print("\n Re-refining Response with Feedback...")
            try:
                full_response = primary_agent.run(re_refine_prompt)
                response = clean_response(extract_assistant_response(full_response))

                if "Acceptance and rejection" in full_response:
                    print("\n Debug: Reasoning detected in response (should be excluded):")
                    print(full_response)
            except Exception as e:
                logging.error(f"Error re-refining response: {e}")
                raise

            # Truncate the response again to ensure it stays within limits
            response = truncate_text(response, 1500)

            iteration += 1

    print("\n Max iterations reached. Returning best response.")
    return save_response(case_thread_id, response, user_message)

async def run_refinement(case_thread_id, user_message=None, previous_conversation="", company_policies=""):
    """
    This is the main entry point function for this module, called by the Celery task.
    """
    # <<<--- ADD LOCAL IMPORT ---<<<
    from app import app, db
    try:
        with app.app_context():
            thread = db.session.get(CaseThread, case_thread_id)
            if not thread:
                return {"error": "Invalid case_thread_id"}
            if thread.status == 'completed':
                latest_message = ChatMessageLincolnCase.query.filter_by(case_thread_id=case_thread_id).order_by(ChatMessageLincolnCase.timestamp.desc()).first()
                bot_response = latest_message.bot_response if latest_message else "Processing completed."
                return {"case_thread_id": case_thread_id, "user_message": user_message or thread.prompt, "bot_response": bot_response, "status": "already_completed"}
            
            case_details = thread.case_details
            if not case_details:
                return {"error": f"No case details for case_thread_id {case_thread_id}"}
            user_message = user_message or case_details
            thread.status = 'processing'
            db.session.commit()

        initial_response = generate_initial_response(case_details)
        summaries = fetch_case_summaries(case_thread_id)
        if "error" in summaries:
            raise Exception(summaries["error"])

        final_response = refine_response_with_context(
            case_thread_id=case_thread_id,
            case_details=case_details,
            user_message=user_message,
            previous_conversation=previous_conversation,
            company_policies=company_policies,
            initial_response=initial_response,
            summaries=summaries
        )

        with app.app_context():
            thread = db.session.get(CaseThread, case_thread_id)
            thread.status = 'completed'
            db.session.commit()
        
        return final_response
    except Exception as e:
        with app.app_context():
            thread = db.session.get(CaseThread, case_thread_id)
            if thread:
                thread.status = 'failed'
                db.session.commit()
        logging.error(f"Error processing case thread {case_thread_id}: {e}", exc_info=True)
        return {"error": f"Processing failed: {str(e)}"}

async def run_chat_refinement(main_context, user_message, previous_conversation):
    """
    Generates a conversational response based on the main case analysis and recent chat history.
    """
    from phi.agent import Agent
    from phi.model.groq import Groq
    import os
    
    chat_agent = Agent(
        model=Groq(id="llama-3.3-70b-versatile", api_key=os.getenv("GROQ_API_KEY"), temperature=0.7)
    )

    prompt = (
        f"You are a helpful legal assistant. Your primary knowledge base for this case is the following detailed analysis. "
        f"Use this analysis to answer the user's follow-up questions concisely and accurately. "
        f"Do not search for new cases or deviate from this context.\n\n"
        f"--- MAIN CASE ANALYSIS ---\n{main_context}\n\n"
        f"--- PREVIOUS CONVERSATION ---\n{previous_conversation}\n\n"
        f"--- CURRENT USER QUESTION ---\nUser: {user_message}\n\n"
        f"Assistant:"
    )

    try:
        response = chat_agent.run(prompt)
        # Assuming extract_assistant_response is defined in this file
        return extract_assistant_response(response)
    except Exception as e:
        logging.error(f"Error in run_chat_refinement: {e}", exc_info=True)
        return "I'm sorry, I encountered an error while processing your message."

def main():
    parser = argparse.ArgumentParser(description="Refine legal response for a case thread.")
    parser.add_argument("case_thread_id", type=int, help="ID of the case thread to process")
    parser.add_argument("--user_message", type=str, help="User message to process", default=None)
    parser.add_argument("--previous_conversation", type=str, help="Previous conversation history", default="")
    parser.add_argument("--company_policies", type=str, help="Company policies", default="")
    args = parser.parse_args()

    case_thread_id = args.case_thread_id
    user_message = args.user_message
    previous_conversation = args.previous_conversation
    company_policies = args.company_policies

    # Ensure the Flask app context is active for the entire script
    with app.app_context():
        result = asyncio.run(process_and_refine(case_thread_id, user_message, previous_conversation, company_policies))
        print(json.dumps(result, ensure_ascii=False))

if __name__ == "__main__":
    main()