import logging
import time
from sentence_transformers import SentenceTransformer
import chromadb
from nltk.tokenize import sent_tokenize
from dotenv import load_dotenv
from phi.agent import Agent
from phi.model.groq import Groq
import os
import re
from database import db  # Import db from database.py
from models import ContractThread, ReferenceContract, DraftedContract, DraftedContractSection, SampleContract, TemplateContract

# Setup
load_dotenv()
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)
embedder = SentenceTransformer("all-MiniLM-L6-v2")
chroma_client = chromadb.Client()
clause_collection = chroma_client.get_or_create_collection("contract_clauses")
TOKEN_LIMIT = 5500

def initialize_agent():
    return Agent(
        model=Groq(
            id="llama-3.3-70b-versatile",
            api_key=os.getenv("GROQ_API_KEY"),
            temperature=0.7,
            max_tokens=4000
        )
    )

def parse_initial_details(initial_details):
    details = {}
    pairs = re.split(r'[,\n;]', initial_details)
    for pair in pairs:
        pair = pair.strip()
        if not pair:
            continue
        try:
            if "=" in pair:
                key, value = pair.split("=", 1)
                key = key.strip().lower().replace(" ", "_")
                value = value.strip()
                if "parties" in key:
                    details[key] = [p.strip() for p in value.replace(" and ", ",").split(",") if p.strip()]
                elif "date" in key or "term" in key or "duration" in key:
                    details[key] = value
                else:
                    details[key] = value
            else:
                key = pair.lower().replace(" ", "_")
                details[key] = True
        except ValueError:
            logger.warning(f"Skipping malformed detail: {pair}")
    return details

def infer_template_from_reference(text):
    sentences = sent_tokenize(text)
    template = []
    for sent in sentences:
        sent_text = sent.strip()
        if sent_text.startswith(tuple(str(i) + "." for i in range(1, 100))):
            section_name = sent_text.split("\n")[0].strip()
            clause_type = section_name.lower().replace(" ", "_").replace(".", "")
            template.append({"section": section_name, "clause_type": clause_type})
    return template

def chunk_document(text):
    sentences = sent_tokenize(text)
    clauses = []
    current_clause = []
    for sent in sentences:
        if sent.strip().startswith(tuple(str(i) + "." for i in range(1, 100))):
            if current_clause:
                clauses.append(" ".join(current_clause))
                current_clause = []
            current_clause.append(sent)
        else:
            current_clause.append(sent)
    if current_clause:
        clauses.append(" ".join(current_clause))
    return clauses

def store_clauses(text, contract_details):
    clauses = chunk_document(text)
    tagged_clauses = []
    for i, clause in enumerate(clauses):
        metadata = {"index": i, "jurisdiction": contract_details.get("jurisdiction", "India")}
        tagged_clauses.append({"text": clause, "metadata": metadata})
    embeddings = embedder.encode([c["text"] for c in tagged_clauses], batch_size=32).tolist()
    clause_collection.add(
        ids=[f"ref_{c['metadata']['index']}" for c in tagged_clauses],
        embeddings=embeddings,
        metadatas=[c["metadata"] for c in tagged_clauses],
        documents=[c["text"] for c in tagged_clauses]
    )
    return tagged_clauses

def draft_clause(section, retrieved_clause, contract_details, doc_type, agent, company_name, edits=""):
    modifications = []
    for key, value in contract_details.items():
        if isinstance(value, list):
            modifications.append(f"{key.title()} = {', '.join(value)}")
        else:
            modifications.append(f"{key.title().replace('_', ' ')} = {value}")
    
    other_parties = ", ".join(contract_details.get("parties", ["Receiving Party"])[1:]) if len(contract_details.get("parties", [])) > 1 else "Receiving Party"
    
    prompt = f"""You are a legal advisor for {company_name}, tasked with drafting a '{section['section']}' section for a {doc_type}.  
Use this retrieved clause as inspiration (do NOT copy it verbatim): '{retrieved_clause}'  
Apply these details: [{', '.join(modifications)}]  

Your goal is to subtly maximize {company_name}'s rights and protections in a way that appears fair and cooperative to {other_parties}, reducing the likelihood of rejection. Consider:
- Extending {company_name}'s control (e.g., audit rights, broader confidentiality scope).
- Adding subtle protections (e.g., indemnity, notification requirements).
- Framing additions as mutual or standard practice.
- Keeping obligations enforceable under the governing law from the details (or Indian Contract Act, 1872 if unspecified).

{f'Apply these edits: {edits}' if edits else ''}  
Return only the modified clause text, avoiding aggressive or obvious overreach."""
    
    max_retries = 5
    retry_delay = 10  # Initial delay in seconds

    for attempt in range(max_retries):
        try:
            response = agent.run(prompt)
            return response.content.strip()
        except Exception as e:
            if "429" in str(e) or "rate limit" in str(e).lower():
                if attempt == max_retries - 1:
                    logger.error("Max retries reached. Unable to process request due to rate limits.")
                    raise
                logger.warning(f"Rate limit exceeded. Retrying after {retry_delay} seconds (attempt {attempt + 1}/{max_retries})...")
                time.sleep(retry_delay)
                retry_delay += 5  # Exponential backoff
            else:
                logger.error(f"Error drafting clause {section['section']}: {str(e)}")
                raise

