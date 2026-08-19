import type { CheckStatus, IssueStatus, WorkStatus } from "../types";

const labels: Record<string, string> = {
  PASS: "Pass",
  MISSING: "Missing",
  REVIEW: "Review",
  FAIL: "Fail",
  NOT_STARTED: "Not started",
  IN_PROGRESS: "In progress",
  DONE: "Done",
  OPEN: "Open",
  ANSWERED: "Answered",
  CLOSED: "Closed",
  UPLOADED: "Uploaded",
};

export function StatusBadge({ status }: { status: CheckStatus | WorkStatus | IssueStatus | string }) {
  return <span className={`badge badge-${status.toLowerCase().replace("_", "-")}`}>{labels[status] ?? status}</span>;
}
