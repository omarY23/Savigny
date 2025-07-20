from celery_worker import celery
# from app import db
import asyncio
import logging
from config import db # <-- IMPORT `db` FROM `config.py` INSTEAD
import asyncio
import aiohttp
import logging
from datetime import datetime
import pdfplumber
from io import BytesIO
from sqlalchemy.orm import Session
from sqlalchemy import asc
import nltk
from nltk.tokenize import sent_tokenize
import pytesseract
from pdf2image import convert_from_bytes
from docx import Document
import json
import re
import fitz  # PyMuPDF

# Import the necessary models
from models import ReviewThread, ReviewSection, ReviewIssue

# Download NLTK data
try:
    nltk.download('punkt', quiet=True)
except Exception as e:
    logging.warning(f"Failed to download NLTK punkt data: {str(e)}")

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

OPENAI_API_KEY = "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"
MAX_TOKENS_PER_REQUEST = 4096
MAX_RESPONSE_TOKENS = 1000

def encode_text(text):
    return len(text.split())

async def extract_sections(pdf_data, db: Session, review_thread_id: int):
    logger.debug(f"Extracting sections for review thread {review_thread_id}")
    pdf_stream = BytesIO(pdf_data)
    text = ""
    with pdfplumber.open(pdf_stream) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            if not page_text.strip():
                logger.warning("No text extracted with pdfplumber. Falling back to OCR.")
                images = convert_from_bytes(pdf_data, first_page=page.page_number, last_page=page.page_number)
                for image in images:
                    page_text += pytesseract.image_to_string(image) + "\n"
            text += page_text + "\n"
    logger.debug(f"Extracted text for section extraction: {text[:200]}...")

    prompt = """
    You are a legal document parser. Extract all headings and subheadings from the following document text.
    Return them in the format: level: title
    Example:
    1: Confidentiality Obligations
    2: Non-Disclosure Agreement
    """
    async with aiohttp.ClientSession() as session:
        logger.debug("Sending request to OpenAI API for section extraction")
        try:
            response = await session.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": f"Document text:\n{text}"}
                    ],
                    "max_tokens": MAX_RESPONSE_TOKENS
                }
            )
            response.raise_for_status()
            result = await response.json()
            response_text = result["choices"][0]["message"]["content"].strip()
            logger.debug(f"Received section extraction response: {response_text}")
        except Exception as e:
            logger.error(f"Error calling OpenAI API for section extraction: {str(e)}")
            raise

    sections = []
    if not response_text:
        logger.warning("No sections extracted from the document.")
        section = ReviewSection(
            section_title="Default Section",
            content="No sections identified.",
            page_number=1,
            order_index=0,
            review_thread_id=review_thread_id,
            status="open"
        )
        sections.append(section)
    else:
        for idx, line in enumerate(response_text.split("\n")):
            if not line.strip():
                continue
            try:
                level, title = line.split(":", 1)
                section = ReviewSection(
                    section_title=title.strip(),
                    content="",  # Will be populated by chunk_document
                    page_number=1,  # Will be updated by chunk_document
                    order_index=idx,
                    review_thread_id=review_thread_id,
                    status="open"
                )
                sections.append(section)
            except ValueError as e:
                logger.warning(f"Failed to parse section line '{line}': {str(e)}")
                continue

    db.session.add_all(sections)
    db.session.commit()
    logger.debug(f"Extracted {len(sections)} sections for review thread {review_thread_id}")
    return sections

async def determine_doc_type(pdf_data, db: Session, review_thread_id: int):
    logger.debug(f"Determining document type for review thread {review_thread_id}")
    pdf_stream = BytesIO(pdf_data)
    text = ""
    with pdfplumber.open(pdf_stream) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            if not page_text.strip():
                logger.warning("No text extracted with pdfplumber. Falling back to OCR.")
                images = convert_from_bytes(pdf_data, first_page=page.page_number, last_page=page.page_number)
                for image in images:
                    page_text += pytesseract.image_to_string(image) + "\n"
            text += page_text + "\n"
    logger.debug(f"Extracted text for doc type determination: {text[:200]}...")

    prompt = """
    You are a legal expert. Identify the type of legal document (e.g., NDA, Employment Contract) based on the following text.
    Return the document type as a single string.
    """
    async with aiohttp.ClientSession() as session:
        logger.debug("Sending request to OpenAI API for document type determination")
        try:
            response = await session.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": f"Document text:\n{text}"}
                    ],
                    "max_tokens": 50
                }
            )
            response.raise_for_status()
            result = await response.json()
            doc_type = result["choices"][0]["message"]["content"].strip()
            logger.debug(f"Document type determined: {doc_type}")
        except Exception as e:
            logger.error(f"Error calling OpenAI API for document type determination: {str(e)}")
            raise

    review_thread = db.session.query(ReviewThread).filter(ReviewThread.id == review_thread_id).first()
    review_thread.doc_type = doc_type
    db.session.commit()
    return doc_type

