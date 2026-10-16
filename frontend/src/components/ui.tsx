import type { CSSProperties, ReactNode } from "react";

import { useI18n } from "../i18n";
import { humanize, initials } from "../lib/format";
import { useCountUp, useMounted } from "../lib/hooks";

/* ------------------------------------------------------------------ */
/* Status                                                              */
/* ------------------------------------------------------------------ */

type Tone = "ok" | "danger" | "warn" | "neutral";

const STATUS_TONE: Record<string, Tone> = {
  PASS: "ok",
  DONE: "ok",
  ANSWERED: "ok",
  FAIL: "danger",
  MISSING: "danger",
  REVIEW: "warn",
  IN_PROGRESS: "warn",
  OPEN: "warn",
  NOT_STARTED: "neutral",
  CLOSED: "neutral",
  UPLOADED: "neutral",
};

export function statusTone(status: string): Tone {
  return STATUS_TONE[status] ?? "neutral";
}

export function StatusBadge({ status }: { status: string }) {
  const { tx } = useI18n();
  return (
    <span className={`badge badge-${statusTone(status)}`}>
      <span className="badge-dot" aria-hidden="true" />
      {tx(`status.${status}`, humanize(status))}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Layout primitives                                                   */
/* ------------------------------------------------------------------ */

/** Inline style that staggers entrance animations by list position. */
export function stagger(index: number): CSSProperties {
  return { "--i": index } as CSSProperties;
}

interface PageHeaderProps {
  eyebrow: string;
  title: ReactNode;
  lead?: ReactNode;
  actions?: ReactNode;
}

export function PageHeader({ eyebrow, title, lead, actions }: PageHeaderProps) {
  return (
    <header className="page-header reveal" style={stagger(0)}>
      <div className="page-heading">
        <span className="eyebrow">{eyebrow}</span>
        <h1>{title}</h1>
        {lead && <p className="lead">{lead}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </header>
  );
}

interface PanelProps {
  title?: ReactNode;
  eyebrow?: string;
  action?: ReactNode;
  className?: string;
  index?: number;
  children: ReactNode;
}

export function Panel({ title, eyebrow, action, className = "", index = 1, children }: PanelProps) {
  return (
    <section className={`panel reveal ${className}`} style={stagger(index)}>
      {(title || action) && (
        <div className="panel-head">
          <div>
            {eyebrow && <span className="eyebrow">{eyebrow}</span>}
            {title && <h2>{title}</h2>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function EmptyState({ icon, children }: { icon?: ReactNode; children: ReactNode }) {
  return (
    <div className="empty">
      {icon}
      <span>{children}</span>
    </div>
  );
}

export function Avatar({ name }: { name: string }) {
  return (
    <span className="avatar" aria-hidden="true">
      {initials(name)}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Data visualisation                                                  */
/* ------------------------------------------------------------------ */

interface ProgressBarProps {
  value: number;
  tone?: Tone | "brand";
  label?: string;
}

/** Horizontal meter; fills from zero on mount (transform only). */
export function ProgressBar({ value, tone = "brand", label }: ProgressBarProps) {
  const mounted = useMounted();
  const clamped = Math.max(0, Math.min(100, value));
  return (
    <div
      className={`meter meter-${tone}`}
      role="meter"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={clamped}
      aria-label={label}
    >
      <span style={{ transform: `scaleX(${mounted ? clamped / 100 : 0})` }} />
    </div>
  );
}

interface RingProps {
  value: number;
  size?: number;
  stroke?: number;
  caption?: string;
  className?: string;
}

/** Circular readiness gauge with a counting number. */
export function ReadinessRing({ value, size = 132, stroke = 10, caption, className = "" }: RingProps) {
  const mounted = useMounted();
  const shown = useCountUp(value);
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const clamped = Math.max(0, Math.min(100, value));
  const offset = circumference * (1 - (mounted ? clamped : 0) / 100);

  return (
    <div className={`ring ${className}`} style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <defs>
          <linearGradient id="ring-gradient" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="var(--mint-400)" />
            <stop offset="100%" stopColor="var(--brand-500)" />
          </linearGradient>
        </defs>
        <circle className="ring-track" cx={size / 2} cy={size / 2} r={radius} strokeWidth={stroke} />
        <circle
          className="ring-value"
          cx={size / 2}
          cy={size / 2}
          r={radius}
          strokeWidth={stroke}
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      <div className="ring-label">
        <strong className="numeric">{shown}%</strong>
        {caption && <span>{caption}</span>}
      </div>
    </div>
  );
}

/** A number that counts up to its value. */
export function CountUp({ value }: { value: number }) {
  return <>{useCountUp(value)}</>;
}
