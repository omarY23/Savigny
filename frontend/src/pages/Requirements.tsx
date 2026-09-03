import { ExternalLink, Filter, Save } from "lucide-react";
import { useMemo, useState } from "react";

import { api } from "../api";
import { StatusBadge } from "../components/StatusBadge";
import type { Requirement, WorkStatus, Workspace } from "../types";

interface Props {
  workspace: Workspace;
  onRefresh: () => Promise<void>;
  onOpenSource: (requirement: Requirement) => void;
}

export function Requirements({ workspace, onRefresh, onOpenSource }: Props) {
  const [filter, setFilter] = useState("ALL");
  const [saving, setSaving] = useState<number | null>(null);
  const categories = useMemo(() => Array.from(new Set(workspace.requirements.map((item) => item.category))), [workspace]);
  const visible = workspace.requirements.filter((item) => filter === "ALL" || item.category === filter || item.check_status === filter);

  async function save(item: Requirement, field: string, value: string) {
    setSaving(item.id);
    const payload = field === "owner"
      ? { owner: value }
      : { work_status: value as WorkStatus };
    await api.updateRequirement(workspace.tender.id, item.id, payload);
    await onRefresh();
    setSaving(null);
  }

  return (
    <>
      <header className="page-header"><div><span className="eyebrow">Work package</span><h1>Requirements</h1><p>Assign, track, and review every tender obligation.</p></div></header>
      <div className="toolbar"><Filter size={17} /><select value={filter} onChange={(event) => setFilter(event.target.value)}><option value="ALL">All requirements</option>{categories.map((category) => <option key={category}>{category}</option>)}<option value="FAIL">Failed checks</option><option value="MISSING">Missing</option><option value="REVIEW">Needs review</option></select><span>{visible.length} shown</span></div>
      <section className="panel table-panel">
        <div className="data-table requirement-table">
          <div className="table-head"><span>Requirement</span><span>Compliance</span><span>Owner</span><span>Work status</span><span>Source</span></div>
          {visible.map((item) => (
            <div className="table-row" key={item.id}>
              <div><div className="id-line"><strong>{item.external_id}</strong><span>{item.category}</span>{item.mandatory && <em>Mandatory</em>}</div><p>{item.text}</p><small>{item.comment || "No internal comment"}</small></div>
              <div><StatusBadge status={item.check_status} /><small>{item.check_reason}</small></div>
              <div><input aria-label="Owner" defaultValue={item.owner} onBlur={(event) => event.target.value !== item.owner && save(item, "owner", event.target.value)} /></div>
              <div><select value={item.work_status} onChange={(event) => save(item, "work_status", event.target.value as WorkStatus)}><option value="NOT_STARTED">Not started</option><option value="IN_PROGRESS">In progress</option><option value="REVIEW">Review</option><option value="DONE">Done</option></select>{saving === item.id && <span className="saving"><Save size={13} /> Saving</span>}</div>
              <div><button className="link-button" onClick={() => onOpenSource(item)}>{item.source_section}<ExternalLink size={14} /></button><small>Page {item.source_page ?? "n/a"}</small></div>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