def chunk_document(pdf_data, db: Session, review_thread_id: int):
    logger.debug(f"Chunking document for review thread {review_thread_id}")
    pdf_stream = BytesIO(pdf_data)
    chunks = []
    current_chunk = ""
    page_number = 1
    order_index = 0

    with pdfplumber.open(pdf_stream) as pdf:
        num_pages = len(pdf.pages)
        logger.debug(f"PDF has {num_pages} pages")
        if num_pages == 0:
            logger.warning("PDF has no pages. Creating a default section.")
            section = ReviewSection(
                section_title="Default Section",
                content="PDF has no pages.",
                page_number=1,
                order_index=0,
                review_thread_id=review_thread_id,
                status="open"
            )
            chunks.append(section)
        else:
            for page in pdf.pages:
                text = page.extract_text() or ""
                if not text.strip():
                    logger.warning(f"No text extracted from page {page_number} with pdfplumber. Falling back to OCR.")
                    images = convert_from_bytes(pdf_data, first_page=page.page_number, last_page=page.page_number)
                    text = ""
                    for image in images:
                        text += pytesseract.image_to_string(image) + "\n"
                logger.debug(f"Page {page_number} extracted text: {text[:200] if text else 'No text extracted'}...")
                if not text.strip():
                    logger.warning(f"No text extracted from page {page_number} after OCR")
                    page_number += 1
                    continue

                # Split by paragraphs instead of sentences
                paragraphs = text.split("\n\n")  # Assuming paragraphs are separated by double newlines
                for paragraph in paragraphs:
                    if not paragraph.strip():
                        continue
                    if encode_text(current_chunk + paragraph) > MAX_TOKENS_PER_REQUEST // 2:
                        if current_chunk:
                            section = ReviewSection(
                                section_title=f"Section {order_index + 1}",
                                content=current_chunk.strip(),
                                page_number=page_number,
                                order_index=order_index,
                                review_thread_id=review_thread_id,
                                status="open"
                            )
                            chunks.append(section)
                            logger.debug(f"Created section {section.section_title} with content: {current_chunk[:100]}...")
                            order_index += 1
                        current_chunk = paragraph
                    else:
                        current_chunk += "\n\n" + paragraph
                page_number += 1

            if current_chunk:
                section = ReviewSection(
                    section_title=f"Section {order_index + 1}",
                    content=current_chunk.strip(),
                    page_number=page_number - 1,
                    order_index=order_index,
                    review_thread_id=review_thread_id,
                    status="open"
                )
                chunks.append(section)
                logger.debug(f"Created final section {section.section_title} with content: {current_chunk[:100]}...")
            else:
                logger.warning("No chunks created from the document. Creating a default section.")
                section = ReviewSection(
                    section_title="Default Section",
                    content="No extractable text found in the document.",
                    page_number=1,
                    order_index=0,
                    review_thread_id=review_thread_id,
                    status="open"
                )
                chunks.append(section)

    db.session.add_all(chunks)
    db.session.commit()
    for chunk in chunks:
        logger.debug(f"Chunk ID after commit: {chunk.id}")
    logger.debug(f"Created {len(chunks)} chunks for review thread {review_thread_id}")
    return chunks

