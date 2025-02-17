from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv
import time
import os
import numpy as np
from phi.utils.pprint import pprint_run_response
from sentence_transformers import SentenceTransformer
import glob  # Handle multiple case summary files
import re  # For cleaning response formatting

# Load environment variables
load_dotenv()

LEGAL_SUMMARIES_DIR = "legal_summaries"  # Define the correct directory path

# Initialize LLaMA-3 model
agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile",
               temperature=0.7,  # Balanced creativity
               max_tokens=4000,  # Allow for extended legal reasoning
               top_p=0.95,
               )
)

# Load embedding model (for similarity check)
embedder = SentenceTransformer("all-MiniLM-L6-v2")  # Lightweight and effective


def clean_response(text):
    """
    Cleans and formats the AI's response by removing unwanted escape characters.
    """
    if not isinstance(text, str):
        return text  # If already clean, return as is

    text = text.replace("\\n", "\n")  # Convert escaped newlines
    text = re.sub(r'\s+', ' ', text)  # Normalize excessive spaces
    return text.strip()  # Remove leading/trailing spaces


def extract_assistant_response(response):
    """
    Extracts only the assistant's response text from the RunResponse object.
    """
    if isinstance(response, dict):
        # Extract content where role is 'assistant'
        for msg in response.get("messages", []):
            if msg.get("role") == "assistant":
                return msg.get("content", "").strip()  # Ensure clean response

    elif hasattr(response, "content"):  # Check if response object has a `content` attribute
        return response.content.strip()

    elif isinstance(response, str):  # If it's already a string
        return response.strip()

    return "⚠️ No valid assistant response found."


def generate_initial_response(case_details):
    """
    Generates an initial response for the given legal case.
    """
    full_prompt = f"{case_details}\n\nProvide a detailed legal analysis of this case."

    print("\n🔹 Generating Initial Response...")
    response = agent.run(full_prompt)  # Fetch response

    pprint_run_response(response, markdown=True)  # Pretty-print output
    extracted_response = extract_assistant_response(response)  # Extract clean response
    return clean_response(extracted_response)  # Return formatted response


def is_relevant(response, case_text, threshold=0.65):
    """
    Check if a case summary is relevant to the initial response using embedding similarity.
    """
    # 🔹 Ensure response is in plain text format
    response_text = extract_assistant_response(response)  # Extract text from RunResponse
    response_text = clean_response(str(response_text))  # Ensure it's a string

    # 🔹 Convert case summary to text
    case_text = clean_response(str(case_text))  # Ensure case text is also a string


    # 🔹 Ensure both texts are non-empty before encoding
    if not response_text.strip() or not case_text.strip():
        print("⚠️ Empty text detected. Skipping similarity check.")
        return False

    # 🔹 Generate sentence embeddings
    response_embed = embedder.encode([response_text], normalize_embeddings=True)[0]
    case_embed = embedder.encode([case_text], normalize_embeddings=True)[0]

    # 🔹 Compute similarity score
    similarity = np.dot(response_embed, case_embed.T)
    print(f"🔍 Similarity Score: {similarity:.4f}")  # Log similarity values

    return similarity > threshold  # Return True if similarity is above the threshold



def refine_response_with_context(initial_response, case_summaries):
    """
    Streams case summaries one by one to refine the response.

    - Only modifies the response if the case is relevant.
    - Otherwise, keeps the existing response unchanged.
    """
    refined_response = initial_response  # Start with the initial response
    modified = False  # Flag to check if any change was made

    for case_summary in case_summaries:
        try:
            with open(case_summary, "r", encoding="utf-8") as file:
                case_text = file.read()
        except Exception as e:
            print(f"⚠️ Error reading file {case_summary}: {e}")
            continue

        print(f"\n🔹 Streaming Case Summary: {case_summary}...")

        if is_relevant(refined_response, case_text):  # Only proceed if relevant
            print("✅ Case is relevant. Modifying response...")
            modified = True  # Set flag to indicate modification

            # Construct new prompt for refinement
            context_prompt = (
                f"[INSTRUCTION] Revise the legal response below using the case summary. "
                f"Keep the original structure but add/correct details ONLY if relevant. "
                f"If unrelated, return the original unchanged.\n\n"
                f"[CURRENT RESPONSE]\n{refined_response}\n\n"
                f"[CASE SUMMARY]\n{case_text}\n\n"
                f"[REVISED RESPONSE]"
            )

            # Generate refined response
            response = agent.run(context_prompt)
            refined_response = extract_assistant_response(response)  # Extract clean response
        else:
            print("❌ Case is not relevant. Keeping the existing response unchanged.")

        # Simulate streaming delay
        time.sleep(1)

    if not modified:
        print("\n❗ No relevant case summaries found. Returning original response.")
        return initial_response  # Ensure unchanged response is returned

    return refined_response


def main():
    # Legal case details
    case_details = '''
        Case Title: XYZ Ltd. vs. Alpha Investors 
         Case Background
        XYZ Ltd. is a publicly listed automobile manufacturing company. A dispute arose between the company’s majority shareholders and Alpha Investors, a private equity firm holding 12% of XYZ Ltd.’s shares.

        XYZ Ltd. had a Right-of-First-Refusal (ROFR) clause in its Articles of Association (AoA), requiring shareholders to first offer their shares to existing members before selling to outsiders.
        Alpha Investors attempted to sell its stake directly in the open market but was blocked by XYZ Ltd. under Clause 14 of the AoA, arguing that the sale violated the ROFR clause.
        Alpha Investors challenged the restriction, claiming it violated Section 58(2) of the Companies Act, 2013, which ensures free transferability of shares in public companies.
        XYZ Ltd. argued that pre-emption clauses in public companies are enforceable if voluntarily agreed upon.
        Legal Issues:
        - Does Clause 14 of the Articles of Association impose an illegal restriction on share transferability?
        - Can a Right-of-First-Refusal (ROFR) clause override the statutory right of free transferability under Section 58(2) of the Companies Act, 2013?
        - How does the Securities Contracts (Regulation) Act, 1956 impact such restrictions?
    '''

    # Step 1: Generate initial response
    initial_response = generate_initial_response(case_details)

    # Step 2: Collect case summary files from the 'legal_summaries/' directory
    case_summaries = glob.glob(os.path.join(LEGAL_SUMMARIES_DIR, "*.txt"))

    if not case_summaries:
        print("⚠️ No legal case summaries found. Skipping refinement.")
        final_response = initial_response
    else:
        # Step 3: Stream summaries & refine response
        print("\n🔹 Refining Response with Relevant Case Summaries...")
        final_response = refine_response_with_context(initial_response, case_summaries)

    # Step 4: Extract only the assistant's response
    final_response = extract_assistant_response(final_response)

    print("\n🔹 Final Refined Response:\n")
    print(final_response)  # Now prints only the legal analysis text


# Run if executed directly
if __name__ == "__main__":
    main()
