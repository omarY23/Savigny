import { Check, ChevronRight, LoaderCircle, Search } from "lucide-react";
import { useMemo, useState } from "react";

import { api } from "../api";
import { useToast } from "../components/Toast";
import { EmptyState, PageHeader, StatusBadge, stagger } from "../components/ui";
import { useI18n } from "../i18n";
import { CHECK_STATUSES, WORK_STATUSES, REQUIREMENT_SCOPES, type CheckStatus, type Requirement, type RequirementUpdate, type WorkStatus } from "../types";
import type { PageProps } from "./types";

type StatusFilter = "ALL" | CheckStatus;

type RowState = { id: number; state: "saving" | "saved" } | null;

export function Requirements({ workspace, refresh, openRequirement }: PageProps) {
  const { t, tx } = useI18n();
  const toast = useToast();
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<StatusFilter>("ALL");
  const [category, setCategory] = useState("ALL");
  const [scope, setScope] = useState("ALL");
  const [rowState, setRowState] = useState<RowState>(null);

  const requirements = workspace.requirements;

  const categories = useMemo(
    () => Array.from(new Set(requirements.map((item) => item.category))).sort(),
    [requirements],
  );

  const statusCounts = useMemo(() => {
    const counts = { ALL: requirements.length } as Record<StatusFilter, number>;
    for (const value of CHECK_STATUSES) {
      counts[value] = requirements.filter((item) => item.check_status === value).length;
    }
    return counts;
  }, [requirements]);

  const visible = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase();
    return requirements.filter((item) => {
      if (status !== "ALL" && item.check_status !== status) return false;
      if (category !== "ALL" && item.category !== category) return false;
      if (scope !== "ALL" && (item.scope || "unspecified") !== scope) return false;
      if (!needle) return true;
      return [item.external_id, item.text, item.owner, item.category]
        .some((value) => value.toLocaleLowerCase().includes(needle));
    });
  }, [requirements, query, status, category, scope]);

  async function save(item: Requirement, payload: RequirementUpdate) {
    setRowState({ id: item.id, state: "saving" });
    try {
      await api.updateRequirement(workspace.tender.id, item.id, payload);
      await refresh();
      setRowState({ id: item.id, state: "saved" });
      window.setTimeout(
        () => setRowState((current) => (current?.id === item.id ? null : current)),
        1800,
      );
    } catch (caught) {
      setRowState(null);
      toast.error(caught);
    }
  }

  return (
    <>
      <PageHeader eyebrow={t("requirements.eyebrow")} title={t("requirements.title")} lead={t("requirements.lead")} />

      <div className="toolbar reveal" style={stagger(1)}>
        <label className="search">
          <Search size={16} aria-hidden="true" />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("requirements.search")}
            aria-label={t("requirements.search")}
          />
        </label>

        <div className="chips" role="group" aria-label={t("common.status")}>
          {(["ALL", ...CHECK_STATUSES] as StatusFilter[]).map((value) => (
            <button
              key={value}
              type="button"
              className={`chip-button ${status === value ? "active" : ""}`}
              aria-pressed={status === value}
              onClick={() => setStatus(value)}
            >
              {value === "ALL" ? t("requirements.all") : <StatusLabel status={value} />}
              <span className="chip-count">{statusCounts[value]}</span>
            </button>
          ))}
        </div>

        <select
          className="select-compact"
          value={category}
          onChange={(event) => setCategory(event.target.value)}
          aria-label={t("requirements.allCategories")}
        >
          <option value="ALL">{t("requirements.allCategories")}</option>
          {categories.map((value) => (
            <option key={value} value={value}>
              {tx(`category.${value}`, value)}
            </option>
          ))}
        </select>

        <select className="select-compact" value={scope}
          onChange={(event) => setScope(event.target.value)} aria-label={t("requirements.allScopes")}>
          <option value="ALL">{t("requirements.allScopes")}</option>
          {REQUIREMENT_SCOPES.map((value) => (
            <option key={value} value={value}>
              {tx(`scope.${value}`, value)} ({requirements.filter((item) => (item.scope || "unspecified") === value).length})
            </option>
          ))}
        </select>

        <span className="toolbar-count" aria-live="polite">
          {t("requirements.shown", { n: visible.length, total: requirements.length })}
        </span>
      </div>

      <section className="panel table-panel reveal" style={stagger(2)}>
        <div className="req-table" role="table" aria-label={t("requirements.title")}>
          <div className="req-row req-head" role="row">
            <span role="columnheader">{t("requirements.col.requirement")}</span>
            <span role="columnheader">{t("requirements.col.compliance")}</span>
            <span role="columnheader">{t("common.owner")}</span>
            <span role="columnheader">{t("requirements.col.work")}</span>
            <span role="columnheader">{t("requirements.col.source")}</span>
          </div>

          {visible.length === 0 && <EmptyState>{t("requirements.empty")}</EmptyState>}

          {visible.map((item, index) => (
            <RequirementRow
              key={item.id}
              item={item}
              index={index}
              state={rowState?.id === item.id ? rowState.state : null}
              onSave={(payload) => save(item, payload)}
              onOpen={() => openRequirement(item.id)}
            />
          ))}
        </div>
      </section>
    </>
  );
}

