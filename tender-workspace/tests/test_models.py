from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models import (
    Base,
    BidDocument,
    CheckEvidence,
    CheckStatus,
    ExtractedField,
    Requirement,
    RequirementCheck,
    RequirementSource,
    Task,
    Tender,
    TenderDocument,
    TenderForm,
    WorkStatus,
)
from app.services import load_workspace, serialize, serialize_requirement


def _session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return Session(engine)


def test_new_models_persist_and_serialize() -> None:
    with _session() as db:
        tender = Tender(title="Demo tender")
        db.add(tender)
        db.flush()

        requirement = Requirement(tender_id=tender.id, external_id="REQ-1", text="Insurance")
        db.add(requirement)
        db.flush()

        tender_doc = TenderDocument(tender_id=tender.id, filename="spec.pdf", stored_path="x")
        form = TenderForm(
            tender_id=tender.id,
            name="Formblatt 124",
            fields_required=["Company name", "Signature"],
            signature_required=True,
            status=CheckStatus.MISSING,
        )
        source = RequirementSource(
            requirement_id=requirement.id, document="spec.pdf", section="4.2", page=18, quote="..."
        )
        check = RequirementCheck(
            requirement_id=requirement.id,
            check_type="numeric",
            label="Min revenue",
            status=CheckStatus.FAIL,
            expected_value="5000000",
            actual_value="4600000",
        )
        db.add_all([tender_doc, form, source, check])
        db.flush()

        evidence = CheckEvidence(
            requirement_check_id=check.id, document_name="annual_report.pdf", quote="4.6M", page=12
        )
        task = Task(tender_id=tender.id, title="Sign form", owner="Anna", status=WorkStatus.IN_PROGRESS)
        bid_doc = BidDocument(
            tender_id=tender.id, filename="profile.pdf", stored_path="y", document_type="Company Documents"
        )
        db.add_all([evidence, task, bid_doc])
        db.flush()
        db.add(
            ExtractedField(
                bid_document_id=bid_doc.id, field_name="employees", field_value="118", value_type="number"
            )
        )
        db.commit()

        assert serialize(tender_doc)["filename"] == "spec.pdf"
        assert serialize(form)["fields_required"] == ["Company name", "Signature"]
        assert serialize(form)["status"] == "MISSING"
        assert serialize(form)["signature_required"] is True
        assert serialize(check)["status"] == "FAIL"
        assert serialize(check)["expected_value"] == "5000000"

        serialized_requirement = serialize_requirement(db.get(Requirement, requirement.id))
        assert serialized_requirement["sources"][0]["document"] == "spec.pdf"
        assert serialized_requirement["checks"][0]["evidence"][0]["document_name"] == "annual_report.pdf"
        assert serialize(task)["status"] == "IN_PROGRESS"


def test_workspace_aggregate_includes_new_collections() -> None:
    with _session() as db:
        tender = Tender(title="Demo tender")
        db.add(tender)
        db.flush()
        db.add(
            TenderForm(
                tender_id=tender.id, name="Formblatt 124", fields_required=["Signature"], status=CheckStatus.MISSING
            )
        )
        db.add(Task(tender_id=tender.id, title="Sign form", owner="Anna", status=WorkStatus.NOT_STARTED))
        db.add(TenderDocument(tender_id=tender.id, filename="spec.pdf", stored_path="x"))
        db.commit()

        workspace = load_workspace(db, tender.id)
        assert workspace is not None
        assert workspace["metrics"]["forms"] == 1
        assert workspace["metrics"]["unresolved"] == 0
        assert len(workspace["tender_documents"]) == 1
        assert len(workspace["forms"]) == 1
        assert len(workspace["tasks"]) == 1
        assert workspace["forms"][0]["fields_required"] == ["Signature"]


def test_unresolved_counts_review_requirements_and_open_issues() -> None:
    with _session() as db:
        tender = Tender(title="Demo tender")
        db.add(tender)
        db.flush()
        db.add(Requirement(tender_id=tender.id, external_id="REQ-1", text="x", check_status=CheckStatus.REVIEW))
        db.add(Requirement(tender_id=tender.id, external_id="REQ-2", text="y", check_status=CheckStatus.PASS))
        from app.models import Issue, IssueStatus

        db.add(Issue(tender_id=tender.id, title="q", question="?", status=IssueStatus.OPEN))
        db.commit()

        workspace = load_workspace(db, tender.id)
        assert workspace is not None
        assert workspace["metrics"]["unresolved"] == 2  # 1 review requirement + 1 open issue
