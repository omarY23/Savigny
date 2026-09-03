import { AlertCircle, CheckCircle2, Download, PlayCircle, TriangleAlert } from "lucide-react";
import { useState } from "react";

import { api } from "../api";
import type { Workspace } from "../types";

export function Submission({ workspace, onRefresh }: { workspace: Workspace; onRefresh: () => Promise<void> }) {
  const [running, setRunning] = useState(false);
  async function run() { setRunning(true); await api.runSubmissionCheck(workspace.tender.id); await onRefresh(); setRunning(false); }
  return (
    <>
      <header className="page-header"><div><span className="eyebrow">Final review</span><h1>Submission readiness</h1><p>One view of everything that still blocks a compliant bid.</p></div><div className="header-actions"><a className="secondary button" href={api.exportUrl(workspace.tender.id)}><Download size={17} />Export matrix</a><button className="primary" onClick={run} disabled={running}><PlayCircle size={17} />{running ? "Checking..." : "Run final check"}</button></div></header>
      <section className="readiness-hero"><div className="score-ring" style={{ "--score": `${workspace.submission.readiness * 3.6}deg` } as React.CSSProperties}><div><strong>{workspace.submission.readiness}%</strong><span>Ready</span></div></div><div><span className="eyebrow">Current decision</span><h2>{workspace.submission.blockers.length === 0 ? "Ready for controlled submission" : "Not ready for submission"}</h2><p>{workspace.submission.blockers.length} blockers and {workspace.submission.warnings.length} warnings remain.</p><div className="score-legend"><span><CheckCircle2 />{workspace.metrics.checks.PASS} passed</span><span><AlertCircle />{workspace.metrics.checks.REVIEW} review</span><span><TriangleAlert />{workspace.metrics.checks.FAIL + workspace.metrics.checks.MISSING} failed or missing</span></div></div></section>
      <div className="two-column">
        <section className="panel findings blockers"><div className="panel-title"><div><span className="eyebrow">Must fix</span><h2>Blockers</h2></div><strong>{workspace.submission.blockers.length}</strong></div>{workspace.submission.blockers.length === 0 ? <div className="empty"><CheckCircle2 />No blockers detected.</div> : workspace.submission.blockers.map((item) => <article key={item.id}><TriangleAlert /><div><strong>{item.id}</strong><p>{item.message}</p><small>{item.source}</small></div></article>)}</section>
        <section className="panel findings warnings"><div className="panel-title"><div><span className="eyebrow">Needs review</span><h2>Warnings</h2></div><strong>{workspace.submission.warnings.length}</strong></div>{workspace.submission.warnings.length === 0 ? <div className="empty"><CheckCircle2 />No warnings detected.</div> : workspace.submission.warnings.map((item) => <article key={item.id}><AlertCircle /><div><strong>{item.id}</strong><p>{item.message}</p><small>{item.source}</small></div></article>)}</section>
      </div>
    </>
  );
}
