import { useState, type FormEvent } from "react";

import { useI18n } from "../i18n";
import type { TenderInput } from "../types";
import { Overlay } from "./Overlay";

interface Props {
  open: boolean;
  onClose: () => void;
  onCreate: (payload: TenderInput, file: File | null) => Promise<void>;
}

const EMPTY: TenderInput = { title: "", authority: "", reference_number: "", description: "" };

export function CreateTenderDialog({ open, onClose, onCreate }: Props) {
  const { t } = useI18n();
  const [form, setForm] = useState<TenderInput>(EMPTY);
  const [file, setFile] = useState<File | null>(null);
  const [saving, setSaving] = useState(false);

  const field = (name: keyof TenderInput) => ({
    value: form[name],
    onChange: (event: { target: { value: string } }) =>
      setForm((current) => ({ ...current, [name]: event.target.value })),
  });

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      await onCreate({ ...form, title: form.title.trim() }, file);
      setForm(EMPTY);
      setFile(null);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Overlay
      open={open}
      variant="dialog"
      onClose={onClose}
      eyebrow={t("create.eyebrow")}
      title={t("create.title")}
      label={t("create.title")}
    >
      <form className="stack-form" onSubmit={submit}>
        <label>
          {t("create.name")}
          <input data-autofocus required minLength={3} maxLength={250} placeholder={t("create.namePlaceholder")} {...field("title")} />
        </label>
        <div className="form-row">
          <label>
            {t("create.authority")}
            <input placeholder={t("create.authorityPlaceholder")} {...field("authority")} />
          </label>
          <label>
            {t("create.reference")}
            <input className="mono" placeholder={t("create.referencePlaceholder")} {...field("reference_number")} />
          </label>
        </div>
        <label>
          {t("create.description")}
          <textarea rows={3} {...field("description")} />
        </label>
        <label>
          {t("create.file")}
          <input type="file" accept=".pdf,application/pdf" onChange={(event) => setFile(event.target.files?.[0] ?? null)} />
          <small className="muted">{t("create.fileHint")}</small>
        </label>
        <div className="form-actions">
          <button type="button" className="button ghost" onClick={onClose}>
            {t("common.cancel")}
          </button>
          <button className="button primary" disabled={saving}>
            {saving ? t("create.busy") : t("create.submit")}
          </button>
        </div>
      </form>
    </Overlay>
  );
}
