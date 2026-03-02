import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { API_CONFIG, QUERY_KEYS } from "../config";

const API_URL = API_CONFIG.BASE_URL;

/**
 * Hook for managing development environment with React Query.
 * Provides caching for status and package components.
 */
export function useDevelopment(projectId) {
  const queryClient = useQueryClient();

  // Query for development status
  const {
    data: status,
    isLoading: statusLoading,
    error: statusError,
    refetch: refetchStatus,
  } = useQuery({
    queryKey: QUERY_KEYS.development.status(projectId),
    queryFn: async () => {
      const res = await fetch(
        `${API_URL}/projects/${projectId}/development/status`
      );
      if (!res.ok) throw new Error("Failed to fetch environment status");
      return res.json();
    },
    enabled: !!projectId,
  });

  // Query for package components
  const {
    data: packageData,
    refetch: refetchPackage,
  } = useQuery({
    queryKey: QUERY_KEYS.development.package(projectId),
    queryFn: async () => {
      const res = await fetch(
        `${API_URL}/projects/${projectId}/development/package`
      );
      if (res.ok) {
        const data = await res.json();
        return data.components || [];
      }
      return [];
    },
    enabled: !!projectId,
  });

  // Mutation for initializing environment
  const initMutation = useMutation({
    mutationFn: async () => {
      const res = await fetch(
        `${API_URL}/projects/${projectId}/development/setup`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error("Failed to setup environment");
      return res.json();
    },
    onSuccess: (data) => {
      queryClient.setQueryData(
        QUERY_KEYS.development.status(projectId),
        data
      );
    },
  });

  // Mutation for deployment
  const deployMutation = useMutation({
    mutationFn: async ({ ticketIds = null, runTests = true, checkOnly = false }) => {
      const res = await fetch(
        `${API_URL}/projects/${projectId}/development/deploy`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            ticket_ids: ticketIds,
            run_tests: runTests,
            check_only: checkOnly,
          }),
        }
      );
      if (!res.ok) throw new Error("Deployment failed");
      return res.json();
    },
  });

  // Mutation for checkout ticket branch
  const checkoutMutation = useMutation({
    mutationFn: async (ticketId) => {
      const res = await fetch(
        `${API_URL}/projects/${projectId}/development/ticket/${ticketId}/workspace`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error("Failed to checkout branch");
      return res.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: QUERY_KEYS.development.status(projectId),
      });
    },
  });

  // Mutation for raising PR
  const prMutation = useMutation({
    mutationFn: async () => {
      const res = await fetch(
        `${API_URL}/projects/${projectId}/development/pr`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error("Failed to raise PR");
      return res.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: QUERY_KEYS.development.status(projectId),
      });
    },
  });

  // Mutation for pulling from org
  const pullMutation = useMutation({
    mutationFn: async () => {
      const res = await fetch(
        `${API_URL}/projects/${projectId}/development/pull`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error("Failed to pull from org");
      return res.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: QUERY_KEYS.development.package(projectId),
      });
    },
  });

  // Wrapper functions for mutations
  const initializeEnvironment = () => initMutation.mutateAsync();

  const deployToOrg = (ticketIds = null, runTests = true, checkOnly = false) =>
    deployMutation.mutateAsync({ ticketIds, runTests, checkOnly });

  const checkoutTicketBranch = (ticketId) =>
    checkoutMutation.mutateAsync(ticketId);

  const raisePR = () => prMutation.mutateAsync();

  const pullFromOrg = () => pullMutation.mutateAsync();

  // Combine loading states
  const loading =
    statusLoading ||
    initMutation.isPending ||
    checkoutMutation.isPending ||
    prMutation.isPending ||
    pullMutation.isPending;

  return {
    status,
    loading,
    error: statusError?.message || null,
    deploying: deployMutation.isPending,
    refetch: refetchStatus,
    initializeEnvironment,
    deployToOrg,
    checkoutTicketBranch,
    raisePR,
    pullFromOrg,
    packageComponents: packageData || [],
    refetchPackage,
  };
}
