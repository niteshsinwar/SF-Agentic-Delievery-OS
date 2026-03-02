import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { getKanbanBoard, updateTicket } from "../api/tickets";
import { QUERY_KEYS } from "../config";

/**
 * Hook for managing project tickets with Kanban board view.
 * Uses React Query for caching and optimistic updates.
 */
export const useTickets = (projectId) => {
  const queryClient = useQueryClient();

  // Query for fetching kanban data
  const {
    data: kanbanData,
    isLoading: loading,
    error,
    refetch,
  } = useQuery({
    queryKey: QUERY_KEYS.kanban(projectId),
    queryFn: async () => {
      const response = await getKanbanBoard(projectId);
      if (response.success) {
        return response.data;
      }
      throw new Error(response?.message || "Failed to load tickets");
    },
    enabled: !!projectId,
  });

  // Mutation for moving tickets with optimistic updates
  const moveTicketMutation = useMutation({
    mutationFn: async ({ ticketId, newStatus }) => {
      await updateTicket(projectId, ticketId, { status: newStatus });
      return { ticketId, newStatus };
    },
    onMutate: async ({ ticketId, newStatus }) => {
      // Cancel outgoing refetches
      await queryClient.cancelQueries({
        queryKey: QUERY_KEYS.kanban(projectId),
      });

      // Snapshot previous value
      const previousKanban = queryClient.getQueryData(
        QUERY_KEYS.kanban(projectId)
      );

      // Optimistically update
      queryClient.setQueryData(QUERY_KEYS.kanban(projectId), (old) => {
        if (!old) return old;

        const newColumns = old.columns.map((col) => ({
          ...col,
          tickets: col.tickets.filter((t) => t.ticketId !== ticketId),
        }));

        let movedTicket = null;
        for (const col of old.columns) {
          const ticket = col.tickets.find((t) => t.ticketId === ticketId);
          if (ticket) {
            movedTicket = { ...ticket, status: newStatus };
            break;
          }
        }

        if (movedTicket) {
          const targetColumn = newColumns.find(
            (col) => col.status === newStatus
          );
          if (targetColumn) {
            targetColumn.tickets.push(movedTicket);
          }
        }

        return { ...old, columns: newColumns };
      });

      return { previousKanban };
    },
    onError: (err, variables, context) => {
      // Rollback on error
      if (context?.previousKanban) {
        queryClient.setQueryData(
          QUERY_KEYS.kanban(projectId),
          context.previousKanban
        );
      }
    },
    onSettled: () => {
      // Refetch to ensure server state
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.kanban(projectId) });
    },
  });

  const moveTicket = async (ticketId, newStatus) => {
    return moveTicketMutation.mutateAsync({ ticketId, newStatus });
  };

  // Compute summary statistics
  const stats = kanbanData
    ? {
        total: kanbanData.totalTickets,
        todo:
          kanbanData.columns.find((c) => c.status === "todo")?.tickets.length ||
          0,
        inProgress:
          kanbanData.columns.find((c) => c.status === "in_progress")?.tickets
            .length || 0,
        inReview:
          kanbanData.columns.find((c) => c.status === "in_review")?.tickets
            .length || 0,
        done:
          kanbanData.columns.find((c) => c.status === "done")?.tickets.length ||
          0,
      }
    : null;

  return {
    kanbanData,
    stats,
    loading,
    error: error?.message || null,
    updating: moveTicketMutation.isPending,
    refetch,
    moveTicket,
  };
};
