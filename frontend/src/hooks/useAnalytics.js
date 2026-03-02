import { useQuery } from "@tanstack/react-query";
import { getAnalyticsSummary } from "../api/analytics";

/**
 * Hook for fetching analytics data for the Reports dashboard.
 */
export const useAnalytics = () => {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["analytics", "summary"],
    queryFn: async () => {
      const response = await getAnalyticsSummary();
      return response.data;
    },
    staleTime: 30000, // 30 seconds
    refetchInterval: 60000, // Refresh every minute
  });

  return {
    analytics: data,
    isLoading,
    error: error?.message || null,
    refetch,
  };
};
