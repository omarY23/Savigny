import { AlertCircle, CheckCircle2, Download, PlayCircle, TriangleAlert } from "lucide-react";
import { useState, type ReactNode } from "react";

import { api } from "../api";
import { useToast } from "../components/Toast";
import { EmptyState, Panel, PageHeader, ReadinessRing, stagger } from "../components/ui";
import { useI18n } from "../i18n";
import type { Finding } from "../types";
import type { PageProps } from "./types";

export function Submission({ workspace, refresh }: PageProps) {
  const { t } = useI18n();
  const toast = useToast();
  const [running, setRunning] = useState(false);
  const { submission, metrics } = workspace;
  const ready = submission.blockers.length === 0;

  async function run() {
    setRunning(true);
    try {
      const result = await api.runSubmissionCheck(workspace.tender.id);
      await refresh();
      toast.success(
        t("submission.done", {
          b: result.submission.blockers.length,
          w: result.submission.warnings.length,
        }),
      );
    } catch (caught) {
      toast.error(caught);
    } finally {
      setRunning(false);
    }
  }

  return (
    <>
      <PageHeader
        eyebrow={t("submission.eyebrow")}
        title={t("submission.title")}
        lead={t("submission.lead")}
        actions={
          <>
            <a className="button secondary" href={api.exportUrl(workspace.tender.id)} download>
              <Download size={16} aria-hidden="true" />
              {t("submission.export")}
            </a>
            <button type="button" className="button primary" onClick={run} disabled={running}>
              <PlayCircle size={16} className={running ? "spin" : ""} aria-hidden="true" />
              {running ? t("submission.running") : t("submission.run")}
            </button>
          </>
        }
      />

      <section className={`hero-card hero-wide reveal ${ready ? "is-ready" : ""}`} style={stagger(1)}>
        <ReadinessRing value={submission.readiness} caption={t("submission.readyLabel")} size={164} stroke={12} />
        <div className="hero-copy">
          <span className="eyebrow eyebrow-light">{t("overview.readiness")}</span>
          <h2>{ready ? t("submission.ready") : t("submission.notReady")}</h2>
          <p>{t("submission.remaining", { b: submission.blockers.length, w: submission.warnings.length })}</p>
          <div className="legend">
            <span>
              <CheckCircle2 size={15} aria-hidden="true" />
              {t("submission.passed", { n: metrics.checks.PASS })}
            </span>
            <span>
              <AlertCircle size={15} aria-hidden="true" />
              {t("submission.review", { n: metrics.checks.REVIEW })}
            </span>
            <span>
              <TriangleAlert size={15} aria-hidden="true" />
              {t("submission.failed", { n: metrics.checks.FAIL + metrics.checks.MISSING })}
            </span>
          </div>
        </div>
      </section>

      <div className="grid-2">
        <FindingPanel
          index={2}
          tone="danger"
          eyebrow={t("submission.blockersEyebrow")}
          title={t("submission.blockers")}
          items={submission.blockers}
          empty={t("submission.noBlockers")}
          icon={<TriangleAlert size={17} />}
        />
        <FindingPanel
          index={3}
          tone="warn"
          eyebrow={t("submission.warningsEyebrow")}
          title={t("submission.warnings")}
          items={submission.warnings}
          empty={t("submission.noWarnings")}
          icon={<AlertCircle size={17} />}
        />
      </div>
    </>
  );
}

function FindingPanel({
  index,
  tone,
  eyebrow,
  title,
  items,
  empty,
  icon,
}: {
  index: number;
  tone: "danger" | "warn";
  eyebrow: string;
  title: string;
  items: Finding[];
  empty: string;
  icon: ReactNode;
}) {
  return (
    <Panel
      index={index}
      eyebrow={eyebrow}
      title={title}
      className={`findings findings-${tone}`}
      action={<strong className="findings-count numeric">{items.length}</strong>}
    >
      {items.length === 0 ? (
        <EmptyState icon={<CheckCircle2 size={18} />}>{empty}</EmptyState>
      ) : (
        <ul className="findings-list">
          {items.map((item) => (
            <li key={item.id}>
              <span className="findings-icon" aria-hidden="true">
                {icon}
              </span>
              <div>
                <strong className="mono">{item.id}</strong>
                <p>{item.message}</p>
                {item.source && <small className="muted">{item.source}</small>}
              </div>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
