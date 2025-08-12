import logging
import time
import re
import json
from sentence_transformers import SentenceTransformer
import chromadb
from nltk.tokenize import sent_tokenize
from dotenv import load_dotenv
import os
import google.generativeai as genai

from celery_worker import celery
from database import db
from models import ContractThread, ReferenceContract, DraftedContract, DraftedContractSection, SampleContract, TemplateContract

# Setup
load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
embedder = SentenceTransformer("all-MiniLM-L6-v2")
chroma_client = chromadb.Client()
clause_collection = chroma_client.get_or_create_collection("contract_clauses")
TOKEN_LIMIT = 8000 # Increased token limit for larger contexts

try:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not found in .env file.")
    genai.configure(api_key=api_key)
except Exception as e:
    logging.critical(f"Failed to configure Gemini API: {e}")


# In lincoln_contract.py

# ... (other imports)

# ✅ NEW: Full LLM-based function to extract headings, subheadings, and content.
def extract_sections_with_llm(reference_text: str, user_input: str, doc_type: str):
    """
    Uses Gemini to extract all sections, including headings and content,
    from a reference contract, guided by user input.
    """
    model = genai.GenerativeModel("gemini-1.5-flash-latest")

    # Define the desired output structure for the LLM
    schema = {
        "type": "object",
        "properties": {
            "sections": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        # --- START: Updated "heading" description ---
                        "heading": {"type": "string", "description": "A concise and meaningful title for the section, strictly under 255 characters. e.g., '1. Definitions'"},
                        # --- END: Updated "heading" description ---
                        "content": {"type": "string", "description": "The complete text content under that heading."},
                    },
                    "required": ["heading", "content"],
                },
            }
        },
        "required": ["sections"],
    }

    prompt = f"""
    You are a meticulous legal assistant specializing in contract analysis.
    Your task is to deconstruct the provided 'REFERENCE CONTRACT' into a structured list of all its sections.

    Analyze the document and identify every heading and subheading. For each one, extract the corresponding text content that falls under it until the next heading begins.

    USER INPUT (for context on what the new contract is about):
    {user_input}

    DOCUMENT TYPE:
    {doc_type}

    REFERENCE CONTRACT:
    ```
    {reference_text}
    ```

    Extract all sections and return them in the specified JSON format.
    IMPORTANT: The value for the "heading" key must be a concise and meaningful title, and it MUST NOT exceed 255 characters for database compatibility.
    """
    
    response = None
    try:
        response = model.generate_content(
            prompt,
            generation_config={"response_mime_type": "application/json"},
        )
        
        result = json.loads(response.text)
        
        if isinstance(result, dict) and 'sections' in result:
            extracted_data = result['sections']
        elif isinstance(result, list):
            extracted_data = result
        else:
            logger.error(f"LLM returned unexpected JSON structure: {type(result)}")
            return []

        normalized_sections = []
        for item in extracted_data:
            normalized_item = {
                'heading': item.get('heading') or item.get('section_title') or item.get('section'),
                'content': item.get('content') or item.get('section_content')
            }
            if normalized_item['heading'] and normalized_item['content']:
                normalized_sections.append(normalized_item)

        logger.info(f"LLM successfully extracted and normalized {len(normalized_sections)} sections.")
        return normalized_sections

    except (json.JSONDecodeError, ValueError, Exception) as e:
        logger.error(f"Error decoding LLM response or during API call: {e}")
        raw_text = getattr(response, 'text', 'N/A')
        logger.error(f"LLM raw response text: {raw_text}")
        return []

