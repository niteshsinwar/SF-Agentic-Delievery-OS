import { apiClient } from "./client";
import { API_CONFIG } from "../config";

/**
 * Upload one or multiple files to a project's stage.
 * @param {string} projectId
 * @param {string} stage
 * @param {File[]} files
 * @returns {Promise<Object>} FileUploadResponse
 */
export const uploadStageFiles = async (projectId, stage, files) => {
  const formData = new FormData();
  files.forEach((file) => {
    formData.append("files", file);
  });

  // Note: we don't set Content-Type header manually when sending FormData
  // fetch API sets it automatically with the correct boundary
  return await apiClient(`/projects/${projectId}/stage/${stage}/files`, {
    method: "POST",
    body: formData,
  });
};

/**
 * Download a file from the backend (downloads directly in browser rather than returning JSON)
 */
export const downloadFile = (projectId, stage, category, filename) => {
  const url = `${API_CONFIG.BASE_URL}/projects/${projectId}/stage/${stage}/${category}/${filename}/download`;
  window.open(url, "_blank");
};

/**
 * Delete a file from a project stage.
 * @param {string} projectId
 * @param {string} stage
 * @param {string} category 'input' or 'output'
 * @param {string} filename
 * @returns {Promise<Object>} BaseResponse[bool]
 */
export const deleteFile = async (projectId, stage, category, filename) => {
  return await apiClient(
    `/projects/${projectId}/stage/${stage}/${category}/${filename}`,
    {
      method: "DELETE",
    }
  );
};
