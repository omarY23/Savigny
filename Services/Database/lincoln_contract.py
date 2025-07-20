import logging
import time
import re
import json
from sentence_transformers import SentenceTransformer
import chromadb
from nltk.tokenize import sent_tokenize
from dotenv import load_dotenv
from phi.agent import Agent
from phi.model.groq import Groq
import os

from celery_worker import celery
from database import db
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
    """Initialize Groq's LLaMA model agent."""
    return Agent(
        model=Groq(
            id="llama-3.3-70b-versatile",
            api_key=os.getenv("GROQ_API_KEY"),
            temperature=0.7,
            max_tokens=4000
        )
    )

def parse_initial_details(initial_details):
    """
    Parse initial details into a structured dictionary for any contract type.
    Extracts common contract fields dynamically.
    """
    details = {
        'parties': [],
        'effective_date': '',
        'jurisdiction': '',
        'doc_type': '',
        'project_name': '',
        'term': '',
        'exceptions': [],
        'additional_terms': {}
    }
    
    # Normalize input
    text = initial_details.lower().replace('\n', ' ').replace('"', '')
    
    # Extract doc_type
    doc_type_match = re.search(r'(?:draft\s+a\s+|type\s*=\s*)([\w\s]+?)(?:,|\s+between|\s+for|\s*$)', text)
    if doc_type_match:
        details['doc_type'] = doc_type_match.group(1).title().strip()
    
    # Extract parties
    parties_match = re.search(r'between\s+(.+?),\s*(?:a|an)\s+.+?,\s*and\s+(.+?)(?:,|\s+dated|\s+for)', text)
    if parties_match:
        details['parties'] = [parties_match.group(1).title(), parties_match.group(2).title()]
    else:
        parties_match = re.search(r'between\s+(.+?)\s+and\s+(.+?)(?:,|\s+dated|\s+for)', text)
        if parties_match:
            details['parties'] = [parties_match.group(1).title(), parties_match.group(2).title()]
    
    # Extract effective_date
    date_match = re.search(r'dated\s+(\d{1,2}\s+[a-z]+\s+\d{4})', text)
    if date_match:
        details['effective_date'] = date_match.group(1)
    
    # Extract jurisdiction
    jurisdiction_match = re.search(r'(?:jurisdiction\s+|courts\s+of\s+|governed\s+by\s+.+\s+of\s+)([\w\s]+?)(?:\.|\s+having|\s*$)', text)
    if jurisdiction_match:
        details['jurisdiction'] = jurisdiction_match.group(1).title()
    
    # Extract project_name
    project_match = re.search(r'(?:called|named|for\s+a\s+project\s+called)\s+([\w\s]+?)(?:\.|\s+it\s+should|\s+the\s+)', text)
    if project_match:
        details['project_name'] = project_match.group(1).title().strip()
    
    # Extract term
    term_match = re.search(r'(?:valid\s+for|lasts\s+for|term\s+of)\s+(.+?)(?:\s+from|\s+unless|\s+\.)', text)
    if term_match:
        details['term'] = term_match.group(1).strip()
    
    # Extract exceptions
    exceptions_match = re.search(r'exceptions\s+\(e\.g\.\s+(.+?)\)', text)
    if exceptions_match:
        exceptions = exceptions_match.group(1).split(', ')
        details['exceptions'] = [exc.strip() for exc in exceptions]
    
    # Capture additional terms as key-value pairs
    terms_match = re.findall(r'(\w+)\s*=\s*([^,]+?)(?=\s*(?:,|$))', text)
    for key, value in terms_match:
        details['additional_terms'][key.strip()] = value.strip()
    
    logger.debug(f"Parsed details: {details}")
    return details

