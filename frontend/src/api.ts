import type {
  BidDocument,
  Issue,
  IssueInput,
  IssueUpdate,
  Requirement,
  RequirementUpdate,
  SubmissionCheckResult,
  Tender,
  TenderDocument,
  TenderInput,
  Workspace,
} from "./types";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api";

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const isForm = options.body instanceof FormData;
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      ...(isForm ? {} : { "Content-Type": "application/json" }),
      ...options.headers,
    },
  });

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : response.statusText;
    throw new ApiError(detail || `Request failed (${response.status})`, response.status);
  }

  return response.json() as Promise<T>;
}

const json = (method: string, payload: unknown): RequestInit => ({
  method,
  body: JSON.stringify(payload),
});

export const api = {
  listTenders: () => request<Tender[]>("/tenders"),

  createTender: (payload: TenderInput) => request<Tender>("/tenders", json("POST", payload)),

  workspace: (tenderId: number) => request<Workspace>(`/tenders/${tenderId}/workspace`),

  resetAnalysis: (tenderId: number) => request<Workspace>(`/tenders/${tenderId}/reset-analysis`, { method: "POST" }),
  analysisReportUrl: (tenderId: number) => `${API_URL}/tenders/${tenderId}/report.md`,

  updateRequirement: (tenderId: number, requirementId: number, payload: RequirementUpdate) =>
    request<Requirement>(`/tenders/${tenderId}/requirements/${requirementId}`, json("PATCH", payload)),

  uploadBidDocument: (tenderId: number, file: File, documentType: string) => {
    const body = new FormData();
    body.append("file", file);
    body.append("document_type", documentType);
    return request<BidDocument>(`/tenders/${tenderId}/bid-documents`, { method: "POST", body });
  },

  uploadTenderDocument: (tenderId: number, file: File) => {
    const body = new FormData();
    body.append("file", file);
    return request<TenderDocument>(`/tenders/${tenderId}/tender-documents`, { method: "POST", body });
  },

  reanalyzeTenderDocument: (tenderId: number, documentId: number) =>
    request<TenderDocument>(`/tenders/${tenderId}/tender-documents/${documentId}/analyze`, { method: "POST" }),

  rerunBidAnalysis: (tenderId: number) =>
    request<{ run_id: number }>(`/tenders/${tenderId}/bid-analysis`, { method: "POST" }),

  createIssue: (tenderId: number, payload: IssueInput) =>
    request<Issue>(`/tenders/${tenderId}/issues`, json("POST", payload)),

  updateIssue: (tenderId: number, issueId: number, payload: IssueUpdate) =>
    request<Issue>(`/tenders/${tenderId}/issues/${issueId}`, json("PATCH", payload)),

  runSubmissionCheck: (tenderId: number) =>
    request<SubmissionCheckResult>(`/tenders/${tenderId}/submission-check`, { method: "POST" }),

  exportUrl: (tenderId: number) => `${API_URL}/tenders/${tenderId}/export.xlsx`,
};
