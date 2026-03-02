export const STAGES = {
  REQUIREMENTS_GATHERING: "requirements_gathering",
  SOLUTION_DESIGN: "solution_design",
  SPRINT_PLANNING: "sprint_planning",
  DEVELOPMENT: "development",
};

export const STAGE_LABELS = {
  [STAGES.REQUIREMENTS_GATHERING]: "Requirements Gathering",
  [STAGES.SOLUTION_DESIGN]: "Solution Design",
  [STAGES.SPRINT_PLANNING]: "Sprint Planning",
  [STAGES.DEVELOPMENT]: "Development",
};

export const STAGE_ORDER = [
  STAGES.REQUIREMENTS_GATHERING,
  STAGES.SOLUTION_DESIGN,
  STAGES.SPRINT_PLANNING,
  STAGES.DEVELOPMENT,
];

export const ALLOWED_FILE_TYPES = [".md", ".txt"];
export const ALLOWED_MIME_TYPES = ["text/plain", "text/markdown"];
