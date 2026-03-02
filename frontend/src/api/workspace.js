import { apiClient } from "./client";

export const workspaceApi = {
  /**
   * Fetches all projects inside the workspace.
   * Standard backend endpoint: GET /api/projects
   */
  getAllProjects: async () => {
    return await apiClient("/projects");
  },

  /**
   * Fetches details for a specific project based on its ID.
   * Standard backend endpoint: GET /api/projects/{project_id}
   */
  getProjectDetails: async (projectId) => {
    return await apiClient(`/projects/${projectId}`);
  },
};