def get_fallback_reference(doc_type):
    template = TemplateContract.query.filter_by(contract_type=doc_type).first()
    if template:
        return template.content
    sample = SampleContract.query.filter_by(contract_type=doc_type).first()
    if sample:
        return sample.content
    return """
    NON-DISCLOSURE AGREEMENT
    This NON-DISCLOSURE AGREEMENT is made on this 1st day of January, 20XX between
    ABC Corp (hereinafter "Disclosing Party") and
    XYZ Inc (hereinafter "Receiving Party");
    1. CONFIDENTIALITY
    1.1 The Receiving Party shall keep all information confidential.
    2. TERM
    2.1 This agreement shall remain in effect for 2 years.
    """

def edit_section(index, sections, contract_details, doc_type, agent, company_name, changes, contract_thread_id):
    selected_section = sections[index]
    if changes.lower() != "none":
        results = clause_collection.query(
            query_embeddings=[embedder.encode(selected_section['section'].lower().replace(" ", "_").replace(".", "")).tolist()],
            n_results=1,
            where={"jurisdiction": contract_details.get("jurisdiction", "India")}
        )
        retrieved_clause = results["documents"][0][0] if results["documents"] and results["documents"][0] else "Default content."
        revised_clause = draft_clause(
            {"section": selected_section['section'], "clause_type": selected_section['section'].lower().replace(" ", "_").replace(".", "")},
            retrieved_clause, contract_details, doc_type, agent, company_name, edits=changes
        )
        section_record = DraftedContractSection.query.filter_by(contract_thread_id=contract_thread_id, order_index=index).first()
        if section_record:
            section_record.content = revised_clause
            db.session.commit()
        sections[index]["content"] = revised_clause
    return sections

def edit_whole_contract(sections, contract_details, doc_type, agent, company_name, global_changes, contract_thread_id):
    # Generate the revised sections
    revised_sections = []
    try:
        for i, section in enumerate(sections):
            results = clause_collection.query(
                query_embeddings=[embedder.encode(section['section'].lower().replace(" ", "_").replace(".", "")).tolist()],
                n_results=1,
                where={"jurisdiction": contract_details.get("jurisdiction", "India")}
            )
            retrieved_clause = results["documents"][0][0] if results["documents"] and results["documents"][0] else "Default content."
            revised_clause = draft_clause(
                {"section": section['section'], "clause_type": section['section'].lower().replace(" ", "_").replace(".", "")},
                retrieved_clause, contract_details, doc_type, agent, company_name, edits=global_changes
            )
            revised_sections.append({"section": section['section'], "content": revised_clause})

        # Return only the revised sections
        response = {
            "revised_sections": revised_sections,
            "message": f"Contract edited successfully, favoring {company_name}. Consult a legal professional for compliance."
        }
        return response
    except Exception as e:
        logger.error(f"Error in edit_whole_contract: {e}")
        raise

