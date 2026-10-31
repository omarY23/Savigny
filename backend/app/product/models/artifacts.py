# app/product/models/artifacts.py

from typing import Literal

from pydantic import BaseModel, Field

from app.product.models.sources import (
    SourceReference,
)


ArtifactType = Literal[
    "form",
    "declaration",
    "certificate",
    "evidence",
    "report",
    "plan",
    "questionnaire",
    "price_schedule",
    "list",
    "profile",
    "agreement",
    "schedule",
    "other",
]


DeliveryStage = Literal[
    "bid_submission",
    "conditional_bid_submission",
    "post_award",
    "on_request",
    "unspecified",
]


ArtifactRequirementType = Literal[
    "required",
    "optional",
    "conditional",
]


class RawArtifact(BaseModel):
    identity_anchor: str | None = None
    signature_anchor: str | None = None
    artifact_id: str | None = None

    source_requirement_id: str | None = None

    name: str

    artifact_type: ArtifactType

    delivery_stage: DeliveryStage

    requirement_type: ArtifactRequirementType

    condition: str | None = None

    evidence_anchor: str


class ArtifactExtraction(BaseModel):
    artifacts: list[
        RawArtifact
    ] = Field(
        default_factory=list
    )


class ArtifactDecision(BaseModel):
    candidate_index: int

    is_artifact: bool

    corrected_name: str | None = None

    corrected_artifact_type: (
        ArtifactType | None
    ) = None

    corrected_delivery_stage: (
        DeliveryStage | None
    ) = None


class ArtifactDecisionBatch(BaseModel):
    decisions: list[
        ArtifactDecision
    ] = Field(
        default_factory=list
    )


class RequiredArtifact(BaseModel):
    fields_required: list[str] = Field(default_factory=list)
    review_note: str = ""
    alternative_group: str | None = None
    alternative_quote: str | None = None
    signature_sources: list[SourceReference] = Field(default_factory=list)
    decision_sources: list[SourceReference] = Field(default_factory=list)
    signature_required: bool = False
    artifact_id: str | None = None

    source_requirement_id: str | None = None

    name: str

    artifact_type: ArtifactType

    delivery_stage: DeliveryStage

    requirement_type: ArtifactRequirementType

    condition: str | None = None

    source_quotes: list[str] = Field(
        default_factory=list
    )

    # Page of the first source.
    page: int | None = None

    block_ids: list[str] = Field(
        default_factory=list
    )

    # Every statement requiring this artifact, with exact
    # page/block provenance. Duplicates merged by
    # deduplication keep all of their sources.
    sources: list[SourceReference] = Field(
        default_factory=list
    )

    parsed_ok: bool = True
