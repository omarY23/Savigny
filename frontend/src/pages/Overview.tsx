import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronRight,
  FileCheck2,
  FileUp,
  ListChecks,
  MessageCircleQuestion,
  ShieldAlert,
} from "lucide-react";
import type { ReactNode } from "react";

import { AnalysisBanner } from "../components/TenderDocuments";
import { Avatar, CountUp, EmptyState, Panel, PageHeader, ProgressBar, ReadinessRing, StatusBadge, stagger } from "../components/ui";
import { useI18n } from "../i18n";
import { dateParts, daysUntil, percent, relativeDays, urgency } from "../lib/format";
import type { View } from "../types";
import type { PageProps } from "./types";

interface Action {
  key: string;
  icon: ReactNode;
  title: string;
  detail: string;
  owner?: string;
  onSelect: () => void;
}

export function Overview({ workspace, navigate, openRequirement }: PageProps) {
  const { t } = useI18n();
  const { metrics, tender } = workspace;

  return (
    <>
      <PageHeader
        eyebrow={t("overview.eyebrow")}
        title={tender.title}
        lead={
          <>
            {tender.authority}
            {tender.authority && tender.reference_number && <span className="dot-sep" aria-hidden="true" />}
            {tender.reference_number && <span className="mono">{tender.reference_number}</span>}
          </>
        }
      />

      <AnalysisBanner workspace={workspace} navigate={navigate} />

      <div className="overview-top">
        <section className="hero-card reveal" style={stagger(1)}>
          <ReadinessRing value={metrics.readiness} caption={t("overview.readiness")} size={148} />
          <div className="hero-copy">
            <span className="eyebrow eyebrow-light">{t("overview.readiness")}</span>
            <h2>
              {workspace.submission.blockers.length === 0 ? t("submission.ready") : t("submission.notReady")}
            </h2>
            <p>
              {t("submission.remaining", {
                b: workspace.submission.blockers.length,
                w: workspace.submission.warnings.length,
              })}
            </p>
            <button type="button" className="button light" onClick={() => navigate("submission")}>
              {t("nav.submission")}
              <ArrowRight size={16} aria-hidden="true" />
            </button>
          </div>
        </section>

        <div className="kpi-grid">
          <Kpi
            index={2}
            icon={<ListChecks size={18} />}
            label={t("overview.kpi.requirements")}
            value={<CountUp value={metrics.requirements} />}
            hint={t("overview.kpi.requirementsHint", { n: metrics.mandatory })}
            progress={percent(metrics.mandatory_passed, metrics.mandatory)}
            onSelect={() => navigate("requirements")}
          />
          <Kpi
            index={3}
            icon={<CheckCircle2 size={18} />}
            label={t("overview.kpi.mandatory")}
            value={
              <>
                <CountUp value={metrics.mandatory_passed} />
                <span className="kpi-total">/{metrics.mandatory}</span>
              </>
            }
            hint={t("overview.kpi.mandatoryHint")}
            progress={percent(metrics.mandatory_passed, metrics.mandatory)}
            onSelect={() => navigate("requirements")}
          />
          <Kpi
            index={4}
            icon={<FileCheck2 size={18} />}
            label={t("overview.kpi.documents")}
            value={
              <>
                <CountUp value={metrics.documents_present} />
                <span className="kpi-total">/{metrics.required_documents}</span>
              </>
            }
            hint={t("overview.kpi.documentsHint")}
            progress={percent(metrics.documents_present, metrics.required_documents)}
            onSelect={() => navigate("documents")}
          />
          <Kpi
            index={5}
            icon={<AlertTriangle size={18} />}
            label={t("overview.kpi.issues")}
            value={<CountUp value={metrics.open_issues} />}
            hint={t("overview.kpi.issuesHint")}
            tone={metrics.open_issues > 0 ? "warn" : "ok"}
            onSelect={() => navigate("issues")}
          />
        </div>
      </div>

      <div className="grid-2">
        <NextActions {...{ workspace, navigate, openRequirement }} />
        <UpcomingDeadlines {...{ workspace, navigate }} />
      </div>

      <div className="grid-2 grid-2-wide">
        <Coverage {...{ workspace, navigate }} />
        <Findings {...{ workspace, openRequirement, navigate }} />
      </div>
    </>
  );
}

function Kpi({
  index,
  icon,
  label,
  value,
  hint,
  progress,
  tone,
  onSelect,
}: {
  index: number;
  icon: ReactNode;
  label: string;
  value: ReactNode;
  hint: string;
  progress?: number;
  tone?: "ok" | "warn";
  onSelect: () => void;
}) {
  return (
    <button type="button" className={`kpi reveal ${tone ? `kpi-${tone}` : ""}`} style={stagger(index)} onClick={onSelect}>
      <span className="kpi-icon" aria-hidden="true">
        {icon}
      </span>
      <span className="kpi-label">{label}</span>
      <strong className="kpi-value numeric">{value}</strong>
      <span className="kpi-hint">{hint}</span>
      {progress !== undefined && <ProgressBar value={progress} label={label} />}
    </button>
  );
}

