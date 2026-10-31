import { FileSearch, FileText, Quote, Save } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";

import { useI18n } from "../i18n";
import type { Requirement, RequirementSource } from "../types";
import { Overlay } from "./Overlay";
import { StatusBadge } from "./ui";

interface Props {
  requirement: Requirement | null;
  onClose: () => void;
  onSave: (requirement: Requirement, dueDate: string, comment: string) => Promise<void>;
}

export function RequirementDrawer({ requirement, onClose, onSave }: Props) {
  const { t, tx } = useI18n();
  const [dueDate, setDueDate] = useState("");
  const [comment, setComment] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setDueDate(requirement?.due_date ?? "");
    setComment(requirement?.comment ?? "");
  }, [requirement]);

  if (!requirement) return null;

  const page = (value: number | null) =>
    value == null ? t("common.pageUnknown") : t("common.pageLong", { n: value });

  // Prefer the grounded source quotes; fall back to the summary location.
  const sources: RequirementSource[] =
    requirement.sources.length > 0
      ? requirement.sources
      : [
          {
            id: 0,
            document: requirement.source_document,
            section: requirement.source_section,
            page: requirement.source_page,
            quote: "",
          },
        ];

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!requirement) return;
    setSaving(true);
    try {
      await onSave(requirement, dueDate, comment);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Overlay
      open
      variant="drawer"
      onClose={onClose}
      eyebrow={t("drawer.eyebrow")}
      label={`${t("drawer.eyebrow")} ${requirement.external_id}`}
      title={<span className="mono">{requirement.external_id}</span>}
    >
      <div className="drawer-meta">
        <span className="chip">{tx(`category.${requirement.category}`, requirement.category)}</span>
        <span className="chip">{tx(`scope.${requirement.scope || "unspecified"}`, requirement.scope || "unspecified")}</span>
        {requirement.mandatory && <span className="chip chip-danger">{t("common.mandatory")}</span>}
      </div>

      <section className="drawer-section">
        <h3>{t("drawer.decision")}</h3>
        <div className={`decision decision-${requirement.check_status.toLowerCase()}`}>
          <StatusBadge status={requirement.check_status} />
          <p>{requirement.check_reason}</p>
        </div>
      </section>

      <section className="drawer-section">
        <h3>{t("drawer.text")}</h3>
        <blockquote className="quote">{requirement.text}</blockquote>
      </section>

      <section className="drawer-section">
        <h3>{t("drawer.sources")}</h3>
        <div className="source-list">
          {sources.map((source, index) => (
            <article className="source-card" key={source.id || index}>
              <FileText size={18} aria-hidden="true" />
              <div>
                <strong>{source.document || "—"}</strong>
                <span>
                  {[source.section, page(source.page)].filter(Boolean).join(" · ")}
                </span>
                {source.quote && <q>{source.quote}</q>}
              </div>
            </article>
          ))}
        </div>
      </section>

      {requirement.checks.length > 0 && (
        <section className="drawer-section">
          <h3>{t("drawer.checks")}</h3>
          <div className="check-list">
            {requirement.checks.map((check) => (
              <article className="check-card" key={check.id}>
                <div className="check-head">
                  <StatusBadge status={check.status} />
                  <strong>{check.label || check.check_type}</strong>
                </div>
                {check.reason && <p>{check.reason}</p>}
                {(check.expected_value || check.actual_value) && (
                  <dl className="check-values">
                    {check.expected_value && (
                      <div>
                        <dt>{t("drawer.expected")}</dt>
                        <dd className="mono">{check.expected_value}</dd>
                      </div>
                    )}
                    {check.actual_value && (
                      <div>
                        <dt>{t("drawer.actual")}</dt>
                        <dd className="mono">{check.actual_value}</dd>
                      </div>
                    )}
                  </dl>
                )}
                {check.evidence.map((item) => (
                  <div className="evidence" key={item.id}>
                    <Quote size={14} aria-hidden="true" />
                    <span>
                      <q>{item.quote}</q>
                      <small>
                        {item.document_name}
                        {item.page != null && ` · ${t("common.page", { n: item.page })}`}
                      </small>
                    </span>
                  </div>
                ))}
              </article>
            ))}
          </div>
        </section>
      )}

      {requirement.evidence_document && (
        <section className="drawer-section">
          <h3>{t("drawer.evidence")}</h3>
          <article className="source-card">
            <FileSearch size={18} aria-hidden="true" />
            <div>
              <strong>{requirement.evidence_document}</strong>
              <span>{page(requirement.evidence_page)}</span>
            </div>
          </article>
        </section>
      )}

      {requirement.conditions.length > 0 && (
        <section className="drawer-section">
          <h3>{t("drawer.conditions")}</h3>
          <ul className="condition-list">
            {requirement.conditions.map((condition) => (
              <li key={condition.id}>
                <StatusBadge status={condition.status} />
                <span>{condition.label}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="drawer-section">
        <h3>{t("drawer.tracking")}</h3>
        <form className="stack-form" onSubmit={submit}>
          <label>
            {t("drawer.dueDate")}
            <input type="date" value={dueDate} onChange={(event) => setDueDate(event.target.value)} />
          </label>
          <label>
            {t("drawer.comment")}
            <textarea
              rows={4}
              value={comment}
              onChange={(event) => setComment(event.target.value)}
              placeholder={t("drawer.commentPlaceholder")}
            />
          </label>
          <button className="button primary" disabled={saving}>
            <Save size={16} aria-hidden="true" />
            {saving ? t("common.saving") : t("common.save")}
          </button>
        </form>
      </section>
    </Overlay>
  );
}
