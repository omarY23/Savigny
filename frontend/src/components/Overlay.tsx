import { X } from "lucide-react";
import { useEffect, useRef, type KeyboardEvent, type ReactNode } from "react";

import { useI18n } from "../i18n";
import { useEscape } from "../lib/hooks";

interface OverlayProps {
  open: boolean;
  onClose: () => void;
  eyebrow: string;
  title: ReactNode;
  /** Accessible name when `title` is not plain text. */
  label: string;
  variant: "drawer" | "dialog";
  children: ReactNode;
}

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Shared shell for the side drawer and the centred dialog: Escape and
 * backdrop close, focus moves in on open and returns on close, Tab stays
 * inside, and the page behind does not scroll.
 */
export function Overlay({ open, onClose, eyebrow, title, label, variant, children }: OverlayProps) {
  const { t } = useI18n();
  const panelRef = useRef<HTMLElement>(null);

  useEscape(open, onClose);

  useEffect(() => {
    if (!open) return;
    const previous = document.activeElement as HTMLElement | null;
    const { overflow } = document.body.style;
    document.body.style.overflow = "hidden";

    const panel = panelRef.current;
    const first = panel?.querySelector<HTMLElement>("[data-autofocus]") ?? panel;
    first?.focus({ preventScroll: true });

    return () => {
      document.body.style.overflow = overflow;
      previous?.focus?.({ preventScroll: true });
    };
  }, [open]);

  if (!open) return null;

  const trapTab = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key !== "Tab" || !panelRef.current) return;
    const items = Array.from(panelRef.current.querySelectorAll<HTMLElement>(FOCUSABLE));
    if (items.length === 0) return;
    const first = items[0];
    const last = items[items.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };

  return (
    <div className={`overlay overlay-${variant}`} onMouseDown={onClose}>
      <section
        ref={panelRef}
        className={`overlay-panel ${variant}`}
        role="dialog"
        aria-modal="true"
        aria-label={label}
        tabIndex={-1}
        onMouseDown={(event) => event.stopPropagation()}
        onKeyDown={trapTab}
      >
        <header className="overlay-header">
          <div>
            <span className="eyebrow">{eyebrow}</span>
            <h2>{title}</h2>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label={t("common.close")}>
            <X size={18} />
          </button>
        </header>
        <div className="overlay-body">{children}</div>
      </section>
    </div>
  );
}