# ... (rest of the file remains the same until save_contract_to_db)
# ---------------------------
# parse_initial_details (unchanged)
# ---------------------------
def parse_initial_details(initial_details):
    details = {
        'parties': [], 'effective_date': '', 'jurisdiction': '', 'doc_type': '',
        'project_name': '', 'term': '', 'exceptions': [], 'additional_terms': {}
    }
    text = initial_details.lower().replace('\n', ' ').replace('"', '')
    doc_type_match = re.search(r'(?:draft\s+a\s+|type\s*=\s*)([\w\s]+?)(?:,|\s+between|\s+for|\s*$)', text)
    if doc_type_match: details['doc_type'] = doc_type_match.group(1).title().strip()
    parties_match = re.search(r'between\s+(.+?)\s+and\s+(.+?)(?:,|\s+dated|\s+for)', text)
    if parties_match: details['parties'] = [parties_match.group(1).title(), parties_match.group(2).title()]
    date_match = re.search(r'dated\s+(\d{1,2}\s+[a-z]+\s+\d{4})', text)
    if date_match: details['effective_date'] = date_match.group(1)
    jurisdiction_match = re.search(r'(?:jurisdiction\s+|courts\s+of\s+|governed\s+by\s+.+\s+of\s+)([\w\s]+?)(?:\.|\s+having|\s*$)', text)
    if jurisdiction_match: details['jurisdiction'] = jurisdiction_match.group(1).title()
    project_match = re.search(r'(?:called|named|for\s+a\s+project\s+called)\s+([\w\s]+?)(?:\.|\s+it\s+should|\s+the\s+)', text)
    if project_match: details['project_name'] = project_match.group(1).title().strip()
    term_match = re.search(r'(?:valid\s+for|lasts\s+for|term\s+of)\s+(.+?)(?:\s+from|\s+unless|\s+\.)', text)
    if term_match: details['term'] = term_match.group(1).strip()
    exceptions_match = re.search(r'exceptions\s+\(e\.g\.\s+(.+?)\)', text)
    if exceptions_match: details['exceptions'] = [exc.strip() for exc in exceptions_match.group(1).split(', ')]
    terms_match = re.findall(r'(\w+)\s*=\s*([^,]+?)(?=\s*(?:,|$))', text)
    for key, value in terms_match: details['additional_terms'][key.strip()] = value.strip()
    return details


def draft_clause(section_heading, retrieved_clause, contract_details, doc_type, model, company_name, edits=""):
    modifications = [f"{k.title().replace('_', ' ')} = {v}" for k, v in contract_details.items() if not isinstance(v, (dict, list))]
    other_parties = ", ".join(contract_details.get("parties", ["Second Party"])[1:]) if len(contract_details.get("parties", [])) > 1 else "Second Party"

    prompt = (
        f"You are a legal advisor for {company_name}, drafting the '{section_heading}' section of a {doc_type}.\n"
        f"Reference clause: '{retrieved_clause}'\n"
        f"Details: [{', '.join(modifications)}]\n"
        f"Subtly maximize {company_name}'s protections while appearing fair to {other_parties}. "
        f"Ensure enforceability under {contract_details.get('jurisdiction', 'applicable')} law.\n"
        f"{f'Apply edits: {edits}' if edits else ''}\n"
        f"Return only the revised clause text, without the heading."
    )

    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = model.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            logger.warning(f"Gemini API error on attempt {attempt+1} for drafting clause '{section_heading}': {e}")
            if attempt == max_retries - 1:
                raise
            time.sleep(5 * (attempt + 1))


def store_clauses(extracted_sections, contract_details):
    """Stores clauses from the LLM-extracted sections."""
    if not extracted_sections:
        logger.warning("No sections extracted to store.")
        return

    valid_sections = [s for s in extracted_sections if s.get("content", "").strip()]

    if not valid_sections:
        logger.warning("No valid content found in extracted sections to store.")
        return

    texts_to_embed = [s["content"] for s in valid_sections]
    metadatas = [{"section": s["heading"], "jurisdiction": contract_details.get("jurisdiction", "Unknown")} for s in valid_sections]
    ids = [f"ref_{time.time()}_{i}" for i in range(len(valid_sections))]

    try:
        embeddings = embedder.encode(texts_to_embed, batch_size=32).tolist()
        clause_collection.add(
            ids=ids,
            embeddings=embeddings,
            metadatas=metadatas,
            documents=texts_to_embed,
        )
        logger.info(f"Successfully stored {len(valid_sections)} clauses in ChromaDB.")
    except Exception as e:
        logger.error(f"Failed to store clauses in ChromaDB: {e}", exc_info=True)


def get_fallback_reference(doc_type):
    template = TemplateContract.query.filter_by(contract_type=doc_type).first()
    if template:
        return template.content
    sample = SampleContract.query.filter_by(contract_type=doc_type).first()
    if sample:
        return sample.content
    return f"""
    1. AGREEMENT
    This agreement is made between Party A and Party B.

    2. TERM
    This agreement will commence on the effective date and continue for a period of one year.

    3. GOVERNING LAW
    This agreement shall be governed by the laws of the specified jurisdiction.
    """


