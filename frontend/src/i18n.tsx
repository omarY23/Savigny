import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

/**
 * UI copy in German (default) and English.
 *
 * German is the primary language of the product: it serves German public
 * procurement teams. Data coming from the API (requirement texts, check
 * reasons) is shown as stored and is not translated here.
 */

const de = {
  "app.name": "BidReady",
  "app.prototype": "Prototyp · v0.1",

  "nav.overview": "Übersicht",
  "nav.requirements": "Anforderungen",
  "nav.documents": "Unterlagen",
  "nav.deadlines": "Fristen",
  "nav.issues": "Rückfragen",
  "nav.submission": "Abgabe",
  "nav.label": "Hauptnavigation",

  "shell.currentTender": "Aktuelle Ausschreibung",
  "shell.switchTender": "Ausschreibung wechseln",
  "shell.newTender": "Neue Ausschreibung",
  "shell.openMenu": "Menü öffnen",
  "shell.closeMenu": "Menü schließen",
  "shell.language": "Sprache",
  "shell.workspace": "Ausschreibungs-Workspace",
  "shell.skip": "Zum Inhalt springen",

  "status.PASS": "Erfüllt",
  "status.FAIL": "Nicht erfüllt",
  "status.MISSING": "Fehlt",
  "status.REVIEW": "In Prüfung",
  "status.NOT_STARTED": "Nicht begonnen",
  "status.IN_PROGRESS": "In Arbeit",
  "status.DONE": "Erledigt",
  "status.OPEN": "Offen",
  "status.ANSWERED": "Beantwortet",
  "status.CLOSED": "Geschlossen",
  "status.UPLOADED": "Hochgeladen",

  "state.loading": "Workspace wird geladen …",
  "state.unavailable": "Workspace nicht erreichbar",
  "state.retry": "Erneut versuchen",
  "state.actionFailed": "Aktion fehlgeschlagen",

  "relative.today": "heute",
  "relative.tomorrow": "morgen",
  "relative.inDays": "in {n} Tagen",
  "relative.overdueOne": "1 Tag überfällig",
  "relative.overdueMany": "{n} Tage überfällig",

  "common.page": "S. {n}",
  "common.pageLong": "Seite {n}",
  "common.pageUnknown": "Seite unbekannt",
  "common.mandatory": "Pflicht",
  "common.unassigned": "Nicht zugewiesen",
  "common.viewAll": "Alle anzeigen",
  "common.save": "Speichern",
  "common.saving": "Speichert …",
  "common.saved": "Gespeichert",
  "common.cancel": "Abbrechen",
  "common.close": "Schließen",
  "common.status": "Status",
  "common.owner": "Verantwortlich",

  "overview.eyebrow": "Ausschreibung",
  "overview.readiness": "Angebotsreife",
  "overview.kpi.requirements": "Anforderungen",
  "overview.kpi.requirementsHint": "davon {n} Pflicht",
  "overview.kpi.mandatory": "Pflicht erfüllt",
  "overview.kpi.mandatoryHint": "Prüfentscheidungen",
  "overview.kpi.documents": "Pflichtunterlagen",
  "overview.kpi.documentsHint": "vorhanden & geprüft",
  "overview.kpi.issues": "Offene Rückfragen",
  "overview.kpi.issuesHint": "warten auf Antwort",
  "overview.next": "Nächste Schritte",
  "overview.nextEmpty": "Alles erledigt – keine offenen Aufgaben.",
  "overview.action.requirement": "{id} klären",
  "overview.action.document": "{name} hochladen",
  "overview.action.issue": "Rückfrage beantworten",
  "overview.deadlines": "Nächste Fristen",
  "overview.deadlinesEmpty": "Keine anstehenden Fristen.",
  "overview.coverage": "Abdeckung nach Kategorie",
  "overview.findings": "Aktuelle Prüfergebnisse",
  "overview.findingsEmpty": "Keine offenen Prüfergebnisse.",
  "overview.col.id": "ID",
  "overview.col.finding": "Befund",

  "requirements.eyebrow": "Arbeitspaket",
  "requirements.title": "Anforderungen",
  "requirements.lead": "Jede Pflicht der Ausschreibung zuweisen, verfolgen und prüfen.",
  "requirements.search": "ID, Text oder Person suchen",
  "requirements.all": "Alle",
  "requirements.allCategories": "Alle Kategorien",
  "requirements.shown": "{n} von {total}",
  "requirements.col.requirement": "Anforderung",
  "requirements.col.compliance": "Prüfung",
  "requirements.col.work": "Bearbeitung",
  "requirements.col.source": "Quelle",
  "requirements.openSource": "Details und Quelle öffnen",
  "requirements.empty": "Keine Anforderungen für diese Auswahl.",
  "requirements.ownerLabel": "Verantwortlich für {id}",
  "requirements.workLabel": "Bearbeitungsstand für {id}",

  "documents.eyebrow": "Angebotspaket",
  "documents.title": "Unterlagen",
  "documents.lead": "Pflichtunterlagen verfolgen und Nachweise für die Prüfung hochladen.",
  "documents.upload.title": "Angebotsdokument hochladen",
  "documents.upload.hint": "PDF, DOCX oder XLSX – hierher ziehen oder auswählen.",
  "documents.upload.choose": "Datei auswählen",
  "documents.upload.drop": "Zum Hochladen loslassen",
  "documents.upload.type": "Dokumenttyp",
  "documents.upload.submit": "Hochladen",
  "documents.upload.busy": "Lädt hoch …",
  "documents.upload.done": "{name} hochgeladen",
  "documents.upload.remove": "Auswahl entfernen",
  "documents.type.Supporting evidence": "Nachweis",
  "documents.type.Certificate": "Zertifikat",
  "documents.type.Reference projects": "Referenzprojekte",
  "documents.type.Declaration form": "Eigenerklärung",
  "documents.type.Pricing": "Preisblatt",
  "documents.required": "Pflichtunterlagen",
  "documents.col.item": "Unterlage",
  "documents.col.source": "Fundstelle",
  "documents.col.file": "Datei",
  "documents.notUploaded": "Nicht hochgeladen",
  "documents.requiredEmpty": "Keine Pflichtunterlagen erfasst.",
  "documents.forms": "Formblätter",
  "documents.formsEmpty": "Keine Formblätter erfasst.",
  "documents.fields": "Pflichtfelder",
  "documents.signature": "Unterschrift erforderlich",
  "documents.bid": "Hochgeladene Angebotsdokumente",
  "documents.bidEmpty": "Noch keine Angebotsdokumente hochgeladen.",
  "documents.uploadedOn": "hochgeladen am {date}",

  "deadlines.eyebrow": "Zeitplan",
  "deadlines.title": "Fristen",
  "deadlines.lead": "Alle Termine aus den Vergabeunterlagen auf einen Blick.",
  "deadlines.critical": "Ausschlussfrist für die Angebotsabgabe",
  "deadlines.empty": "Noch keine Fristen erfasst.",
  "deadlines.today": "Heute",
  "deadlines.kind.submission": "Angebotsabgabe",
  "deadlines.kind.questions": "Bieterfragen",
  "deadlines.kind.clarification_request": "Bieterfragen",
  "deadlines.kind.clarification_response": "Antworten auf Bieterfragen",
  "deadlines.kind.site_visit": "Ortsbesichtigung",
  "deadlines.kind.award": "Zuschlag",
  "deadlines.kind.publication": "Veröffentlichung",
  "deadlines.kind.bid_validity": "Bindefrist",
  "deadlines.kind.presentation": "Präsentation",
  "deadlines.kind.contract_start": "Vertragsbeginn",
  "deadlines.kind.contract_end": "Vertragsende",
  "deadlines.kind.delivery": "Lieferung",
  "deadlines.kind.milestone": "Meilenstein",
  "deadlines.kind.reporting": "Berichtspflicht",
  "deadlines.kind.notification": "Meldepflicht",
  "deadlines.kind.service_level": "Service-Level",
  "deadlines.kind.other": "Sonstiges",

  "issues.eyebrow": "Klärungen",
  "issues.title": "Rückfragen",
  "issues.lead": "Unklare Anforderungen und Bieterfragen festhalten und beantworten.",
  "issues.new": "Neue Rückfrage",
  "issues.requirement": "Anforderung",
  "issues.general": "Allgemeine Rückfrage",
  "issues.titleLabel": "Titel",
  "issues.question": "Frage",
  "issues.create": "Rückfrage anlegen",
  "issues.created": "Rückfrage angelegt",
  "issues.queue": "Rückfragen im Team",
  "issues.tab.open": "Offen",
  "issues.tab.all": "Alle",
  "issues.empty": "Keine Rückfragen in dieser Ansicht.",
  "issues.answer": "Antwort",
  "issues.answerPlaceholder": "Antwort der Vergabestelle erfassen …",
  "issues.recordAnswer": "Antwort erfassen",
  "issues.saveAnswer": "Antwort speichern",
  "issues.answered": "Antwort gespeichert",
  "issues.closeIssue": "Rückfrage schließen",
  "issues.closed": "Rückfrage geschlossen",
  "issues.linked": "zu {id}",

  "submission.eyebrow": "Abschlussprüfung",
  "submission.title": "Abgabebereitschaft",
  "submission.lead": "Alles, was einer konformen Angebotsabgabe noch im Weg steht.",
  "submission.export": "Matrix exportieren",
  "submission.run": "Prüfung starten",
  "submission.running": "Prüft …",
  "submission.ready": "Bereit zur kontrollierten Abgabe",
  "submission.notReady": "Noch nicht abgabebereit",
  "submission.remaining": "{b} Blocker und {w} Hinweise offen.",
  "submission.passed": "{n} erfüllt",
  "submission.review": "{n} in Prüfung",
  "submission.failed": "{n} nicht erfüllt oder fehlend",
  "submission.readyLabel": "bereit",
  "submission.blockers": "Blocker",
  "submission.blockersEyebrow": "Muss behoben werden",
  "submission.warnings": "Hinweise",
  "submission.warningsEyebrow": "Zu prüfen",
  "submission.noBlockers": "Keine Blocker gefunden.",
  "submission.noWarnings": "Keine Hinweise.",
  "submission.done": "Prüfung abgeschlossen: {b} Blocker, {w} Hinweise",

  "drawer.eyebrow": "Anforderung",
  "drawer.decision": "Prüfentscheidung",
  "drawer.text": "Text der Ausschreibung",
  "drawer.sources": "Fundstellen",
  "drawer.checks": "Automatische Prüfungen",
  "drawer.expected": "Soll",
  "drawer.actual": "Ist",
  "drawer.evidence": "Nachweis im Angebot",
  "drawer.conditions": "Teilprüfungen",
  "drawer.tracking": "Bearbeitung im Team",
  "drawer.dueDate": "Fällig am",
  "drawer.comment": "Interner Kommentar",
  "drawer.commentPlaceholder": "Übergabenotizen oder nächste Schritte",
  "drawer.saved": "Änderungen gespeichert",

  "create.eyebrow": "Neuer Workspace",
  "create.title": "Ausschreibung anlegen",
  "create.name": "Titel der Ausschreibung",
  "create.namePlaceholder": "IT-Supportleistungen Bonn",
  "create.authority": "Vergabestelle",
  "create.authorityPlaceholder": "Bundesstadt Bonn",
  "create.reference": "Vergabenummer",
  "create.referencePlaceholder": "BN-IT-2026-041",
  "create.description": "Beschreibung",
  "create.submit": "Workspace anlegen",
  "create.busy": "Wird angelegt …",
  "create.done": "Ausschreibung angelegt",
};