def infer_template_from_reference(text):
    """
    Dynamically infer section headings from a reference contract.
    Uses agent-based extraction with improved regex fallback.
    """
    agent = initialize_agent()
    template = []
    
    # Updated regex patterns to capture diverse section formats
    section_patterns = [
        r'^\d+\.\s*[A-Za-z\s]+$',  # e.g., "1. Definitions"
        r'^\d+\s*[A-Za-z\s]+$',  # e.g., "1 CONFIDENTIALITY"
        r'^[A-Z][A-Za-z\s]+$',  # e.g., "Scope of the Agreement"
        r'^[A-Z\s]+$',  # e.g., "TERM"
        r'^(Article|Section|Clause)\s+\d+[A-Za-z\s]*$',  # e.g., "Article 1"
        r'^[A-Z][A-Za-z\s]+\s*[:-]\s*[A-Za-z\s]*$'  # e.g., "In this agreement:"
    ]
    
    def is_non_section(sent_text, line_index, total_lines):
        sent_text = sent_text.strip()
        if not sent_text:
            return True
        if re.match(r'^\s*[-*+=~#]\s*$', sent_text):
            return True
        if line_index < 5 and len(sent_text.split()) <= 5 and sent_text.isupper() and not any(re.match(p, sent_text, re.IGNORECASE) for p in section_patterns):
            return True
        if line_index > total_lines * 0.8 and (
            re.search(r'(sign|execute|witness|signature|by|name|title|designation|_+)', sent_text, re.IGNORECASE) or
            "_" in sent_text
        ):
            return True
        if len(sent_text.split()) > 20 or len(sent_tokenize(sent_text)) > 1:
            return True
        return False
    
    def sanitize_text(input_text):
        return (input_text
                .replace("{", "{{")
                .replace("}", "}}")
                .replace("%", "%%")
                .replace("\r", " ")
                .replace("\t", " ")
                .replace("'", "''"))
    
    # Improved chunking to avoid splitting section headings
    max_input_length = 4000
    lines = text.split('\n')
    total_lines = len(lines)
    chunks = []
    current_chunk = ""
    i = 0
    while i < len(lines):
        line = lines[i]
        # Check if line is a potential section heading
        is_section = any(re.match(pattern, line.strip(), re.IGNORECASE) for pattern in section_patterns)
        if is_section and current_chunk:
            chunks.append(current_chunk)
            current_chunk = line + "\n"
            i += 1
            continue
        if len(current_chunk) + len(line) + 1 <= max_input_length:
            current_chunk += line + "\n"
            i += 1
        else:
            chunks.append(current_chunk)
            current_chunk = ""
            # Backtrack to include potential section heading in next chunk
            if i > 0 and any(re.match(pattern, lines[i-1].strip(), re.IGNORECASE) for pattern in section_patterns):
                i -= 1
                current_chunk = lines[i] + "\n"
                i += 1
    if current_chunk:
        chunks.append(current_chunk)
    
    logger.debug(f"Split text into {len(chunks)} chunks")
    
    prompt_extract = (
        "You are a legal document expert tasked with identifying section headings in a contract.\n"
        "Text chunk:\n{sanitized_text}\n\n"
        "Extract all section headings (e.g., '1. Definitions', 'TERM', 'Scope of the Agreement').\n"
        "Headings may:\n"
        "- Start with a number (e.g., '1.', '2.').\n"
        "- Be in all-caps (e.g., 'TERM').\n"
        "- Use title case (e.g., 'Scope of the Agreement').\n"
        "- Include 'Article', 'Section', or 'Clause'.\n"
        "- Be standalone lines or followed by a colon.\n"
        "Ignore:\n"
        "- Document titles (short, all-caps, at start).\n"
        "- Signature blocks (end, with 'sign,' 'witness,' '___').\n"
        "- Paragraphs, preambles, or numbered clauses (e.g., '(i)', '(ii)').\n"
        "For each heading, provide the clause type (lowercase, spaces to underscores, no punctuation).\n"
        "Return a JSON list: [{\"section\": \"1. Definitions\", \"clause_type\": \"definitions\"}, ...]\n"
        "Return only the list, no explanations."
    )
    
    for i, chunk in enumerate(chunks):
        sanitized_chunk = sanitize_text(chunk)
        formatted_prompt = prompt_extract.replace("{sanitized_text}", sanitized_chunk)
        logger.debug(f"Agent prompt chunk {i+1}: {formatted_prompt[:500]}...")
        
        try:
            response = agent.run(formatted_prompt)
            agent_template = json.loads(response.content)
            if isinstance(agent_template, list):
                template.extend(agent_template)
            else:
                logger.warning(f"Invalid agent response for chunk {i+1}: {response.content}")
        except Exception as e:
            logger.error(f"Agent error for chunk {i+1}: {str(e)}. Using regex.")
            sentences = sent_tokenize(chunk)
            for j, sent in enumerate(sentences):
                sent_text = sent.strip()
                if not sent_text:
                    continue
                line_index = i * max_input_length // len(lines) + j
                if not is_non_section(sent_text, line_index, total_lines):
                    section_name = sent_text
                    clause_type = (section_name.lower()
                                  .replace(" ", "_")
                                  .replace(".", "")
                                  .replace(":", "")
                                  .replace("-", "_"))
                    template.append({"section": section_name, "clause_type": clause_type})
        time.sleep(1)
        

    
    # Deduplicate while preserving all unique sections
    unique_template = []
    seen_sections = set()
    for item in template:
        section_name = item["section"]
        if not is_non_section(section_name, 0, total_lines) and section_name not in seen_sections:
            seen_sections.add(section_name)
            unique_template.append(item)
    
    # If template is empty or too short, use fallback
    if len(unique_template) < 2:
        logger.warning("Insufficient sections detected. Using fallback template.")
        unique_template = [
            {"section": "1. Definitions", "clause_type": "definitions"},
            {"section": "2. Scope", "clause_type": "scope"},
            {"section": "3. Obligations", "clause_type": "obligations"},
            {"section": "4. Term", "clause_type": "term"},
            {"section": "5. Dispute Resolution", "clause_type": "dispute_resolution"},
            {"section": "6. Governing Law", "clause_type": "governing_law"},
            {"section": "7. Entire Agreement", "clause_type": "entire_agreement"},
            {"section": "8. Severability", "clause_type": "severability"}
        ]
    
    logger.debug(f"Final inferred template: {unique_template}")
    return unique_template

