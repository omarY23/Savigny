from models import CaseThread, ChatMessageLincolnCase, User, Summary
from phi.agent import Agent
from phi.model.groq import Groq
import subprocess
import logging
import tiktoken

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Initialize Lincoln Agent without memory parameter (relying on explicit context)
lincoln_agent = Agent(
    model=Groq(
        id="llama-3.3-70b-versatile",
        temperature=0.3,
        max_tokens=4000,
        top_p=0.9,
    )
)

# Token limit for Grok API (buffered below 6000 tokens/minute)
TOKEN_LIMIT = 5500

def count_tokens(text):
    """Estimate token count using tiktoken (approximation for LLaMA)."""
    try:
        encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")
        return len(encoding.encode(text))
    except Exception as e:
        logger.error(f"Error counting tokens: {e}")
        return 0

def truncate_text(text, max_tokens):
    """Truncate text to fit within a specified token limit."""
    encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")
    tokens = encoding.encode(text)
    if len(tokens) <= max_tokens:
        return text
    truncated_tokens = tokens[:max_tokens]
    return encoding.decode(truncated_tokens)

# Company policies
COMPANY_POLICIES_DEFAULT = """
[Your Firm Name] Policies:
1. Prioritize client defense against liability claims.
2. Avoid settlements unless evidence is weak or damages are minimal.
3. Ensure compliance with workplace safety regulations.
4. Document all incidents and responses for legal protection.
"""
COMPANY_POLICIES_DEFAULT = truncate_text(COMPANY_POLICIES_DEFAULT, 500)
logger.debug(f"Default company policies token count: {count_tokens(COMPANY_POLICIES_DEFAULT)}")

def fetch_case_summaries(case_thread_id):
    """Fetch summaries from the database."""
    from app import db
    case_thread = db.session.get(CaseThread, case_thread_id)
    if not case_thread:
        logger.error(f"No case thread found for ID {case_thread_id}")
        return "Error: Invalid case thread."
    summaries = Summary.query.filter_by(case_thread_id=case_thread_id).all()
    summaries_list = [s.summary for s in summaries if s.summary and isinstance(s.summary, str)]
    summaries_list = [' '.join(s.split()[:50]) for s in summaries_list]
    return summaries_list if summaries_list else []

def trigger_pipeline(case_thread_id):
    """Trigger the external pipeline."""
    logger.info(f"Triggering keyword_extraction_agent.py for case_thread_id {case_thread_id}")
    try:
        subprocess.run(["python", "keyword_extraction_agent.py", str(case_thread_id)], check=True)
        logger.info(f"Pipeline completed for case_thread_id {case_thread_id}")
    except subprocess.CalledProcessError as e:
        logger.error(f"Error running pipeline: {e}")
        raise Exception(f"Failed to run pipeline: {str(e)}")

