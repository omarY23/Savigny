import { AlertTriangle, FileUp, LoaderCircle, RotateCw, ScanText } from "lucide-react";
import { useRef, useState } from "react";

import { api } from "../api";
import { useI18n } from "../i18n";
import { formatInstant, percent } from "../lib/format";
import type { TenderDocument, View, Workspace } from "../types";
import { useToast } from "./Toast";
import { EmptyState, Panel, ProgressBar } from "./ui";

function RateLimitStatus({ detail }: { detail?: TenderDocument["analysis_detail"] }) {
  const { t } = useI18n();
  if (detail?.phase !== "rate_limited" && detail?.phase !== "pacing" && detail?.phase !== "connection_retry") return null;
  const seconds = Math.max(0, Math.ceil((Date.parse(detail.retry_at ?? "") - Date.now()) / 1000));
  return <small role="status">{t(detail.phase === "connection_retry" ? "analysis.connectionRetry" : detail.phase === "pacing" ? "analysis.pacing" : "analysis.rateLimited", { provider: detail.provider ?? "LLM", seconds: Number.isFinite(seconds) ? seconds : 0 })}</small>;
}

export function isAnalysing(document: TenderDocument): boolean {
  return document.analysis_status === "pending" || document.analysis_status === "running";
}

/** Overview banner: prompts for the tender PDF, or reports analysis state. */
export function AnalysisBanner({ workspace, navigate }: { workspace: Workspace; navigate: (view: View) => void }) {
  const { t } = useI18n();
  const documents = workspace.tender_documents;
  const bid = workspace.bid_analysis;
  const running = documents.find(isAnalysing);
  const bidRunning = bid !== null && ["pending", "running"].includes(bid.status);
  const failed = documents.find((item) => item.analysis_status === "failed");
  const ready = documents.find((item) => item.analysis_status === "ready");

  let tone = "info";
  let message = "";
  if (documents.length === 0) message = t("analysis.bannerEmpty");
  else if (running) message = t("analysis.bannerRunning");
  else if (ready) message = t("analysis.bannerReady");
  else if (failed && !documents.some((item) => item.analysis_status === "done")) {
    tone = "danger";
    message = t("analysis.bannerFailed", { error: failed.analysis_error });
  }
  if (!message && bidRunning) message = t("bid.running");
  else if (!message && bid?.status === "failed") {
    tone = "danger";
    message = t("bid.failed", { error: bid.error });
  }
  if (!message) return null;

  return (
    <div className={`banner banner-${tone} reveal`}>
      {running || (bidRunning && message === t("bid.running")) ? <LoaderCircle size={18} className="spin" /> : tone === "danger" ? <AlertTriangle size={18} /> : <ScanText size={18} />}
      <span>{message}{running && <RateLimitStatus detail={running.analysis_detail} />}</span>
      <button type="button" className="link-button" onClick={() => navigate("documents")}>
        {t("analysis.open")}
      </button>
    </div>
  );
}

/** Upload of tender PDFs with live analysis status. */
export function TenderDocumentsPanel({ workspace, refresh }: { workspace: Workspace; refresh: () => Promise<void> }) {
  const { t, locale } = useI18n();
  const toast = useToast();
  const inputRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [retrying, setRetrying] = useState<number | null>(null);

  async function upload(file: File) {
    setUploading(true);
    try {
      await api.uploadTenderDocument(workspace.tender.id, file);
      await refresh();
      toast.success(t("analysis.started", { name: file.name }));
    } catch (caught) {
      toast.error(caught);
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  async function retry(document: TenderDocument) {
    setRetrying(document.id);
    try {
      await api.reanalyzeTenderDocument(workspace.tender.id, document.id);
      await refresh();
    } catch (caught) {
      toast.error(caught);
    } finally {
      setRetrying(null);
    }
  }

  return (
    <Panel
      title={t("analysis.title")}
      index={1}
      action={
        <button type="button" className="button primary small" disabled={uploading} onClick={() => inputRef.current?.click()}>
          <FileUp size={15} aria-hidden="true" />
          {t("analysis.upload")}
        </button>
      }
    >
      <input
        ref={inputRef}
        className="visually-hidden"
        type="file"
        accept=".pdf,application/pdf"
        tabIndex={-1}
        aria-hidden="true"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) void upload(file);
        }}
      />
      <p className="muted panel-hint">{t("analysis.hint")}</p>
      {workspace.tender_documents.length === 0 ? (
        <EmptyState icon={<ScanText size={18} />}>{t("analysis.empty")}</EmptyState>
      ) : (
        <ul className="file-list">
          {workspace.tender_documents.map((document) => (
            <li key={document.id} className="tender-doc">
              <span className="file-icon" aria-hidden="true">
                {isAnalysing(document) ? <LoaderCircle size={18} className="spin" /> : <ScanText size={18} />}
              </span>
              <span className="file-text">
                <strong>{document.filename}</strong>
                {document.analysis_status === "running" && <RateLimitStatus detail={document.analysis_detail} />}
                <small>
                  {formatInstant(document.uploaded_at, locale)}
                  {document.analysis_status === "running" && document.analysis_total > 0 &&
                    ` · ${t("analysis.progress", { done: document.analysis_done, total: document.analysis_total })}`}
                  {document.analysis_status === "failed" && ` · ${document.analysis_error}`}
                </small>
                {document.analysis_status === "running" && document.analysis_total > 0 && (
                  <ProgressBar value={percent(document.analysis_done, document.analysis_total)} label={document.filename} />
                )}
              </span>
              <div className="form-actions">
                <span className={`badge badge-${document.analysis_status === "done" ? "ok" : "warn"}`}>
                  <span className="badge-dot" aria-hidden="true" />
                  {t(`analysis.status.${document.analysis_status}`)}
                </span>
              {!isAnalysing(document) && (
                <button type="button" className="button ghost small" disabled={retrying !== null} onClick={() => void retry(document)}>
                  <RotateCw size={14} aria-hidden="true" />
                  {t("analysis.retry")}
                </button>
              )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

/** Status line of the automated bid check, with retry. */
export function BidAnalysisStatus({ workspace, refresh }: { workspace: Workspace; refresh: () => Promise<void> }) {
  const { t } = useI18n();
  const toast = useToast();
  const run = workspace.bid_analysis;
  if (!run) return null;

  const active = run.status === "pending" || run.status === "running";

  async function rerun() {
    try {
      await api.rerunBidAnalysis(workspace.tender.id);
      await refresh();
    } catch (caught) {
      toast.error(caught);
    }
  }

  return (
    <div className={`banner ${run.status === "failed" ? "banner-danger" : "banner-info"} reveal`}>
      {active ? <LoaderCircle size={18} className="spin" /> : run.status === "failed" ? <AlertTriangle size={18} /> : <ScanText size={18} />}
      <span>
        {t("bid.status", { status: t(`analysis.status.${run.status}`) })}
        {active && run.progress_total > 0 && ` · ${t("bid.progress", { done: run.progress_done, total: run.progress_total })}`}
        {active && <RateLimitStatus detail={run.analysis_detail} />}
        {run.status === "failed" && ` · ${run.error}`}
      </span>
      {!active && (
        <button type="button" className="link-button" onClick={() => void rerun()}>
          {t("bid.rerun")}
        </button>
      )}
    </div>
  );
}
