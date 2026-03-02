/**
 * Frontend Stage Registry
 *
 * Maps stage IDs to their view components.
 * This mirrors the backend stage registry architecture.
 *
 * Views are registered per stage. When the backend sends stage config
 * with available views, the frontend looks up the component here.
 */

import DevelopmentSummary from "../components/development/DevelopmentSummary";
import PlanningKanban from "../components/development/PlanningKanban";

/**
 * View registry - maps view IDs to component and metadata
 *
 * Structure:
 * {
 *   [viewId]: {
 *     component: ReactComponent,
 *     requiresProjectId: boolean,
 *   }
 * }
 */
const viewRegistry = {
  // Development stage views
  development_summary: {
    component: DevelopmentSummary,
    requiresProjectId: true,
  },

  // Sprint Planning stage views
  planning_kanban: {
    component: PlanningKanban,
    requiresProjectId: true,
  },

  // Command center is handled by the default ChatPanel
  // No need to register it as a separate view
};

/**
 * Get view component for a given view ID
 *
 * @param {string} viewId - The view identifier
 * @returns {Object|null} View config with component, or null
 */
export function getViewComponent(viewId) {
  return viewRegistry[viewId] || null;
}

/**
 * Check if a view ID has a custom component
 * Command center is always available as default
 *
 * @param {string} viewId - The view identifier
 * @returns {boolean}
 */
export function hasCustomView(viewId) {
  return viewId !== "command_center" && viewId in viewRegistry;
}

/**
 * Register a custom view component
 * Allows dynamic registration at runtime
 *
 * @param {string} viewId - Unique view identifier
 * @param {Object} config - View configuration
 */
export function registerView(viewId, config) {
  if (viewRegistry[viewId]) {
    console.warn(`View "${viewId}" is already registered. Overwriting.`);
  }
  viewRegistry[viewId] = config;
}

export default {
  getViewComponent,
  hasCustomView,
  registerView,
};