def chunk_document(text, template):
    """
    Chunk reference document into clauses based on inferred sections.
    Returns a dictionary mapping section titles to their content.
    """
    clauses = {}
    current_section = None
    current_content = []
    
    # Normalize template sections for matching
    section_titles = [item["section"].strip() for item in template]
    
    for line in text.split('\n'):
        line = line.strip()
        if not line:
            continue
        if line in section_titles:
            if current_section and current_content:
                clauses[current_section] = " ".join(current_content).strip()
                current_content = []
            current_section = line
        elif current_section:
            current_content.append(line)
    
    if current_section and current_content:
        clauses[current_section] = " ".join(current_content).strip()
    
    return clauses

def store_clauses(clauses, contract_details):
    """Store clauses in ChromaDB."""
    tagged_clauses = []
    for i, (section, text) in enumerate(clauses.items()):
        metadata = {"section": section, "jurisdiction": contract_details.get("jurisdiction", "Unknown")}
        tagged_clauses.append({"text": text, "metadata": metadata})
    
    embeddings = embedder.encode([c["text"] for c in tagged_clauses], batch_size=32).tolist()
    clause_collection.add(
        ids=[f"ref_{c['metadata']['section']}_{i}" for i, c in enumerate(tagged_clauses)],
        embeddings=embeddings,
        metadatas=[c["metadata"] for c in tagged_clauses],
        documents=[c["text"] for c in tagged_clauses]
    )
    return tagged_clauses