function StatusLabel({ status }: { status: CheckStatus }) {
  const { tx } = useI18n();
  return (
    <>
      <span className={`status-dot tone-${status.toLowerCase()}`} aria-hidden="true" />
      {tx(`status.${status}`, status)}
    </>
  );
}

function RequirementRow({
  item,
  index,
  state,
  onSave,
  onOpen,
}: {
  item: Requirement;
  index: number;
  state: "saving" | "saved" | null;
  onSave: (payload: RequirementUpdate) => void;
  onOpen: () => void;
}) {
  const { t, tx } = useI18n();

  const commitOwner = (value: string) => {
    const owner = value.trim();
    if (owner && owner !== item.owner) onSave({ owner });
  };

  return (
    <div className="req-row reveal-row" role="row" style={stagger(Math.min(index, 12))}>
      <div className="req-main" role="cell">
        <div className="req-id">
          <span className="mono">{item.external_id}</span>
          <span className="chip">{tx(`category.${item.category}`, item.category)}</span>
          <span className="chip">{tx(`scope.${item.scope || "unspecified"}`, item.scope || "unspecified")}</span>
          {item.mandatory && <span className="chip chip-danger">{t("common.mandatory")}</span>}
        </div>
        <p>{item.text}</p>
        {item.comment && <small className="req-comment">{item.comment}</small>}
      </div>

      <div className="req-compliance" role="cell">
        <StatusBadge status={item.check_status} />
        <small>{item.check_reason}</small>
      </div>

      <div role="cell">
        <input
          className="input-compact"
          defaultValue={item.owner}
          key={item.owner}
          aria-label={t("requirements.ownerLabel", { id: item.external_id })}
          onBlur={(event) => commitOwner(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") event.currentTarget.blur();
          }}
        />
      </div>

      <div className="req-work" role="cell">
        <select
          className="input-compact"
          value={item.work_status}
          aria-label={t("requirements.workLabel", { id: item.external_id })}
          onChange={(event) => onSave({ work_status: event.target.value as WorkStatus })}
        >
          {WORK_STATUSES.map((value) => (
            <option key={value} value={value}>
              {tx(`status.${value}`, value)}
            </option>
          ))}
        </select>
        {state && (
          <span className={`row-state row-${state}`}>
            {state === "saving" ? <LoaderCircle size={13} className="spin" /> : <Check size={13} />}
            {state === "saving" ? t("common.saving") : t("common.saved")}
          </span>
        )}
      </div>

      <div className="req-source" role="cell">
        <button type="button" className="source-button" onClick={onOpen} aria-label={`${t("requirements.openSource")}: ${item.external_id}`}>
          <span>
            <strong>{item.source_section || "—"}</strong>
            {item.source_page != null && <small>{t("common.page", { n: item.source_page })}</small>}
          </span>
          <ChevronRight size={16} aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
