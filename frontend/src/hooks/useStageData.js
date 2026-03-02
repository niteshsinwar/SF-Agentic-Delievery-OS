import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../api/client";
import { QUERY_KEYS } from "../config";

/**
 * Hook for fetching stage-specific data (files + conversation).
 * Used for viewing past stages in read-only mode.
 *
 * @param {string} projectId - Project ID
 * @param {string} stage - Stage to fetch data for (e.g., 'requirements_gathering')
 * @param {boolean} enabled - Whether to enable the query
 */
export const useStageData = (projectId, stage, enabled = true) => {
  // Fetch files for the stage from GitHub (source of truth)
  const {
    data: filesData,
    isLoading: filesLoading,
    error: filesError,
  } = useQuery({
    queryKey: [...QUERY_KEYS.project(projectId), "stage", stage, "files"],
    queryFn: async () => {
      const response = await apiClient(
        `/projects/${projectId}/stage/${stage}/files`
      );
      return response.data?.files || [];
    },
    enabled: !!projectId && !!stage && enabled,
  });

  // Fetch conversation for the stage
  const {
    data: conversationData,
    isLoading: conversationLoading,
    error: conversationError,
  } = useQuery({
    queryKey: [...QUERY_KEYS.project(projectId), "stage", stage, "conversation"],
    queryFn: async () => {
      const response = await apiClient(
        `/projects/${projectId}/stages/${stage}/conversation`
      );
      return response.data || [];
    },
    enabled: !!projectId && !!stage && enabled,
  });

  // Parse files into input/output lists
  // API returns: { category: "input"|"output", filename: "..." }
  const inputFiles = (filesData || [])
    .filter((f) => f.category === "input")
    .map((f) => f.filename);

  const outputFiles = (filesData || [])
    .filter((f) => f.category === "output")
    .map((f) => f.filename);

  return {
    inputFiles,
    outputFiles,
    conversation: conversationData || [],
    loading: filesLoading || conversationLoading,
    error: filesError?.message || conversationError?.message || null,
  };
};
