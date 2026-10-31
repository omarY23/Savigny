export type CheckStatus = "PASS" | "MISSING" | "REVIEW" | "FAIL";
export type WorkStatus = "NOT_STARTED" | "IN_PROGRESS" | "REVIEW" | "DONE";
export type IssueStatus = "OPEN" | "ANSWERED" | "CLOSED";

export const CHECK_STATUSES: CheckStatus[] = ["FAIL", "MISSING", "REVIEW", "PASS"];
export const WORK_STATUSES: WorkStatus[] = ["NOT_STARTED", "IN_PROGRESS", "REVIEW", "DONE"];

export interface Tender {
  id: number;
  title: string;
  authority: string;
  reference_number: string;
  description: string;
  created_at: string;
}

export interface TenderInput {
  title: string;
  authority: string;
  reference_number: string;
  description: string;
}

export interface RequirementCondition {
  id: number;
  label: string;
  operator: string;
  expected_value: string;
  status: CheckStatus;
}

export interface RequirementSource {
  id: number;
  document: string;
  section: string;
  page: number | null;
  quote: string;
}

export interface CheckEvidence {
  id: number;
  document_name: string;
  quote: string;
  page: number | null;
  score: number | null;
}

export interface RequirementCheck {
  id: number;
  check_type: string;
  label: string;
  status: CheckStatus;
  reason: string;
  expected_value: string;
  actual_value: string;
  evidence: CheckEvidence[];
}

export const REQUIREMENT_SCOPES = ["bid_submission", "eligibility", "solution", "contract_delivery", "unspecified"] as const;
export type RequirementScope = (typeof REQUIREMENT_SCOPES)[number];

export interface Requirement {
  scope: RequirementScope;
  id: number;
  external_id: string;
  category: string;
  text: string;
  mandatory: boolean;
  source_document: string;
  source_section: string;
  source_page: number | null;
  owner: string;
  work_status: WorkStatus;
  due_date: string | null;
  comment: string;
  check_status: CheckStatus;
  check_reason: string;
  evidence_document: string;
  evidence_page: number | null;
  conditions: RequirementCondition[];
  sources: RequirementSource[];
  checks: RequirementCheck[];
}

export interface RequirementUpdate {
  owner?: string;
  work_status?: WorkStatus;
  due_date?: string | null;
  comment?: string;
}

export interface RequiredDocument {
  delivery_stage: string;
  condition: string;
  alternatives: string[];
  sources: RequirementSource[];
  id: number;
  name: string;
  source_section: string;
  mandatory: boolean;
  uploaded_filename: string;
  status: CheckStatus;
  note: string;
}

export interface TenderForm {
  delivery_stage: string;
  condition: string;
  signature_sources: RequirementSource[];
  id: number;
  name: string;
  form_id: string;
  source_section: string;
  fields_required: string[];
  signature_required: boolean;
  status: CheckStatus;
  uploaded_filename: string;
  note: string;
}

export interface TenderDeadline {
  relative_to?: string | null;
  offset_value?: number | null;
  offset_unit?: string | null;
  offset_direction?: string | null;
  has_time?: boolean;
  id: number;
  kind: string;
  label: string;
  /** null for relative or unparsed deadlines; see raw_expression. */
  due_at: string | null;
  temporal_kind: "absolute" | "range" | "relative";
  raw_expression: string;
  page: number | null;
  source_section: string;
}

export type AnalysisStatus = "ready" | "pending" | "running" | "done" | "failed";

export interface TenderDocument {
  id: number;
  filename: string;
  uploaded_at: string;
  analysis_status: AnalysisStatus;
  analysis_done: number;
  analysis_total: number;
  analysis_detail?: { phase?: string; provider?: string; retry_at?: string };
  analysis_error: string;
  analyzed_at: string | null;
}

export interface BidAnalysisRun {
  id: number;
  status: AnalysisStatus;
  progress_done: number;
  progress_total: number;
  analysis_detail?: { phase?: string; provider?: string; retry_at?: string };
  error: string;
  created_at: string;
}

export interface BidDocument {
  id: number;
  filename: string;
  document_type: string;
  uploaded_at: string;
  processing_status: string;
}

export interface Issue {
  id: number;
  requirement_id: number | null;
  title: string;
  question: string;
  answer: string;
  owner: string;
  status: IssueStatus;
  created_at: string;
}

export interface IssueInput {
  requirement_id?: number;
  title: string;
  question: string;
  owner: string;
}

export interface IssueUpdate {
  answer?: string;
  owner?: string;
  status?: IssueStatus;
}

export interface Finding {
  id: string;
  message: string;
  source: string;
}

export interface Workspace {
  tender: Tender;
  metrics: {
    requirements: number;
    mandatory: number;
    mandatory_passed: number;
    required_documents: number;
    documents_present: number;
    open_issues: number;
    readiness: number;
    checks: Record<CheckStatus, number>;
    forms: number;
    unresolved: number;
  };
  requirements: Requirement[];
  required_documents: RequiredDocument[];
  deadlines: TenderDeadline[];
  bid_documents: BidDocument[];
  issues: Issue[];
  forms: TenderForm[];
  tender_documents: TenderDocument[];
  bid_analysis: BidAnalysisRun | null;
  submission: {
    readiness: number;
    blockers: Finding[];
    warnings: Finding[];
  };
}

export interface SubmissionCheckResult {
  submission: Workspace["submission"];
}

export const VIEWS = ["overview", "requirements", "documents", "deadlines", "issues", "submission"] as const;

export type View = (typeof VIEWS)[number];
