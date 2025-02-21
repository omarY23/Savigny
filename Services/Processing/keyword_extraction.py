import csv
import re
from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv
from fetch_prompt import user_prompt  # Import case details

# Load environment variables
load_dotenv()

case_details=user_prompt

print(case_details)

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
    return "No valid assistant response found."


def clean_deepseek_response(response_text):
    """
    Removes all content before and including the last <think></think> tag in DeepSeek's response.
    """
    think_pattern = r"<think>.*?</think>"
    matches = list(re.finditer(think_pattern, response_text, re.DOTALL))

    if matches:
        # Get the position of the last <think></think> occurrence
        last_match_end = matches[-1].end()
        return response_text[last_match_end:].strip()

    return response_text.strip()


# Initialize the AI agent using phi.agent
agent = Agent(
    model=Groq(id="deepseek-r1-distill-llama-70b")
)

### **Step 1: Extract All Possible Legal Keywords**
extract_keywords_prompt = f"""
Extract all **legal keywords and phrases** from the following case details:
"{case_details}"
Ensure the keywords are strictly **legal terms, statutes, legal principles, and case-relevant contractual clauses**.
Provide only a **comma-separated list** of keywords and phrases.
"""

# Get extracted keywords from the model
extracted_keywords = agent.run(extract_keywords_prompt, temperature=0)
extracted_keywords_clean = extract_assistant_response(extracted_keywords)
extracted_keywords_cleaned = clean_deepseek_response(extracted_keywords_clean)
extracted_keywords = clean_response(extracted_keywords_cleaned)

# Convert the comma-separated string into a list
keyword_list = [kw.strip() for kw in extracted_keywords.split(",")]

### **Step 2: Filter Keywords to Remove Generic/Redundant Terms**
filter_keywords_prompt = f"""
From the following list of legal keywords, remove any **generic, irrelevant, or redundant** terms.
Ensure only **legally significant, case-specific keywords** remain.
Provide only a **comma-separated list** of the remaining refined legal keywords.

Keywords: {keyword_list}
"""

# Use agent to refine the keyword list
refined_keywords = agent.run(filter_keywords_prompt, temperature=0)
refined_keywords_clean = extract_assistant_response(refined_keywords)
refined_keywords_cleaned = clean_deepseek_response(refined_keywords_clean)
refined_keywords = clean_response(refined_keywords_cleaned)

# Convert to list
refined_keyword_list = [kw.strip() for kw in refined_keywords.split(",")]

### **Step 3: Rank the Most Important Keywords**
rank_keywords_prompt = f"""
From the following list of refined legal keywords, determine the ** 8 most critical** based on the context of the case.
Prioritize keywords that are:
1. **Directly referenced in statutes, case laws, or legal agreements**.
2. **Crucial for resolving the legal dispute**.
4. **Keywords that are not more than 4 words and have acts or sections mentioned**

Provide only a **comma-separated list** of these most important legal keywords.

Keywords: {refined_keyword_list}
"""

# Use agent to rank the most important keywords
top_keywords = agent.run(rank_keywords_prompt, temperature=0)
top_keywords_clean = extract_assistant_response(top_keywords)
top_keywords_cleaned = clean_deepseek_response(top_keywords_clean)
top_keywords = clean_response(top_keywords_cleaned)

top_keywords_list = [kw.strip() for kw in top_keywords.split(",")]

### **Step 4: Save the Top-Ranked Keywords to a CSV File**
csv_filename = "legal_keywords.csv"
with open(csv_filename, mode="w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    for keyword in top_keywords_list:
        writer.writerow([keyword])

print(f"Top 5 important legal keywords saved to {csv_filename}")
