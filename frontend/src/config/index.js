/**
 * Centralized configuration for the frontend application.
 * All URLs, timeouts, and environment-specific settings should be defined here.
 */

// API Configuration
export const API_CONFIG = {
  BASE_URL: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api",
  WS_URL: import.meta.env.VITE_WS_URL || "ws://localhost:8000/api/ws",
  TIMEOUT: 30000, // 30 seconds
};

// React Query Configuration
export const QUERY_CONFIG = {
  staleTime: 5 * 60 * 1000, // 5 minutes - data considered fresh
  gcTime: 10 * 60 * 1000, // 10 minutes - garbage collection time (formerly cacheTime)
  refetchOnWindowFocus: false,
  retry: 1,
};

// Query Keys - Centralized for cache invalidation
export const QUERY_KEYS = {
  projects: ["projects"],
  project: (id) => ["project", id],
  stages: ["stages"],
  tickets: (projectId) => ["tickets", projectId],
  kanban: (projectId) => ["kanban", projectId],
  development: {
    status: (projectId) => ["development", "status", projectId],
    package: (projectId) => ["development", "package", projectId],
  },
};

// File Configuration
export const FILE_CONFIG = {
  ALLOWED_EXTENSIONS: [".md", ".txt"],
  ALLOWED_MIME_TYPES: ["text/plain", "text/markdown"],
  MAX_FILE_SIZE: 10 * 1024 * 1024, // 10MB
};

// Stage Configuration (kept for backwards compatibility, prefer fetching from API)
export const STAGES = {
  REQUIREMENTS_GATHERING: "requirements_gathering",
  SOLUTION_DESIGN: "solution_design",
  SPRINT_PLANNING: "sprint_planning",
  DEVELOPMENT: "development",
};

export const STAGE_ORDER = [
  STAGES.REQUIREMENTS_GATHERING,
  STAGES.SOLUTION_DESIGN,
  STAGES.SPRINT_PLANNING,
  STAGES.DEVELOPMENT,
];

export default {
  API_CONFIG,
  QUERY_CONFIG,
  QUERY_KEYS,
  FILE_CONFIG,
  STAGES,
  STAGE_ORDER,
};
