import { CalendarClock, Flag } from "lucide-react";
import { Fragment } from "react";

import { EmptyState, Panel, PageHeader, stagger } from "../components/ui";
import { useI18n } from "../i18n";
import { dateParts, daysUntil, formatDate, formatTime, humanize, normalizeKind, relativeDays, urgency } from "../lib/format";
import type { PageProps } from "./types";

export function Deadlines({ workspace }: PageProps) {
  const { t, tx, locale } = useI18n();
  type Dated = (typeof workspace.deadlines)[number] & { due_at: string };
  const deadlines = workspace.deadlines
    .filter((item): item is Dated => item.due_at !== null)
    .sort((a, b) => a.due_at.localeCompare(b.due_at));
  // Relative ("20 working days after award") or unparsed: no date to plot.
  const undated = workspace.deadlines.filter((item) => item.due_at === null);
  // The "today" divider sits before the first deadline that has not passed.
  const todayIndex = deadlines.findIndex((item) => daysUntil(item.due_at) >= 0);

  return (
    <>
      <PageHeader eyebrow={t("deadlines.eyebrow")} title={t("deadlines.title")} lead={t("deadlines.lead")} />

      <section className="panel timeline-panel reveal" style={stagger(1)}>
        {deadlines.length === 0 ? (
          <EmptyState icon={<CalendarClock size={18} />}>{t("deadlines.empty")}</EmptyState>
        ) : (
          <ol className="timeline">
            {deadlines.map((item, index) => {
              const kind = normalizeKind(item.kind);
              const days = daysUntil(item.due_at);
              const state = urgency(days);
              const critical = kind === "submission";
              const parts = dateParts(item.due_at, locale);

              return (
                <Fragment key={item.id}>
                  {index === todayIndex && (
                    <li className="timeline-today" aria-label={t("deadlines.today")}>
                      <span>{t("deadlines.today")}</span>
                    </li>
                  )}
                  <li
                    className={`timeline-item state-${state} ${critical ? "critical" : ""} reveal`}
                    style={stagger(index + 2)}
                  >
                    <time className="timeline-date" dateTime={item.due_at}>
                      <strong className="numeric">{parts.day}</strong>
                      <span>
                        {parts.month} {parts.year}
                      </span>
                    </time>
                    <span className="timeline-node" aria-hidden="true">
                      {critical ? <Flag size={14} /> : <CalendarClock size={14} />}
                    </span>
                    <article className="timeline-card">
                      <div className="timeline-card-head">
                        <span className="eyebrow">{tx(`deadlines.kind.${kind}`, humanize(kind))}</span>
                        <span className={`pill pill-${state}`}>{relativeDays(days, t)}</span>
                      </div>
                      <h2>{item.label}</h2>
                      <p className="timeline-meta">
                        <span className="mono">
                          {formatDate(item.due_at, locale)}
                          {(item.has_time ?? /\d{1,2}:\d{2}/.test(item.raw_expression)) && ` · ${formatTime(item.due_at, locale)}`}
                        </span>
                        {item.source_section && <span>{item.source_section}</span>}
                      </p>
                      {critical && <strong className="critical-note">{t("deadlines.critical")}</strong>}
                    </article>
                  </li>
                </Fragment>
              );
            })}
            {todayIndex === -1 && (
              <li className="timeline-today" aria-label={t("deadlines.today")}>
                <span>{t("deadlines.today")}</span>
              </li>
            )}
          </ol>
        )}
      </section>

      {undated.length > 0 && (
        <Panel title={t("deadlines.relative")} index={deadlines.length + 3}>
          <p className="muted panel-hint">{t("deadlines.relativeLead")}</p>
          <ul className="file-list">
            {undated.map((item) => {
              const kind = normalizeKind(item.kind);
              return (
                <li key={item.id} className="relative-deadline">
                  <span className="file-icon" aria-hidden="true">
                    <CalendarClock size={18} />
                  </span>
                  <span className="file-text">
                    <span className="eyebrow">{tx(`deadlines.kind.${kind}`, humanize(kind))}</span>
                    <strong>{item.label}</strong>
                    <small>
                      „{item.raw_expression}“{item.page != null && ` · ${t("common.page", { n: item.page })}`}
                    </small>
                  </span>
                </li>
              );
            })}
          </ul>
        </Panel>
      )}
    </>
  );
}
