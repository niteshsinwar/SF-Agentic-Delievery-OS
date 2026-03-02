"""
FastAPI Dependency Injection Providers

Provides singleton instances of services for dependency injection.
All services use PostgreSQL database or external APIs (no local file storage).
"""

from typing import Annotated

from fastapi import Depends

from services.database import get_database_service, DatabaseService
from processors.project.processor_db import get_project_processor, ProjectProcessor


# Database Service dependency
def get_db_service() -> DatabaseService:
    """Provide DatabaseService instance."""
    return get_database_service()


DatabaseServiceDep = Annotated[DatabaseService, Depends(get_db_service)]


# Project Processor dependency
def get_proj_processor() -> ProjectProcessor:
    """Provide ProjectProcessor instance."""
    return get_project_processor()


ProjectProcessorDep = Annotated[ProjectProcessor, Depends(get_proj_processor)]
