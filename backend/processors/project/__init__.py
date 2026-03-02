"""
Project Processor

Handles stage-agnostic project operations:
- Create project
- Update project settings
- List projects
- Delete project

Architecture: API → Processor → DatabaseService → PostgreSQL
"""

from .processor_db import ProjectProcessor, get_project_processor

__all__ = ["ProjectProcessor", "get_project_processor"]