async def review_chunk(chunk, review_thread_id: int, doc_type: str, db):
    logger.debug(f"Reviewing chunk ID {chunk.id} for thread {review_thread_id}")

    # Fetch previously identified issues
    existing_issues = db.session.query(ReviewIssue).filter_by(review_thread_id=review_thread_id).all()
    issue_summary = "\n".join([f"- {issue.issue_type}: {issue.description}" for issue in existing_issues])
    if not issue_summary:
        issue_summary = "No issues identified in previous sections."

    prompt = f"""
    You are a legal expert reviewing a section of a {doc_type} under Indian Law. Analyze the following section and identify **unique** potential issues specific to this content, avoiding repetitive or generic issues unless they are explicitly relevant. Below are issues already identified in other sections; avoid duplicating these unless they are uniquely applicable to this section:

    Previously identified issues:
    {issue_summary}

    Focus on:
    - Ambiguous language or undefined terms specific to this section
    - Missing clauses critical for Indian law (e.g., stamp duty, registration, jurisdiction)
    - Legal risks unique to this section (e.g., unenforceable clauses, liability concerns)
    - Inconsistencies or contradictions within this section
    - Compliance with Indian contract practices relevant to this section

    For each issue, ensure it is distinct and tied to the provided text. Provide a structured response with:
    - Type
    - Description
    - Suggested Action
    - Suggested Text
    - Severity
    - Level

    Example:
    1. **Ambiguous Payment Terms**
       - **Type:** Ambiguous language
       - **Description:** Payment schedule lacks specific dates.
       - **Suggested Action:** Specify exact payment dates.
       - **Suggested Text:** Payments due on the 1st of each month.
       - **Severity:** Medium
       - **Level:** Clause
    """

    async with aiohttp.ClientSession() as session_http:
        logger.debug(f"Sending review request for chunk ID {chunk.id}")
        try:
            response = await session_http.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": f"Section content:\n{chunk.content}"}
                    ],
                    "max_tokens": MAX_RESPONSE_TOKENS
                }
            )
            response.raise_for_status()
            result = await response.json()
            response_text = result["choices"][0]["message"]["content"].strip()
            logger.debug(f"Review response for chunk ID {chunk.id} (length: {len(response_text)}):\n{response_text}")
        except Exception as e:
            logger.error(f"Failed to review chunk ID {chunk.id}: {str(e)}")
            return []

    parsed_issues = await parse_issues_with_llm(response_text, chunk.id, review_thread_id)
    issues = []

    # Deduplicate issues
    existing_issue_types = {issue.issue_type for issue in existing_issues}
    for issue_data in parsed_issues:
        issue_type = issue_data["issue_type"]
        # Skip if issue type is already reported and not specific to this chunk
        if issue_type in existing_issue_types and issue_data["description"].lower().find(chunk.content[:50].lower()) == -1:
            logger.debug(f"Skipping duplicate issue type '{issue_type}' for chunk ID {chunk.id}")
            continue

        issue = ReviewIssue(
            review_section_id=chunk.id,
            review_thread_id=review_thread_id,
            issue_type=issue_data["issue_type"],
            description=issue_data["description"],
            suggested_action=issue_data["suggested_action"],
            suggested_text=issue_data["suggested_text"],
            severity=issue_data["severity"],
            level=issue_data["level"],
            target_text=chunk.content,
            start_pos=0,
            end_pos=len(chunk.content)
        )
        logger.debug(f"Adding issue for chunk ID {chunk.id}: {issue_data}")
        try:
            db.session.add(issue)
            issues.append(issue)
            logger.debug(f"Added issue for chunk ID {chunk.id}: {issue_data['issue_type']}")
        except Exception as e:
            logger.error(f"Failed to add issue for chunk ID {chunk.id}: {str(e)}")
            raise

    if issues:
        db.session.commit()
        logger.debug(f"Saved {len(issues)} issues for chunk ID {chunk.id}")
    else:
        logger.debug(f"No issues parsed for chunk ID {chunk.id}")

    return issues

def populate_issue_locations(section, db):
    logger.debug(f"Populating issue locations for section ID {section.id}, content length: {len(section.content)}")
    
    issues = db.session.query(ReviewIssue).filter_by(review_section_id=section.id).all()
    if not issues:
        logger.debug(f"No issues found for section ID {section.id}")
        return

    logger.debug(f"Found {len(issues)} issues for section ID {section.id}")
    
    sentences = sent_tokenize(section.content)
    if not sentences:
        logger.warning(f"No sentences tokenized for section ID {section.id}, content: {section.content[:100]}...")
        sentences = [section.content.strip()] if section.content.strip() else []
    
    logger.debug(f"Tokenized {len(sentences)} sentences for section ID {section.id}")

    for idx, issue in enumerate(issues):
        if issue.target_text and issue.start_pos is not None and issue.end_pos is not None:
            logger.debug(f"Issue ID {issue.id} already has target_text, start_pos, and end_pos populated")
            continue

        if idx < len(sentences):
            target_text = sentences[idx].strip()
            start_pos = section.content.find(target_text)
            end_pos = start_pos + len(target_text) if start_pos != -1 else -1
            if start_pos == -1:
                logger.warning(f"Could not find target text '{target_text[:50]}...' for issue ID {issue.id} in section ID {section.id}")
                target_text = section.content.strip()
                start_pos = 0
                end_pos = len(target_text)
        else:
            logger.warning(f"More issues than sentences for section ID {section.id}, issue index {idx}")
            target_text = sentences[-1].strip() if sentences else section.content.strip()
            start_pos = section.content.rfind(target_text)
            end_pos = start_pos + len(target_text) if start_pos != -1 else len(section.content)

        if not target_text:
            logger.warning(f"No target text found for issue ID {issue.id}, using entire section content")
            target_text = section.content.strip()
            start_pos = 0
            end_pos = len(target_text)

        issue.target_text = target_text
        issue.start_pos = start_pos
        issue.end_pos = end_pos
        logger.debug(f"Populated issue ID {issue.id}: target_text='{target_text[:50]}...', start_pos={start_pos}, end_pos={end_pos}")

    try:
        db.session.commit()
        logger.debug(f"Committed issue locations for section ID {section.id}")
    except Exception as e:
        logger.error(f"Failed to commit issue locations for section ID {section.id}: {str(e)}")
        db.session.rollback()

