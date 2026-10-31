"""Local, complete snapshots of the workspace payload consumed by the UI."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .config import settings


SECTIONS = [
    ("tender", "Tender"), ("metrics", "Overview metrics"),
    ("requirements", "Requirements, classifications, sources and checks"),
    ("required_documents", "Bid submission documents"), ("forms", "Forms"),
    ("deadlines", "Deadlines"), ("tender_documents", "Uploaded tender PDFs"),
    ("bid_documents", "Uploaded bid documents and extracted fields"),
    ("issues", "Clarification questions"), ("tasks", "Tasks"),
    ("submission", "Submission readiness, blockers and warnings"),
    ("bid_analysis", "Latest bid compliance analysis"),
]


def render_workspace_report(workspace: dict, *, event: str = "manual-export") -> str:
    """Preserve every workspace field without reading environment secrets.

    JSON blocks retain types, nulls, complete quotes and Unicode; heading
    labels aid human review. These are stored API values, before UI locale
    labels or browser translation, not a scrape of visible table rows.
    """
    lines = [
        "# Lincoln analysis report", "",
        f"Generated (UTC): {datetime.now(timezone.utc).isoformat()}",
        f"Event: {event}", "",
        "Complete workspace data supplied to the frontend, including records hidden by filters.",
        "Text is preserved as stored; UI translations and browser translations are not applied.",
        "Deadline has_time=false means no cutoff time was specified.", "",
    ]
    known = dict(SECTIONS)
    for key in [key for key, _ in SECTIONS if key in workspace] + [key for key in workspace if key not in known]:
        value = workspace[key]
        count = f" ({len(value)})" if isinstance(value, list) else ""
        lines.extend([f"## {known.get(key, key)}{count}", ""])
        records = value if isinstance(value, list) else [value]
        if not records:
            lines.extend(["No records.", ""])
        for record in records:
            if isinstance(value, list) and isinstance(record, dict):
                identifier = record.get("external_id") or record.get("form_id") or record.get("id", "")
                lines.extend([f"### Record {identifier}", ""])
            data = json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False)
            # User/source content can contain Markdown code fences itself.
            longest = max((len(item) for item in re.findall(r"`+", data)), default=0)
            fence = "`" * max(3, longest + 1)
            lines.extend([f"{fence}json", data, fence, ""])
    return "\n".join(lines)


def write_workspace_report(workspace: dict, *, event: str) -> tuple[Path, str]:
    tender_id = int(workspace["tender"]["id"])
    folder = Path(settings.analysis_report_dir) / f"tender-{tender_id}"
    folder.mkdir(parents=True, exist_ok=True)
    content = render_workspace_report(workspace, event=event)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    safe_event = re.sub(r"[^a-zA-Z0-9_-]", "-", event)
    archive = folder / f"{stamp}-{safe_event}-{uuid4().hex[:8]}.md"
    archive.write_text(content, encoding="utf-8")
    temporary = folder / f".latest-{uuid4().hex}.tmp"
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(folder / "latest.md")
    return archive, content
