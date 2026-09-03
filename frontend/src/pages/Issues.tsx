import { MessageSquarePlus } from "lucide-react";
import { FormEvent, useState } from "react";

import { api } from "../api";
import { StatusBadge } from "../components/StatusBadge";
import type { Workspace } from "../types";

export function Issues({ workspace, onRefresh }: { workspace: Workspace; onRefresh: () => Promise<void> }) {
  const [title, setTitle] = useState("");
  const [question, setQuestion] = useState("");
  const [owner, setOwner] = useState("Fahad");
  const [requirementId, setRequirementId] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    await api.createIssue(workspace.tender.id, { title, question, owner, ...(requirementId ? { requirement_id: Number(requirementId) } : {}) });
    setTitle(""); setQuestion(""); setRequirementId("");
    await onRefresh();
  }

  return (
    <>
      <header className="page-header"><div><span className="eyebrow">Clarifications</span><h1>Issue tracker</h1><p>Record ambiguous requirements and bidder questions.</p></div></header>
      <div className="two-column issues-layout">
        <section className="panel">
          <div className="panel-title"><div><span className="eyebrow">New item</span><h2>Create clarification question</h2></div><MessageSquarePlus /></div>
          <form className="stack-form" onSubmit={submit}><label>Requirement<select value={requirementId} onChange={(event) => setRequirementId(event.target.value)}><option value="">General issue</option>{workspace.requirements.map((item) => <option key={item.id} value={item.id}>{item.external_id} / {item.category}</option>)}</select></label><label>Title<input required value={title} onChange={(event) => setTitle(event.target.value)} /></label><label>Question<textarea required rows={5} value={question} onChange={(event) => setQuestion(event.target.value)} /></label><label>Owner<input value={owner} onChange={(event) => setOwner(event.target.value)} /></label><button className="primary">Create issue</button></form>
        </section>
        <section className="panel">
          <div className="panel-title"><div><span className="eyebrow">Team queue</span><h2>Tender questions</h2></div></div>
          <div className="issue-list">{workspace.issues.map((item) => <article key={item.id}><div><StatusBadge status={item.status} /><small>{item.owner}</small></div><h3>{item.title}</h3><p>{item.question}</p>{item.answer && <blockquote>{item.answer}</blockquote>}<button className="secondary" disabled={item.status !== "OPEN"} onClick={async () => { await api.updateIssue(workspace.tender.id, item.id, { status: "ANSWERED", answer: "Answer received and recorded by the bid team." }); await onRefresh(); }}>Mark answered</button></article>)}</div>
        </section>
      </div>
    </>
  );
}
