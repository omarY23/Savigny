# tests/product/test_contract.py

from app.product.contract import (
    build_requirements_contract,
    condition_to_contract,
    requirement_to_contract,
)
from app.product.models.compliance import (
    TenderAnalysis,
)
from app.product.models.requirements import (
    Requirement,
    RequirementCategory,
    RequirementCondition,
    RequirementSource,
    RequirementType,
)


def _requirement(title, description, quote, conditions, req_id=None, requirement_type=RequirementType.REQUIRED):
    return Requirement(
        requirement_id=req_id,
        title=title,
        description=description,
        requirement_type=requirement_type,
        category=RequirementCategory.EXPERIENCE,
        conditions=conditions,
        sources=[
            RequirementSource(
                page=24,
                block_ids=[],
                quote=quote,
            )
        ],
    )


def test_condition_to_contract_matches_condition_in_shape() -> None:
    condition = RequirementCondition(label="At least 3 references", operator="gte", expected_value="3")
    assert condition_to_contract(condition) == {
        "label": "At least 3 references",
        "operator": "gte",
        "expected_value": "3",
    }


def test_condition_to_contract_present_check_uses_empty_expected_value() -> None:
    condition = RequirementCondition(label="Insurance policy provided", operator="present", expected_value="")
    contract = condition_to_contract(condition)
    assert contract["operator"] == "present"
    assert contract["expected_value"] == ""


def test_requirement_to_contract_includes_conditions_and_sources() -> None:
    requirement = _requirement(
        "References",
        "Submit three references.",
        "Submit three references.",
        [RequirementCondition(label="At least 3 references", operator="gte", expected_value="3")],
        req_id="REQ-31",
    )
    contract = requirement_to_contract(requirement, "REQ-31")

    assert contract["external_id"] == "REQ-31"
    assert contract["category"] == "experience"
    assert contract["text"] == "Submit three references."
    assert contract["mandatory"] is True
    assert contract["source_page"] == 24
    assert contract["source_document"] == ""
    assert contract["source_section"] == ""
    assert len(contract["conditions"]) == 1
    assert contract["conditions"][0] == {
        "label": "At least 3 references",
        "operator": "gte",
        "expected_value": "3",
    }
    assert len(contract["sources"]) == 1
    assert contract["sources"][0]["quote"] == "Submit three references."
    assert contract["sources"][0]["page"] == 24


def test_mandatory_flag_maps_requirement_type() -> None:
    required = _requirement("A", "a", "a", [], requirement_type=RequirementType.REQUIRED)
    optional = _requirement("B", "b", "b", [], requirement_type=RequirementType.OPTIONAL)
    conditional = _requirement("C", "c", "c", [], requirement_type=RequirementType.CONDITIONAL)

    assert requirement_to_contract(required, "REQ-1")["mandatory"] is True
    assert requirement_to_contract(optional, "REQ-2")["mandatory"] is False
    assert requirement_to_contract(conditional, "REQ-3")["mandatory"] is True


def test_build_requirements_contract_synthesizes_missing_ids() -> None:
    r1 = _requirement("A", "desc a", "quote a", [], req_id=None)
    r2 = _requirement("B", "desc b", "quote b", [], req_id="REQ-50")
    analysis = TenderAnalysis(requirements=[r1, r2])

    contract = build_requirements_contract(analysis)

    assert len(contract) == 2
    assert contract[0]["external_id"] == "REQ-001"
    assert contract[1]["external_id"] == "REQ-50"
    assert contract[0]["conditions"] == []
    assert contract[1]["conditions"] == []


def test_build_requirements_contract_carries_decomposed_conditions() -> None:
    requirement = _requirement(
        "References",
        "Submit three references within five years.",
        "Submit three references within five years.",
        [
            RequirementCondition(label="At least 3 references", operator="gte", expected_value="3"),
            RequirementCondition(label="Within last 5 years", operator="within", expected_value="5 years"),
        ],
        req_id="REQ-31",
    )
    analysis = TenderAnalysis(requirements=[requirement])

    contract = build_requirements_contract(analysis)

    assert len(contract[0]["conditions"]) == 2
    assert contract[0]["conditions"][0]["operator"] == "gte"
    assert contract[0]["conditions"][1]["operator"] == "within"
