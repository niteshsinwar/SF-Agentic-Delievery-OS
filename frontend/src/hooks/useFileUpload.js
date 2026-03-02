import { useState } from "react";
import { uploadStageFiles } from "../api/files";

export const useFileUpload = (projectId, stage, onSuccess) => {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);

  const uploadFiles = async (files) => {
    if (!projectId || !stage || !files || files.length === 0) return;

    setUploading(true);
    setError(null);

    try {
      const response = await uploadStageFiles(projectId, stage, files);
      if (onSuccess) {
        onSuccess(response.data.files);
      }
      return response.data;
    } catch (err) {
      setError(err);
      return false;
    } finally {
      setUploading(false);
    }
  };

  return {
    uploadFiles,
    uploading,
    error,
    clearError: () => setError(null),
  };
};
