import { apiClient } from "./client";

/**
 * Get all tickets for a project
 */
export const getProjectTickets = async (projectId) => {
  return await apiClient(`/projects/${projectId}/tickets`);
};

/**
 * Get tickets organized as a Kanban board
 */
export const getKanbanBoard = async (projectId) => {
  return await apiClient(`/projects/${projectId}/tickets/kanban`);
};

/**
 * Create a new ticket
 */
export const createTicket = async (projectId, ticketData) => {
  return await apiClient(`/projects/${projectId}/tickets`, {
    method: "POST",
    body: JSON.stringify(ticketData),
  });
};

/**
 * Update a ticket (including status for drag-drop)
 */
export const updateTicket = async (projectId, ticketId, updates) => {
  return await apiClient(`/projects/${projectId}/tickets/${ticketId}`, {
    method: "PATCH",
    body: JSON.stringify(updates),
  });
};

/**
 * Delete a ticket
 */
export const deleteTicket = async (projectId, ticketId) => {
  return await apiClient(`/projects/${projectId}/tickets/${ticketId}`, {
    method: "DELETE",
  });
};
