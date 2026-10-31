from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import Session

from app.database import Base, migrate_schema
from app.models import Requirement, RequiredDocument, Tender
from app.schemas import ExtractionPayload, FormIn
from app.services import apply_extraction, load_workspace


def test_migration_preserves_existing_rows_and_is_repeatable():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE requirements (id INTEGER PRIMARY KEY, text TEXT)"))
        connection.execute(text("INSERT INTO requirements VALUES (1, 'Keep this requirement')"))
        connection.execute(text("CREATE TABLE tender_deadlines (id INTEGER PRIMARY KEY, due_at DATETIME)"))
        connection.execute(text("INSERT INTO tender_deadlines VALUES (1, '2026-10-15 12:00:00'), (2, '2026-09-01 00:00:00')"))
    migrate_schema(engine)
    migrate_schema(engine)
    assert "scope" in {column["name"] for column in inspect(engine).get_columns("requirements")}
    with engine.connect() as connection:
        assert connection.execute(text("SELECT text, scope FROM requirements")).one() == ("Keep this requirement", "unspecified")
        assert connection.execute(text("SELECT has_time FROM tender_deadlines ORDER BY id")).scalars().all() == [1, 0]


def test_refresh_updates_classification_and_retires_only_unmodified_owned_checklist_items():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        tender = Tender(title="Test")
        db.add(tender)
        db.flush()
        db.add(Requirement(tender_id=tender.id, external_id="R014", text="Old plan requirement",
                           source_document="tender.pdf", owner="Alice", comment="Keep my work"))
        for name, fields in [
            ("Old operational report", {}),
            ("Uploaded evidence", {"uploaded_filename": "proof.pdf"}),
            ("Annotated evidence", {"note": "Keep my note"}),
            ("Other tender attachment", {"source_document": "other.pdf"}),
        ]:
            db.add(RequiredDocument(tender_id=tender.id, name=name, **fields))
        db.commit()
        apply_extraction(db, ExtractionPayload.model_validate({
            "tender_id": tender.id, "source_document": "tender.pdf",
            "requirements": [{"external_id": "R014", "category": "delivery",
                              "scope": "contract_delivery", "text": "Project plan after award",
                              "source_document": "tender.pdf"}],
            "required_documents": [{"name": "Insurance certificate"}],
            "forms": [{"name": "Price sheet", "form_id": "F10"}],
            "deadlines": [{"kind": "publication", "label": "Publication",
                           "due_at": "2026-09-01T00:00:00", "has_time": False}],
        }))
        names = set(db.scalars(select(RequiredDocument.name)))
        assert "Old operational report" not in names
        assert {"Uploaded evidence", "Annotated evidence", "Other tender attachment", "Insurance certificate"} <= names
        workspace = load_workspace(db, tender.id)
        [requirement] = workspace["requirements"]
        assert requirement["scope"] == "contract_delivery"
        assert requirement["owner"] == "Alice"
        assert requirement["comment"] == "Keep my work"
        assert workspace["forms"][0]["signature_required"] is False
        assert workspace["deadlines"][0]["has_time"] is False


def test_forms_do_not_invent_a_signature_duty():
    assert FormIn(name="Example API").signature_required is False


def test_logical_document_metadata_survives_storage_and_readiness_counts_one_choice():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        tender = Tender(title="Logical obligations")
        db.add(tender)
        db.commit()
        apply_extraction(db, ExtractionPayload.model_validate({
            "tender_id": tender.id, "source_document": "unrelated.pdf",
            "required_documents": [
                {"name": "Record A / Record B", "alternatives": ["Record A", "Record B"],
                 "mandatory": True, "delivery_stage": "bid_submission",
                 "sources": [{"document": "unrelated.pdf", "page": 4, "quote": "Provide either record"}]},
                {"name": "Conditional document", "mandatory": True, "condition": "When acting jointly",
                 "delivery_stage": "conditional_bid_submission"},
                {"name": "Unknown timing", "mandatory": True, "delivery_stage": "unspecified", "status": "REVIEW"},
            ],
            "forms": [{"name": "Supplier statement", "form_id": "EX-915", "signature_required": True,
                       "signature_sources": [{"document": "unrelated.pdf", "page": 6, "quote": "Sign the statement"}]}],
            "deadlines": [{"kind": "milestone", "label": "Launch", "temporal_kind": "relative",
                           "relative_to": "contract signature", "offset_value": 7,
                           "offset_unit": "weeks", "offset_direction": "after"}],
        }))
        workspace = load_workspace(db, tender.id)
        choice = next(item for item in workspace["required_documents"] if item["alternatives"])
        assert choice["alternatives"] == ["Record A", "Record B"]
        assert choice["sources"][0]["page"] == 4
        assert len(workspace["submission"]["blockers"]) == 1
        assert len(workspace["submission"]["warnings"]) == 2
        assert workspace["forms"][0]["signature_sources"][0]["page"] == 6
        assert workspace["deadlines"][0]["offset_value"] == 7
