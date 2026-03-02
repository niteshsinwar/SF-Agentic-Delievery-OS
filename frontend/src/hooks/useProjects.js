import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { workspaceApi } from "../api/workspace";
import { createProject as apiCreateProject } from "../api/projects";
import { QUERY_KEYS } from "../config";

/**
 * Custom hook using React Query for project data management.
 * Provides automatic caching, deduplication, and background refetching.
 */
export const useProjects = () => {
  const queryClient = useQueryClient();

  // Query for fetching all projects
  const {
    data: projectsData,
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: QUERY_KEYS.projects,
    queryFn: async () => {
      const response = await workspaceApi.getAllProjects();
      if (response && response.success) {
        return response.data;
      }
      throw new Error(response?.message || "Failed to fetch projects");
    },
  });

  // Mutation for creating a project
  const createProjectMutation = useMutation({
    mutationFn: async (projectData) => {
      const response = await apiCreateProject(projectData);
      if (response && response.success) {
        return response.data;
      }
      throw new Error(response?.message || "Failed to create project");
    },
    onSuccess: () => {
      // Invalidate and refetch projects list
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.projects });
    },
  });

  const createProject = async (projectData) => {
    return createProjectMutation.mutateAsync(projectData);
  };

  return {
    data: projectsData || [],
    isLoading,
    error: error?.message || null,
    refetch,
    createProject,
    isCreating: createProjectMutation.isPending,
  };
};
