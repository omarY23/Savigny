import { CalendarClock } from "lucide-react";

import type { Workspace } from "../types";

export function Deadlines({ workspace }: { workspace: Workspace }) {
  return (
    <>
      <header className="page-header"><div><span className="eyebrow">Tender schedule</span><h1>Deadlines</h1><p>Important dates extracted from the tender package.</p></div></header>
      <section className="panel deadline-panel">
        <div className="timeline">
          {workspace.deadlines.map((item, index) => {
            const date = new Date(item.due_at);
            return <div className="timeline-item" key={item.id}><div className="timeline-date"><strong>{date.toLocaleDateString("en-GB", { day: "2-digit" })}</strong><span>{date.toLocaleDateString("en-GB", { month: "short", year: "numeric" })}</span></div><div className={`timeline-marker ${item.kind === "SUBMISSION" ? "critical" : ""}`}><CalendarClock size={17} /></div><div className="timeline-content"><span>{item.kind.replace("_", " ")}</span><h2>{item.label}</h2><p>{date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })} / {item.source_section}</p>{item.kind === "SUBMISSION" && <strong className="deadline-warning">Final bid submission</strong>}</div>{index < workspace.deadlines.length - 1 && <div className="timeline-line" />}</div>;
          })}
        </div>
      </section>
    </>
  );
}
