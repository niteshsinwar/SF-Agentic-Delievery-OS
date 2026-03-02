"""
Processors Module

Processors define the core workflow orchestration of the system.
Each processor handles a specific domain:
- Stage processors: Handle workflow stages (requirements, design, sprint, development)
- Project processor: Handle stage-agnostic project operations

Architecture:
    API Route → Processor → Services → Resources

Processor Types:
- stage_*: Stage-specific workflow processors
- project: Stage-agnostic project management processor
- auth: (Future) Authentication/authorization processor
- tenant: (Future) Multi-tenant processor
"""

from .registry import StageRegistry, get_stage_registry
from .base import BaseStage, StageConfig

__all__ = [
    "StageRegistry",
    "get_stage_registry",
    "BaseStage",
    "StageConfig",
]