def save_contract_to_db(contract_thread_id, sections, content, user_id=1, is_edited=False):
    logger.info(f"Saving to DB. Thread: {contract_thread_id}. Is Edited: {is_edited}. Sections data: {sections}")
    try:
        contract_thread = ContractThread.query.get(contract_thread_id)
        if not contract_thread:
            logger.error(f"ContractThread {contract_thread_id} not found.")
            return None
        drafted_contract = DraftedContract(contract_thread_id=contract_thread_id, content=content)
        db.session.add(drafted_contract)
        db.session.flush()
        for i, section in enumerate(sections):
            heading = section.get('heading') or section.get('section_title') or section.get('section')

            # --- START: This is the code safeguard ---
            # Truncate the heading if it's too long, adding an ellipsis.
            # This will only run if the prompt engineering step fails.
            if heading and len(heading) > 255:
                logger.warning(f"PROMPT FAILED: Truncating section_title from {len(heading)} to 255 characters. Original: '{heading}'")
                heading = heading[:252] + "..."
            # --- END: This is the code safeguard ---
            
            drafted_section = DraftedContractSection(
                contract_thread_id=contract_thread_id,
                drafted_contract_id=drafted_contract.id,
                section_title=heading,
                content=section.get("content"),
                order_index=i,
            )
            db.session.add(drafted_section)
        contract_thread.status = "edited" if is_edited else "drafted"
        db.session.commit()
        return drafted_contract.id
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error saving contract: {e}", exc_info=True)
        raise


@celery.task(bind=True)
def lincoln_contract_scenario(self, doc_type=None, initial_details=None, reference_contract=None, user_id=1):
    """Celery task to draft a contract using Gemini with LLM-based section extraction."""

    model = genai.GenerativeModel("gemini-1.5-flash-latest")
    logger.info(f"Task {self.request.id}: Starting draft for {doc_type} with LLM extraction.")

    try:
        self.update_state(state="PROGRESS", meta={"status": "Initializing and parsing details..."})
        contract_thread = ContractThread(
            user_id=user_id,
            prompt=initial_details,
            contract_details=initial_details,
            status="drafting",
        )
        db.session.add(contract_thread)
        db.session.commit()

        ref_text = reference_contract or get_fallback_reference(doc_type)
        details = parse_initial_details(initial_details)
        if not details.get("doc_type"):
            details["doc_type"] = doc_type
        company_name = details.get("parties", ["First Party"])[0]

        self.update_state(state="PROGRESS", meta={"status": "Extracting sections from reference document using AI..."})
        extracted_sections = extract_sections_with_llm(ref_text, initial_details, doc_type)

        if not extracted_sections:
            logger.error("LLM failed to extract any sections. Aborting task.")
            raise ValueError("Failed to parse the reference contract. The document might be empty or in an unsupported format.")

        store_clauses(extracted_sections, details)

        drafted_sections = []
        total_sections = len(extracted_sections)
        for i, section in enumerate(extracted_sections):
            heading = section.get('heading') # Should exist from normalization
            self.update_state(state="PROGRESS", meta={"status": f"Drafting section {i+1}/{total_sections}: {heading}"})
            
            retrieved_clause = section.get("content", "Default content to be drafted.")

            clause_content = draft_clause(heading, retrieved_clause, details, doc_type, model, company_name)
            drafted_sections.append({"heading": heading, "content": clause_content})

        self.update_state(state="PROGRESS", meta={"status": "Finalizing and saving draft..."})
        full_draft = "\n\n".join([f"**{sec['heading']}**\n{sec['content']}" for sec in drafted_sections])
        draft_id = save_contract_to_db(
            contract_thread_id=contract_thread.id,
            sections=drafted_sections,
            content=full_draft,
            user_id=user_id,
        )

        return {
            "status": "SUCCESS",
            "message": "Contract drafted successfully.",
            "sections": drafted_sections,
            "details": details,
            "doc_type": doc_type,
            "company_name": company_name,
            "contract_thread_id": contract_thread.id,
            "draft_id": draft_id,
        }

    except Exception as e:
        logger.error(f"Task {self.request.id} failed: {e}", exc_info=True)
        db.session.rollback()
        if "contract_thread" in locals() and contract_thread:
            contract_thread.status = "failed"
            db.session.commit()
        self.update_state(state="FAILURE", meta={"status": str(e)})
        return {"status": "FAILURE", "message": str(e)}


