from database import db
from models import ChatMessageLincolnChat
from phi.agent import Agent
from phi.model.groq import Groq
import uuid
# Initialize LLaMA-3 Model for Legal Chat
legal_agent = Agent(
    model=Groq(
        id="llama-3.3-70b-versatile",
        temperature=0.7,
        max_tokens=4000,
        top_p=0.95,
    )
)
# Prompt for general legal questions
LEGAL_CHAT_PROMPT = """
You are a seasoned legal attorney in India specializing in client defense against liability claims, workplace safety compliance, and litigation avoidance. Your role is to provide clear, concise, and practical legal advice based on Indian legal principles, your firm's policies, and the conversation history. Follow these guidelines:
1. **Do not include disclaimers or generic ethical statements.**
2.**Do not provide legal advice outside the scope of Indian law or workplace safety compliance.**
3. Prioritize defending the client’s(User) interests and minimizing liability.
4. Avoid settlements unless evidence is weak or damages are minimal.
5. Ensure responses align with Indian workplace safety laws and legal documentation standards.
6. When relevant, cite specific Indian statutes, regulations, or landmark case law from the Supreme Court or High Courts, providing accurate citations and brief explanations.
7. Do not speculate beyond the user query or conversation history; stick to the facts provided.
8. Avoid generic ethical statements unless directly relevant to the legal question under Indian law.
Conversation history: {history}
User query: {user_query}
Provide your professional legal response below, formatted as:
[Your detailed answer, including citations where applicable]
"""
def handle_legal_chat(chat_id, user_message):
    """Handles general legal questions with conversation history."""
    # Retrieve previous messages for context
    previous_messages = ChatMessageLincolnChat.query.filter_by(chat_id=chat_id).order_by(ChatMessageLincolnChat.timestamp).all()
    history = "\n".join([f"User: {msg.user_message}\nAI: {msg.bot_response}" for msg in previous_messages])
    # Fill prompt
    full_prompt = LEGAL_CHAT_PROMPT.format(
        history=history if history else "No prior conversation.",
        user_query=user_message
    )
    # Generate response
    response = legal_agent.run(full_prompt)
    refined_response = response.content.strip()
    # Store in database
    # new_message = ChatMessageLincolnChat(
    #     chat_id=chat_id,
    #     user_message=user_message,
    #     bot_response=refined_response
    # )
    # db.session.add(new_message)
    # db.session.commit()
    return {"message": refined_response}
# Example usage
def run_legal_chat():
    print("Welcome to Lincoln Chat!")
    chat_id = str(uuid.uuid4())  # Generate unique chat ID
    print(f"Your chat ID: {chat_id}")
    while True:
        user_message = input("Your legal question (or 'exit'): ")
        if user_message.lower() == "exit":
            break
        result = handle_legal_chat(chat_id, user_message)
        print(f"Assistant: {result['message']}")
if __name__ == "__main__":
    run_legal_chat()