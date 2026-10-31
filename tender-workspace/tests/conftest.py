from types import SimpleNamespace

import pytest

from app import reports


@pytest.fixture(autouse=True)
def isolate_analysis_reports(tmp_path, monkeypatch):
    # Test data must never overwrite a real tender's latest report.
    monkeypatch.setattr(reports, "settings", SimpleNamespace(analysis_report_dir=str(tmp_path / "reports")))