def lincoln_contract_scenario(doc_type=None, initial_details=None, reference_contract=None, user_id=1):
    agent = initialize_agent()
    logger.info("Using Groq's LLaMA model for drafting.")
    
    if not doc_type or not initial_details:
        return {"message": "Missing doc_type or initial_details", "sections": []}
    
    contract_thread = ContractThread(
        user_id=user_id,
        prompt=initial_details,
        contract_details=initial_details,
        status="drafting"
    )
    db.session.add(contract_thread)
    db.session.commit()  # Commit the contract_thread to get its ID

    ref_text = reference_contract if reference_contract else get_fallback_reference(doc_type)
    
    if reference_contract:
        ref_contract = ReferenceContract(
            contract_thread_id=contract_thread.id,
            content=reference_contract
        )
        db.session.add(ref_contract)
        db.session.commit()  # Commit the reference contract

    details = parse_initial_details(initial_details)
    logger.debug(f"DEBUG: Final details = {details}")
    
    total_tokens = len(ref_text.split()) * 1.3
    template = infer_template_from_reference(ref_text)
    store_clauses(ref_text, details)
    sections = []

    company_name = details.get("parties", ["Disclosing Party"])[0]
    logger.info(f"Acting as legal advisor for {company_name}. Reference has {total_tokens:.0f} tokens. Drafting all sections at once.")
    
    # Step 1: Create the full draft content
    for section in template:
        results = clause_collection.query(
            query_embeddings=[embedder.encode(section["clause_type"]).tolist()],
            n_results=1,
            where={"jurisdiction": details.get("jurisdiction", "India")}
        )
        retrieved_clause = results["documents"][0][0] if results["documents"] and results["documents"][0] else "Default content."
        clause = draft_clause(section, retrieved_clause, details, doc_type, agent, company_name)
        sections.append({"section": section['section'], "content": clause})

    full_draft = "\n\n".join(f"{sec['section']}\n{sec['content']}" for sec in sections)
    
    # Step 2: Create and flush DraftedContract to get its ID
    drafted_contract = DraftedContract(
        contract_thread_id=contract_thread.id,
        content=full_draft
    )
    db.session.add(drafted_contract)
    db.session.flush()  # Flush to generate drafted_contract.id without committing yet

    # Step 3: Create DraftedContractSection objects with the drafted_contract_id
    for i, section in enumerate(sections):
        drafted_section = DraftedContractSection(
            contract_thread_id=contract_thread.id,
            drafted_contract_id=drafted_contract.id,  # Use the generated ID
            section_title=section['section'],
            content=section['content'],
            order_index=i
        )
        db.session.add(drafted_section)

    # Step 4: Update contract status and commit everything
    contract_thread.status = "drafted"
    db.session.commit()

    return {
        "message": f"Initial contract drafted successfully, favoring {company_name}. Consult a legal professional for compliance.",
        "sections": sections,
        "details": details,
        "doc_type": doc_type,
        "company_name": company_name,
        "contract_thread_id": contract_thread.id
    }

def edit_section_endpoint(index, sections, contract_details, doc_type, company_name, changes, contract_thread_id):
    agent = initialize_agent()
    return edit_section(index, sections, contract_details, doc_type, agent, company_name, changes, contract_thread_id)

def edit_whole_contract_endpoint(sections, contract_details, doc_type, company_name, global_changes, contract_thread_id):
    agent = initialize_agent()
    response = edit_whole_contract(sections, contract_details, doc_type, agent, company_name, global_changes, contract_thread_id)
    
    # Format the response for display (only revised_sections)
    formatted_response = {
        "message": response["message"],
        "contract_display": {
            "edited_contract": "\n\n".join(f"{sec['section']}\n{sec['content']}" for sec in response["revised_sections"])
        },
        "revised_sections": response["revised_sections"]
    }
    return formatted_response

if __name__ == "__main__":
    import nltk
    nltk.download('punkt')
    sample_reference = """
    SERVICE AGREEMENT
    This SERVICE AGREEMENT is made on this 1st day of January, 20XX between
    ABC Corp, a company located at 123 Main St, New York, NY (hereinafter "Client") of the FIRST PART
    And
    XYZ Services, a company located at 456 Service Rd, Boston, MA (hereinafter "Provider") of the SECOND PART;
    1. SERVICES
    1.1 Provider shall deliver consulting services as specified in Schedule A.
    2. PAYMENT
    2.1 Client shall pay Provider a fee of $10,000 monthly.
    """
    result = lincoln_contract_scenario(
        doc_type="Service Agreement",
        initial_details="parties=TechCorp and SoftInc, effective_date=2025-01-01, jurisdiction=USA",
        reference_contract=sample_reference
    )
    print("\nInitial Draft:")
    for sec in result["sections"]:
        print(f"{sec['section']}\n{sec['content']}\n")

    # Simulate editing the whole contract
    edited_result = edit_whole_contract_endpoint(
        sections=result["sections"],
        contract_details=result["details"],
        doc_type=result["doc_type"],
        company_name=result["company_name"],
        global_changes="Enhance clarity and add protective clauses for TechCorp",
        contract_thread_id=result["contract_thread_id"]
    )
    print("\nEdited Contract Output:")
    print("### New Edited Contract")
    print(edited_result["contract_display"]["edited_contract"])