def draft_clause(section, retrieved_clause, contract_details, doc_type, agent, company_name, edits=""):
    """Draft a clause using the agent, tailored to the contract type and details."""
    modifications = []
    for key, value in contract_details.items():
        if key == 'additional_terms':
            for k, v in value.items():
                modifications.append(f"{k.title()} = {v}")
        elif isinstance(value, list):
            modifications.append(f"{key.title()} = {', '.join(value)}")
        else:
            modifications.append(f"{key.title().replace('_', ' ')} = {value}")
    
    other_parties = ", ".join(contract_details.get("parties", ["Second Party"])[1:]) if len(contract_details.get("parties", [])) > 1 else "Second Party"
    
    prompt = (
        f"You are a legal advisor for {company_name}, drafting the '{section['section']}' section of a {doc_type}.\n"
        f"Use this reference clause as inspiration (do NOT copy verbatim): '{retrieved_clause}'\n"
        f"Apply these details: [{', '.join(modifications)}]\n\n"
        f"Maximize {company_name}'s protections subtly, appearing fair to {other_parties}. Consider:\n"
        f"- Broadening {company_name}'s rights (e.g., oversight, termination).\n"
        f"- Adding protections (e.g., indemnities, notifications).\n"
        f"- Framing as mutual or standard.\n"
        f"- Ensuring enforceability under {contract_details.get('jurisdiction', 'applicable')} law.\n"
        f"{f'Apply edits: {edits}' if edits else ''}\n"
        f"Return only the clause text."
    )
    
    max_retries = 5
    retry_delay = 10
    for attempt in range(max_retries):
        try:
            response = agent.run(prompt)
            return response.content.strip()
        except Exception as e:
            if "429" in str(e) or "rate limit" in str(e).lower():
                if attempt == max_retries - 1:
                    logger.error("Max retries reached due to rate limits.")
                    raise
                logger.warning(f"Rate limit hit. Retrying in {retry_delay}s (attempt {attempt + 1}/{max_retries})...")
                time.sleep(retry_delay)
                retry_delay += 5
            else:
                logger.error(f"Error drafting clause {section['section']}: {str(e)}")
                raise

def get_fallback_reference(doc_type):
    """Return a fallback reference contract."""
    template = TemplateContract.query.filter_by(contract_type=doc_type).first()
    if template:
        return template.content
    sample = SampleContract.query.filter_by(contract_type=doc_type).first()
    if sample:
        return sample.content
    return (
        f"{doc_type.upper()}\n"
        f"This {doc_type} is made on 1 January, 20XX between\n"
        f"Party A and Party B;\n"
        f"1. Definitions\nDefinitions apply as agreed.\n"
        f"2. Scope\nParties agree to terms herein.\n"
        f"3. Term\nEffective for 2 years."
    )

def save_contract_to_db(contract_thread_id, sections, content, user_id=1, is_edited=False):
    """Saves a drafted contract and its sections to the database."""
    try:
        contract_thread = ContractThread.query.get(contract_thread_id)
        if not contract_thread:
            # This case should ideally be handled before calling the task
            logger.error(f"ContractThread with id {contract_thread_id} not found.")
            return None

        drafted_contract = DraftedContract(
            contract_thread_id=contract_thread_id,
            content=content
        )
        db.session.add(drafted_contract)
        db.session.flush()

        for i, section in enumerate(sections):
            drafted_section = DraftedContractSection(
                contract_thread_id=contract_thread_id,
                drafted_contract_id=drafted_contract.id,
                section_title=section['section'],
                content=section['content'],
                order_index=i
            )
            db.session.add(drafted_section)

        if is_edited:
            contract_thread.status = "edited"
        else:
            contract_thread.status = "drafted"
        
        db.session.commit()
        logger.info(f"Successfully saved draft {drafted_contract.id} for thread {contract_thread_id}")
        return drafted_contract.id
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error saving contract to DB for thread {contract_thread_id}: {e}", exc_info=True)
        raise