def map_sections_and_issues(review_thread, doc, db):
    logger.debug(f"Mapping sections and issues for review thread ID {review_thread.id}")
    
    sections = db.session.query(ReviewSection).filter_by(review_thread_id=review_thread.id).all()
    if not sections:
        logger.warning(f"No sections found for review thread ID {review_thread.id}")
        return

    logger.debug(f"Found {len(sections)} sections for review thread ID {review_thread.id}")

    if not doc.paragraphs:
        logger.error(f"DOCX document has no paragraphs for review thread ID {review_thread.id}")
        return

    logger.debug(f"DOCX document has {len(doc.paragraphs)} paragraphs")

    for section in sections:
        section_content = section.content.strip()
        logger.debug(f"Mapping section ID {section.id}, content: {section_content[:100]}...")

        for idx, paragraph in enumerate(doc.paragraphs):
            paragraph_text = paragraph.text.strip()
            if not paragraph_text:
                continue
            if (section_content in paragraph_text or 
                paragraph_text in section_content or
                section_content[:50].lower() in paragraph_text.lower() or
                paragraph_text[:50].lower() in section_content.lower()):
                section.paragraph_index = idx
                logger.debug(f"Mapped section ID {section.id} to paragraph index {idx}")
                break
        else:
            logger.warning(f"Could not find section ID {section.id} content '{section_content[:50]}...' in DOCX")
            section.paragraph_index = 0
            logger.debug(f"Fallback: Assigned section ID {section.id} to paragraph index 0")

        populate_issue_locations(section, db)

        issues = db.session.query(ReviewIssue).filter_by(review_section_id=section.id).all()
        if not issues:
            logger.debug(f"No issues found for section ID {section.id} after population")
            continue

        if section.paragraph_index >= len(doc.paragraphs):
            logger.error(f"Paragraph index {section.paragraph_index} out of range for section ID {section.id}")
            section.paragraph_index = 0

        paragraph = doc.paragraphs[section.paragraph_index]
        paragraph_text = paragraph.text
        logger.debug(f"Validating issues for section ID {section.id}, paragraph text: {paragraph_text[:100]}...")

        for issue in issues:
            if issue.target_text is None or issue.start_pos is None or issue.end_pos is None:
                logger.warning(f"Issue ID {issue.id} missing target_text, start_pos, or end_pos after population")
                issue.target_text = paragraph_text
                issue.start_pos = 0
                issue.end_pos = len(paragraph_text)
                logger.debug(f"Fallback populated issue ID {issue.id}: target_text='{issue.target_text[:50]}...', start_pos={issue.start_pos}, end_pos={issue.end_pos}")
                continue

            actual_text = paragraph_text[issue.start_pos:issue.end_pos]
            if actual_text != issue.target_text:
                logger.warning(f"Mismatch for issue ID {issue.id}: expected '{issue.target_text[:50]}...', found '{actual_text[:50]}...'")
                new_start = paragraph_text.find(issue.target_text)
                if new_start != -1:
                    issue.start_pos = new_start
                    issue.end_pos = new_start + len(issue.target_text)
                    logger.debug(f"Adjusted issue ID {issue.id} positions to {issue.start_pos}-{issue.end_pos}")
                else:
                    logger.error(f"Could not find issue ID {issue.id} target_text '{issue.target_text[:50]}...' in paragraph")
                    issue.target_text = paragraph_text
                    issue.start_pos = 0
                    issue.end_pos = len(paragraph_text)
                    logger.debug(f"Fallback adjusted issue ID {issue.id}: target_text='{issue.target_text[:50]}...', start_pos={issue.start_pos}, end_pos={issue.end_pos}")

    try:
        db.session.commit()
        logger.debug(f"Committed section mappings and issue adjustments for review thread ID {review_thread.id}")
    except Exception as e:
        logger.error(f"Failed to commit section mappings for review thread ID {review_thread.id}: {str(e)}")
        db.session.rollback()

