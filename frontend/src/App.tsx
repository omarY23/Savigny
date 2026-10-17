import { AlertTriangle, RotateCw } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { api } from "./api";
import { CreateTenderDialog } from "./components/CreateTenderDialog";
import { isAnalysing } from "./components/TenderDocuments";
import { Layout } from "./components/Layout";
import { RequirementDrawer } from "./components/RequirementDrawer";
import { ToastProvider, useToast } from "./components/Toast";
import { I18nProvider, useI18n } from "./i18n";
import { normalizeKind } from "./lib/format";
import { Deadlines } from "./pages/Deadlines";
import { Documents } from "./pages/Documents";
import { Issues } from "./pages/Issues";
import { Overview } from "./pages/Overview";
import type { PageProps } from "./pages/types";
import { Requirements } from "./pages/Requirements";
import { Submission } from "./pages/Submission";
import { VIEWS, type Tender, type TenderInput, type View, type Workspace } from "./types";

const TENDER_KEY = "bidready.tender";
const POLL_MS = 3000;

function readStoredTenderId(): number | null {
  try {
    const stored = Number(window.localStorage.getItem(TENDER_KEY));
    return Number.isInteger(stored) && stored > 0 ? stored : null;
  } catch {
    return null;
  }
}

function storeTenderId(id: number) {
  try {
    window.localStorage.setItem(TENDER_KEY, String(id));
  } catch {
    // Not persisted in private mode; the session still works.
  }
}

