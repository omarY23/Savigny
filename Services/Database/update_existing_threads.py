from app import app, db
from models import ReviewThread
from io import BytesIO
import fitz  # PyMuPDF
import pypandoc
import tempfile
import os
import logging

# Configure logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def update_existing_threads():
    threads = db.session.query(ReviewThread).filter(ReviewThread.docx_data.is_(None)).all()
    logger.debug(f"Found {len(threads)} threads with NULL docx_data")

    for thread in threads:
        logger.debug(f"Updating thread ID {thread.id} - Converting PDF to DOCX")
        try:
            if not thread.pdf_data:
                logger.error(f"No PDF data found for thread ID {thread.id}, skipping")
                continue

            # Extract text from PDF using PyMuPDF
            pdf_buffer = BytesIO(thread.pdf_data)
            pdf_doc = fitz.open(stream=pdf_buffer, filetype="pdf")
            text = ""
            for page in pdf_doc:
                text += page.get_text("text") + "\n"
            pdf_doc.close()
            pdf_buffer.close()

            # Convert extracted text to Markdown (intermediate format)
            with tempfile.NamedTemporaryFile(delete=False, suffix='.md') as temp_md_file:
                temp_md_file.write(text.encode('utf-8'))
                temp_md_path = temp_md_file.name

            # Convert Markdown to DOCX using pypandoc
            temp_docx_path = temp_md_path.replace('.md', '.docx')
            try:
                pypandoc.convert_file(temp_md_path, 'docx', outputfile=temp_docx_path)
            except Exception as e:
                logger.error(f"Failed to convert Markdown to DOCX for thread ID {thread.id}: {str(e)}")
                raise

            # Read the DOCX file into memory
            with open(temp_docx_path, 'rb') as docx_file:
                thread.docx_data = docx_file.read()
            logger.debug(f"Converted PDF to DOCX for thread ID {thread.id}, DOCX size: {len(thread.docx_data)} bytes")

            db.session.commit()
            logger.debug(f"Successfully updated thread ID {thread.id} with DOCX data")

            # Clean up temporary files
            os.unlink(temp_md_path)
            os.unlink(temp_docx_path)

        except Exception as e:
            logger.error(f"Failed to update thread ID {thread.id}: {str(e)}")
            db.session.rollback()
            # Clean up temporary files if they exist
            for temp_file in [temp_md_path, temp_docx_path]:
                if os.path.exists(temp_file):
                    os.unlink(temp_file)
            continue

if __name__ == "__main__":
    with app.app_context():
        try:
            update_existing_threads()
        except Exception as e:
            logger.error(f"Script failed: {str(e)}")