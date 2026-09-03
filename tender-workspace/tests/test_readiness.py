from types import SimpleNamespace

from app.models import CheckStatus
from app.services import calculate_readiness


def item(status: CheckStatus, mandatory: bool = True) -> SimpleNamespace:
    return SimpleNamespace(check_status=status, status=status, mandatory=mandatory)


def test_readiness_counts_only_passed_mandatory_items() -> None:
    requirements = [item(CheckStatus.PASS), item(CheckStatus.FAIL), item(CheckStatus.PASS, False)]
    documents = [item(CheckStatus.PASS), item(CheckStatus.MISSING)]
    assert calculate_readiness(requirements, documents, open_issue_count=0) == 50


def test_open_issues_reduce_readiness() -> None:
    requirements = [item(CheckStatus.PASS)]
    documents = [item(CheckStatus.PASS)]
    assert calculate_readiness(requirements, documents, open_issue_count=2) == 96
