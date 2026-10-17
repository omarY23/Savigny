# tests/product/test_contract_payload.py

import importlib
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.product.contract import (
    build_extraction_payload,
    build_requirements_contract,
    deadline_to_contract,
    unmappable_deadlines,
)
from app.product.models.artifacts import RequiredArtifact
from app.product.models.compliance import TenderAnalysis
from app.product.models.deadlines import TenderDeadline
from app.product.models.requirements import (
    Requirement,
    RequirementCategory,
    RequirementType,
)


WORKSPACE = Path(__file__).resolve().parents[3] / "tender-workspace"


def _person2_schemas():
    """Person 2's real contract models, if the workspace is present."""

    if not (WORKSPACE / "app" / "schemas.py").exists():
        pytest.skip("tender-workspace not available")

    pytest.importorskip("sqlalchemy")

    sys.path.insert(0, str(WORKSPACE))
    try:
        # Person 2's package is also called "app"; import it under its
        # own name without disturbing the backend's "app" package.
        spec = importlib.util.spec_from_file_location(
            "tender_workspace_app",
            WORKSPACE / "app" / "__init__.py",
            submodule_search_locations=[str(WORKSPACE / "app")],
        )
        package = importlib.util.module_from_spec(spec)
        sys.modules["tender_workspace_app"] = package
        spec.loader.exec_module(package)
        return importlib.import_module("tender_workspace_app.schemas")
    finally:
        sys.path.remove(str(WORKSPACE))


def _requirement(requirement_id=None, title="T") -> Requirement:
    return Requirement(
        requirement_id=requirement_id,
        title=title,
        description=f"{title} description",
        requirement_type=RequirementType.REQUIRED,
        category=RequirementCategory.ADMINISTRATIVE,
    )


def _deadline(**overrides) -> TenderDeadline:
    values = {
        "title": "Angebotsfrist",
        "deadline_type": "submission",
        "temporal_kind": "absolute",
        "date": datetime(2026, 10, 15, 12, 0),
        "has_time": True,
        "timezone": "CET",
        "raw_temporal_expression": "15.10.2026, 12:00 Uhr CET",
        "source_quote": "Angebotsfrist 15.10.2026, 12:00 Uhr CET",
        "page": 20,
    }
    values.update(overrides)
    return TenderDeadline(**values)


def _artifact(**overrides) -> RequiredArtifact:
    values = {
        "artifact_id": "F10",
        "name": "Preisblatt",
        "artifact_type": "price_schedule",
        "delivery_stage": "bid_submission",
        "requirement_type": "required",
        "page": 19,
    }
    values.update(overrides)
    return RequiredArtifact(**values)


ANALYSIS = TenderAnalysis(
    requirements=[_requirement("R138"), _requirement(None, "Plan")],
    deadlines=[
        _deadline(),
        _deadline(
            title="Praesentation",
            deadline_type="presentation",
            temporal_kind="range",
            date=None,
            start_date=datetime(2026, 11, 3),
            end_date=datetime(2026, 11, 6),
            timezone=None,
            raw_temporal_expression="03.-06.11.2026",
        ),
        _deadline(
            title="Projektplan",
            deadline_type="delivery",
            temporal_kind="relative",
            date=None,
            raw_temporal_expression="innerhalb von 20 Werktagen nach Zuschlag",
        ),
    ],
    artifacts=[
        _artifact(),
        _artifact(
            artifact_id=None,
            name="ISO-27001-Zertifikat",
            artifact_type="certificate",
        ),
        _artifact(
            artifact_id=None,
            name="Bietergemeinschaftserklaerung",
            artifact_type="declaration",
            requirement_type="conditional",
        ),
    ],
)


def test_payload_validates_against_person2_schema() -> None:
    schemas = _person2_schemas()

    payload = build_extraction_payload(
        ANALYSIS,
        tender_id=7,
        document_name="tender.pdf",
    )

    validated = schemas.ExtractionPayload.model_validate(payload)

    assert validated.tender_id == 7
    assert len(validated.requirements) == 2
    assert len(validated.deadlines) == 3
    assert len(validated.forms) == 1
    assert len(validated.required_documents) == 2


def test_payload_content() -> None:
    payload = build_extraction_payload(ANALYSIS, tender_id=7)

    [form] = payload["forms"]
    assert form["form_id"] == "F10"
    assert form["source_section"] == "p. 19"

    documents = {item["name"]: item for item in payload["required_documents"]}
    assert documents["ISO-27001-Zertifikat"]["mandatory"] is True
    assert documents["Bietergemeinschaftserklaerung"]["mandatory"] is False

    submission, presentation, relative = payload["deadlines"]
    assert submission["due_at"] == "2026-10-15T12:00:00"
    assert submission["label"] == "Angebotsfrist (CET)"
    assert presentation["due_at"] == "2026-11-06T00:00:00"
    assert "03.-06.11.2026" in presentation["label"]
    assert relative["due_at"] is None
    assert relative["temporal_kind"] == "relative"
    assert relative["raw_expression"] == "innerhalb von 20 Werktagen nach Zuschlag"


def test_relative_and_unparsed_deadlines_are_sent_without_date() -> None:
    [relative] = unmappable_deadlines(ANALYSIS)

    assert relative.temporal_kind == "relative"
    unparsed = deadline_to_contract(_deadline(parsed_ok=False))
    assert unparsed["due_at"] is None
    assert unparsed["raw_expression"] == "15.10.2026, 12:00 Uhr CET"


def test_aware_datetimes_are_sent_as_naive_utc() -> None:
    aware = _deadline(
        date=datetime(2026, 10, 15, 12, 0, tzinfo=timezone(timedelta(hours=2)))
    )

    assert deadline_to_contract(aware)["due_at"] == "2026-10-15T10:00:00"


def test_external_ids_are_unique() -> None:
    analysis = TenderAnalysis(
        requirements=[
            _requirement("R1"),
            _requirement("r 1"),
            _requirement(None),
            # A real id equal to a synthetic one.
            _requirement("REQ-003"),
        ]
    )

    ids = [item["external_id"] for item in build_requirements_contract(analysis)]

    assert ids[0] == "R1"
    assert ids[1] == "r 1-2"
    assert ids[2] == "REQ-003-2"
    assert ids[3] == "REQ-003"
    assert len(set(ids)) == 4
