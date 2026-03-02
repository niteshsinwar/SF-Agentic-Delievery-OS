/**
 * React Query Provider
 *
 * Wraps the application with TanStack Query for:
 * - Automatic caching
 * - Request deduplication
 * - Background refetching
 * - Optimistic updates
 */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { QUERY_CONFIG } from "../config";

// Create a client with default options
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: QUERY_CONFIG.staleTime,
      gcTime: QUERY_CONFIG.gcTime,
      refetchOnWindowFocus: QUERY_CONFIG.refetchOnWindowFocus,
      retry: QUERY_CONFIG.retry,
    },
  },
});

export function QueryProvider({ children }) {
  return (
    <QueryClientProvider client={queryClient}>
      {children}
    </QueryClientProvider>
  );
}

// Export queryClient for manual cache invalidation
export { queryClient };
