import { apiClient } from "./client";

/**
 * Fetch a single project by ID including stage data (input/output files, conversation state).
 * @param {string} projectId
 * @returns {Promise<Object>} The ProjectDetailResponse
 */
export const getProjectDetails = async (projectId) => {
  return await apiClient(`/projects/${projectId}`);
};

/**
 * Endpoint to approve the current stage and advance the project to the next stage.
 * @param {string} projectId
 * @returns {Promise<Object>} The updated ProjectDetailResponse
 */
export const approveStage = async (projectId) => {
  return await apiClient(`/projects/${projectId}/approve`, {
    method: "POST",
  });
};

/**
 * Create a new empty project.
 * @param {Object} projectData
 * @param {string} projectData.projectName
 * @param {string} [projectData.projectOwner]
 * @returns {Promise<Object>} The ProjectDetailResponse
 */
export const createProject = async (projectData) => {
  return await apiClient(`/projects/`, {
    method: "POST",
    body: JSON.stringify(projectData),
  });
};

/**
 * Update project settings.
 * @param {string} projectId - Project ID
 * @param {Object} updateData - Fields to update (projectName, projectOwner, timelineToComplete, etc.)
 * @returns {Promise<Object>} The updated ProjectDetailResponse
 */
export const updateProject = async (projectId, updateData) => {
  return await apiClient(`/projects/${projectId}`, {
    method: "PUT",
    body: JSON.stringify(updateData),
  });
};
