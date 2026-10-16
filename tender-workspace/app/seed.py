from datetime import datetime

from sqlalchemy import select

from .database import Base, SessionLocal, engine
from .models import (
    BidDocument,
    CheckEvidence,
    CheckStatus,
    ExtractedField,
    Issue,
    Requirement,
    RequirementCheck,
    RequirementCondition,
    RequirementSource,
    RequiredDocument,
    Task,
    Tender,
    TenderDeadline,
    TenderDocument,
    TenderForm,
    WorkStatus,
)


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.scalar(select(Tender).limit(1)) is not None:
            print("Seed skipped: database already contains a tender")
            return
        tender = Tender(
            title="IT Support Services Bonn",
            authority="City of Bonn",
            reference_number="BN-IT-2026-041",
            description="Demo workspace for a public IT support services tender.",
        )
        db.add(tender)
        db.flush()

        requirements = [
            Requirement(
                tender_id=tender.id,
                external_id="REQ-12",
                category="Insurance",
                text="Provide professional liability insurance valid through the contract period.",
                mandatory=True,
                source_document="tender-specification.pdf",
                source_section="Section 4.2",
                source_page=18,
                owner="Omar",
                work_status=WorkStatus.DONE,
                check_status=CheckStatus.PASS,
                check_reason="Policy is present and coverage meets the threshold.",
                evidence_document="insurance.pdf",
                evidence_page=1,
            ),
            Requirement(
                tender_id=tender.id,
                external_id="REQ-31",
                category="References",
                text="Submit three comparable public-sector projects completed within five years.",
                mandatory=True,
                source_document="tender-specification.pdf",
                source_section="Section 5.1",
                source_page=24,
                owner="Anna",
                work_status=WorkStatus.IN_PROGRESS,
                check_status=CheckStatus.FAIL,
                check_reason="Reference 2 project value is below EUR 500,000.",
                evidence_document="references.docx",
                evidence_page=3,
            ),
            Requirement(
                tender_id=tender.id,
                external_id="REQ-41",
                category="Certificates",
                text="Provide a relevant information security certification.",
                mandatory=True,
                source_document="tender-specification.pdf",
                source_section="Section 8.3",
                source_page=36,
                owner="Fahad",
                work_status=WorkStatus.REVIEW,
                check_status=CheckStatus.REVIEW,
                check_reason="Certification type is ambiguous and needs clarification.",
                evidence_document="iso27001.pdf",
                evidence_page=1,
            ),
            Requirement(
                tender_id=tender.id,
                external_id="REQ-52",
                category="Submission",
                text="Formblatt 124 must be completed and signed.",
                mandatory=True,
                source_document="annex-7.pdf",
                source_section="Annex 7",
                source_page=2,
                owner="Omar",
                work_status=WorkStatus.NOT_STARTED,
                check_status=CheckStatus.MISSING,
                check_reason="Signed Formblatt 124 was not found.",
            ),
        ]
        db.add_all(requirements)
        db.flush()
        db.add_all([
            RequirementCondition(requirement_id=requirements[1].id, label="At least 3 references", operator="gte", expected_value="3", status=CheckStatus.PASS),
            RequirementCondition(requirement_id=requirements[1].id, label="Each project value at least EUR 500,000", operator="gte", expected_value="500000", status=CheckStatus.FAIL),
            RequirementCondition(requirement_id=requirements[1].id, label="Public-sector customer", operator="equals", expected_value="public", status=CheckStatus.PASS),
        ])
        db.add_all([
            RequiredDocument(tender_id=tender.id, name="Liability insurance", source_section="Section 4.2", uploaded_filename="insurance.pdf", status=CheckStatus.PASS),
            RequiredDocument(tender_id=tender.id, name="Commercial register extract", source_section="Section 4.4", uploaded_filename="register.pdf", status=CheckStatus.REVIEW, note="Document date needs review"),
            RequiredDocument(tender_id=tender.id, name="Three project references", source_section="Section 5.1", uploaded_filename="references.docx", status=CheckStatus.FAIL, note="One reference fails minimum value"),
            RequiredDocument(tender_id=tender.id, name="Formblatt 124", source_section="Annex 7", status=CheckStatus.MISSING, note="File not uploaded"),
        ])
        db.add_all([
            TenderDeadline(tender_id=tender.id, kind="QUESTIONS", label="Questions deadline", due_at=datetime(2026, 8, 21, 17, 0), source_section="Section 2.1"),
            TenderDeadline(tender_id=tender.id, kind="SITE_VISIT", label="Site visit", due_at=datetime(2026, 9, 2, 10, 0), source_section="Section 2.3"),
            TenderDeadline(tender_id=tender.id, kind="SUBMISSION", label="Bid submission", due_at=datetime(2026, 9, 24, 12, 0), source_section="Section 2.2"),
            TenderDeadline(tender_id=tender.id, kind="AWARD", label="Expected award", due_at=datetime(2026, 11, 1, 9, 0), source_section="Schedule"),
        ])
        db.add(Issue(
            tender_id=tender.id,
            requirement_id=requirements[2].id,
            title="Certification requirement",
            question="Please clarify which certifications are considered relevant under section 8.3.",
            owner="Fahad",
        ))
        db.add(TenderDocument(
            tender_id=tender.id,
            filename="tender-specification.pdf",
            stored_path="uploads/1/tender-specification.pdf",
            document_type="tender",
        ))
        db.add_all([
            TenderForm(
                tender_id=tender.id,
                name="Formblatt 124",
                form_id="Formblatt 124",
                source_section="Annex 7",
                fields_required=["Company name", "Geschäftsführer", "Register number", "Tax number", "Signature"],
                signature_required=True,
                status=CheckStatus.MISSING,
                note="Signed form not yet uploaded",
            ),
            TenderForm(
                tender_id=tender.id,
                name="Preisblatt",
                form_id="Preisblatt",
                source_section="Annex 4",
                fields_required=["Service item", "Unit price", "Quantity"],
                signature_required=False,
                status=CheckStatus.REVIEW,
                uploaded_filename="pricing.xlsx",
                note="Pricing received but needs verification",
            ),
        ])
        value_check = RequirementCheck(
            requirement_id=requirements[1].id,
            check_type="numeric",
            label="Minimum project value per reference",
            status=CheckStatus.FAIL,
            reason="Reference 3 project value of EUR 350,000 is below the EUR 500,000 minimum.",
            expected_value="500000",
            actual_value="350000",
        )
        db.add(value_check)
        db.flush()
        db.add(CheckEvidence(
            requirement_check_id=value_check.id,
            document_name="references.docx",
            quote="City of Cologne, EUR 350,000, 2023",
            page=3,
        ))
        db.add(RequirementSource(
            requirement_id=requirements[1].id,
            document="tender-specification.pdf",
            section="Section 5.1",
            page=24,
            quote="Submit three comparable public-sector projects completed within five years.",
        ))
        profile_doc = BidDocument(
            tender_id=tender.id,
            filename="company_profile.pdf",
            stored_path="uploads/1/company_profile.pdf",
            document_type="Company Documents",
        )
        form_doc = BidDocument(
            tender_id=tender.id,
            filename="Formblatt_124.pdf",
            stored_path="uploads/1/Formblatt_124.pdf",
            document_type="Tender Forms",
        )
        db.add_all([profile_doc, form_doc])
        db.flush()
        db.add_all([
            ExtractedField(
                bid_document_id=profile_doc.id,
                field_name="employees",
                field_value="118",
                value_type="number",
                page=2,
                confidence=0.95,
                source_quote="Our team currently comprises 118 employees.",
            ),
            ExtractedField(
                bid_document_id=form_doc.id,
                field_name="employees",
                field_value="125",
                value_type="number",
                page=1,
                confidence=0.92,
                source_quote="Number of employees: 125",
            ),
        ])
        db.add(Task(
            tender_id=tender.id,
            title="Complete and sign Formblatt 124",
            description="Fill company details, register and tax numbers, and sign Annex 7.",
            category="Tender Forms",
            owner="Omar",
            status=WorkStatus.NOT_STARTED,
        ))
        db.commit()
        print(f"Created demo tender with ID {tender.id}")


if __name__ == "__main__":
    seed()
