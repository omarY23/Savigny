from enum import Enum


class RequirementType(str, Enum):
    MANDATORY = "mandatory"
    OPTIONAL = "optional"
    UNCLEAR = "unclear"


class RequirementCategory(str, Enum):
    ELIGIBILITY = "eligibility"
    TECHNICAL = "technical"
    FINANCIAL = "financial"
    LEGAL = "legal"
    ADMINISTRATIVE = "administrative"
    CERTIFICATE = "certificate"
    REFERENCE = "reference"
    DECLARATION = "declaration"
    PRICING = "pricing"
    SUBMISSION = "submission"
    OTHER = "other"


class ComplianceStatus(str, Enum):
    PASS = "pass"
    MISSING = "missing"
    REVIEW = "review"


class DocumentType(str, Enum):
    TENDER = "tender"
    CERTIFICATE = "certificate"
    FINANCIAL_STATEMENT = "financial_statement"
    REFERENCE = "reference"
    DECLARATION = "declaration"
    PRICING = "pricing"
    COMPANY_INFORMATION = "company_information"
    FORM = "form"
    TECHNICAL_PROPOSAL = "technical_proposal"
    CONTRACT = "contract"
    UNKNOWN = "unknown"