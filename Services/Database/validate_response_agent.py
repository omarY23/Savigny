from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv
import json
import argparse
import re
import os
import sys

# Load environment variables (assumes .env in root or Database)
load_dotenv()

# Initialize Validating LLaMA-3 model
validating_agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile", temperature=0.3, max_tokens=2000, top_p=0.8)
)

def clean_response(text):
    """Cleans and formats AI responses."""
    if not isinstance(text, str):
        return text
    text = text.replace("\\n", "\n")
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def extract_assistant_response(response):
    """Extracts assistant's response text."""
    if isinstance(response, dict):
        for msg in response.get("messages", []):
            if msg.get("role") == "assistant":
                return msg.get("content", "").strip()
    elif hasattr(response, "content"):
        return response.content.strip()
    elif isinstance(response, str):
        return response.strip()
    return "⚠️ No valid assistant response found."

def validate_response(case_details, response_text):
    """Validates the response and returns feedback."""
    validation_prompt = (
        f"[INSTRUCTION] Evaluate the following legal analysis for the given case scenario. Assess its "
        f"accuracy (alignment with facts), relevance (addresses key issues), depth (legal reasoning), "
        f"and coherence (logical structure). If insufficient, provide specific, actionable insights "
        f"(e.g., 'Add statutory context,' 'Clarify diversion rationale') to improve it. If adequate, "
        f"state 'Response is sufficient.'\n\n"
        f"🔹 **Case Details:**\n{case_details}\n\n"
        f"🔹 **Response to Evaluate:**\n{response_text}\n\n"
        f"🔹 **Evaluation and Feedback:**"
    )
    feedback = validating_agent.run(validation_prompt)
    return clean_response(extract_assistant_response(feedback))

def main():
    parser = argparse.ArgumentParser(description="Validate a legal response.")
    parser.add_argument("--case_details", required=True, help="Case details JSON string")
    parser.add_argument("--response", required=True, help="Response text JSON string")
    args = parser.parse_args()

    # Parse JSON inputs
    try:
        case_details = json.loads(args.case_details)
        response_text = json.loads(args.response)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON input - {e}")
        sys.exit(1)

    # Get feedback
    feedback = validate_response(case_details, response_text)
    print(json.dumps({"feedback": feedback}))

if __name__ == "__main__":
    main()