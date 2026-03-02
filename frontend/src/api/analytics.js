import { apiClient } from "./client";

/**
 * Fetch analytics summary for the Reports dashboard.
 * @returns {Promise<Object>} Analytics summary with KPIs, distributions, cycle times, etc.
 */
export const getAnalyticsSummary = async () => {
  return await apiClient(`/analytics/summary`);
};
