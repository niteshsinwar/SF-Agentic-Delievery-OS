from enum import Enum

class ProjectStage(str, Enum):
    REQUIREMENTS_GATHERING = "requirements_gathering"
    SOLUTION_DESIGN = "solution_design"
    SPRINT_PLANNING = "sprint_planning"
    DEVELOPMENT = "development"

class FileCategory(str, Enum):
    INPUT = "input"
    OUTPUT = "output"
    CONVERSATION = "conversation"

ALLOWED_FILE_EXTENSIONS = {".md", ".txt"}

STAGE_ORDER = [
    ProjectStage.REQUIREMENTS_GATHERING,
    ProjectStage.SOLUTION_DESIGN,
    ProjectStage.SPRINT_PLANNING,
    ProjectStage.DEVELOPMENT,
]
