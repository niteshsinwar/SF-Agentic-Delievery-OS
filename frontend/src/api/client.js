/**
 * Centralized API client using the native fetch API.
 * Uses centralized configuration for all URLs.
 */

import { API_CONFIG } from "../config";

const API_BASE_URL = API_CONFIG.BASE_URL;

class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

export const apiClient = async (endpoint, options = {}) => {
  const url = `${API_BASE_URL}${endpoint}`;

  // Don't set Content-Type for FormData - browser sets it automatically with boundary
  const isFormData = options.body instanceof FormData;

  const headers = isFormData
    ? { ...options.headers }
    : { "Content-Type": "application/json", ...options.headers };

  const config = {
    ...options,
    headers,
  };

  try {
    const response = await fetch(url, config);
    const data = await response.json();

    if (!response.ok) {
      // Native FastAPI errors or our custom ErrorResponses
      const errorMessage =
        data?.message || data?.detail || "An unexpected error occurred";
      throw new ApiError(errorMessage, response.status, data);
    }

    // Our BaseResponse pattern wraps actual data in the `data` field
    // But we'll return the whole standardized payload just in case components need `success` or `message`
    return data;
  } catch (error) {
    // If it's already an ApiError, rethrow it
    if (error instanceof ApiError) {
      throw error;
    }
    // Network errors, bad JSON, etc.
    throw new ApiError(error.message, 0, null);
  }
};
