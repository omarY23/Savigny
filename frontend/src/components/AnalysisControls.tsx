import { Download, RotateCcw } from "lucide-react";
import { useState } from "react";

import { api } from "../api";
import { useI18n } from "../i18n";
import type { Workspace } from "../types";
import { Overlay } from "./Overlay";
import { isAnalysing } from "./TenderDocuments";
import { useToast } from "./Toast";
import { Panel } from "./ui";


export function AnalysisControls({ workspace, refresh }: { workspace: Workspace; refresh: () => Promise<void> }) {
  const { t } = useI18n();
  const toast = useToast();
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetting, setResetting] = useState(false);
  const busy = workspace.tender_documents.some(isAnalysing)
    || ["pending", "running"].includes(workspace.bid_analysis?.status ?? "");

  async function reset() {
    setResetting(true);
    try {
      await api.resetAnalysis(workspace.tender.id);
      await refresh();
      setConfirmReset(false);
      toast.success(t("analysis.resetDone"));
    } catch (caught) {
      toast.error(caught);
    } finally {
      setResetting(false);
    }
  }

  return (
    <>
      <Panel title={t("analysis.reviewTitle")} index={0}>
        <p className="muted panel-hint">{t("analysis.reportHint")}</p>
        <div className="form-actions">
          <a className="button secondary small" href={api.analysisReportUrl(workspace.tender.id)}>
            <Download size={15} aria-hidden="true" />{t("analysis.downloadReport")}
          </a>
          <button type="button" className="button ghost small" disabled={busy || resetting} onClick={() => setConfirmReset(true)}>
            <RotateCcw size={15} aria-hidden="true" />{t("analysis.reset")}
          </button>
        </div>
      </Panel>
      <Overlay open={confirmReset} onClose={() => { if (!resetting) setConfirmReset(false); }}
        eyebrow={t("analysis.reviewTitle")} title={t("analysis.reset")} label={t("analysis.reset")} variant="dialog">
        <p>{t("analysis.resetConfirm")}</p>
        <div className="form-actions">
          <button type="button" className="button secondary" data-autofocus disabled={resetting} onClick={() => setConfirmReset(false)}>
            {t("common.cancel")}
          </button>
          <button type="button" className="button primary" disabled={resetting || busy} onClick={() => void reset()}>
            {resetting ? t("common.saving") : t("analysis.reset")}
          </button>
        </div>
      </Overlay>
    </>
  );
}
