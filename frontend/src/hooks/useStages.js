/**
 * useStages Hook - React Query Version
 *
 * Fetches and caches stage configurations from the backend.
 * Uses React Query for automatic caching and deduplication.
 */

import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { getAllStages } from "../api/stages";
import { QUERY_KEYS, QUERY_CONFIG } from "../config";

/**
 * Hook to get all stage configurations
 *
 * @returns {Object} { stages, stageMap, stageOrder, loading, error }
 */
export function useStages() {
  const {
    data: stages = [],
    isLoading: loading,
    error,
  } = useQuery({
    queryKey: QUERY_KEYS.stages,
    queryFn: getAllStages,
    staleTime: QUERY_CONFIG.staleTime * 2, // Stages rarely change, cache longer
  });

  // Create a map for quick lookup by stage_id
  const stageMap = useMemo(() => {
    const map = {};
    stages.forEach((stage) => {
      map[stage.stage_id] = stage;
    });
    return map;
  }, [stages]);

  // Get ordered stage IDs
  const stageOrder = useMemo(() => {
    return stages.map((s) => s.stage_id);
  }, [stages]);

  return {
    stages,
    stageMap,
    stageOrder,
    loading,
    error: error?.message || null,
  };
}

export default useStages;
