# app/llm/policy.py

from enum import Enum

from pydantic import BaseModel


class DataSensitivity(
    str,
    Enum,
):
    PUBLIC = "public"

    INTERNAL = "internal"

    CONFIDENTIAL = "confidential"

    RESTRICTED = "restricted"


class LLMPolicy(BaseModel):
    """
    Security rules for routing content to external
    inference providers.

    Defaults are deliberately conservative.
    """

    allow_external_public: bool = True

    allow_external_internal: bool = False

    allow_external_confidential: bool = False

    allow_external_restricted: bool = False

    def external_allowed(
        self,
        sensitivity: DataSensitivity,
    ) -> bool:

        if sensitivity == DataSensitivity.PUBLIC:
            return self.allow_external_public

        if sensitivity == DataSensitivity.INTERNAL:
            return self.allow_external_internal

        if sensitivity == DataSensitivity.CONFIDENTIAL:
            return (
                self.allow_external_confidential
            )

        return (
            self.allow_external_restricted
        )