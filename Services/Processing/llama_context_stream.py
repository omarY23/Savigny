from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv
import time
import os
import numpy as np
import glob  # Handle multiple case summary files
import re  # For cleaning response formatting
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from phi.utils.pprint import pprint_run_response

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
    """Cleans and formats AI responses by removing unwanted escape characters."""
    if not isinstance(text, str):
        return text
    text = text.replace("\\n", "\n")
    text = re.sub(r'\s+', ' ', text)  # Normalize excessive spaces
    return text.strip()


def extract_assistant_response(response):
    """Extracts only the assistant's response text from the RunResponse object."""
    if isinstance(response, dict):
        for msg in response.get("messages", []):
            if msg.get("role") == "assistant":
                return msg.get("content", "").strip()
    elif hasattr(response, "content"):
        return response.content.strip()
    elif isinstance(response, str):
        return response.strip()
    return "⚠️ No valid assistant response found."


def generate_initial_response(case_details):
    """Generates an initial legal response for the given case details."""
    full_prompt = f"{case_details}\n\nProvide a detailed legal analysis of this case."

    print("\n🔹 Generating Initial Response...")
    response = agent.run(full_prompt)

    pprint_run_response(response, markdown=True)
    extracted_response = extract_assistant_response(response)
    return clean_response(extracted_response)


def keyword_score(text, keywords):
    """
    Assigns a score based on the presence of important keywords.
    - Returns 1 if at least one keyword is found, otherwise 0.
    """
    text_lower = text.lower()
    return 1 if any(re.search(rf'\b{re.escape(keyword)}\b', text_lower) for keyword in keywords) else 0


def is_relevant(response, case_texts, base_threshold=0.45, top_k=3, fallback_k=2):
    """
    Dynamically ranks case summaries based on:
    - Semantic similarity to key legal arguments in the response
    - Whether the case alters the reasoning (strengthens or weakens)
    """

    response_text = extract_assistant_response(response)
    response_text = clean_response(response_text)

    if not response_text.strip():
        return []

    filtered_cases = [(idx, clean_response(text)) for idx, text in enumerate(case_texts) if text.strip()]
    if not filtered_cases:
        return []

    case_indices, valid_case_texts = zip(*filtered_cases)

    # Encode response and case texts
    all_texts = [response_text] + list(valid_case_texts)
    embeddings = embedder.encode(all_texts, normalize_embeddings=True)

    response_embed = embeddings[0]
    case_embeds = embeddings[1:]
    similarities = np.dot(case_embeds, response_embed.T)

    # Rank cases based on similarity
    scored_cases = [(idx, text, sim) for (idx, text), sim in zip(filtered_cases, similarities)]
    scored_cases.sort(key=lambda x: x[2], reverse=True)

    # Select top-k relevant cases
    relevant_cases = [text for _, text, sim in scored_cases if sim > base_threshold][:top_k]

    # Fallback to closest matches if no cases meet threshold
    if not relevant_cases:
        relevant_cases = [text for _, text, _ in scored_cases[:fallback_k]]

    return relevant_cases


