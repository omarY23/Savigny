import type { IssueStatus, Tender, Workspace, WorkStatus } from "./types";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      ...(options?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...options?.headers,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(body.detail ?? "Request failed");
  }
  return response.json() as Promise<T>;
}

export const api = {
  listTenders: () => request<Tender[]>("/tenders"),

  createTender: (payload: { title: string; authority: string; reference_number: string; description: string }) =>
    request<Tender>("/tenders", { method: "POST", body: JSON.stringify(payload) }),

  workspace: (tenderId: number) => request<Workspace>(`/tenders/${tenderId}/workspace`),

  updateRequirement: (
    tenderId: number,
    requirementId: number,
    payload: { owner?: string; work_status?: WorkStatus; due_date?: string | null; comment?: string },
  ) => request(`/tenders/${tenderId}/requirements/${requirementId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  }),

  uploadBidDocument: (tenderId: number, file: File, documentType: string) => {
    const body = new FormData();
    body.append("file", file);
    body.append("document_type", documentType);
    return request(`/tenders/${tenderId}/bid-documents`, { method: "POST", body });
  },

  createIssue: (tenderId: number, payload: { requirement_id?: number; title: string; question: string; owner: string }) =>
    request(`/tenders/${tenderId}/issues`, { method: "POST", body: JSON.stringify(payload) }),

  updateIssue: (tenderId: number, issueId: number, payload: { answer?: string; owner?: string; status?: IssueStatus }) =>
    request(`/tenders/${tenderId}/issues/${issueId}`, { method: "PATCH", body: JSON.stringify(payload) }),

  runSubmissionCheck: (tenderId: number) =>
    request(`/tenders/${tenderId}/submission-check`, { method: "POST" }),

  exportUrl: (tenderId: number) => `${API_URL}/tenders/${tenderId}/export.xlsx`,
};
