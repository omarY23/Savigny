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
import argparse
from sqlalchemy import text
import subprocess

# Import local modules
from database import db
from models import ChatThread, ChatMessage, Summary
from app import app

# Load environment variables
load_dotenv()

# Initialize Primary LLaMA-3 model
primary_agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile", temperature=0.5, max_tokens=4000, top_p=0.9)
)

# Load embedding model
embedder = SentenceTransformer("all-mpnet-base-v2")

# Similarity threshold
SIMILARITY_THRESHOLD = 0.45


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


def fetch_case_summaries(chat_thread_id):
    """Fetches all summaries for the given chat_thread_id without keyword filtering."""
    with app.app_context():
        summaries = Summary.query.filter_by(chat_thread_id=chat_thread_id).all()
        return [s.summary for s in summaries]


def generate_initial_response(case_details):
    full_prompt = (
        f"{case_details}\n\n"
        "Provide a detailed legal analysis of this case, addressing any questions posed, "
        "and offering reasoned insights based on general legal principles. "
        "Focus primarily on the specifics of the case provided."
    )
    print("\n🔹 Generating Initial Response...")
    response = primary_agent.run(full_prompt)
    return clean_response(extract_assistant_response(response))


def validate_response(case_details, response_text):
    case_details_json = json.dumps(case_details)
    response_json = json.dumps(response_text)

    try:
        result = subprocess.run(
            ["python", os.path.join(os.path.dirname(__file__), "validate_response.py"),
             "--case_details", case_details_json, "--response", response_json],
            capture_output=True, text=True, check=True
        )
        feedback = json.loads(result.stdout)["feedback"]
        print(f"\n🔹 Validation Feedback: {feedback}")
        return feedback
    except subprocess.CalledProcessError as e:
        print(f"Error calling validate_response.py: {e.stderr}")
        return "Validation failed due to script error."


def refine_response_with_context(case_details, initial_response, summaries, max_iterations=2):
    print(f"\n🔹 Initial Response:\n{initial_response}")
    response = initial_response
    iteration = 0

    while iteration < max_iterations:
        print("\n🔹 Evaluating Summaries for Relevance...")
        summary_scores = [(summary, calculate_similarity(case_details, summary)) for summary in summaries]
        summary_scores.sort(key=lambda x: x[1], reverse=True)
        top_summaries = [(summary, score) for summary, score in summary_scores[:3] if score > SIMILARITY_THRESHOLD]

        if not top_summaries:
            print("\nℹ️ No summaries met threshold. Proceeding with validation.")
        else:
            summaries_text = "\n\n".join(
                [f"Summary {i + 1} (Similarity: {score:.3f}): {summary}"
                 for i, (summary, score) in enumerate(top_summaries)]
            )
            refinement_prompt = (
                f"[INSTRUCTION] Refine the following legal analysis by deeply integrating statutory provisions, "
                f"judicial trends, or general legal principles derived from the provided case summaries. "
                f"Do NOT directly cite, quote, or reproduce specific case details unless they strongly align "
                f"with the current case. Focus on adapting the reasoning with broader legal concepts that "
                f"significantly enhance the analysis, prioritizing the specifics of the provided case details. "
                f"Ensure the response is coherent, authoritative, and enriched with legal depth.\n\n"
                f"🔹 **Initial Analysis:**\n{response}\n\n"
                f"🔹 **Case Summaries for Legal Principles:**\n{summaries_text}\n\n"
                f"🔹 **Refined Analysis:**"
            )
            print("\n🔹 Refining Response with Summaries...")
            response = clean_response(extract_assistant_response(primary_agent.run(refinement_prompt)))

        feedback = validate_response(case_details, response)
        if "Response is sufficient" in feedback:
            return response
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
            print("\n🔹 Re-refining Response with Feedback...")
            full_response = primary_agent.run(re_refine_prompt)
            response = clean_response(extract_assistant_response(full_response))

            if "Acceptance and rejection" in full_response:
                print("\n🔹 Debug: Reasoning detected in response (should be excluded):")
                print(full_response)

            iteration += 1

    print("\nℹ️ Max iterations reached. Returning best response.")
    return response


def calculate_similarity(case_details, summary):
    short_summary = ' '.join(summary.split()[:100])
    embeddings = embedder.encode([case_details, short_summary], normalize_embeddings=True)
    return cosine_similarity([embeddings[0]], [embeddings[1]])[0][0]


def save_response(chat_thread_id, final_response):
    with app.app_context():
        thread = ChatThread.query.get(chat_thread_id)
        thread.refined_response = final_response
        db.session.commit()
        print(f"Saved refined_response to ChatThread ID {chat_thread_id}")

        latest_message = ChatMessage.query.filter_by(chat_thread_id=chat_thread_id).order_by(
            ChatMessage.timestamp.desc()).first()
        if latest_message:
            latest_message.bot_response = final_response
            db.session.commit()
            print(f"Saved bot_response to ChatMessage ID {latest_message.id}")
        else:
            new_message = ChatMessage(
                chat_thread_id=chat_thread_id,
                user_message=thread.case_details,
                bot_response=final_response
            )
            db.session.add(new_message)
            db.session.commit()
            print(f"Created and saved new ChatMessage with bot_response for ChatThread ID {chat_thread_id}")

        return {
            "chat_thread_id": chat_thread_id,
            "user_message": thread.case_details,
            "bot_response": final_response,
            "refined_response": final_response
        }


async def process_and_refine(chat_thread_id):

    with app.app_context():
        thread = ChatThread.query.get(chat_thread_id)
        if not thread:
            print(f"No chat thread found for ID {chat_thread_id}. Exiting...")
            return {"error": "Invalid chat_thread_id"}

        case_details = thread.case_details
        if not case_details:
            print(f"No case details found for chat_thread_id {chat_thread_id}. Exiting...")
            return {"error": f"No case details for chat_thread_id {chat_thread_id}"}

    print(f"\n🔹 Processing Chat Thread ID: {chat_thread_id}")
    print(f"🔹 Case Details: {case_details}")

    initial_response = generate_initial_response(case_details)
    summaries = fetch_case_summaries(chat_thread_id)
    print(f"\n🔹 Found {len(summaries)} summaries for chat_thread_id {chat_thread_id}")

    final_response = refine_response_with_context(case_details, initial_response, summaries)
    print("\n🔹 Final Refined Response:\n")
    print(final_response)

    return save_response(chat_thread_id, final_response)


def main():
    parser = argparse.ArgumentParser(description="Refine legal response for a chat thread.")
    parser.add_argument("chat_thread_id", type=int, help="ID of the chat thread to process")
    args = parser.parse_args()

    result = asyncio.run(process_and_refine(args.chat_thread_id))
    print(json.dumps(result))


if __name__ == "__main__":
    main()