async def process_review(pdf_data, db, review_thread_id: int):
    logger.debug(f"Starting review process for thread {review_thread_id}")
    logger.debug(f"Type of db in process_review: {type(db)}")
    try:
        review_thread = db.session.query(ReviewThread).get(review_thread_id)
        if not review_thread or not review_thread.pdf_data:
            logger.error(f"No PDF data found for thread ID {review_thread_id}")
            raise ValueError("PDF data not found")

        logger.debug("Calling determine_doc_type")
        doc_type_task = asyncio.create_task(determine_doc_type(pdf_data, db, review_thread_id))
        logger.debug("Calling extract_sections")
        sections_task = asyncio.create_task(extract_sections(pdf_data, db, review_thread_id))

        logger.debug("Awaiting doc_type_task")
        doc_type = await doc_type_task
        logger.debug("Awaiting sections_task")
        sections = await sections_task

        logger.debug("Calling chunk_document")
        chunks = chunk_document(pdf_data, db, review_thread_id)
        logger.debug(f"Processing {len(chunks)} chunks for review thread {review_thread_id}")

        logger.debug("Creating review tasks")
        review_tasks = [review_chunk(chunk, review_thread_id, doc_type, db) for chunk in chunks]
        logger.debug("Awaiting review tasks")
        issues_per_chunk = await asyncio.gather(*review_tasks, return_exceptions=True)

        all_issues = []
        for idx, chunk_issues in enumerate(issues_per_chunk):
            if isinstance(chunk_issues, Exception):
                logger.error(f"Error in review task for chunk {chunks[idx].id}: {str(chunk_issues)}")
                continue
            all_issues.extend(chunk_issues)
            logger.debug(f"Collected {len(chunk_issues)} issues from chunk {chunks[idx].id}")

        if all_issues:
            try:
                logger.debug("Committing issues")
                db.session.add_all(all_issues)
                db.session.commit()
                logger.debug(f"Created {len(all_issues)} issues for review thread {review_thread_id}")
            except Exception as e:
                logger.error(f"Failed to commit {len(all_issues)} issues for thread {review_thread_id}: {str(e)}")
                db.session.rollback()
        else:
            logger.warning(f"No issues created for review thread {review_thread_id}")

        logger.debug("Final session commit")
        db.session.commit()
        return sections, all_issues
    except Exception as e:
        logger.error(f"Error in process_review for thread {review_thread_id}: {str(e)}")
        db.session.rollback()
        return [], []

async def start_review(pdf_data, user_id, db, review_thread_id):
    logger.debug(f"Starting review process for thread {review_thread_id}")
    try:
        review_thread = db.session.query(ReviewThread).filter(ReviewThread.id == review_thread_id).first()
        if not review_thread or not review_thread.pdf_data:
            logger.error(f"No PDF data found for thread ID {review_thread_id}")
            raise ValueError("PDF data not found")

        sections, issues = await process_review(pdf_data, db, review_thread_id)

        for section in sections:
            populate_issue_locations(section, db)

        sections_with_issues = []
        sections = db.session.query(ReviewSection).filter(
            ReviewSection.review_thread_id == review_thread_id
        ).order_by(
            ReviewSection.page_number.asc(),
            ReviewSection.order_index.asc()
        ).all()

        for section in sections:
            issues_for_section = db.session.query(ReviewIssue).filter(
                ReviewIssue.review_section_id == section.id
            ).all()
            if issues_for_section:
                sections_with_issues.append(section)
                logger.debug(f"Section {section.id} ({section.section_title}, Page {section.page_number}) has {len(issues_for_section)} issues, including in response")
            else:
                logger.debug(f"Section {section.id} ({section.section_title}, Page {section.page_number}) has no issues, excluding from response")

        db.session.commit()

        return {
            "status": "completed",
            "review_thread_id": review_thread_id,
            "sections": [
                {
                    "id": section.id,
                    "section_title": section.section_title,
                    "page_number": section.page_number,
                    "content": section.content
                } for section in sections_with_issues
            ]
        }
    except Exception as e:
        logger.error(f"Error in start_review for thread {review_thread_id}: {str(e)}")
        return {"status": "failed", "error": str(e)}

