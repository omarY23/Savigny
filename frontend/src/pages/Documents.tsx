import { FilePlus2, UploadCloud } from "lucide-react";
import { FormEvent, useState } from "react";

import { api } from "../api";
import { StatusBadge } from "../components/StatusBadge";
import type { Workspace } from "../types";

export function Documents({ workspace, onRefresh }: { workspace: Workspace; onRefresh: () => Promise<void> }) {
  const [file, setFile] = useState<File | null>(null);
  const [documentType, setDocumentType] = useState("Supporting evidence");
  const [uploading, setUploading] = useState(false);

  async function upload(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setUploading(true);
    await api.uploadBidDocument(workspace.tender.id, file, documentType);
    setFile(null);
    await onRefresh();
    setUploading(false);
  }

  return (
    <>
      <header className="page-header"><div><span className="eyebrow">Bid package</span><h1>Documents</h1><p>Track required items and upload evidence for compliance checking.</p></div></header>
      <section className="panel upload-panel">
        <div><UploadCloud size={28} /><div><h2>Upload bid document</h2><p>PDF, DOCX, or XLSX. Person 1 receives the uploaded document for analysis.</p></div></div>
        <form onSubmit={upload}><input type="file" onChange={(event) => setFile(event.target.files?.[0] ?? null)} /><select value={documentType} onChange={(event) => setDocumentType(event.target.value)}><option>Supporting evidence</option><option>Certificate</option><option>Reference projects</option><option>Declaration form</option><option>Pricing</option></select><button className="primary" disabled={!file || uploading}>{uploading ? "Uploading..." : "Upload"}</button></form>
      </section>
      <section className="panel table-panel">
        <div className="panel-title"><div><span className="eyebrow">Compliance matrix</span><h2>Required documents</h2></div></div>
        <div className="data-table document-table"><div className="table-head"><span>Required item</span><span>Tender source</span><span>Uploaded file</span><span>Status</span></div>{workspace.required_documents.map((item) => <div className="table-row" key={item.id}><div><strong>{item.name}</strong>{item.mandatory && <small>Mandatory</small>}</div><span>{item.source_section}</span><span>{item.uploaded_filename || "Not uploaded"}</span><div><StatusBadge status={item.status} /><small>{item.note}</small></div></div>)}</div>
      </section>
      <section className="panel">
        <div className="panel-title"><div><span className="eyebrow">Workspace files</span><h2>Uploaded bid documents</h2></div><FilePlus2 /></div>
        {workspace.bid_documents.length === 0 ? <div className="empty">No bid documents uploaded yet.</div> : <div className="file-grid">{workspace.bid_documents.map((item) => <article key={item.id}><FilePlus2 /><div><strong>{item.filename}</strong><span>{item.document_type}</span></div><StatusBadge status={item.processing_status} /></article>)}</div>}
      </section>
    </>
  );
}
