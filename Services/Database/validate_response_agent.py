from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv
import json
import argparse
import re
import os
import sys
import logging

# Load environment variables
load_dotenv()

# Logging setup for review tracking
logging.basicConfig(
    filename='legal_validation.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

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
    """Validates the response like a lawyer reviewing a brief, returning structured feedback."""
    validation_prompt = (
        "You are an expert legal reviewer with deep knowledge of contract law, civil litigation, and legal drafting. "
        "Your task is to evaluate the provided legal analysis against the case details, simulating a lawyer’s critical review process. "
        "Assess the response across these criteria:\n"
        "1. **Factual Accuracy**: Does it correctly reflect the case details without distortion?\n"
        "2. **Legal Grounding**: Are relevant legal principles, statutes, or doctrines (e.g., 'breach of contract,' 'Section 73 of the Indian Contract Act') identified and applied?\n"
        "3. **Relevance to Issues**: Does it address the core legal questions or disputes in the case?\n"
        "4. **Depth of Reasoning**: Is the analysis supported by logical legal arguments, not just surface-level claims?\n"
        "5. **Clarity and Structure**: Is it concise, coherent, and professionally presented?\n"
        "If the response meets all criteria, return 'Response is sufficient.' If not, provide specific, actionable feedback "
        "(e.g., 'Incorporate Section 9 of the Arbitration Act,' 'Clarify the basis for damages calculation') without rewriting the response. "
        "Avoid vague suggestions—mimic a lawyer’s precise critique. Output only the evaluation, no extra commentary.\n\n"
        f"🔹 **Case Details:**\n{case_details}\n\n"
        f"🔹 **Response to Evaluate:**\n{response_text}\n\n"
        f"🔹 **Evaluation and Feedback:**"
    )
    feedback = validating_agent.run(validation_prompt)
    cleaned_feedback = clean_response(extract_assistant_response(feedback))
    
    # Handle model refusals or unhelpful output
    if "illegal" in cleaned_feedback.lower() or "cannot assist" in cleaned_feedback.lower():
        logging.warning(f"Validation flagged as problematic: {cleaned_feedback}")
        return "Feedback unavailable due to content restrictions—review case details for sensitive terms."
    if not cleaned_feedback or "⚠️" in cleaned_feedback:
        logging.error(f"Invalid feedback generated: {cleaned_feedback}")
        return "Feedback generation failed—ensure response aligns with case details."

    logging.info(f"Generated feedback: {cleaned_feedback}")
    return cleaned_feedback

def main():
    parser = argparse.ArgumentParser(description="Validate a legal response like a lawyer’s review.")
    parser.add_argument("--case_details", required=True, help="Case details JSON string (e.g., '{\"facts\": \"Supplier failed to deliver goods\"}')")
    parser.add_argument("--response", required=True, help="Response text JSON string (e.g., '{\"text\": \"Supplier is liable\"}')")
    args = parser.parse_args()

    # Parse JSON inputs
    try:
        case_details = json.loads(args.case_details)
        response_text = json.loads(args.response)
        # Convert to strings if nested JSON
        case_details_str = json.dumps(case_details) if isinstance(case_details, dict) else case_details
        response_text_str = json.dumps(response_text) if isinstance(response_text, dict) else response_text
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON input - {e}")
        sys.exit(1)

    # Get feedback
    feedback = validate_response(case_details_str, response_text_str)
    output = {
        "feedback": feedback,
        "status": "sufficient" if "Response is sufficient" in feedback else "needs_revision"
    }
    print(json.dumps(output, indent=2))

if __name__ == "__main__":
    main()