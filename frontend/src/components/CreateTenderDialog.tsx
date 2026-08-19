import { FormEvent, useState } from "react";
import { X } from "lucide-react";

interface Props {
  onClose: () => void;
  onCreate: (payload: { title: string; authority: string; reference_number: string; description: string }) => Promise<void>;
}

export function CreateTenderDialog({ onClose, onCreate }: Props) {
  const [title, setTitle] = useState("");
  const [authority, setAuthority] = useState("");
  const [referenceNumber, setReferenceNumber] = useState("");
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    await onCreate({ title, authority, reference_number: referenceNumber, description });
    setSaving(false);
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <section className="modal" onClick={(event) => event.stopPropagation()}>
        <div className="drawer-header"><div><span className="eyebrow">New workspace</span><h2>Create tender</h2></div><button className="icon-button" onClick={onClose}><X size={19} /></button></div>
        <form className="stack-form" onSubmit={submit}>
          <label>Tender title<input required minLength={3} value={title} onChange={(event) => setTitle(event.target.value)} placeholder="IT Support Services Bonn" /></label>
          <label>Contracting authority<input value={authority} onChange={(event) => setAuthority(event.target.value)} placeholder="City of Bonn" /></label>
          <label>Reference number<input value={referenceNumber} onChange={(event) => setReferenceNumber(event.target.value)} placeholder="BN-IT-2026-041" /></label>
          <label>Description<textarea rows={4} value={description} onChange={(event) => setDescription(event.target.value)} /></label>
          <button className="primary" disabled={saving}>{saving ? "Creating..." : "Create workspace"}</button>
        </form>
      </section>
    </div>
  );
}
