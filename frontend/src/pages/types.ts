import type { View, Workspace } from "../types";

/** Props shared by every workspace page. */
export interface PageProps {
  workspace: Workspace;
  /** Reloads the workspace from the API. */
  refresh: () => Promise<void>;
  navigate: (view: View) => void;
  /** Opens the requirement detail drawer. */
  openRequirement: (requirementId: number) => void;
}
