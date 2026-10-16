import { CheckCheck, Link2, MessageSquarePlus, MessageSquareReply } from "lucide-react";
import { useState, type FormEvent } from "react";

import { api } from "../api";
import { useToast } from "../components/Toast";
import { Avatar, EmptyState, Panel, PageHeader, StatusBadge } from "../components/ui";
import { useI18n } from "../i18n";
import { formatInstant } from "../lib/format";
import type { Issue, IssueUpdate } from "../types";
import type { PageProps } from "./types";

type Tab = "open" | "all";

export function Issues({ workspace, refresh }: PageProps) {
  const { t } = useI18n();
  const toast = useToast();
  const [tab, setTab] = useState<Tab>("open");

  const [title, setTitle] = useState("");
  const [question, setQuestion] = useState("");
  const [owner, setOwner] = useState("");
  const [requirementId, setRequirementId] = useState("");
  const [creating, setCreating] = useState(false);

  const requirementsById = new Map(workspace.requirements.map((item) => [item.id, item]));
  const openCount = workspace.issues.filter((item) => item.status === "OPEN").length;
  const visible = tab === "open" ? workspace.issues.filter((item) => item.status === "OPEN") : workspace.issues;

  async function create(event: FormEvent) {
    event.preventDefault();
    setCreating(true);
    try {
      await api.createIssue(workspace.tender.id, {
        title: title.trim(),
        question: question.trim(),
        owner: owner.trim() || t("common.unassigned"),
        ...(requirementId ? { requirement_id: Number(requirementId) } : {}),
      });
      await refresh();
      setTitle("");
      setQuestion("");
      setRequirementId("");
      setTab("open");
      toast.success(t("issues.created"));
    } catch (caught) {
      toast.error(caught);
    } finally {
      setCreating(false);
    }
  }

  async function update(issue: Issue, payload: IssueUpdate, message: string) {
    try {
      await api.updateIssue(workspace.tender.id, issue.id, payload);
      await refresh();
      toast.success(message);
    } catch (caught) {
      toast.error(caught);
      throw caught;
    }
  }

  return (
    <>
      <PageHeader eyebrow={t("issues.eyebrow")} title={t("issues.title")} lead={t("issues.lead")} />

      <div className="issues-layout">
        <Panel title={t("issues.new")} index={1} className="issue-form-panel" action={<MessageSquarePlus size={18} className="muted" aria-hidden="true" />}>
          <form className="stack-form" onSubmit={create}>
            <label>
              {t("issues.requirement")}
              <select value={requirementId} onChange={(event) => setRequirementId(event.target.value)}>
                <option value="">{t("issues.general")}</option>
                {workspace.requirements.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.external_id} · {item.category}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("issues.titleLabel")}
              <input required minLength={3} maxLength={250} value={title} onChange={(event) => setTitle(event.target.value)} />
            </label>
            <label>
              {t("issues.question")}
              <textarea required minLength={3} rows={5} value={question} onChange={(event) => setQuestion(event.target.value)} />
            </label>
            <label>
              {t("common.owner")}
              <input value={owner} onChange={(event) => setOwner(event.target.value)} placeholder={t("common.unassigned")} />
            </label>
            <button className="button primary" disabled={creating}>
              {creating ? t("common.saving") : t("issues.create")}
            </button>
          </form>
        </Panel>

        <Panel
          title={t("issues.queue")}
          index={2}
          action={
            <div className="segmented segmented-light" role="group" aria-label={t("issues.queue")}>
              <button type="button" className={tab === "open" ? "active" : ""} aria-pressed={tab === "open"} onClick={() => setTab("open")}>
                {t("issues.tab.open")} <span className="numeric">{openCount}</span>
              </button>
              <button type="button" className={tab === "all" ? "active" : ""} aria-pressed={tab === "all"} onClick={() => setTab("all")}>
                {t("issues.tab.all")} <span className="numeric">{workspace.issues.length}</span>
              </button>
            </div>
          }
        >
          {visible.length === 0 ? (
            <EmptyState icon={<CheckCheck size={18} />}>{t("issues.empty")}</EmptyState>
          ) : (
            <ul className="issue-list">
              {visible.map((issue) => (
                <IssueCard
                  key={issue.id}
                  issue={issue}
                  requirementLabel={issue.requirement_id ? requirementsById.get(issue.requirement_id)?.external_id : undefined}
                  onAnswer={(answer) => update(issue, { answer, status: "ANSWERED" }, t("issues.answered"))}
                  onClose={() => update(issue, { status: "CLOSED" }, t("issues.closed"))}
                />
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </>
  );
}

function IssueCard({
  issue,
  requirementLabel,
  onAnswer,
  onClose,
}: {
  issue: Issue;
  requirementLabel?: string;
  onAnswer: (answer: string) => Promise<void>;
  onClose: () => Promise<void>;
}) {
  const { t, locale } = useI18n();
  const [answering, setAnswering] = useState(false);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    try {
      await action();
      setAnswering(false);
      setAnswer("");
    } catch {
      // Already reported by the caller's toast.
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className={`issue-card issue-${issue.status.toLowerCase()}`}>
      <div className="issue-head">
        <StatusBadge status={issue.status} />
        {requirementLabel && (
          <span className="chip">
            <Link2 size={12} aria-hidden="true" />
            {t("issues.linked", { id: requirementLabel })}
          </span>
        )}
        <span className="issue-owner">
          <Avatar name={issue.owner} />
          {issue.owner}
        </span>
      </div>
      <h3>{issue.title}</h3>
      <p>{issue.question}</p>
      <small className="muted">{formatInstant(issue.created_at, locale)}</small>

      {issue.answer && (
        <blockquote className="answer">
          <span className="eyebrow">{t("issues.answer")}</span>
          {issue.answer}
        </blockquote>
      )}

      {answering ? (
        <form
          className="answer-form"
          onSubmit={(event) => {
            event.preventDefault();
            if (answer.trim()) void run(() => onAnswer(answer.trim()));
          }}
        >
          <textarea
            autoFocus
            rows={3}
            required
            value={answer}
            onChange={(event) => setAnswer(event.target.value)}
            placeholder={t("issues.answerPlaceholder")}
            aria-label={t("issues.answer")}
          />
          <div className="form-actions">
            <button type="button" className="button ghost small" onClick={() => setAnswering(false)}>
              {t("common.cancel")}
            </button>
            <button className="button primary small" disabled={busy || !answer.trim()}>
              {t("issues.saveAnswer")}
            </button>
          </div>
        </form>
      ) : (
        issue.status !== "CLOSED" && (
          <div className="issue-actions">
            {issue.status === "OPEN" && (
              <button type="button" className="button secondary small" onClick={() => setAnswering(true)}>
                <MessageSquareReply size={15} aria-hidden="true" />
                {t("issues.recordAnswer")}
              </button>
            )}
            <button type="button" className="button ghost small" disabled={busy} onClick={() => void run(onClose)}>
              {t("issues.closeIssue")}
            </button>
          </div>
        )
      )}
    </li>
  );
}
