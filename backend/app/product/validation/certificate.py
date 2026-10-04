# app/product/validation/certificate.py

from dataclasses import dataclass
from datetime import date


@dataclass
class CertificateValidation:
    valid: bool

    reason: str


class CertificateValidator:

    @staticmethod
    def validity(
        *,
        valid_from: date | None,
        valid_until: date | None,
        reference_date: date,
    ) -> CertificateValidation:

        if (
            valid_from
            and reference_date
            < valid_from
        ):

            return CertificateValidation(
                valid=False,
                reason=(
                    "Certificate is not yet valid."
                ),
            )

        if (
            valid_until
            and reference_date
            > valid_until
        ):

            return CertificateValidation(
                valid=False,
                reason=(
                    "Certificate has expired."
                ),
            )

        return CertificateValidation(
            valid=True,
            reason=(
                "Certificate validity period "
                "covers the reference date."
            ),
        )