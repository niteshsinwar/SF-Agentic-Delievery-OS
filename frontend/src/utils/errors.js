/**
 * Standardized Error Handling Utilities
 *
 * Provides consistent error handling across all hooks and components.
 */

/**
 * Extract a user-friendly error message from any error type.
 * @param {Error|string|object} error - The error to extract message from
 * @param {string} fallback - Fallback message if extraction fails
 * @returns {string} User-friendly error message
 */
export function getErrorMessage(error, fallback = "An unexpected error occurred") {
  if (!error) return fallback;

  // String error
  if (typeof error === "string") return error;

  // Error object with message
  if (error.message) return error.message;

  // API error response
  if (error.data?.message) return error.data.message;
  if (error.data?.detail) return error.data.detail;

  // FastAPI validation error
  if (error.detail) {
    if (Array.isArray(error.detail)) {
      return error.detail.map((e) => e.msg || e.message).join(", ");
    }
    return error.detail;
  }

  return fallback;
}

/**
 * Check if an error is a network error
 * @param {Error} error
 * @returns {boolean}
 */
export function isNetworkError(error) {
  return (
    error?.status === 0 ||
    error?.message?.toLowerCase().includes("network") ||
    error?.message?.toLowerCase().includes("failed to fetch")
  );
}

/**
 * Check if an error is a not found error (404)
 * @param {Error} error
 * @returns {boolean}
 */
export function isNotFoundError(error) {
  return error?.status === 404;
}

/**
 * Check if an error is an authentication error (401/403)
 * @param {Error} error
 * @returns {boolean}
 */
export function isAuthError(error) {
  return error?.status === 401 || error?.status === 403;
}

/**
 * Check if an error is a validation error (400/422)
 * @param {Error} error
 * @returns {boolean}
 */
export function isValidationError(error) {
  return error?.status === 400 || error?.status === 422;
}

/**
 * Check if an error is a server error (5xx)
 * @param {Error} error
 * @returns {boolean}
 */
export function isServerError(error) {
  return error?.status >= 500 && error?.status < 600;
}

/**
 * Log error to console with context (for debugging)
 * In production, this could send to an error tracking service.
 * @param {string} context - Where the error occurred
 * @param {Error} error - The error object
 * @param {object} metadata - Additional context
 */
export function logError(context, error, metadata = {}) {
  console.error(`[${context}]`, {
    message: getErrorMessage(error),
    status: error?.status,
    data: error?.data,
    ...metadata,
  });
}

/**
 * Create a standardized error object
 * @param {string} message - Error message
 * @param {number} status - HTTP status code
 * @param {object} data - Additional error data
 * @returns {object} Standardized error object
 */
export function createError(message, status = 0, data = null) {
  return {
    message,
    status,
    data,
    isError: true,
  };
}

export default {
  getErrorMessage,
  isNetworkError,
  isNotFoundError,
  isAuthError,
  isValidationError,
  isServerError,
  logError,
  createError,
};