def lincoln_case_scenario(case_thread_id, user_message, previous_conversation=None, company_policies=None):
    """Process case scenarios with RAG, policies, and conversation memory."""
    from app import db
    case_thread = db.session.get(CaseThread, case_thread_id)
    if not case_thread:
        logger.error(f"Invalid case_thread_id: {case_thread_id}")
        return {"error": "Invalid case_thread_id."}

    # Use provided or default company policies
    company_policies = company_policies if company_policies else COMPANY_POLICIES_DEFAULT
    company_policies = truncate_text(company_policies, 500)

    # Fetch conversation history (last 6 messages)
    if previous_conversation is None:
        previous_messages = ChatMessageLincolnCase.query.filter_by(case_thread_id=case_thread_id).order_by(ChatMessageLincolnCase.timestamp.desc()).limit(6).all()
        previous_messages = list(reversed(previous_messages))  # Chronological order
        context = "\n".join([f"User: {msg.user_message}\nAI: {msg.bot_response or 'Processing...'}" for msg in previous_messages])
    else:
        context = previous_conversation
    context = truncate_text(context, 1500)  # Increased to retain more history
    logger.debug(f"Context token count: {count_tokens(context)}")

    # Use case_details and refined_response
    case_details = case_thread.case_details or ""
    refined_response = case_thread.refined_response or ""
    case_details = truncate_text(case_details, 1500)
    refined_response = truncate_text(refined_response, 2000)
    logger.debug(f"Case details token count: {count_tokens(case_details)}")
    logger.debug(f"Refined response token count: {count_tokens(refined_response)}")

    message_count = ChatMessageLincolnCase.query.filter_by(case_thread_id=case_thread_id).count()
    if message_count == 0:
        # First message: Store initial prompt and ask for more details
        case_thread.case_details = user_message
        db.session.commit()

        follow_up_prompt = """
        You are Lincoln, a legal AI assistant. The user has provided an initial case scenario: "{user_scenario}".
        Generate a concise, specific follow-up question to gather more details for accurate legal analysis.
        Focus on key details (e.g., dates, locations, contract terms, incident circumstances).
        Example questions:
        - "What was the exact date and location of the incident?"
        - "Can you specify the terms of the agreement?"
        Only ask a question, no analysis.
        """
        full_prompt = follow_up_prompt.format(user_scenario=truncate_text(user_message, 1000))
        token_count = count_tokens(full_prompt)
        if token_count > TOKEN_LIMIT:
            full_prompt = truncate_text(full_prompt, TOKEN_LIMIT - 100)

        try:
            response = lincoln_agent.run(full_prompt)
            bot_response = response.content.strip() + "?"
        except Exception as e:
            logger.error(f"Error generating follow-up: {e}")
            bot_response = "Can you provide more details about your case?"

        bot_response = truncate_text(bot_response, 200)
        new_message = ChatMessageLincolnCase(case_thread_id=case_thread_id, user_message=user_message, bot_response=bot_response)
        db.session.add(new_message)
        db.session.commit()
        return {
            "message": bot_response,
            "follow_up": "Please provide the requested details."
        }

    # Check status and handle post-completion interaction
    if case_thread.status == "completed" and case_thread.refined_response:
        # Build a rich context for follow-up questions
        full_context = f"""
        Case Details: {case_details}
        Refined Analysis: {refined_response}
        Company Policies: {company_policies}
        Previous Conversation (Last 6 Messages): {context}
        """
        total_tokens = count_tokens(full_context)
        if total_tokens > TOKEN_LIMIT:
            # Prioritize refined_response and case_details, truncate context
            remaining_tokens = TOKEN_LIMIT - count_tokens(case_details) - count_tokens(refined_response) - count_tokens(company_policies) - count_tokens(user_message)
            context = truncate_text(context, max(remaining_tokens, 500))
            full_context = f"""
            Case Details: {case_details}
            Refined Analysis: {refined_response}
            Company Policies: {company_policies}
            Previous Conversation (Truncated): {context}
            User Question: {user_message}
            """

        prompt = f"""
        You are Lincoln, a legal AI assistant. Using the provided context, answer the user's follow-up question accurately and concisely.
        Context:
        {full_context}
        User Question: {user_message}
        Provide a direct response to the user's question, leveraging the case details, refined analysis, and conversation history.
        """
        try:
            response = lincoln_agent.run(prompt)
            bot_response = response.content.strip()
        except Exception as e:
            logger.error(f"Error generating follow-up response: {e}")
            bot_response = "I couldn’t process your request. Please try again."

        bot_response = truncate_text(bot_response, 1000)
        new_message = ChatMessageLincolnCase(case_thread_id=case_thread_id, user_message=user_message, bot_response=bot_response)
        db.session.add(new_message)
        db.session.commit()
        return {"message": bot_response}

    # Gathering details phase
    last_message = ChatMessageLincolnCase.query.filter_by(case_thread_id=case_thread_id).order_by(ChatMessageLincolnCase.timestamp.desc()).first()
    gathering_details = last_message.bot_response.endswith("?") or \
                       last_message.bot_response == "Lincoln: Have you entered all the details of the case? (yes/no)" or \
                       last_message.bot_response == "Lincoln: Please provide the additional details for the case:"

    if gathering_details:
        if last_message.bot_response == "Lincoln: Please provide the additional details for the case:":
            case_thread.case_details = (case_thread.case_details or "") + f"\nAdditional Details: {user_message}"
            db.session.commit()
            bot_response = "Lincoln: Have you entered all the details of the case? (yes/no)"
        elif user_message.lower() in ["yes", "y"]:
            bot_response = "Lincoln: Proceeding with the analysis..."
            new_message = ChatMessageLincolnCase(case_thread_id=case_thread_id, user_message=user_message, bot_response=bot_response)
            db.session.add(new_message)
            db.session.commit()
            try:
                trigger_pipeline(case_thread_id)
            except Exception as e:
                bot_response = f"Error: Failed to trigger analysis pipeline: {str(e)}"
                new_message.bot_response = bot_response
                db.session.commit()
                return {"message": bot_response}
            return {
                "message": "Lincoln: Proceeding with the analysis...",
                "follow_up": "Please wait while the analysis is being generated..."
            }
        elif user_message.lower() in ["no", "n"]:
            bot_response = "Lincoln: Please provide the additional details for the case:"
        else:
            case_thread.case_details = (case_thread.case_details or "") + f"\nAdditional Details: {user_message}"
            db.session.commit()
            bot_response = "Lincoln: Have you entered all the details of the case? (yes/no)"

        new_message = ChatMessageLincolnCase(case_thread_id=case_thread_id, user_message=user_message, bot_response=bot_response)
        db.session.add(new_message)
        db.session.commit()
        return {
            "message": bot_response,
            "follow_up": "Please respond accordingly."
        }

    # Default case
    bot_response = "The analysis is in progress or complete. Please wait or ask a follow-up question."
    return {"message": bot_response}

def run_lincoln():
    from app import app, db
    print("Welcome to Lincoln Case Scenario!")
    user_id = 1
    user = db.session.get(User, user_id)
    if not user:
        user = User(username=f"user_{user_id}")
        db.session.add(user)
        db.session.commit()
    new_case_thread = CaseThread(user_id=user.id, prompt="Starting a new case scenario.")
    db.session.add(new_case_thread)
    db.session.commit()
    case_thread_id = new_case_thread.id
    print(f"Your case thread ID: {case_thread_id}")
    previous_conversation = ""
    while True:
        user_message = input("Your personal scenario (or 'exit'): ")
        if user_message.lower() == "exit":
            break
        result = lincoln_case_scenario(
            case_thread_id=case_thread_id,
            user_message=user_message,
            previous_conversation=previous_conversation,
            company_policies=COMPANY_POLICIES_DEFAULT
        )
        print(f"Lincoln: {result['message']}")
        if "follow_up" in result:
            print(f"Follow-up needed: {result['follow_up']}")
        previous_conversation += f"\nUser: {user_message}\nAI: {result['message']}"
        previous_conversation = truncate_text(previous_conversation, 1500)

if __name__ == "__main__":
    run_lincoln()