async def parse_issues_with_llm(response_text: str, chunk_id: int, review_thread_id: int) -> list:
    logger.debug(f"Parsing issues with LLM for chunk ID {chunk_id}")
    prompt = """
    You are a legal assistant tasked with extracting contract issues from a raw text response. The response contains a list of issues, each with fields like Type, Description, Suggested Action, Suggested Text, Severity, and Level. Your job is to parse the text into a structured JSON array, where each issue has the following fields:
    - issue_type: The title or type of the issue (string, required)
    - description: A detailed description of the issue (string, required, keep under 200 characters)
    - suggested_action: Recommended action to address the issue (string, default: "Review and clarify")
    - suggested_text: Proposed text for the contract (string, default: "N/A")
    - severity: High, Medium, or Low (string, default: "Medium")
    - level: Section or specific clause (string, default: "Section")

    If a field is missing or unclear, use the default value or infer it from context. Ensure every issue has all fields. Limit the total output to 6000 characters to avoid truncation. If there are too many issues, prioritize the most severe and summarize descriptions. Return only the JSON array, no explanations or extra text (e.g., no ```json markers).

    Example input:
    1. **Ambiguous Parties Definition**
       - **Type:** Ambiguous language
       - **Description:** The introduction lacks clear definitions for the seller and buyer.
       - **Severity:** High
    2. **Missing Clause**
       - **Type:** Missing clause
       - **Description:** No force majeure clause provided.

    Example output:
    [
        {
            "issue_type": "Ambiguous Parties Definition",
            "description": "The introduction lacks clear definitions for the seller and buyer.",
            "suggested_action": "Review and clarify",
            "suggested_text": "N/A",
            "severity": "High",
            "level": "Section"
        },
        {
            "issue_type": "Missing Clause",
            "description": "No force majeure clause provided.",
            "suggested_action": "Review and clarify",
            "suggested_text": "N/A",
            "severity": "Medium",
            "level": "Section"
        }
    ]
    """
    MAX_RESPONSE_TOKENS = 8192
    max_retries = 3
    for attempt in range(max_retries):
        logger.debug(f"Sending LLM parsing request for chunk ID {chunk_id}, attempt {attempt + 1}")
        async with aiohttp.ClientSession() as session_http:
            try:
                response = await session_http.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                    json={
                        "model": "gpt-4o-mini",
                        "messages": [
                            {"role": "system", "content": prompt},
                            {"role": "user", "content": f"Raw response text:\n{response_text}"}
                        ],
                        "max_tokens": MAX_RESPONSE_TOKENS
                    }
                )
                response.raise_for_status()
                result = await response.json()
                parsed_text = result["choices"][0]["message"]["content"].strip()
                logger.debug(f"Raw LLM parsed response for chunk ID {chunk_id} (length: {len(parsed_text)}):\n{parsed_text}")
                cleaned_text = re.sub(r'```json\s*|\s*```', '', parsed_text).strip()
                try:
                    parsed_issues = json.loads(cleaned_text)
                    if not isinstance(parsed_issues, list):
                        logger.error(f"LLM returned non-list for chunk ID {chunk_id}: {cleaned_text}")
                        continue
                    valid_issues = []
                    for issue in parsed_issues:
                        if not isinstance(issue, dict):
                            logger.warning(f"Invalid issue format in chunk ID {chunk_id}: {issue}")
                            continue
                        valid_issue = {
                            "issue_type": issue.get("issue_type", "Unknown"),
                            "description": issue.get("description", "No description provided"),
                            "suggested_action": issue.get("suggested_action", "Review and clarify"),
                            "suggested_text": issue.get("suggested_text", "N/A"),
                            "severity": issue.get("severity", "Medium"),
                            "level": issue.get("level", "Section")
                        }
                        valid_issues.append(valid_issue)
                    logger.debug(f"Parsed {len(valid_issues)} valid issues for chunk ID {chunk_id}")
                    return valid_issues
                except json.JSONDecodeError as e:
                    logger.error(f"JSON parsing failed for chunk ID {chunk_id}, attempt {attempt + 1}: {str(e)}")
                    last_brace = cleaned_text.rfind('}')
                    if last_brace != -1:
                        partial_text = cleaned_text[:last_brace + 1] + ']'
                        parsed_issues = json.loads(partial_text)
                        if isinstance(parsed_issues, list):
                            valid_issues = []
                            for issue in parsed_issues:
                                if not isinstance(issue, dict):
                                    continue
                                valid_issue = {
                                    "issue_type": issue.get("issue_type", "Unknown"),
                                    "description": issue.get("description", "No description provided"),
                                    "suggested_action": issue.get("suggested_action", "Review and clarify"),
                                    "suggested_text": issue.get("suggested_text", "N/A"),
                                    "severity": issue.get("severity", "Medium"),
                                    "level": issue.get("level", "Section")
                                }
                                valid_issues.append(valid_issue)
                            logger.debug(f"Salvaged {len(valid_issues)} issues for chunk ID {chunk_id} after truncation")
                            return valid_issues
                    if attempt == max_retries - 1:
                        logger.error(f"Max retries reached for chunk ID {chunk_id}")
                        return []
                    continue
            except Exception as e:
                logger.error(f"LLM request failed for chunk ID {chunk_id}, attempt {attempt + 1}: {str(e)}")
                if attempt == max_retries - 1:
                    return []
    return []