@celery.task(bind=True)
def lincoln_contract_scenario(self, doc_type=None, initial_details=None, reference_contract=None, user_id=1):
    """Celery task to draft a contract following the pipeline."""
    agent = initialize_agent()
    logger.info(f"Task {self.request.id}: Drafting {doc_type} with Groq's LLaMA model.")
    
    if not doc_type or not initial_details:
        return {"status": "FAILURE", "message": "Missing doc_type or initial_details"}

    try:
        # Step 0: Create and save the initial thread
        self.update_state(state='PROGRESS', meta={'status': 'Initializing contract thread...'})
        contract_thread = ContractThread(
            user_id=user_id,
            prompt=initial_details,
            contract_details=initial_details,
            status="drafting"
        )
        db.session.add(contract_thread)
        db.session.commit()

        ref_text = reference_contract if reference_contract else get_fallback_reference(doc_type)
        
        if reference_contract:
            ref_contract_db = ReferenceContract(
                contract_thread_id=contract_thread.id,
                content=reference_contract
            )
            db.session.add(ref_contract_db)
            db.session.commit()

        details = parse_initial_details(initial_details)
        if not details.get('doc_type'):
            details['doc_type'] = doc_type
        
        company_name = details.get("parties", ["First Party"])[0]
        logger.info(f"Task {self.request.id}: Advising {company_name}. Reference tokens: {len(ref_text.split()) * 1.3:.0f}.")
        
        self.update_state(state='PROGRESS', meta={'status': 'Inferring sections from reference...'})
        template = infer_template_from_reference(ref_text)
        
        self.update_state(state='PROGRESS', meta={'status': 'Chunking document and storing clauses...'})
        clauses = chunk_document(ref_text, template)
        store_clauses(clauses, details)
        
        self.update_state(state='PROGRESS', meta={'status': 'Drafting individual sections...'})
        sections = []
        for i, section in enumerate(template):
            self.update_state(state='PROGRESS', meta={'status': f'Drafting section {i+1}/{len(template)}: {section["section"]}'})
            retrieved_clause = clauses.get(section["section"], "Default content.")
            clause = draft_clause(section, retrieved_clause, details, doc_type, agent, company_name)
            sections.append({"section": section['section'], "content": clause})
        
        self.update_state(state='PROGRESS', meta={'status': 'Constructing and saving final draft...'})
        preamble = (
            f"{doc_type.upper()}\n\n"
            f"THIS {doc_type.upper()} is made on {details.get('effective_date', 'the date of execution')} "
            f"between {details.get('parties', ['First Party'])[0]}, "
            f"with its registered office in {details.get('jurisdiction', 'Unknown')} (“Party A”), "
            f"and {details.get('parties', ['Second Party'])[1] if len(details.get('parties', [])) > 1 else 'Second Party'}, "
            f"with its registered office in {details.get('jurisdiction', 'Unknown')} (“Party B”), "
            f"collectively the “Parties.”"
        )
        sections_text = '\n\n'.join(f"{sec['section']}\n{sec['content']}" for sec in sections)
        signature_block = (
            f"IN WITNESS WHEREOF, the Parties have executed this {doc_type} as of the date first written above.\n\n"
            f"For {details.get('parties', ['First Party'])[0]}: ____________________\n(Signature, Name, Designation)\n\n"
            f"For {details.get('parties', ['Second Party'])[1] if len(details.get('parties', [])) > 1 else 'Second Party'}: ____________________\n(Signature, Name, Designation)\n\n"
            f"Witnesses:\n1. ____________________\n2. ____________________"
        )
        full_draft = f"{preamble}\n\n{sections_text}\n\n{signature_block}"
        
        draft_id = save_contract_to_db(
            contract_thread_id=contract_thread.id,
            sections=sections,
            content=full_draft,
            user_id=user_id,
            is_edited=False
        )

        return {
            "status": "SUCCESS",
            "message": f"Contract drafted successfully, favoring {company_name}. Consult a legal professional.",
            "sections": sections,
            "details": details,
            "doc_type": doc_type,
            "company_name": company_name,
            "contract_thread_id": contract_thread.id,
            "draft_id": draft_id
        }
    except Exception as e:
        logger.error(f"Task {self.request.id} failed: {e}", exc_info=True)
        db.session.rollback()
        # Ensure thread status is updated on failure
        if 'contract_thread' in locals() and contract_thread:
            contract_thread.status = "failed"
            db.session.commit()
        return {"status": "FAILURE", "message": str(e)}

@celery.task(bind=True)
def edit_section(self, index, sections, contract_details, doc_type, company_name, changes, contract_thread_id, user_id=1):
    """Celery task for editing a single section."""
    agent = initialize_agent()
    logger.info(f"Task {self.request.id}: Editing section {index} for contract thread {contract_thread_id}")
    self.update_state(state='PROGRESS', meta={'status': f'Re-drafting section {index}...' })
    
    try:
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
            sections[index]["content"] = revised_clause

        self.update_state(state='PROGRESS', meta={'status': 'Saving edited section...'})
        content = "\n\n".join([f"{sec['section']}\n{sec['content']}" for sec in sections])
        draft_id = save_contract_to_db(
            contract_thread_id=contract_thread_id,
            sections=sections,
            content=content,
            user_id=user_id,
            is_edited=True
        )
        
        return {
            "status": "SUCCESS",
            "message": f"Section {index} edited successfully.",
            "sections": sections,
            "draft_id": draft_id
        }
    except Exception as e:
        logger.error(f"Task {self.request.id} failed: {e}", exc_info=True)
        db.session.rollback()
        return {"status": "FAILURE", "message": str(e)}