export type MessageKey = keyof typeof de;

const en: Record<MessageKey, string> = {
  "app.name": "BidReady",
  "app.prototype": "Prototype · v0.1",

  "nav.overview": "Overview",
  "nav.requirements": "Requirements",
  "nav.documents": "Documents",
  "nav.deadlines": "Deadlines",
  "nav.issues": "Issues",
  "nav.submission": "Submission",
  "nav.label": "Main navigation",

  "shell.currentTender": "Current tender",
  "shell.switchTender": "Switch tender",
  "shell.newTender": "New tender",
  "shell.openMenu": "Open menu",
  "shell.closeMenu": "Close menu",
  "shell.language": "Language",
  "shell.workspace": "Tender workspace",
  "shell.skip": "Skip to content",

  "status.PASS": "Pass",
  "status.FAIL": "Fail",
  "status.MISSING": "Missing",
  "status.REVIEW": "Review",
  "status.NOT_STARTED": "Not started",
  "status.IN_PROGRESS": "In progress",
  "status.DONE": "Done",
  "status.OPEN": "Open",
  "status.ANSWERED": "Answered",
  "status.CLOSED": "Closed",
  "status.UPLOADED": "Uploaded",

  "state.loading": "Loading tender workspace …",
  "state.unavailable": "Workspace unavailable",
  "state.retry": "Try again",
  "state.actionFailed": "Action failed",

  "relative.today": "today",
  "relative.tomorrow": "tomorrow",
  "relative.inDays": "in {n} days",
  "relative.overdueOne": "1 day overdue",
  "relative.overdueMany": "{n} days overdue",

  "common.page": "p. {n}",
  "common.pageLong": "Page {n}",
  "common.pageUnknown": "Page unknown",
  "common.mandatory": "Mandatory",
  "common.unassigned": "Unassigned",
  "common.viewAll": "View all",
  "common.save": "Save",
  "common.saving": "Saving …",
  "common.saved": "Saved",
  "common.cancel": "Cancel",
  "common.close": "Close",
  "common.status": "Status",
  "common.owner": "Owner",

  "overview.eyebrow": "Tender",
  "overview.readiness": "Bid readiness",
  "overview.kpi.requirements": "Requirements",
  "overview.kpi.requirementsHint": "{n} mandatory",
  "overview.kpi.mandatory": "Mandatory passed",
  "overview.kpi.mandatoryHint": "Compliance decisions",
  "overview.kpi.documents": "Required documents",
  "overview.kpi.documentsHint": "present & verified",
  "overview.kpi.issues": "Open issues",
  "overview.kpi.issuesHint": "awaiting an answer",
  "overview.next": "Next actions",
  "overview.nextEmpty": "All clear – nothing left to do.",
  "overview.action.requirement": "Resolve {id}",
  "overview.action.document": "Upload {name}",
  "overview.action.issue": "Answer clarification",
  "overview.deadlines": "Upcoming deadlines",
  "overview.deadlinesEmpty": "No upcoming deadlines.",
  "overview.coverage": "Coverage by category",
  "overview.findings": "Latest compliance findings",
  "overview.findingsEmpty": "No open compliance findings.",
  "overview.col.id": "ID",
  "overview.col.finding": "Finding",

  "requirements.eyebrow": "Work package",
  "requirements.title": "Requirements",
  "requirements.lead": "Assign, track, and review every tender obligation.",
  "requirements.search": "Search ID, text or owner",
  "requirements.all": "All",
  "requirements.allCategories": "All categories",
  "requirements.shown": "{n} of {total}",
  "requirements.col.requirement": "Requirement",
  "requirements.col.compliance": "Compliance",
  "requirements.col.work": "Work status",
  "requirements.col.source": "Source",
  "requirements.openSource": "Open details and source",
  "requirements.empty": "No requirements match this selection.",
  "requirements.ownerLabel": "Owner of {id}",
  "requirements.workLabel": "Work status of {id}",

  "documents.eyebrow": "Bid package",
  "documents.title": "Documents",
  "documents.lead": "Track required items and upload evidence for compliance checking.",
  "documents.upload.title": "Upload bid document",
  "documents.upload.hint": "PDF, DOCX or XLSX – drop it here or browse.",
  "documents.upload.choose": "Choose file",
  "documents.upload.drop": "Release to upload",
  "documents.upload.type": "Document type",
  "documents.upload.submit": "Upload",
  "documents.upload.busy": "Uploading …",
  "documents.upload.done": "{name} uploaded",
  "documents.upload.remove": "Remove selection",
  "documents.type.Supporting evidence": "Supporting evidence",
  "documents.type.Certificate": "Certificate",
  "documents.type.Reference projects": "Reference projects",
  "documents.type.Declaration form": "Declaration form",
  "documents.type.Pricing": "Pricing",
  "documents.required": "Required documents",
  "documents.col.item": "Required item",
  "documents.col.source": "Tender source",
  "documents.col.file": "Uploaded file",
  "documents.notUploaded": "Not uploaded",
  "documents.requiredEmpty": "No required documents recorded.",
  "documents.forms": "Forms",
  "documents.formsEmpty": "No forms recorded.",
  "documents.fields": "Required fields",
  "documents.signature": "Signature required",
  "documents.bid": "Uploaded bid documents",
  "documents.bidEmpty": "No bid documents uploaded yet.",
  "documents.uploadedOn": "uploaded {date}",

  "deadlines.eyebrow": "Tender schedule",
  "deadlines.title": "Deadlines",
  "deadlines.lead": "Every date from the tender package at a glance.",
  "deadlines.critical": "Final bid submission – exclusion deadline",
  "deadlines.empty": "No deadlines recorded yet.",
  "deadlines.today": "Today",
  "deadlines.kind.submission": "Bid submission",
  "deadlines.kind.questions": "Bidder questions",
  "deadlines.kind.clarification_request": "Bidder questions",
  "deadlines.kind.clarification_response": "Answers to questions",
  "deadlines.kind.site_visit": "Site visit",
  "deadlines.kind.award": "Award",
  "deadlines.kind.publication": "Publication",
  "deadlines.kind.bid_validity": "Bid validity",
  "deadlines.kind.presentation": "Presentation",
  "deadlines.kind.contract_start": "Contract start",
  "deadlines.kind.contract_end": "Contract end",
  "deadlines.kind.delivery": "Delivery",
  "deadlines.kind.milestone": "Milestone",
  "deadlines.kind.reporting": "Reporting",
  "deadlines.kind.notification": "Notification",
  "deadlines.kind.service_level": "Service level",
  "deadlines.kind.other": "Other",

  "issues.eyebrow": "Clarifications",
  "issues.title": "Issues",
  "issues.lead": "Record ambiguous requirements and bidder questions, and capture the answers.",
  "issues.new": "New clarification question",
  "issues.requirement": "Requirement",
  "issues.general": "General issue",
  "issues.titleLabel": "Title",
  "issues.question": "Question",
  "issues.create": "Create issue",
  "issues.created": "Issue created",
  "issues.queue": "Team queue",
  "issues.tab.open": "Open",
  "issues.tab.all": "All",
  "issues.empty": "No issues in this view.",
  "issues.answer": "Answer",
  "issues.answerPlaceholder": "Record the contracting authority's answer …",
  "issues.recordAnswer": "Record answer",
  "issues.saveAnswer": "Save answer",
  "issues.answered": "Answer saved",
  "issues.closeIssue": "Close issue",
  "issues.closed": "Issue closed",
  "issues.linked": "on {id}",

  "submission.eyebrow": "Final review",
  "submission.title": "Submission readiness",
  "submission.lead": "One view of everything that still blocks a compliant bid.",
  "submission.export": "Export matrix",
  "submission.run": "Run final check",
  "submission.running": "Checking …",
  "submission.ready": "Ready for controlled submission",
  "submission.notReady": "Not ready for submission",
  "submission.remaining": "{b} blockers and {w} warnings remain.",
  "submission.passed": "{n} passed",
  "submission.review": "{n} in review",
  "submission.failed": "{n} failed or missing",
  "submission.readyLabel": "ready",
  "submission.blockers": "Blockers",
  "submission.blockersEyebrow": "Must fix",
  "submission.warnings": "Warnings",
  "submission.warningsEyebrow": "Needs review",
  "submission.noBlockers": "No blockers detected.",
  "submission.noWarnings": "No warnings detected.",
  "submission.done": "Check complete: {b} blockers, {w} warnings",

  "drawer.eyebrow": "Requirement",
  "drawer.decision": "Compliance decision",
  "drawer.text": "Tender requirement",
  "drawer.sources": "Source references",
  "drawer.checks": "Automated checks",
  "drawer.expected": "Expected",
  "drawer.actual": "Actual",
  "drawer.evidence": "Matched bid evidence",
  "drawer.conditions": "Decomposed checks",
  "drawer.tracking": "Team tracking",
  "drawer.dueDate": "Due date",
  "drawer.comment": "Internal comment",
  "drawer.commentPlaceholder": "Handover notes or follow-up details",
  "drawer.saved": "Changes saved",

  "create.eyebrow": "New workspace",
  "create.title": "Create tender",
  "create.name": "Tender title",
  "create.namePlaceholder": "IT Support Services Bonn",
  "create.authority": "Contracting authority",
  "create.authorityPlaceholder": "City of Bonn",
  "create.reference": "Reference number",
  "create.referencePlaceholder": "BN-IT-2026-041",
  "create.description": "Description",
  "create.submit": "Create workspace",
  "create.busy": "Creating …",
  "create.done": "Tender created",
};