def refine_response_with_context(initial_response, case_summaries):
    """
    Enhances the response by **structurally modifying legal reasoning** based on case law insights.
    - If a case supports enforceability, strengthen that argument.
    - If a case contradicts enforceability, modify conclusions and develop counterarguments.
    """

    relevant_cases = is_relevant(initial_response, case_summaries)

    if not relevant_cases:
        print("\nℹ️ No highly relevant cases found. Keeping original response.")
        return initial_response

    # **Break response into sections to analyze legal arguments**
    sections = re.split(r'\n\s*\n', initial_response.strip())

    section_embeddings = embedder.encode(sections, normalize_embeddings=True)
    case_embeddings = embedder.encode(relevant_cases, normalize_embeddings=True)

    similarity_scores = np.dot(section_embeddings, case_embeddings.T)

    refined_sections = []
    used_cases = set()

    for i, section in enumerate(sections):
        best_case_idx = np.argmax(similarity_scores[i])
        best_case = relevant_cases[best_case_idx]
        best_similarity = similarity_scores[i][best_case_idx]

        if best_similarity > 0.55 and best_case not in used_cases:
            used_cases.add(best_case)

            # **Compare argument strength**
            section_embed = embedder.encode([section], normalize_embeddings=True)[0]
            case_embed = embedder.encode([best_case], normalize_embeddings=True)[0]

            argument_similarity = np.dot(section_embed, case_embed)

            if argument_similarity > 0.75:
                modification_instruction = "Strengthen this argument by integrating the case law’s reasoning."
            else:
                modification_instruction = "Modify this section to address the contradiction posed by the case law."

            # **Rewrite the section using agent.run()**
            context_prompt = (
                f"[INSTRUCTION] Improve the following legal analysis by **rewriting it in light of the provided case precedent**."
                f" Ensure that the case law is **not merely added** but actually influences the legal reasoning."
                f"\n\n🔹 **Current Section:**\n{section}"
                f"\n\n🔹 **Relevant Case Summary:**\n{best_case}"
                f"\n\n🔹 **Modification Requirement:** {modification_instruction}"
                f"\n\n🔹 **Refined Section (Incorporate Case Precedent to Strengthen or Challenge Arguments, Maintain Coherence, Avoid Redundancy):**"
            )

            # Run AI agent to generate a rewritten section
            response = agent.run(context_prompt)
            refined_section = extract_assistant_response(response)

            refined_sections.append(refined_section)
        else:
            refined_sections.append(section)

    # **Adjust the final conclusion if case law contradicts the enforceability claim**
    conclusion_section = refined_sections[-1]
    if "Modify this section to address the contradiction" in conclusion_section:
        refined_sections[-1] += "\n🔹 **Final Conclusion Adjustment:** Given the precedent, enforceability is highly uncertain unless clear distinctions are made."

    refined_response = "\n\n".join(refined_sections)
    return refined_response

# def extract_keywords_from_prompt(prompt):
#     """Extracts potential legal keywords from the user's case description."""
#     common_legal_terms = ["contract", "GDPR", "breach", "liability", "statute", "damages",
#                           "jurisdiction", "precedent", "tort", "fraud", "privacy", "merger"]
#
#     words = set(re.findall(r'\b\w+\b', prompt.lower()))
#     return [word for word in words if word in common_legal_terms]


def main():
    # Legal case details
    case_details = '''
        Case Title: TechInnovate Inc. v. GlobalSoft Ltd., Appeal No. 412 of 2024
        Background:
        TechInnovate Inc. and GlobalSoft Ltd. are major shareholders in FutureTech Solutions, a public limited company. Their shareholders' agreement includes a right of first refusal (ROFR) clause, requiring any shareholder wishing to sell their shares to first offer them to the other shareholder. When GlobalSoft attempted to sell its shares to a third party without offering them to TechInnovate, a dispute arose.
        Key Legal Provisions:   
        Section 58 of the Companies Act, 2013 (free transferability of shares in public companies)
        Articles of Association of FutureTech Solutions
        Shareholders' Agreement between TechInnovate and GlobalSoft
        Questions:
        Is the ROFR clause in the shareholders' agreement valid and enforceable for a public limited company? Explain your reasoning based on relevant legal provisions.
        How does the principle of free transferability of shares, as outlined in Section 58 of the Companies Act, 2013, apply to this case? Discuss potential conflicts with the ROFR clause.
        If the ROFR clause was incorporated into FutureTech Solutions' Articles of Association, would it change the legal position? Why or why not?
        What arguments might TechInnovate present to support the enforceability of the ROFR clause? Consider both contractual and corporate law perspectives.
        If the court rules that the ROFR clause is unenforceable, what implications might this have for shareholder agreements in public companies more broadly?
        Discuss the potential balance between protecting minority shareholder rights and maintaining the principle of free transferability of shares in public companies.
        How might the court's decision in this case impact future corporate governance practices in India, particularly regarding shareholder agreements in public companies?
    '''

    # Step 1: Generate Initial Response
    initial_response = generate_initial_response(case_details)

    # Step 2: Extract Keywords from Case Details
    keywords = ["Right-of-First-Refusal", "Articles of Association", "Section 58(2)"]
    # Step 3: Collect Case Summaries
    case_summaries = [open(file, "r", encoding="utf-8").read() for file in glob.glob(os.path.join(LEGAL_SUMMARIES_DIR, "*.txt"))]

    # Step 4: Refine Response with Relevant Cases
    final_response = refine_response_with_context(initial_response, case_summaries)

    print("\n🔹 Final Refined Response:\n")
    print(final_response)


if __name__ == "__main__":
    main()