async def summarize_chunks(chunks, doc_type: str):
    logger.debug("Summarizing chunks")
    summaries = []
    async with aiohttp.ClientSession() as session:
        for chunk in chunks:
            prompt = f"""
            You are a legal expert. Summarize the following section of a {doc_type} in one sentence.
            Section content:
            {chunk.content}
            """
            try:
                response = await session.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                    json={
                        "model": "gpt-4o-mini",
                        "messages": [
                            {"role": "system", "content": prompt},
                            {"role": "user", "content": ""}
                        ],
                        "max_tokens": 100
                    }
                )
                response.raise_for_status()
                result = await response.json()
                summary = result["choices"][0]["message"]["content"].strip()
                summaries.append({'section_id': chunk.id, 'summary': summary})
                logger.debug(f"Summary for chunk ID {chunk.id}: {summary}")
            except Exception as e:
                logger.error(f"Error summarizing chunk ID {chunk.id}: {str(e)}")
                summaries.append({'section_id': chunk.id, 'summary': 'Summary unavailable'})
    return summaries

async def suggest_changes(chunk, issue, doc_type: str):
    logger.debug(f"Suggesting changes for issue ID {issue.id} in chunk ID {chunk.id}")
    prompt = f"""
    You are a legal expert. Suggest a modification for the following issue in a {doc_type}.
    Issue: {issue.issue_type} - {issue.description}
    Section content:
    {chunk.content}
    Return the suggested modified text.
    """
    async with aiohttp.ClientSession() as session:
        try:
            response = await session.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": ""}
                    ],
                    "max_tokens": 500
                }
            )
            response.raise_for_status()
            result = await response.json()
            modified_text = result["choices"][0]["message"]["content"].strip()
            logger.debug(f"Suggested change for issue ID {issue.id}: {modified_text}")
            return modified_text
        except Exception as e:
            logger.error(f"Error suggesting changes for issue ID {issue.id}: {str(e)}")
            raise

def apply_modification(review_thread_id: int, issue_id: int, action: str, custom_text: str = None, db=None):
    logger.debug(f"Applying {action} for issue ID {issue_id} in thread {review_thread_id}")
    
    try:
        issue = db.session.query(ReviewIssue).get(issue_id)
        if not issue:
            logger.error(f"Issue ID {issue_id} not found")
            return {"error": "Issue not found"}, 404

        if issue.review_thread_id != review_thread_id:
            logger.error(f"Issue ID {issue_id} does not belong to thread {review_thread_id}")
            return {"error": "Issue does not belong to this thread"}, 403

        section = db.session.query(ReviewSection).get(issue.review_section_id)
        if not section:
            logger.error(f"Section ID {issue.review_section_id} not found for issue ID {issue_id}")
            return {"error": "Section not found"}, 404

        review_thread = db.session.query(ReviewThread).get(review_thread_id)
        if not review_thread or not review_thread.pdf_data:
            logger.error(f"Review thread ID {review_thread_id} or PDF data not found")
            return {"error": "Review thread or PDF data not found"}, 404

        if issue.start_pos is None or issue.end_pos is None:
            logger.error(f"Issue ID {issue_id} has invalid start_pos or end_pos")
            return {"error": "Issue location in section not mapped"}, 500

        section_content = section.content

        if section_content[issue.start_pos:issue.end_pos] != issue.target_text:
            logger.warning(f"Issue ID {issue_id} target_text '{issue.target_text}' does not match at positions {issue.start_pos}-{issue.end_pos}")
            new_start = section_content.find(issue.target_text)
            if new_start != -1:
                issue.start_pos = new_start
                issue.end_pos = new_start + len(issue.target_text)
                logger.debug(f"Adjusted issue ID {issue_id} positions to {issue.start_pos}-{issue.end_pos}")
            else:
                logger.error(f"Could not find issue ID {issue_id} target_text '{issue.target_text[:50]}...' in section content")
                return {"error": "Issue target text not found in section content"}, 500

        if action == "modify":
            if not custom_text:
                logger.warning(f"No custom text provided for modify action on issue ID {issue_id}")
                return {"error": "No custom text to apply"}, 400

            new_section_content = (
                section_content[:issue.start_pos] +
                custom_text +
                section_content[issue.end_pos:]
            )
            section.content = new_section_content

            issue.target_text = custom_text
            old_end_pos = issue.end_pos
            issue.end_pos = issue.start_pos + len(custom_text)

            logger.debug(f"Modified issue ID {issue_id}: replaced '{issue.target_text[:50]}...' with '{custom_text[:50]}...'")

            length_diff = issue.end_pos - old_end_pos
            subsequent_issues = db.session.query(ReviewIssue).filter(
                ReviewIssue.review_section_id == section.id,
                ReviewIssue.start_pos > issue.start_pos,
                ReviewIssue.id != issue.id
            ).all()
            for subsequent_issue in subsequent_issues:
                subsequent_issue.start_pos += length_diff
                subsequent_issue.end_pos += length_diff
                logger.debug(f"Adjusted issue ID {subsequent_issue.id} positions to {subsequent_issue.start_pos}-{subsequent_issue.end_pos}")

        elif action == "delete":
            new_section_content = (
                section_content[:issue.start_pos] +
                section_content[issue.end_pos:]
            )
            section.content = new_section_content

            logger.debug(f"Deleted issue ID {issue_id} target text: '{issue.target_text[:50]}...'")

            deleted_length = issue.end_pos - issue.start_pos
            subsequent_issues = db.session.query(ReviewIssue).filter(
                ReviewIssue.review_section_id == section.id,
                ReviewIssue.start_pos > issue.start_pos,
                ReviewIssue.id != issue.id
            ).all()
            for subsequent_issue in subsequent_issues:
                subsequent_issue.start_pos -= deleted_length
                subsequent_issue.end_pos -= deleted_length
                logger.debug(f"Adjusted issue ID {subsequent_issue.id} positions to {subsequent_issue.start_pos}-{subsequent_issue.end_pos}")

            issue.target_text = ""
            issue.start_pos = None
            issue.end_pos = None

        elif action == "add":
            if not custom_text:
                logger.warning(f"No custom text provided for add action on issue ID {issue_id}")
                return {"error": "No custom text to add"}, 400

            insert_pos = issue.end_pos if issue.end_pos is not None else len(section_content)
            new_section_content = (
                section_content[:insert_pos] +
                custom_text +
                section_content[insert_pos:]
            )
            section.content = new_section_content

            issue.target_text = custom_text
            issue.start_pos = insert_pos
            issue.end_pos = insert_pos + len(custom_text)

            logger.debug(f"Added text for issue ID {issue_id}: '{custom_text[:50]}...' at position {issue.start_pos}")

            added_length = len(custom_text)
            subsequent_issues = db.session.query(ReviewIssue).filter(
                ReviewIssue.review_section_id == section.id,
                ReviewIssue.start_pos > issue.start_pos,
                ReviewIssue.id != issue.id
            ).all()
            for subsequent_issue in subsequent_issues:
                subsequent_issue.start_pos += added_length
                subsequent_issue.end_pos += added_length
                logger.debug(f"Adjusted issue ID {subsequent_issue.id} positions to {subsequent_issue.start_pos}-{subsequent_issue.end_pos}")

        else:
            logger.error(f"Unsupported action '{action}' for issue ID {issue_id}")
            return {"error": f"Unsupported action: {action}"}, 400

        issue.status = "resolved"
        logger.debug(f"Marked issue ID {issue_id} as resolved")

        db.session.commit()
        logger.debug(f"Updated section content for section ID {section.id}")

        return {
            "status": "success",
            "issue_id": issue_id,
            "section_id": section.id,
            "new_content": section.content
        }, 200

    except Exception as e:
        logger.error(f"Failed to apply {action} for issue ID {issue_id}: {str(e)}")
        return {"error": str(e)}, 500


