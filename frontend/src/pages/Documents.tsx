import { FileText, PenLine, UploadCloud, X } from "lucide-react";
import { useRef, useState, type DragEvent, type FormEvent } from "react";

import { api } from "../api";
import { BidAnalysisStatus, TenderDocumentsPanel } from "../components/TenderDocuments";
import { AnalysisControls } from "../components/AnalysisControls";
import { useToast } from "../components/Toast";
import { EmptyState, Panel, PageHeader, StatusBadge, stagger } from "../components/ui";
import { useI18n } from "../i18n";
import { formatInstant } from "../lib/format";
import type { PageProps } from "./types";

/** Stored values stay stable (English); labels are translated. */
const DOCUMENT_TYPES = ["Supporting evidence", "Certificate", "Reference projects", "Declaration form", "Pricing"];

const ACCEPT = ".pdf,application/pdf";

export function Documents({ workspace, refresh }: PageProps) {
  const { t, tx, locale } = useI18n();
  const toast = useToast();
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [documentType, setDocumentType] = useState(DOCUMENT_TYPES[0]);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);

  function onDrop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    const dropped = event.dataTransfer.files?.[0];
    if (dropped) setFile(dropped);
  }

  async function upload(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setUploading(true);
    try {
      await api.uploadBidDocument(workspace.tender.id, file, documentType);
      // Refresh first so the confirmation matches what is on screen.
      await refresh();
      toast.success(t("documents.upload.done", { name: file.name }));
      setFile(null);
      if (inputRef.current) inputRef.current.value = "";
    } catch (caught) {
      toast.error(caught);
    } finally {
      setUploading(false);
    }
  }

  const typeLabel = (value: string) => tx(`documents.type.${value}`, value);

  return (
    <>
      <PageHeader eyebrow={t("documents.eyebrow")} title={t("documents.title")} lead={t("documents.lead")} />

      <AnalysisControls workspace={workspace} refresh={refresh} />

      <TenderDocumentsPanel workspace={workspace} refresh={refresh} />

      <form className="upload reveal" style={stagger(1)} onSubmit={upload}>
        <div
          className={`dropzone ${dragging ? "dragging" : ""} ${file ? "has-file" : ""}`}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
        >
          <span className="dropzone-icon" aria-hidden="true">
            <UploadCloud size={22} />
          </span>
          <div className="dropzone-text">
            <strong>{dragging ? t("documents.upload.drop") : t("documents.upload.title")}</strong>
            <span>{t("documents.upload.hint")}</span>
          </div>
          {file ? (
            <span className="file-chip">
              <FileText size={15} aria-hidden="true" />
              <span>{file.name}</span>
              <button
                type="button"
                onClick={() => {
                  setFile(null);
                  if (inputRef.current) inputRef.current.value = "";
                }}
                aria-label={t("documents.upload.remove")}
              >
                <X size={14} />
              </button>
            </span>
          ) : (
            <button type="button" className="button secondary" onClick={() => inputRef.current?.click()}>
              {t("documents.upload.choose")}
            </button>
          )}
          <input
            ref={inputRef}
            className="visually-hidden"
            type="file"
            accept={ACCEPT}
            tabIndex={-1}
            aria-hidden="true"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
        </div>

        <div className="upload-controls">
          <label>
            <span>{t("documents.upload.type")}</span>
            <select value={documentType} onChange={(event) => setDocumentType(event.target.value)}>
              {DOCUMENT_TYPES.map((value) => (
                <option key={value} value={value}>
                  {typeLabel(value)}
                </option>
              ))}
            </select>
          </label>
          <button className="button primary" disabled={!file || uploading}>
            {uploading ? t("documents.upload.busy") : t("documents.upload.submit")}
          </button>
        </div>
      </form>

      <BidAnalysisStatus workspace={workspace} refresh={refresh} />

      <Panel title={t("documents.required")} index={2} className="table-panel">
        {workspace.required_documents.length === 0 ? (
          <EmptyState>{t("documents.requiredEmpty")}</EmptyState>
        ) : (
          <div className="doc-table" role="table" aria-label={t("documents.required")}>
            <div className="doc-row doc-head" role="row">
              <span role="columnheader">{t("documents.col.item")}</span>
              <span role="columnheader">{t("documents.col.source")}</span>
              <span role="columnheader">{t("documents.col.file")}</span>
              <span role="columnheader">{t("common.status")}</span>
            </div>
            {workspace.required_documents.map((item, index) => (
              <div className="doc-row reveal-row" role="row" key={item.id} style={stagger(index)}>
                <div role="cell" className="doc-name">
                  <strong>{item.name}</strong>
                  {(item.alternatives?.length ?? 0) > 1 && <small>{t("documents.oneOf")}</small>}
                  {item.condition && <small>{t("documents.appliesWhen", { condition: item.condition })}</small>}
                  {item.delivery_stage === "unspecified" && <small>{t("documents.timingReview")}</small>}
                  {item.mandatory && <span className="chip chip-danger">{t("common.mandatory")}</span>}
                </div>
                <span role="cell" className="muted">
                  {item.source_section}
                </span>
                <span role="cell" className={item.uploaded_filename ? "mono" : "muted"}>
                  {item.uploaded_filename || t("documents.notUploaded")}
                </span>
                <div role="cell" className="doc-status">
                  <StatusBadge status={item.status} />
                  {item.note && <small>{item.note}</small>}
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>

      <div className="grid-2">
        <Panel title={t("documents.forms")} index={3}>
          {workspace.forms.length === 0 ? (
            <EmptyState>{t("documents.formsEmpty")}</EmptyState>
          ) : (
            <ul className="form-list">
              {workspace.forms.map((form) => (
                <li key={form.id} className="form-card">
                  <div className="form-card-head">
                    <span>
                      <strong>{form.name}</strong>
                      {form.form_id && form.form_id !== form.name && <span className="mono muted">{form.form_id}</span>}
                      <small className="muted">{form.source_section}</small>
                    </span>
                    <StatusBadge status={form.status} />
                  </div>
                  {form.fields_required.length > 0 && (
                    <div className="field-tags" aria-label={t("documents.fields")}>
                      {form.fields_required.map((field) => (
                        <span key={field} className="tag">
                          {field}
                        </span>
                      ))}
                    </div>
                  )}
                  <div className="form-card-foot">
                    {form.signature_required && (
                      <span className="signature">
                        <PenLine size={14} aria-hidden="true" />
                        {t("documents.signature")}
                      </span>
                    )}
                    {form.note && <small className="muted">{form.note}</small>}
                    {form.condition && form.condition !== form.note && <small>{t("documents.appliesWhen", { condition: form.condition })}</small>}
                    {form.delivery_stage === "unspecified" && <small>{t("documents.timingReview")}</small>}
                    {form.signature_sources?.map((source, index) => <small key={index}>{source.quote}</small>)}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel title={t("documents.bid")} index={4}>
          {workspace.bid_documents.length === 0 ? (
            <EmptyState icon={<UploadCloud size={18} />}>{t("documents.bidEmpty")}</EmptyState>
          ) : (
            <ul className="file-list">
              {workspace.bid_documents.map((item) => (
                <li key={item.id}>
                  <span className="file-icon" aria-hidden="true">
                    <FileText size={18} />
                  </span>
                  <span className="file-text">
                    <strong>{item.filename}</strong>
                    <small>
                      {typeLabel(item.document_type)} · {t("documents.uploadedOn", { date: formatInstant(item.uploaded_at, locale) })}
                    </small>
                  </span>
                  <StatusBadge status={item.processing_status} />
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </>
  );
}
