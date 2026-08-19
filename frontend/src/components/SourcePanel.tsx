import { FileText, Save, X } from "lucide-react";
import { useEffect, useState } from "react";

import type { Requirement } from "../types";
import { StatusBadge } from "./StatusBadge";

export function SourcePanel({ requirement, onClose, onSave }: { requirement: Requirement | null; onClose: () => void; onSave: (requirement: Requirement, dueDate: string, comment: string) => Promise<void> }) {
  const [dueDate, setDueDate] = useState("");
  const [comment, setComment] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setDueDate(requirement?.due_date ?? "");
    setComment(requirement?.comment ?? "");
  }, [requirement]);

  if (!requirement) return null;
  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer" onClick={(event) => event.stopPropagation()}>
        <div className="drawer-header">
          <div><span className="eyebrow">Source evidence</span><h2>{requirement.external_id}</h2></div>
          <button className="icon-button" onClick={onClose} aria-label="Close"><X size={20} /></button>
        </div>
        <section className="source-card">
          <FileText size={20} />
          <div><strong>{requirement.source_document}</strong><span>{requirement.source_section}, page {requirement.source_page ?? "n/a"}</span></div>
        </section>
        <h3>Tender requirement</h3>
        <blockquote>{requirement.text}</blockquote>
        <h3>Compliance decision</h3>
        <div className="decision"><StatusBadge status={requirement.check_status} /><p>{requirement.check_reason}</p></div>
        {requirement.evidence_document && (
          <><h3>Matched bid evidence</h3><section className="source-card"><FileText size={20} /><div><strong>{requirement.evidence_document}</strong><span>Page {requirement.evidence_page ?? "n/a"}</span></div></section></>
        )}
        {requirement.conditions.length > 0 && (
          <><h3>Decomposed checks</h3><div className="condition-list">{requirement.conditions.map((condition) => <div key={condition.id}><StatusBadge status={condition.status} /><span>{condition.label}</span></div>)}</div></>
        )}
        <h3>Team tracking</h3>
        <div className="stack-form">
          <label>Due date<input type="date" value={dueDate} onChange={(event) => setDueDate(event.target.value)} /></label>
          <label>Internal comment<textarea rows={4} value={comment} onChange={(event) => setComment(event.target.value)} placeholder="Add handover notes or follow-up details" /></label>
          <button className="primary" disabled={saving} onClick={async () => { setSaving(true); await onSave(requirement, dueDate, comment); setSaving(false); }}><Save size={16} />{saving ? "Saving..." : "Save tracking details"}</button>
        </div>
      </aside>
    </div>
  );
}
