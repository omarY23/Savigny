import { AlertTriangle, CalendarClock, CheckCircle2, FileCheck2, ListChecks } from "lucide-react";

import type { Workspace } from "../types";
import { StatusBadge } from "../components/StatusBadge";

export function Overview({ workspace }: { workspace: Workspace }) {
  const { metrics, deadlines, requirements } = workspace;
  const categories = Array.from(new Set(requirements.map((item) => item.category))).map((category) => ({
    category,
    count: requirements.filter((item) => item.category === category).length,
  }));
  return (
    <>
      <header className="page-header">
        <div><span className="eyebrow">Tender workspace</span><h1>{workspace.tender.title}</h1><p>{workspace.tender.authority} / {workspace.tender.reference_number}</p></div>
        <div className="readiness-mini"><strong>{metrics.readiness}%</strong><span>Bid readiness</span></div>
      </header>
      <div className="metric-grid">
        <article className="metric"><ListChecks /><span>Requirements</span><strong>{metrics.requirements}</strong><small>{metrics.mandatory} mandatory</small></article>
        <article className="metric"><CheckCircle2 /><span>Mandatory passed</span><strong>{metrics.mandatory_passed}/{metrics.mandatory}</strong><small>Compliance decisions</small></article>
        <article className="metric"><FileCheck2 /><span>Required documents</span><strong>{metrics.documents_present}/{metrics.required_documents}</strong><small>Present and verified</small></article>
        <article className="metric"><AlertTriangle /><span>Open issues</span><strong>{metrics.open_issues}</strong><small>Needs team action</small></article>
      </div>
      <div className="two-column">
        <section className="panel">
          <div className="panel-title"><div><span className="eyebrow">Coverage</span><h2>Requirement categories</h2></div></div>
          <div className="category-list">{categories.map((item) => <div key={item.category}><span>{item.category}</span><strong>{item.count}</strong></div>)}</div>
        </section>
        <section className="panel">
          <div className="panel-title"><div><span className="eyebrow">Schedule</span><h2>Upcoming deadlines</h2></div><CalendarClock /></div>
          <div className="compact-timeline">{deadlines.slice(0, 4).map((item) => <div key={item.id}><time>{new Date(item.due_at).toLocaleDateString("en-GB", { day: "2-digit", month: "short" })}</time><span><strong>{item.label}</strong><small>{item.source_section}</small></span></div>)}</div>
        </section>
      </div>
      <section className="panel">
        <div className="panel-title"><div><span className="eyebrow">Attention required</span><h2>Latest compliance findings</h2></div></div>
        <div className="finding-table">{requirements.filter((item) => item.check_status !== "PASS").slice(0, 5).map((item) => <div key={item.id}><StatusBadge status={item.check_status} /><strong>{item.external_id}</strong><span>{item.check_reason}</span><small>{item.owner}</small></div>)}</div>
      </section>
    </>
  );
}
