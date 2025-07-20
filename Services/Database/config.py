from flask_sqlalchemy import SQLAlchemy
import logging
import tiktoken

# Initialize logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Initialize SQLAlchemy
db = SQLAlchemy()

# Token counting and truncation functions
def count_tokens(text):
    try:
        encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")
        return len(encoding.encode(text))
    except Exception as e:
        logger.error(f"Error counting tokens: {e}")
        return 0

def truncate_text(text, max_tokens):
    encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")
    tokens = encoding.encode(text)
    if len(tokens) <= max_tokens:
        return text
    truncated_tokens = tokens[:max_tokens]
    return encoding.decode(truncated_tokens)

# Company policies
COMPANY_POLICIES = """
[Your Firm Name] Policies:
1. Prioritize client defense against liability claims.
2. Avoid settlements unless evidence is weak or damages are minimal.
3. Ensure compliance with workplace safety regulations.
4. Document all incidents and responses for legal protection.
"""
COMPANY_POLICIES = truncate_text(COMPANY_POLICIES, 500)
logger.debug(f"Company policies token count: {count_tokens(COMPANY_POLICIES)}")