function viewFromHash(): View {
  const value = window.location.hash.replace(/^#\/?/, "");
  return (VIEWS as readonly string[]).includes(value) ? (value as View) : "overview";
}

/** The current view lives in the URL hash so back/forward and reload work. */
function useHashView(): [View, (view: View) => void] {
  const [view, setView] = useState<View>(viewFromHash);

  useEffect(() => {
    const onChange = () => setView(viewFromHash());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const navigate = useCallback((next: View) => {
    if (next !== viewFromHash()) window.location.hash = `/${next}`;
    setView(next);
    window.scrollTo({ top: 0 });
  }, []);

  return [view, navigate];
}

export default function App() {
  return (
    <I18nProvider>
      <ToastProvider>
        <Workbench />
      </ToastProvider>
    </I18nProvider>
  );
}

function Workbench() {
  const { t } = useI18n();
  const toast = useToast();
  const [view, navigate] = useHashView();
  const [tenders, setTenders] = useState<Tender[] | null>(null);
  const [tenderId, setTenderId] = useState<number | null>(null);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [error, setError] = useState("");
  const [openRequirementId, setOpenRequirementId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);

  const loadTenders = useCallback(async () => {
    try {
      const list = await api.listTenders();
      setTenders(list);
      setError("");
      // Keep the remembered tender if it still exists, else the newest one.
      setTenderId((current) => {
        const wanted = current ?? readStoredTenderId();
        return list.some((item) => item.id === wanted) ? wanted : (list[0]?.id ?? null);
      });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    }
  }, []);

  const refresh = useCallback(async () => {
    if (tenderId == null) return;
    try {
      setWorkspace(await api.workspace(tenderId));
      setError("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    }
  }, [tenderId]);

  useEffect(() => {
    void loadTenders();
  }, [loadTenders]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  // While a tender document is being analysed, refresh until it finishes.
  const analysing =
    (workspace?.tender_documents.some(isAnalysing) ?? false) ||
    ["pending", "running"].includes(workspace?.bid_analysis?.status ?? "");
  useEffect(() => {
    if (!analysing) return;
    const timer = window.setInterval(() => void refresh(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [analysing, refresh]);

  const selectTender = useCallback(
    (id: number) => {
      setWorkspace(null);
      setOpenRequirementId(null);
      setTenderId(id);
      storeTenderId(id);
      navigate("overview");
    },
    [navigate],
  );

  const createTender = useCallback(
    async (payload: TenderInput, file: File | null) => {
      try {
        const tender = await api.createTender(payload);
        if (file) await api.uploadTenderDocument(tender.id, file);
        setCreating(false);
        toast.success(file ? t("analysis.started", { name: file.name }) : t("create.done"));
        await loadTenders();
        selectTender(tender.id);
      } catch (caught) {
        toast.error(caught);
      }
    },
    [loadTenders, selectTender, t, toast],
  );

  const counts = useMemo(() => {
    if (!workspace) return {};
    return {
      requirements: workspace.requirements.filter(
        (item) => item.check_status === "FAIL" || item.check_status === "MISSING",
      ).length,
      documents: workspace.required_documents.filter((item) => item.status === "MISSING").length,
      issues: workspace.metrics.open_issues,
      submission: workspace.submission.blockers.length,
    };
  }, [workspace]);

  const submissionDeadline = useMemo(
    () =>
      workspace?.deadlines.find((item) => item.due_at && normalizeKind(item.kind) === "submission") ?? null,
    [workspace],
  );

  if (error) {
    return (
      <div className="state-screen">
        <AlertTriangle size={28} aria-hidden="true" />
        <h1>{t("state.unavailable")}</h1>
        <p>{error}</p>
        <button type="button" className="button primary" onClick={() => void loadTenders()}>
          <RotateCw size={16} aria-hidden="true" />
          {t("state.retry")}
        </button>
      </div>
    );
  }

  if (tenders !== null && tenders.length === 0) {
    return (
      <div className="state-screen onboarding">
        <h1>{t("onboarding.title")}</h1>
        <p>{t("onboarding.lead")}</p>
        <button type="button" className="button primary" onClick={() => setCreating(true)}>
          {t("shell.newTender")}
        </button>
        <CreateTenderDialog open={creating} onClose={() => setCreating(false)} onCreate={createTender} />
      </div>
    );
  }

  if (!workspace) return <LoadingScreen />;

  const openRequirement =
    workspace.requirements.find((item) => item.id === openRequirementId) ?? null;

  const pageProps: PageProps = {
    workspace,
    refresh,
    navigate,
    openRequirement: setOpenRequirementId,
  };

  return (
    <Layout
      tender={workspace.tender}
      tenders={tenders ?? []}
      view={view}
      counts={counts}
      submissionDeadline={submissionDeadline}
      onNavigate={navigate}
      onSelectTender={selectTender}
      onCreateTender={() => setCreating(true)}
    >
      {/* Keyed by view so each page replays its entrance animation. */}
      <div className="page" key={`${workspace.tender.id}-${view}`}>
        {view === "overview" && <Overview {...pageProps} />}
        {view === "requirements" && <Requirements {...pageProps} />}
        {view === "documents" && <Documents {...pageProps} />}
        {view === "deadlines" && <Deadlines {...pageProps} />}
        {view === "issues" && <Issues {...pageProps} />}
        {view === "submission" && <Submission {...pageProps} />}
      </div>

      <RequirementDrawer
        requirement={openRequirement}
        onClose={() => setOpenRequirementId(null)}
        onSave={async (requirement, dueDate, comment) => {
          try {
            await api.updateRequirement(workspace.tender.id, requirement.id, {
              due_date: dueDate || null,
              comment,
            });
            await refresh();
            toast.success(t("drawer.saved"));
            setOpenRequirementId(null);
          } catch (caught) {
            toast.error(caught);
          }
        }}
      />

      <CreateTenderDialog open={creating} onClose={() => setCreating(false)} onCreate={createTender} />
    </Layout>
  );
}

function LoadingScreen() {
  const { t } = useI18n();
  return (
    <div className="loading-screen" aria-busy="true">
      <div className="skeleton-sidebar" />
      <div className="skeleton-main">
        <span className="visually-hidden">{t("state.loading")}</span>
        <div className="skeleton skeleton-title" />
        <div className="skeleton-row">
          {[0, 1, 2, 3].map((index) => (
            <div className="skeleton skeleton-card" key={index} />
          ))}
        </div>
        <div className="skeleton skeleton-block" />
      </div>
    </div>
  );
}
