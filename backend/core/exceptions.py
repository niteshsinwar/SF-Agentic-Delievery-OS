from fastapi import HTTPException, status

class WorkspaceNotFoundError(HTTPException):
    def __init__(self, workspace_id: str):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workspace '{workspace_id}' not found.",
        )

class ProjectNotFoundError(HTTPException):
    def __init__(self, project_name: str):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_name}' not found in the workspace.",
        )

class InvalidProjectConfigurationError(HTTPException):
    def __init__(self, project_name: str, details: str = ""):
        message = f"Invalid configuration for project '{project_name}'."
        if details:
            message += f" Details: {details}"
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message,
        )
