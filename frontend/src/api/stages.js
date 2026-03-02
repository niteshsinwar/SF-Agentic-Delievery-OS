/**
 * Stages API
 *
 * API functions for fetching stage configurations from the backend.
 * This allows the frontend to dynamically render stage-specific UI
 * based on backend configuration.
 */

import { apiClient } from './client';

/**
 * Fetch all stage configurations
 *
 * @returns {Promise<Array>} List of stage configs in order
 */
export const getAllStages = async () => {
  return apiClient('/stages/');
};

/**
 * Fetch stage order (list of stage IDs)
 *
 * @returns {Promise<Array<string>>} Ordered list of stage IDs
 */
export const getStageOrder = async () => {
  return apiClient('/stages/order');
};

/**
 * Fetch configuration for a specific stage
 *
 * @param {string} stageId - The stage identifier
 * @returns {Promise<Object>} Stage configuration
 */
export const getStageConfig = async (stageId) => {
  return apiClient(`/stages/${stageId}`);
};