function NextActions({ workspace, navigate, openRequirement }: Pick<PageProps, "workspace" | "navigate" | "openRequirement">) {
  const { t } = useI18n();

  const actions: Action[] = [
    ...workspace.requirements
      .filter((item) => item.mandatory && (item.check_status === "FAIL" || item.check_status === "MISSING"))
      .map<Action>((item) => ({
        key: `req-${item.id}`,
        icon: <ShieldAlert size={18} />,
        title: t("overview.action.requirement", { id: item.external_id }),
        detail: item.check_reason,
        owner: item.owner,
        onSelect: () => openRequirement(item.id),
      })),
    ...workspace.required_documents
      .filter((item) => item.mandatory && item.status === "MISSING")
      .map<Action>((item) => ({
        key: `doc-${item.id}`,
        icon: <FileUp size={18} />,
        title: t("overview.action.document", { name: item.name }),
        detail: item.source_section,
        onSelect: () => navigate("documents"),
      })),
    ...workspace.issues
      .filter((item) => item.status === "OPEN")
      .map<Action>((item) => ({
        key: `issue-${item.id}`,
        icon: <MessageCircleQuestion size={18} />,
        title: t("overview.action.issue"),
        detail: item.title,
        owner: item.owner,
        onSelect: () => navigate("issues"),
      })),
  ].slice(0, 4);

  return (
    <Panel title={t("overview.next")} index={6}>
      {actions.length === 0 ? (
        <EmptyState icon={<CheckCircle2 size={18} />}>{t("overview.nextEmpty")}</EmptyState>
      ) : (
        <ul className="action-list">
          {actions.map((action) => (
            <li key={action.key}>
              <button type="button" className="action-item" onClick={action.onSelect}>
                <span className="action-icon" aria-hidden="true">
                  {action.icon}
                </span>
                <span className="action-text">
                  <strong>{action.title}</strong>
                  <small>{action.detail}</small>
                </span>
                {action.owner && (
                  <span className="action-owner">
                    <Avatar name={action.owner} />
                    <span>{action.owner}</span>
                  </span>
                )}
                <ChevronRight size={16} className="action-chevron" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function UpcomingDeadlines({ workspace, navigate }: Pick<PageProps, "workspace" | "navigate">) {
  const { t, locale } = useI18n();
  const upcoming = workspace.deadlines
    .filter((item): item is typeof item & { due_at: string } => item.due_at !== null && daysUntil(item.due_at) >= 0)
    .slice(0, 4);

  return (
    <Panel title={t("overview.deadlines")} index={7} action={<ViewAll to="deadlines" navigate={navigate} />}>
      {upcoming.length === 0 ? (
        <EmptyState>{t("overview.deadlinesEmpty")}</EmptyState>
      ) : (
        <ul className="deadline-list">
          {upcoming.map((item) => {
            const parts = dateParts(item.due_at, locale);
            const days = daysUntil(item.due_at);
            return (
              <li key={item.id}>
                <span className={`date-tile date-${urgency(days)}`}>
                  <strong>{parts.day}</strong>
                  <span>{parts.month}</span>
                </span>
                <span className="deadline-text">
                  <strong>{item.label}</strong>
                  <small>{item.source_section}</small>
                </span>
                <span className={`pill pill-${urgency(days)}`}>{relativeDays(days, t)}</span>
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}

function Coverage({ workspace, navigate }: Pick<PageProps, "workspace" | "navigate">) {
  const { t, tx } = useI18n();
  const categories = Array.from(
    workspace.requirements.reduce((map, item) => {
      const entry = map.get(item.category) ?? { total: 0, passed: 0 };
      entry.total += 1;
      if (item.check_status === "PASS") entry.passed += 1;
      map.set(item.category, entry);
      return map;
    }, new Map<string, { total: number; passed: number }>()),
  );

  return (
    <Panel title={t("overview.coverage")} index={8} action={<ViewAll to="requirements" navigate={navigate} />}>
      {categories.length === 0 ? (
        <EmptyState>{t("requirements.empty")}</EmptyState>
      ) : (
        <ul className="coverage-list">
          {categories.map(([category, { total, passed }]) => (
            <li key={category}>
              <span className="coverage-name">{tx(`category.${category}`, category)}</span>
              <ProgressBar value={percent(passed, total)} tone={passed === total ? "ok" : "brand"} label={category} />
              <span className="coverage-count numeric">
                {passed}/{total}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function Findings({ workspace, openRequirement, navigate }: Pick<PageProps, "workspace" | "openRequirement" | "navigate">) {
  const { t } = useI18n();
  const findings = workspace.requirements.filter((item) => item.check_status !== "PASS").slice(0, 5);

  return (
    <Panel title={t("overview.findings")} index={9} action={<ViewAll to="requirements" navigate={navigate} />}>
      {findings.length === 0 ? (
        <EmptyState icon={<CheckCircle2 size={18} />}>{t("overview.findingsEmpty")}</EmptyState>
      ) : (
        <ul className="finding-list">
          {findings.map((item) => (
            <li key={item.id}>
              <button type="button" className="finding" onClick={() => openRequirement(item.id)}>
                <StatusBadge status={item.check_status} />
                <span className="mono finding-id">{item.external_id}</span>
                <span className="finding-text">{item.check_reason}</span>
                <span className="finding-owner">
                  <Avatar name={item.owner} />
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function ViewAll({ to, navigate }: { to: View; navigate: (view: View) => void }) {
  const { t } = useI18n();
  return (
    <button type="button" className="link-button" onClick={() => navigate(to)}>
      {t("common.viewAll")}
      <ChevronRight size={15} aria-hidden="true" />
    </button>
  );
}
