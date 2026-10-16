import { AlertTriangle, RotateCw } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { api, ApiError } from "./api";
import { CreateTenderDialog } from "./components/CreateTenderDialog";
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
const DEFAULT_TENDER_ID = Number(import.meta.env.VITE_TENDER_ID ?? 1);

function readTenderId(): number {
  try {
    const stored = Number(window.localStorage.getItem(TENDER_KEY));
    return Number.isInteger(stored) && stored > 0 ? stored : DEFAULT_TENDER_ID;
  } catch {
    return DEFAULT_TENDER_ID;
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
  const [tenderId, setTenderId] = useState(readTenderId);
  const [tenders, setTenders] = useState<Tender[]>([]);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [error, setError] = useState("");
  const [openRequirementId, setOpenRequirementId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);

  const refresh = useCallback(async () => {
    try {
      setWorkspace(await api.workspace(tenderId));
      setError("");
    } catch (caught) {
      // A remembered tender may have been deleted: fall back to the default.
      if (caught instanceof ApiError && caught.status === 404 && tenderId !== DEFAULT_TENDER_ID) {
        setTenderId(DEFAULT_TENDER_ID);
        storeTenderId(DEFAULT_TENDER_ID);
        return;
      }
      setError(caught instanceof Error ? caught.message : String(caught));
    }
  }, [tenderId]);

  const loadTenders = useCallback(async () => {
    try {
      setTenders(await api.listTenders());
    } catch {
      // The switcher is optional; the workspace itself reports errors.
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    void loadTenders();
  }, [loadTenders]);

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
    async (payload: TenderInput) => {
      try {
        const tender = await api.createTender(payload);
        setCreating(false);
        toast.success(t("create.done"));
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
    () => workspace?.deadlines.find((item) => normalizeKind(item.kind) === "submission") ?? null,
    [workspace],
  );

  if (error) {
    return (
      <div className="state-screen">
        <AlertTriangle size={28} aria-hidden="true" />
        <h1>{t("state.unavailable")}</h1>
        <p>{error}</p>
        <button type="button" className="button primary" onClick={() => void refresh()}>
          <RotateCw size={16} aria-hidden="true" />
          {t("state.retry")}
        </button>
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
      tenders={tenders}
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
