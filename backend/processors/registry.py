"""
Stage Registry

Central registry for all stage processors.
Provides lookup and iteration over registered stages.
"""

from typing import Dict, List, Optional, Type
from core.enums import ProjectStage, STAGE_ORDER
from .base import BaseStage, StageConfig


class StageRegistry:
    """
    Registry for stage processors.

    Usage:
        registry = StageRegistry()
        registry.register(RequirementsGatheringStage())
        registry.register(SolutionDesignStage())

        # Get processor for a stage
        processor = registry.get(ProjectStage.REQUIREMENTS_GATHERING)

        # Get all stage configs for frontend
        configs = registry.get_all_configs()
    """

    def __init__(self):
        self._stages: Dict[ProjectStage, BaseStage] = {}

    def register(self, stage: BaseStage) -> None:
        """
        Register a stage processor.

        Args:
            stage: Stage processor instance

        Raises:
            ValueError: If stage.stage is not set or already registered
        """
        if stage.stage is None:
            raise ValueError(f"{stage.__class__.__name__} must set 'stage' attribute")

        if stage.stage in self._stages:
            raise ValueError(f"Stage {stage.stage.value} is already registered")

        self._stages[stage.stage] = stage

    def get(self, stage: ProjectStage) -> Optional[BaseStage]:
        """
        Get processor for a stage.

        Args:
            stage: ProjectStage enum value

        Returns:
            BaseStage processor or None if not found
        """
        return self._stages.get(stage)

    def get_config(self, stage: ProjectStage) -> Optional[StageConfig]:
        """Get config for a specific stage."""
        processor = self.get(stage)
        return processor.get_config() if processor else None

    def get_all_configs(self) -> List[StageConfig]:
        """
        Get configs for all registered stages in order.

        Returns:
            List of StageConfig in STAGE_ORDER
        """
        configs = []
        for stage in STAGE_ORDER:
            processor = self.get(stage)
            if processor:
                configs.append(processor.get_config())
        return configs

    def get_stage_order(self) -> List[str]:
        """Get ordered list of stage IDs."""
        return [s.value for s in STAGE_ORDER]

    @property
    def stages(self) -> Dict[ProjectStage, BaseStage]:
        """Access registered stages."""
        return self._stages


# Singleton registry instance
_registry: Optional[StageRegistry] = None


def get_stage_registry() -> StageRegistry:
    """
    Get the global stage registry.

    Initializes and registers all stages on first call.
    """
    global _registry
    if _registry is None:
        _registry = StageRegistry()
        _register_all_stages(_registry)
    return _registry


def _register_all_stages(registry: StageRegistry) -> None:
    """Register all stage processors."""
    # Import from stage_ prefixed folders
    from .stage_requirements_gathering import RequirementsGatheringStage
    from .stage_solution_design import SolutionDesignStage
    from .stage_sprint_planning import SprintPlanningStage
    from .stage_development import DevelopmentStage

    registry.register(RequirementsGatheringStage())
    registry.register(SolutionDesignStage())
    registry.register(SprintPlanningStage())
    registry.register(DevelopmentStage())