export type Language = "de" | "en";

const dictionaries: Record<Language, Record<MessageKey, string>> = { de, en };

const LOCALES: Record<Language, string> = { de: "de-DE", en: "en-GB" };

const STORAGE_KEY = "bidready.language";

export type Translate = (key: MessageKey, values?: Record<string, string | number>) => string;

interface I18nValue {
  language: Language;
  locale: string;
  setLanguage: (language: Language) => void;
  t: Translate;
  /** Translate a dynamic key (status, deadline kind …), falling back to `fallback`. */
  tx: (key: string, fallback: string) => string;
}

const I18nContext = createContext<I18nValue | null>(null);

function readStoredLanguage(): Language {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return stored === "en" ? "en" : "de";
  } catch {
    return "de";
  }
}

function interpolate(template: string, values?: Record<string, string | number>): string {
  if (!values) return template;
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in values ? String(values[name]) : match,
  );
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<Language>(readStoredLanguage);

  const setLanguage = useCallback((next: Language) => {
    setLanguageState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Storage may be unavailable (private mode); the choice still applies.
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  const value = useMemo<I18nValue>(() => {
    const dictionary = dictionaries[language];
    return {
      language,
      locale: LOCALES[language],
      setLanguage,
      t: (key, values) => interpolate(dictionary[key], values),
      tx: (key, fallback) =>
        key in dictionary ? dictionary[key as MessageKey] : fallback,
    };
  }, [language, setLanguage]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nValue {
  const value = useContext(I18nContext);
  if (!value) throw new Error("useI18n must be used inside <I18nProvider>");
  return value;
}