@celery.task(bind=True)
def edit_whole_contract(self, sections, contract_details, doc_type, company_name, global_changes, contract_thread_id, user_id=1):
    """Celery task for editing the entire contract."""
    agent = initialize_agent()
    logger.info(f"Task {self.request.id}: Editing whole contract for thread {contract_thread_id}")
    
    try:
        revised_sections = []
        for i, section in enumerate(sections):
            self.update_state(state='PROGRESS', meta={'status': f'Re-drafting section {i+1}/{len(sections)}: {section["section"]}'})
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

        self.update_state(state='PROGRESS', meta={'status': 'Constructing and saving final edited draft...'})
        preamble = (
            f"{doc_type.upper()}\n\n"
            f"THIS {doc_type.upper()} is made on {contract_details.get('effective_date', 'the date of execution')} "
            f"between {contract_details.get('parties', ['First Party'])[0]}, "
            f"with its registered office in {contract_details.get('jurisdiction', 'Unknown')} (“Party A”), "
            f"and {contract_details.get('parties', ['Second Party'])[1] if len(contract_details.get('parties', [])) > 1 else 'Second Party'}, "
            f"with its registered office in {contract_details.get('jurisdiction', 'Unknown')} (“Party B”), "
            f"collectively the “Parties.”"
        )
        sections_text = '\n\n'.join(f"{sec['section']}\n{sec['content']}" for sec in revised_sections)
        signature_block = (
            f"IN WITNESS WHEREOF, the Parties have executed this {doc_type} as of the date first written above.\n\n"
            f"For {contract_details.get('parties', ['First Party'])[0]}: ____________________\n(Signature, Name, Designation)\n\n"
            f"For {contract_details.get('parties', ['Second Party'])[1] if len(contract_details.get('parties', [])) > 1 else 'Second Party'}: ____________________\n(Signature, Name, Designation)\n\n"
            f"Witnesses:\n1. ____________________\n2. ____________________"
        )
        full_draft = f"{preamble}\n\n{sections_text}\n\n{signature_block}"
        
        draft_id = save_contract_to_db(
            contract_thread_id=contract_thread_id,
            sections=revised_sections,
            content=full_draft,
            user_id=user_id,
            is_edited=True
        )

        return {
            "status": "SUCCESS",
            "message": f"Contract edited successfully, favoring {company_name}. Consult a legal professional for compliance.",
            "contract_display": {
                "edited_contract": full_draft
            },
            "revised_sections": revised_sections,
            "draft_id": draft_id
        }
    except Exception as e:
        logger.error(f"Task {self.request.id} failed: {e}", exc_info=True)
        db.session.rollback()
        return {"status": "FAILURE", "message": str(e)}

if __name__ == "__main__":
    import nltk
    nltk.download('punkt')
    # This block is for direct execution testing and won't use Celery.
    # To test Celery tasks, you need to run a worker and call the tasks from a shell or another script.
    sample_reference = """
    NON-DISCLOSURE AGREEMENT
    This NON-DISCLOSURE AGREEMENT is made on 1 January, 20XX between
    ABC Corp and XYZ Inc;
    1. DEFINITIONS
    Confidential Information includes all data shared.
    2. OBLIGATIONS
    Recipient shall not disclose information.
    3. TERM
    Effective for 2 years.
    """
    # Note: Running this directly won't use Celery and will not have app context for DB operations.
    # It is left here for potential non-Celery-based testing of the core logic.
    print("This script defines Celery tasks. To run them, start a Celery worker.")
    print("Example: celery -A celery_worker.celery worker --loglevel=info") 