import {
  CalendarDays,
  ClipboardCheck,
  FileStack,
  Gauge,
  LayoutDashboard,
  ListChecks,
  MessageSquareWarning,
  Plus,
  Scale,
} from "lucide-react";

import type { Tender, View } from "../types";

const items: { id: View; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "requirements", label: "Requirements", icon: ListChecks },
  { id: "documents", label: "Documents", icon: FileStack },
  { id: "deadlines", label: "Deadlines", icon: CalendarDays },
  { id: "issues", label: "Issues", icon: MessageSquareWarning },
  { id: "submission", label: "Submission", icon: ClipboardCheck },
];

interface Props {
  tender: Tender;
  view: View;
  onViewChange: (view: View) => void;
  onCreateTender: () => void;
  children: React.ReactNode;
}

export function Layout({ tender, view, onViewChange, onCreateTender, children }: Props) {
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand"><Scale size={22} /><span>BidReady</span></div>
        <div className="workspace-switcher">
          <small>Current tender</small>
          <strong>{tender.title}</strong>
          <span>{tender.reference_number}</span>
        </div>
        <button className="new-tender" onClick={onCreateTender}><Plus size={16} />New tender</button>
        <nav>
          {items.map(({ id, label, icon: Icon }) => (
            <button key={id} className={view === id ? "active" : ""} onClick={() => onViewChange(id)}>
              <Icon size={18} />{label}
            </button>
          ))}
        </nav>
        <div className="sidebar-footer"><Gauge size={17} />Prototype workspace</div>
      </aside>
      <main className="main">{children}</main>
    </div>
  );
}