# THIS IS THE NEW CELERY TASK
@celery.task(bind=True)
def async_start_review(self, pdf_data, user_id, review_thread_id):
    """Celery task to run the full review process in the background."""
    logger.info(f"Celery task {self.request.id} started for review thread {review_thread_id}")
    
    # Update the review thread status in the database
    review_thread = db.session.query(ReviewThread).get(review_thread_id)
    if review_thread:
        review_thread.status = 'processing'
        db.session.commit()

    try:
        # Create a new event loop for the async operations within the task
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        # Call the original processing function
        sections, issues = loop.run_until_complete(
            process_review(pdf_data, db, review_thread_id)
        )

        for section in sections:
            populate_issue_locations(section, db)
        
        # Update status to 'completed' on success
        review_thread.status = 'completed'
        db.session.commit()
        
        logger.info(f"Task {self.request.id} completed successfully for thread {review_thread_id}")
        return {'status': 'completed', 'review_thread_id': review_thread_id}

    except Exception as e:
        logger.error(f"Error in Celery task for thread {review_thread_id}: {str(e)}", exc_info=True)
        db.session.rollback()
        
        # Update status to 'failed' on error
        review_thread.status = 'failed'
        db.session.commit()
        
        # Update the task state to reflect the failure
        self.update_state(state='FAILURE', meta={'exc_type': type(e).__name__, 'exc_message': str(e)})
        return {'status': 'failed', 'error': str(e)}
    
if __name__ == "__main__":
    from app import db

    pdf_path = "sample.pdf"
    with open(pdf_path, "rb") as f:
        pdf_data = f.read()

    loop = asyncio.get_event_loop()
    result = loop.run_until_complete(start_review(pdf_data, user_id=1, db=db, review_thread_id=1))
    print(result)