# lincoln_contract.py (modified)
import json
import logging
from sentence_transformers import SentenceTransformer
import chromadb
import spacy
import redis
from dotenv import load_dotenv
from phi.agent import Agent
from phi.model.groq import Groq

load_dotenv()

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)
nlp = spacy.load("en_core_web_sm")
embedder = SentenceTransformer("all-MiniLM-L6-v2")
chroma_client = chromadb.Client()
clause_collection = chroma_client.get_or_create_collection("contract_clauses")
r = redis.Redis(host="localhost", port=6379, db=0)

# Initialize Lincoln Contract Agent (for drafting)
lincoln_contract_agent = Agent(
    model=Groq(
        id="llama-3.3-70b-versatile",
        temperature=0.7,
        max_tokens=4000,
        top_p=0.95,
    )
)

# Initialize Lincoln Contract Query Agent (for analysis and objections)
lincoln_contract_query_agent = Agent(
    model=Groq(
        id="llama-3.3-70b-versatile",
        temperature=0.5,  # Lower temperature for more precise analysis
        max_tokens=4000,
        top_p=0.9,
    )
)

TOKEN_LIMIT = 5500  # Buffer below 6000

# Hardcoded reference document (unchanged)
HARDCODED_REFERENCE = """[Your NDA text remains here]"""

HARDCODED_SAMPLES = {
    "NDA": {
        "content": """
1. Introduction
This Agreement is made between the Parties.
2. Definitions
Confidential Information means any data shared.
3. Confidentiality
The Parties shall not disclose information.
""",
        "metadata": json.dumps({
            "template": [
                {"section": "1. Introduction", "clause_type": "introduction"},
                {"section": "2. Definitions", "clause_type": "definitions"},
                {"section": "3. Confidentiality", "clause_type": "confidentiality"}
            ]
        })
    },
    "Operation and Maintenance Agreement": {
        "content": """
1. Scope of Work
The Contractor shall perform maintenance services.
2. Payment Schedule
Payment shall be made monthly.
""",
        "metadata": json.dumps({
            "template": [
                {"section": "1. Scope of Work", "clause_type": "scope_of_work"},
                {"section": "2. Payment Schedule", "clause_type": "payment_schedule"}
            ]
        })
    }
}

def infer_template_from_reference(text):
    doc = nlp(text)
    template = []
    for sent in doc.sents:
        sent_text = sent.text.strip()
        if sent_text.startswith(tuple(str(i) + "." for i in range(1, 20))) or ":" in sent_text[:30]:
            section_name = sent_text.split("\n")[0].split(":")[0].strip()
            clause_type = section_name.lower().replace(" ", "_").replace(".", "").replace(":", "")
            template.append({"section": section_name, "clause_type": clause_type})
    return template if template else [{"section": "Default Section", "clause_type": "default"}]

def chunk_document(text, batch_size=100):
    doc = nlp(text)
    clauses = []
    current_clause = []
    for i, sent in enumerate(doc.sents):
        if sent.text.strip().endswith((".", ";")) and len(sent) > 10:
            current_clause.append(sent.text)
            clauses.append(" ".join(current_clause))
            current_clause = []
            if len(clauses) >= batch_size:
                yield clauses
                clauses = []
        else:
            current_clause.append(sent.text)
    if current_clause:
        clauses.append(" ".join(current_clause))
    if clauses:
        yield clauses

def tag_clause(clause, index, contract_details, template):
    metadata = {"index": index, "jurisdiction": contract_details.get("jurisdiction", "Unknown")}
    if index < len(template):
        metadata["clause_type"] = template[index]["clause_type"]
    else:
        metadata["clause_type"] = f"custom_{index}"
    return {"text": clause, "metadata": metadata}

def store_clauses(source_id, source_type, text, contract_details, template):
    stored_clauses = []
    for batch in chunk_document(text):
        tagged_clauses = [tag_clause(clause, i, contract_details, template) for i, clause in enumerate(batch)]
        for clause in tagged_clauses:
            embedding = embedder.encode(clause["text"]).tolist()
            clause_collection.add(
                ids=[f"{source_type}_{source_id}_{clause['metadata']['index']}"],
                embeddings=[embedding],
                metadatas=[clause["metadata"]],
                documents=[clause["text"]]
            )
            stored_clauses.append(clause)
    return stored_clauses

def get_cached_clause(clause_type):
    cached = r.get(clause_type)
    return cached.decode("utf-8") if cached else None

def draft_clause(section, retrieved_clause, contract_details, company_policies):
    company_name = contract_details["parties"][0]
    other_party = contract_details["parties"][1]
    modifications = [f"Parties = {company_name} and {other_party}",
                     f"Effective Date = {contract_details['effective_date']}"]
    for key, value in contract_details.items():
        if key not in ["doc_type", "parties", "effective_date", "jurisdiction"] and value:
            mod_key = key.replace("_", " ").title()
            modifications.append(f"{mod_key} = {value if isinstance(value, str) else ', '.join(value)}")
    strategic_instructions = f"""
    - Maximize {company_name}'s rights by making obligations clear and enforceable.
    - For {other_party}, introduce subtle ambiguity (e.g., 'reasonable efforts' instead of strict duties) where legally permissible.
    - Follow company policies: {company_policies}
    """
    prompt = f"""Draft the '{section['section']}' section for a {contract_details['doc_type']}.
Use this EXACT clause from the reference:
'{retrieved_clause}'
Modify only the following: [{', '.join(modifications)}]
Preserve all other wording unless adjustments are needed to:
{strategic_instructions}"""
    prompt_tokens = len(prompt.split()) * 1.3
    if prompt_tokens > TOKEN_LIMIT:
        logger.error(f"Prompt exceeds token limit: {prompt_tokens} > {TOKEN_LIMIT}")
        return f"Error: Prompt too long for {section['section']}"
    logger.debug(f"Generating clause for {section['section']} with prompt: {prompt[:100]}...")
    output = lincoln_contract_agent.run(prompt, max_tokens=4000)
    return output.content.strip()

