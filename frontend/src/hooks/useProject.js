import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { getProjectDetails, approveStage, updateProject } from "../api/projects";
import { QUERY_KEYS } from "../config";

/**
 * Hook for fetching and managing a single project with React Query.
 * Provides automatic caching and cache invalidation.
 */
export const useProject = (projectId) => {
  const queryClient = useQueryClient();

  // Query for fetching project details
  const {
    data: projectData,
    isLoading: loading,
    error,
    refetch,
  } = useQuery({
    queryKey: QUERY_KEYS.project(projectId),
    queryFn: async () => {
      const response = await getProjectDetails(projectId);
      return response.data;
    },
    enabled: !!projectId,
  });

  // Mutation for approving a stage
  const approveStageMutation = useMutation({
    mutationFn: async () => {
      const response = await approveStage(projectId);
      return response.data;
    },
    onSuccess: (data) => {
      // Update cache with new data
      queryClient.setQueryData(QUERY_KEYS.project(projectId), data);
      // Invalidate projects list to reflect stage changes
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.projects });
    },
  });

  // Mutation for updating project settings
  const updateProjectMutation = useMutation({
    mutationFn: async (updateData) => {
      const response = await updateProject(projectId, updateData);
      return response.data;
    },
    onSuccess: (data) => {
      // Update cache with new data
      queryClient.setQueryData(QUERY_KEYS.project(projectId), data);
      // Invalidate projects list to reflect changes
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.projects });
    },
  });

  const handleApproveStage = async () => {
    try {
      await approveStageMutation.mutateAsync();
      return true;
    } catch {
      return false;
    }
  };

  const handleUpdateProject = async (updateData) => {
    await updateProjectMutation.mutateAsync(updateData);
  };

  return {
    project: projectData?.project || null,
    stageData: projectData?.stageData || null,
    loading,
    error: error?.message || null,
    approving: approveStageMutation.isPending,
    updating: updateProjectMutation.isPending,
    refetch,
    approveStage: handleApproveStage,
    updateProject: handleUpdateProject,
  };
};
