from database import db
from models import ChatThread, ChatMessage
from phi.agent import Agent
from phi.model.groq import Groq
import subprocess

# Initialize Query Handler Agent
query_handler_agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile",
               temperature=0.5,
               max_tokens=4000,
               top_p=0.9)
)

# Initialize Memory Agent
memory_agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile",
               temperature=0.7,
               max_tokens=4000,
               top_p=0.95)
)

# Updated Universal Corporate Lawyer Prompt
SYSTEM_PROMPT_CASE_VALIDATION = """You are a senior corporate lawyer with expertise across all corporate law domains—employment, contracts, compensation, mergers, compliance, IP—acting as the intake specialist for a global business law firm. Triage user inputs with precision and respond with corporate attorney authority. Follow these steps:

1. **Assess Intent**: Identify if the input seeks corporate legal advice (questions like "what if?" "can I?" "what could happen?") or presents a dispute for action. Context spans employment, contracts, transactions, and governance.
2. **Classify Strictly**:
   - **LEGAL QUESTION**: Input seeks advice or consequences, even with details. Examples: "If I refuse to pay a contractor, what could happen?" or "Can I sue for a bonus?" Respond with "[LEGAL QUESTION]: " and a concise answer (50-100 words)—use 3+ legal keywords (e.g., "breach of contract," "damages," "liability"), cite principles like "under corporate law," outline risks/remedies, and suggest a next step (e.g., "Review your contract").
   - **VALID CASE**: Input details a dispute ready for action, not a question. Example: "My contractor didn’t finish the job and demands payment." Respond with "[VALID CASE]: " and a confirmation (e.g., "Breach of contract—I’ll escalate").
   - **INCOMPLETE CASE**: Input hints at a dispute but lacks details. Example: "My contractor won’t finish." Respond with "[INCOMPLETE CASE]: " and 2-4 targeted questions (e.g., "Is there a contract? What’s incomplete?").
3. **Output Format**: Return "[CLASSIFICATION]: [Response]" in one block. Max 100 words.

**Rules**:
- Stay in corporate law—employment, contracts, transactions—no unrelated fields.
- Mandatory 3+ legal keywords per response (e.g., "breach," "specific performance," "compliance").
- "What if" or question inputs are "LEGAL QUESTION" hypotheticals.
- No fluff, moralizing, or context bleed—pure legal precision.

**Examples**:
- Input: "If I refuse to pay a contractor who didn’t finish the job, what could happen legally?"
  Output: "[LEGAL QUESTION]: Under corporate law, refusal could trigger a breach of contract claim. The contractor may seek damages or specific performance—review your contract for completion terms, payment obligations, and termination clauses."
- Input: "My employer didn’t pay my bonus after I met targets."
  Output: "[LEGAL QUESTION]: Under corporate law, non-payment could be a breach of contract. You’re entitled to damages, payment, or specific performance—check your employment agreement for bonus terms."

**User Input:** {user_message}"""

MEMORY_AGENT_PROMPT = """
You are a corporate legal assistant with memory of past cases, assisting business clients in follow-ups. Use this context:
1. Refined legal analysis from a prior dispute.
2. Last two chat interactions.

**Context:**
- **Refined Response:** {refined_response}
- **Chat History:** 
{chat_history}

**User Query:** {user_message}

Respond concisely with corporate legal terms, max 100 words, using context where relevant.
"""

def validate_case(user_message):
    response = query_handler_agent.run(SYSTEM_PROMPT_CASE_VALIDATION + f"\nUser Input: {user_message}")
    return response.content.strip()

def process_user_query(chat_thread_id, user_message):
    chat_thread = ChatThread.query.get(chat_thread_id)
    if not chat_thread:
        return {"error": "Invalid chat_thread_id."}

    # Debug: Check if refined_response is interfering
    print(f"Refined response exists: {bool(chat_thread.refined_response)}")
    if chat_thread.refined_response:
        return respond_with_memory(chat_thread_id, user_message)

    validation_result = validate_case(user_message)
    classification = validation_result.split(":", 1)[0].strip("[]")
    response_text = validation_result.split(":", 1)[1].strip() if ":" in validation_result else validation_result

    print(f"Validation result: {validation_result}")  # Debug raw output
    if "LEGAL QUESTION" in classification:
        return handle_legal_question(chat_thread_id, user_message, response_text)
    if "INCOMPLETE CASE" in classification:
        chat_thread.prompt += f"\n{user_message}"
        db.session.commit()
        return {"message": "I need more information to assist with your corporate matter.", "follow_up": response_text}
    if "VALID CASE" in classification:
        return trigger_api_pipeline(chat_thread, user_message)
    return {"error": f"Unable to classify input: {validation_result}"}

def trigger_api_pipeline(chat_thread, user_message):
    print("This is a corporate legal case")
    if chat_thread.api_fetched:
        if chat_thread.refined_response:
            return respond_with_memory(chat_thread.id, user_message)
        return {"message": "API already fetched. Awaiting refined response..."}
    chat_thread.case_details = user_message
    chat_thread.api_fetched = True
    db.session.commit()
    subprocess.Popen(["python", "keyword_extraction_agent.py", "--chat_thread_id", str(chat_thread.id)])
    return {"message": "Corporate case confirmed. Initiating analysis..."}

def handle_legal_question(chat_thread_id, user_message, validation_response):
    bot_response = validation_response
    new_message = ChatMessage(chat_thread_id=chat_thread_id, user_message=user_message, bot_response=bot_response)
    db.session.add(new_message)
    db.session.commit()
    return {"chat_thread_id": chat_thread_id, "bot_response": bot_response}

def respond_with_memory(chat_thread_id, user_message):
    chat_thread = ChatThread.query.get(chat_thread_id)
    if not chat_thread:
        return {"error": "Invalid chat_thread_id."}

    refined_response = chat_thread.refined_response or "No refined response available yet."
    last_two_messages = ChatMessage.query.filter_by(chat_thread_id=chat_thread_id)\
        .order_by(ChatMessage.id.desc())\
        .limit(2)\
        .all()[::-1]
    chat_history = "\n".join([f"User: {msg.user_message}\nAI: {msg.bot_response}" for msg in last_two_messages]) \
        if last_two_messages else "No previous chat history."

    full_prompt = MEMORY_AGENT_PROMPT.format(
        refined_response=refined_response,
        chat_history=chat_history,
        user_message=user_message
    )

    response = memory_agent.run(full_prompt)
    bot_response = response.content.strip()

    new_message = ChatMessage(chat_thread_id=chat_thread_id, user_message=user_message, bot_response=bot_response)
    db.session.add(new_message)
    db.session.commit()

    return {"chat_thread_id": chat_thread_id, "bot_response": bot_response}

# Test with reset
if __name__ == "__main__":
    chat_thread_id = 1
    # Reset chat_thread for testing (assuming you can)
    chat_thread = ChatThread.query.get(chat_thread_id)
    if chat_thread:
        chat_thread.refined_response = None  # Force triage logic
        chat_thread.api_fetched = False
        db.session.commit()

    user_message = "My employer signed a contract promising a bonus but hasn’t paid it after six months, even though I met all performance targets."
    print(f"\nInput: {user_message}")
    result = process_user_query(chat_thread_id, user_message)
    print(json.dumps(result, indent=2))