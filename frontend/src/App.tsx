import { useCallback, useEffect, useState } from "react";

import { api } from "./api";
import { Layout } from "./components/Layout";
import { CreateTenderDialog } from "./components/CreateTenderDialog";
import { SourcePanel } from "./components/SourcePanel";
import { Deadlines } from "./pages/Deadlines";
import { Documents } from "./pages/Documents";
import { Issues } from "./pages/Issues";
import { Overview } from "./pages/Overview";
import { Requirements } from "./pages/Requirements";
import { Submission } from "./pages/Submission";
import type { Requirement, View, Workspace } from "./types";

const INITIAL_TENDER_ID = Number(import.meta.env.VITE_TENDER_ID ?? 1);

export default function App() {
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [view, setView] = useState<View>("overview");
  const [source, setSource] = useState<Requirement | null>(null);
  const [tenderId, setTenderId] = useState(INITIAL_TENDER_ID);
  const [showCreate, setShowCreate] = useState(false);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try { setWorkspace(await api.workspace(tenderId)); setError(""); }
    catch (caught) { setError(caught instanceof Error ? caught.message : "Could not load workspace"); }
  }, [tenderId]);

  useEffect(() => { void refresh(); }, [refresh]);
  if (error) return <div className="state-screen"><h1>Workspace unavailable</h1><p>{error}</p><button className="primary" onClick={refresh}>Try again</button></div>;
  if (!workspace) return <div className="state-screen"><div className="loader" /><p>Loading tender workspace...</p></div>;

  return (
    <Layout tender={workspace.tender} view={view} onViewChange={setView} onCreateTender={() => setShowCreate(true)}>
      {view === "overview" && <Overview workspace={workspace} />}
      {view === "requirements" && <Requirements workspace={workspace} onRefresh={refresh} onOpenSource={setSource} />}
      {view === "documents" && <Documents workspace={workspace} onRefresh={refresh} />}
      {view === "deadlines" && <Deadlines workspace={workspace} />}
      {view === "issues" && <Issues workspace={workspace} onRefresh={refresh} />}
      {view === "submission" && <Submission workspace={workspace} onRefresh={refresh} />}
      <SourcePanel requirement={source} onClose={() => setSource(null)} onSave={async (requirement, dueDate, comment) => { await api.updateRequirement(workspace.tender.id, requirement.id, { due_date: dueDate || null, comment }); await refresh(); setSource(null); }} />
      {showCreate && <CreateTenderDialog onClose={() => setShowCreate(false)} onCreate={async (payload) => { const tender = await api.createTender(payload); setShowCreate(false); setTenderId(tender.id); setView("overview"); }} />}
    </Layout>
  );
}
