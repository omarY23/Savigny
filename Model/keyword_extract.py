import csv
from groq import Groq
from dotenv import load_dotenv

# Load environment variables (if needed)
load_dotenv()

client = Groq()

# Define the text input (Replace this with your actual legal text)
legal_text = """
M/s DLF Universal Ltd. entered into a contract with M/s Ridhi Sidhi Developers 
for a construction project. Due to unforeseen circumstances, the contractor 
delayed the work and cited material cost escalation. The developer claimed 
breach of contract and sought damages for financial losses. The contractor 
invoked the force majeure clause, arguing that the delay was beyond its control. 
The court analyzed whether the doctrine of impossibility and frustration of 
contract applied in this case.
"""

# Create a prompt for keyword extraction
prompt = f"""
Extract all legal keywords from the following text:

"{legal_text}"

Provide only a comma-separated list of keywords.
"""

# Make the API call to generate the legal keywords
completion = client.chat.completions.create(
    model="deepseek-r1-distill-qwen-32b",
    messages=[{"role": "system", "content": "You are a legal expert extracting keywords."},
              {"role": "user", "content": prompt}],
    temperature=0.3,  # Lower temp for more deterministic results
    max_completion_tokens=500,
    top_p=0.9,
    stream=False,
    stop=None,
)

# Extract the generated keywords
keywords = completion.choices[0].message.content.strip()

# Convert the comma-separated string into a list
keyword_list = [kw.strip() for kw in keywords.split(",")]

# Define a function to determine keyword importance
def rank_keywords(keywords):
    important_terms = [
        "breach of contract", "force majeure", "damages", "financial losses",
        "doctrine of impossibility", "frustration of contract", "contract termination",
        "legal remedies", "material cost escalation", "unforeseen circumstances"
    ]
    
    # Filter and prioritize keywords based on the predefined important terms
    ranked_keywords = [kw for kw in important_terms if kw in keywords]
    
    # Return the top 5 most relevant keywords
    return ranked_keywords[:5]

# Get the 5 most important legal keywords
top_keywords = rank_keywords(keyword_list)

# Save keywords to a CSV file
csv_filename = "keywords.csv"

with open(csv_filename, mode="w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    # writer.writerow(["Top 5 Legal Keywords"])  # Header
    for keyword in top_keywords:
        writer.writerow([keyword])

print(f"Top 5 important legal keywords saved to {csv_filename}")
