import {
  CalendarDays,
  Check,
  ChevronsUpDown,
  ClipboardCheck,
  FileStack,
  LayoutDashboard,
  ListChecks,
  Menu,
  MessageSquareWarning,
  Plus,
  Timer,
  X,
} from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { useI18n, type Language, type MessageKey } from "../i18n";
import { daysUntil, relativeDays, urgency } from "../lib/format";
import { useEscape } from "../lib/hooks";
import type { Tender, TenderDeadline, View } from "../types";

const NAV: { id: View; label: MessageKey; icon: typeof LayoutDashboard }[] = [
  { id: "overview", label: "nav.overview", icon: LayoutDashboard },
  { id: "requirements", label: "nav.requirements", icon: ListChecks },
  { id: "documents", label: "nav.documents", icon: FileStack },
  { id: "deadlines", label: "nav.deadlines", icon: CalendarDays },
  { id: "issues", label: "nav.issues", icon: MessageSquareWarning },
  { id: "submission", label: "nav.submission", icon: ClipboardCheck },
];

interface LayoutProps {
  tender: Tender;
  tenders: Tender[];
  view: View;
  counts: Partial<Record<View, number>>;
  submissionDeadline: TenderDeadline | null;
  onNavigate: (view: View) => void;
  onSelectTender: (tenderId: number) => void;
  onCreateTender: () => void;
  children: ReactNode;
}

export function Layout(props: LayoutProps) {
  const { tender, view, children } = props;
  const { t } = useI18n();
  const [menuOpen, setMenuOpen] = useState(false);

  useEscape(menuOpen, () => setMenuOpen(false));

  const navigate = (next: View) => {
    props.onNavigate(next);
    setMenuOpen(false);
  };

  return (
    <div className={`shell ${menuOpen ? "menu-open" : ""}`}>
      <a className="skip-link" href="#main">
        {t("shell.skip")}
      </a>

      <aside className="sidebar" aria-label={t("shell.workspace")}>
        <div className="sidebar-top">
          <Brand />
          <button
            type="button"
            className="icon-button sidebar-close"
            onClick={() => setMenuOpen(false)}
            aria-label={t("shell.closeMenu")}
          >
            <X size={18} />
          </button>
        </div>

        <TenderSwitcher
          tender={tender}
          tenders={props.tenders}
          onSelect={(id) => {
            props.onSelectTender(id);
            setMenuOpen(false);
          }}
        />

        <nav className="nav" aria-label={t("nav.label")}>
          <span
            className="nav-indicator"
            aria-hidden="true"
            style={{ transform: `translateY(calc(${NAV.findIndex((item) => item.id === view)} * var(--nav-step)))` }}
          />
          {NAV.map(({ id, label, icon: Icon }) => {
            const count = props.counts[id] ?? 0;
            return (
              <button
                key={id}
                type="button"
                className={view === id ? "active" : ""}
                aria-current={view === id ? "page" : undefined}
                onClick={() => navigate(id)}
              >
                <Icon size={18} aria-hidden="true" />
                <span>{t(label)}</span>
                {count > 0 && <span className="nav-count">{count}</span>}
              </button>
            );
          })}
        </nav>

        <button
          type="button"
          className="sidebar-new"
          onClick={() => {
            props.onCreateTender();
            setMenuOpen(false);
          }}
        >
          <Plus size={16} />
          {t("shell.newTender")}
        </button>

        <div className="sidebar-footer">{t("app.prototype")}</div>
      </aside>

      <div className="scrim" onClick={() => setMenuOpen(false)} aria-hidden="true" />

      <div className="frame">
        <header className="topbar">
          <button
            type="button"
            className="icon-button menu-button"
            onClick={() => setMenuOpen(true)}
            aria-label={t("shell.openMenu")}
            aria-expanded={menuOpen}
          >
            <Menu size={19} />
          </button>
          <div className="crumbs">
            <span>{t("shell.workspace")}</span>
            <span className="crumb-sep" aria-hidden="true">/</span>
            <strong>{tender.title}</strong>
          </div>
          <div className="topbar-actions">
            {props.submissionDeadline && (
              <SubmissionCountdown deadline={props.submissionDeadline} onClick={() => navigate("deadlines")} />
            )}
            <LanguageSwitch />
          </div>
        </header>

        <main id="main" className="main" tabIndex={-1}>
          {children}
        </main>
      </div>
    </div>
  );
}

function Brand() {
  const { t } = useI18n();
  return (
    <div className="brand">
      <span className="brand-mark" aria-hidden="true">
        <svg viewBox="0 0 32 32" width="30" height="30">
          <rect x="1" y="1" width="30" height="30" rx="9" fill="currentColor" opacity="0.14" />
          <path d="M9 16.5l4.6 4.6L23 11.5" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
      <span className="brand-name">{t("app.name")}</span>
    </div>
  );
}

function TenderSwitcher({
  tender,
  tenders,
  onSelect,
}: {
  tender: Tender;
  tenders: Tender[];
  onSelect: (tenderId: number) => void;
}) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEscape(open, () => setOpen(false));

  useEffect(() => {
    if (!open) return;
    const onClick = (event: MouseEvent) => {
      if (!ref.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, [open]);

  const canSwitch = tenders.length > 1;

  return (
    <div className="switcher" ref={ref}>
      <button
        type="button"
        className="switcher-current"
        onClick={() => canSwitch && setOpen((value) => !value)}
        aria-haspopup={canSwitch ? "listbox" : undefined}
        aria-expanded={canSwitch ? open : undefined}
        aria-label={canSwitch ? t("shell.switchTender") : undefined}
        disabled={!canSwitch}
      >
        <span className="switcher-text">
          <small>{t("shell.currentTender")}</small>
          <strong>{tender.title}</strong>
          {tender.reference_number && <span className="mono">{tender.reference_number}</span>}
        </span>
        {canSwitch && <ChevronsUpDown size={16} aria-hidden="true" />}
      </button>

      {open && (
        <ul className="switcher-menu" role="listbox" aria-label={t("shell.switchTender")}>
          {tenders.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                role="option"
                aria-selected={item.id === tender.id}
                onClick={() => {
                  setOpen(false);
                  if (item.id !== tender.id) onSelect(item.id);
                }}
              >
                <span>
                  <strong>{item.title}</strong>
                  {item.reference_number && <small className="mono">{item.reference_number}</small>}
                </span>
                {item.id === tender.id && <Check size={16} aria-hidden="true" />}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function SubmissionCountdown({ deadline, onClick }: { deadline: TenderDeadline; onClick: () => void }) {
  const { t } = useI18n();
  if (!deadline.due_at) return null;
  const days = daysUntil(deadline.due_at);
  return (
    <button type="button" className={`countdown countdown-${urgency(days)}`} onClick={onClick}>
      <Timer size={15} aria-hidden="true" />
      <span className="countdown-label">{t("deadlines.kind.submission")}</span>
      <strong>{relativeDays(days, t)}</strong>
    </button>
  );
}

function LanguageSwitch() {
  const { language, setLanguage, t } = useI18n();
  const options: Language[] = ["de", "en"];
  return (
    <div className="segmented" role="group" aria-label={t("shell.language")}>
      {options.map((option) => (
        <button
          key={option}
          type="button"
          className={language === option ? "active" : ""}
          aria-pressed={language === option}
          onClick={() => setLanguage(option)}
        >
          {option.toUpperCase()}
        </button>
      ))}
    </div>
  );
}