def query_clause(section_name, clause_text, contract_details):
    """Analyze a drafted clause and raise objections if needed."""
    prompt = f"""
    Review the following contract section for potential issues related to clarity, fairness, enforceability, or practicality.
    Section: '{section_name}'
    Text: '{clause_text}'
    Context: This is part of a {contract_details['doc_type']} between {contract_details['parties'][0]} (Disclosing Party) and {contract_details['parties'][1]} (Receiving Party), effective {contract_details['effective_date']}, under {contract_details['jurisdiction']} jurisdiction.
    Instructions:
    - Identify any ambiguities, overly harsh terms, or unenforceable provisions.
    - Provide a clear objection with reasoning if an issue is found, or state 'No objections' if the clause seems reasonable.
    - Do not provide legal advice, but use general reasoning about contract principles.
    """
    prompt_tokens = len(prompt.split()) * 1.3
    if prompt_tokens > TOKEN_LIMIT:
        logger.error(f"Query prompt exceeds token limit: {prompt_tokens} > {TOKEN_LIMIT}")
        return f"Error: Query prompt too long for {section_name}"
    logger.debug(f"Querying clause for {section_name}...")
    output = lincoln_contract_query_agent.run(prompt, max_tokens=4000)
    return output.content.strip()

def lincoln_contract_scenario(contract_thread_id, user_message, uploaded_files=None, contract_details=None, previous_conversation="", company_policies=""):
    try:
        doc_type = contract_details.get("doc_type", "Generic Agreement")
        drafted_contract = ""
        if uploaded_files is not None:
            text = HARDCODED_REFERENCE
            template = infer_template_from_reference(text)
            store_clauses(1, "uploaded", text, contract_details, template)
        else:
            sample_data = HARDCODED_SAMPLES.get(doc_type)
            if sample_data:
                text = sample_data["content"]
                template = json.loads(sample_data["metadata"])["template"]
                store_clauses(2, "sample", text, contract_details, template)
            else:
                text = "Default content for testing."
                template = [{"section": "Default Section", "clause_type": "default"}]
                store_clauses(3, "default", text, contract_details, template)
        
        final_document = []
        objections = []
        for section in template:
            cached = get_cached_clause(section["clause_type"])
            if cached:
                clause = cached.replace("{{PARTY_1}}", contract_details["parties"][0]) \
                              .replace("{{PARTY_2}}", contract_details["parties"][1]) \
                              .replace("{{DATE}}", contract_details["effective_date"])
            else:
                results = clause_collection.query(
                    query_embeddings=[embedder.encode(section["clause_type"]).tolist()],
                    n_results=1,
                    where={"jurisdiction": contract_details.get("jurisdiction", "Unknown")}
                )
                retrieved_clause = results["documents"][0][0] if results["documents"] else f"Default {section['section']} content."
                clause = draft_clause(section, retrieved_clause, contract_details, company_policies)
            
            # Query the clause for objections
            objection = query_clause(section["section"], clause, contract_details)
            final_document.append(f"{section['section']}\n{clause}")
            objections.append(f"{section['section']}\nAnalysis: {objection}")
        
        drafted_contract = "\n\n".join(final_document)
        objection_report = "\n\n".join(objections)
        bot_response = "Contract drafted successfully. Below is the draft and analysis with any objections."
        result = {
            "message": bot_response,
            "follow_up": "Would you like to modify any section based on the objections?",
            "drafted_contract": drafted_contract,
            "objection_report": objection_report
        }
        return result
    except Exception as e:
        logger.error(f"Error in lincoln_contract_scenario: {e}")
        return {"message": f"Error: {str(e)}", "follow_up": None}

def test_contract_drafting():
    contract_details_with_ref = {
        "doc_type": "NDA",
        "parties": ["Acme Corp", "Beta Inc"],
        "effective_date": "2025-01-01",
        "jurisdiction": "California"
    }
    result_with_ref = lincoln_contract_scenario(
        contract_thread_id=1,
        user_message="Draft an NDA with reference",
        uploaded_files=["dummy"],
        contract_details=contract_details_with_ref,
        company_policies="Maximize client rights."
    )
    print("With Reference:", json.dumps(result_with_ref, indent=2))
    
    contract_details_no_ref = {
        "doc_type": "Operation and Maintenance Agreement",
        "parties": ["Acme Corp", "Beta Inc"],
        "effective_date": "2025-01-01",
        "jurisdiction": "California"
    }
    result_no_ref = lincoln_contract_scenario(
        contract_thread_id=1,
        user_message="Draft an O&M Agreement without reference",
        uploaded_files=None,
        contract_details=contract_details_no_ref,
        company_policies="Maximize client rights."
    )
    print("Without Reference:", json.dumps(result_no_ref, indent=2))

if __name__ == "__main__":
    test_contract_drafting()