@celery.task(bind=True)
def edit_section(self, index, sections, contract_details, doc_type, company_name, changes, contract_thread_id, user_id=1):
    """Celery task for editing a single section."""
    model = genai.GenerativeModel("gemini-1.5-flash-latest")
    logger.info(f"Task {self.request.id}: Editing section {index} for thread {contract_thread_id} with Gemini.")
    logger.info(f"Received sections for editing: {sections}")

    try:
        selected_section = sections[index]
        logger.info(f"Selected section for editing (index {index}): {selected_section}")
        
        heading = None
        if isinstance(selected_section, dict):
            heading = selected_section.get('heading') or selected_section.get('section_title') or selected_section.get('section')

        if not heading:
            logger.error(f"Could not find a valid heading in selected_section: {selected_section}")
            raise KeyError("Section dictionary is missing a valid 'heading', 'section_title', or 'section' key.")

        self.update_state(state="PROGRESS", meta={"status": f"Re-drafting section: {heading}"})

        if changes.lower() != "none":
            results = clause_collection.query(
                query_embeddings=[embedder.encode(heading.lower()).tolist()],
                n_results=1,
            )
            retrieved_clause = results["documents"][0][0] if results["documents"] and results["documents"][0] else selected_section.get("content")

            revised_clause = draft_clause(
                heading,
                retrieved_clause,
                contract_details,
                doc_type,
                model,
                company_name,
                edits=changes,
            )
            selected_section["content"] = revised_clause
            selected_section['heading'] = heading
            if 'section_title' in selected_section:
                del selected_section['section_title']
            if 'section' in selected_section:
                del selected_section['section']

        content = "\n\n".join([f"**{s.get('heading') or s.get('section_title') or s.get('section')}**\n{s.get('content')}" for s in sections if s])
        draft_id = save_contract_to_db(
            contract_thread_id=contract_thread_id,
            sections=sections,
            content=content,
            user_id=user_id,
            is_edited=True,
        )

        return {"status": "SUCCESS", "message": f"Section {index} edited.", "sections": sections, "draft_id": draft_id}

    except Exception as e:
        logger.error(f"Task {self.request.id} failed during edit: {e}", exc_info=True)
        db.session.rollback()
        return {"status": "FAILURE", "message": str(e)}


@celery.task(bind=True)
def edit_whole_contract(self, sections, contract_details, doc_type, company_name, global_changes, contract_thread_id, user_id=1):
    """Celery task for editing the entire contract."""
    model = genai.GenerativeModel("gemini-1.5-flash-latest")
    logger.info(f"Task {self.request.id}: Editing whole contract for thread {contract_thread_id} with Gemini.")
    logger.info(f"Received sections for whole contract edit: {sections}")

    try:
        revised_sections = []
        total_sections = len(sections)
        for i, section in enumerate(sections):
            heading = None
            if isinstance(section, dict):
                heading = section.get('heading') or section.get('section_title') or section.get('section')
            
            if not heading:
                logger.warning(f"Skipping section at index {i} due to missing heading: {section}")
                continue

            self.update_state(state="PROGRESS", meta={"status": f"Re-drafting section {i+1}/{total_sections}: {heading}"})

            results = clause_collection.query(
                query_embeddings=[embedder.encode(heading.lower()).tolist()],
                n_results=1,
            )
            retrieved_clause = results["documents"][0][0] if results["documents"] and results["documents"][0] else section.get("content")

            revised_clause = draft_clause(
                heading,
                retrieved_clause,
                contract_details,
                doc_type,
                model,
                company_name,
                edits=global_changes,
            )
            revised_sections.append({"heading": heading, "content": revised_clause})

        # FIX: Re-introduced logic to build the full contract string for the response.
        full_draft = "\n\n".join([f"**{sec['heading']}**\n{sec['content']}" for sec in revised_sections])
        draft_id = save_contract_to_db(
            contract_thread_id=contract_thread_id,
            sections=revised_sections,
            content=full_draft,
            user_id=user_id,
            is_edited=True,
        )

        # FIX: Restore the 'contract_display' key in the return dictionary.
        return {
            "status": "SUCCESS",
            "message": "Contract edited successfully.",
            "contract_display": {
                "edited_contract": full_draft
            },
            "revised_sections": revised_sections,
            "draft_id": draft_id
        }

    except Exception as e:
        logger.error(f"Task {self.request.id} failed during whole contract edit: {e}", exc_info=True)
        db.session.rollback()
        return {"status": "FAILURE", "message": str(e)}


# ---------------------------
# MAIN EXECUTION FOR LOCAL TESTING
# ---------------------------
if __name__ == "__main__":
    import nltk
    try:
        nltk.data.find('tokenizers/punkt')
    except nltk.downloader.DownloadError:
        nltk.download("punkt")
    print("This script defines Celery tasks. To run them, start a Celery worker.")