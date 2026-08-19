export type CheckStatus = "PASS" | "MISSING" | "REVIEW" | "FAIL";
export type WorkStatus = "NOT_STARTED" | "IN_PROGRESS" | "REVIEW" | "DONE";
export type IssueStatus = "OPEN" | "ANSWERED" | "CLOSED";

export interface Tender {
  id: number;
  title: string;
  authority: string;
  reference_number: string;
  description: string;
  created_at: string;
}

export interface RequirementCondition {
  id: number;
  label: string;
  operator: string;
  expected_value: string;
  status: CheckStatus;
}

export interface Requirement {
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
}

export interface RequiredDocument {
  id: number;
  name: string;
  source_section: string;
  mandatory: boolean;
  uploaded_filename: string;
  status: CheckStatus;
  note: string;
}

export interface TenderDeadline {
  id: number;
  kind: string;
  label: string;
  due_at: string;
  source_section: string;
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
  };
  requirements: Requirement[];
  required_documents: RequiredDocument[];
  deadlines: TenderDeadline[];
  bid_documents: BidDocument[];
  issues: Issue[];
  submission: {
    readiness: number;
    blockers: Finding[];
    warnings: Finding[];
  };
}

export type View = "overview" | "requirements" | "documents" | "deadlines" | "issues" | "submission";
