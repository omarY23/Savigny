from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import reports, services
from app.database import Base, get_db
from app.models import (
    BidDocument, CheckEvidence, ComplianceRun, ExtractedField, Issue, Requirement,
    RequirementCheck, RequirementSource, RequiredDocument, Task, Tender, TenderDocument,
)
from app.routers import tenders
from app.schemas import ExtractionPayload


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def populate(db):
    tender, other = Tender(title="Review me"), Tender(title="Keep me")
    db.add_all([tender, other])
    db.flush()
    requirement = Requirement(tender_id=tender.id, external_id="R001", text="Daten verschlüsseln.",
                              scope="solution", comment="Original note")
    db.add(requirement)
    db.flush()
    db.add_all([
        TenderDocument(tender_id=tender.id, filename="tender.pdf", stored_path="original.pdf", analysis_status="done"),
        BidDocument(tender_id=tender.id, filename="bid.pdf", stored_path="bid.pdf", processing_status="ANALYZED"),
        Task(tender_id=tender.id, title="Keep task", requirement_id=requirement.id),
        Issue(tender_id=tender.id, requirement_id=requirement.id, title="Keep question", question="What is required?"),
        RequirementSource(requirement_id=requirement.id, document="tender.pdf", quote="Original source quote", page=3),
        RequiredDocument(tender_id=tender.id, name="Certificate"),
        ComplianceRun(tender_id=tender.id, kind="bid_analysis", status="done"),
        Requirement(tender_id=other.id, external_id="KEEP", text="Other tender requirement"),
    ])
    db.flush()
    bid = db.scalar(select(BidDocument))
    check = RequirementCheck(requirement_id=requirement.id, label="Encryption", expected_value="AES")
    db.add(check)
    db.flush()
    db.add_all([
        CheckEvidence(requirement_check_id=check.id, bid_document_id=bid.id, quote="Evidence quote"),
        ExtractedField(bid_document_id=bid.id, field_name="company", field_value="Example"),
    ])
    db.commit()
    return tender.id, other.id


def client_for(db):
    app = FastAPI()
    app.include_router(tenders.router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def test_download_has_all_frontend_records_and_unicode(db):
    tender_id, _ = populate(db)
    with client_for(db) as client:
        response = client.get(f"/api/tenders/{tender_id}/report.md")
    assert response.status_code == 200
    assert "text/markdown" in response.headers["content-type"]
    assert f'tender-{tender_id}-analysis.md' in response.headers["content-disposition"]
    for expected in ["Daten verschlüsseln.", "Original source quote", '"scope": "solution"',
                     "Evidence quote", "Keep task", "Keep question", "Certificate", '"field_name": "company"']:
        assert expected in response.text
    folder = Path(reports.settings.analysis_report_dir) / f"tender-{tender_id}"
    assert (folder / "latest.md").read_text(encoding="utf-8") == response.text
    assert len(list(folder.glob("*manual-export*.md"))) == 1


def test_reset_backs_up_then_clears_only_derived_results_and_keeps_files(db):
    tender_id, other_id = populate(db)
    with client_for(db) as client:
        response = client.post(f"/api/tenders/{tender_id}/reset-analysis")
    assert response.status_code == 200
    workspace = response.json()
    for key in ["requirements", "required_documents", "deadlines", "forms"]:
        assert workspace[key] == []
    assert workspace["bid_analysis"] is None
    assert workspace["tender_documents"][0]["analysis_status"] == "ready"
    assert workspace["tender_documents"][0]["stored_path"] == "original.pdf"
    assert workspace["bid_documents"][0]["filename"] == "bid.pdf"
    assert workspace["bid_documents"][0]["extracted_fields"] == []
    assert workspace["issues"][0]["requirement_id"] is None
    assert workspace["tasks"][0]["requirement_id"] is None
    assert list(db.scalars(select(CheckEvidence))) == []
    assert len(services.load_workspace(db, other_id)["requirements"]) == 1
    folder = Path(reports.settings.analysis_report_dir) / f"tender-{tender_id}"
    [before] = folder.glob("*before-reset*.md")
    assert "Original note" in before.read_text(encoding="utf-8")


@pytest.mark.parametrize("status", ["pending", "running"])
def test_reset_rejects_active_tender_analysis(db, status):
    tender_id, _ = populate(db)
    db.scalar(select(TenderDocument)).analysis_status = status
    db.commit()
    with client_for(db) as client:
        assert client.post(f"/api/tenders/{tender_id}/reset-analysis").status_code == 409
    assert services.load_workspace(db, tender_id)["requirements"]


def test_reset_does_not_clear_data_when_backup_fails(db, monkeypatch):
    tender_id, _ = populate(db)
    def fail(*args, **kwargs):
        raise OSError("Disk full")
    monkeypatch.setattr(services, "write_workspace_report", fail)
    with pytest.raises(OSError, match="Disk full"):
        services.reset_extracted_data(db, tender_id)
    assert services.load_workspace(db, tender_id)["requirements"]


def test_extraction_automatically_saves_report(db):
    tender = Tender(title="Autolog")
    db.add(tender)
    db.commit()
    services.apply_extraction(db, ExtractionPayload.model_validate({
        "tender_id": tender.id, "requirements": [{"external_id": "R002", "category": "technical",
        "text": "Automatically logged requirement", "scope": "solution"}],
    }))
    latest = Path(reports.settings.analysis_report_dir) / f"tender-{tender.id}" / "latest.md"
    assert "Automatically logged requirement" in latest.read_text(encoding="utf-8")


def test_report_missing_tender_returns_404(db):
    with client_for(db) as client:
        assert client.get("/api/tenders/999/report.md").status_code == 404
        assert client.post("/api/tenders/999/reset-analysis").status_code == 404


def test_source_code_fences_do_not_break_report_structure():
    report = reports.render_workspace_report({"tender": {"id": 1}, "requirements": [{"text": "```source```"}]})
    assert "````json" in report
    assert '"text": "```source```"' in report


def test_successful_tender_can_be_reanalysed_and_pending_jobs_are_not_duplicated(db, monkeypatch):
    tender_id, _ = populate(db)
    document = db.scalar(select(TenderDocument))
    called = []
    monkeypatch.setattr(tenders, "run_tender_analysis", called.append)
    with client_for(db) as client:
        url = f"/api/tenders/{tender_id}/tender-documents/{document.id}/analyze"
        assert client.post(url).status_code == 202
        assert called == [document.id]
        assert client.post(url).status_code == 409


def test_reset_rejects_running_bid_compliance(db):
    tender_id, _ = populate(db)
    db.scalar(select(ComplianceRun)).status = "running"
    db.commit()
    with client_for(db) as client:
        assert client.post(f"/api/tenders/{tender_id}/reset-analysis").status_code == 409
