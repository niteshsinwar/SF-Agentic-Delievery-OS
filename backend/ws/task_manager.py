"""
Background Task Manager for AI Processing

Decouples AI agent processing from WebSocket connection lifecycle.
Tasks continue running even if the client disconnects.
"""

import asyncio
from typing import Dict, Optional, Any
from dataclasses import dataclass, field
from enum import Enum


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class AgentTask:
    """Represents a background AI processing task."""
    task_id: str
    project_id: str
    stage: str
    status: TaskStatus = TaskStatus.PENDING
    asyncio_task: Optional[asyncio.Task] = None
    error: Optional[str] = None


class BackgroundTaskManager:
    """
    Manages background AI processing tasks.

    Key features:
    - Tasks run independently of WebSocket connections
    - Multiple clients can subscribe to the same task's output
    - Tasks persist until completion even if all clients disconnect
    """

    def __init__(self):
        # Active tasks: {room_id: AgentTask}
        self.active_tasks: Dict[str, AgentTask] = {}
        # Lock to prevent race conditions
        self._lock = asyncio.Lock()

    def get_room_id(self, project_id: str, stage: str) -> str:
        return f"{project_id}:{stage}"

    async def has_active_task(self, project_id: str, stage: str) -> bool:
        """Check if there's an active task for this room."""
        room_id = self.get_room_id(project_id, stage)
        async with self._lock:
            task = self.active_tasks.get(room_id)
            if task and task.status == TaskStatus.RUNNING:
                return True
            return False

    async def start_task(
        self,
        project_id: str,
        stage: str,
        coro,
    ) -> AgentTask:
        """
        Start a background task for AI processing.

        Args:
            project_id: The project ID
            stage: The stage name
            coro: The coroutine to run (AI processing)

        Returns:
            The AgentTask object
        """
        room_id = self.get_room_id(project_id, stage)

        async with self._lock:
            # Check if task already running
            existing = self.active_tasks.get(room_id)
            if existing and existing.status == TaskStatus.RUNNING:
                # Task already running, don't start another
                return existing

            # Create new task
            task = AgentTask(
                task_id=room_id,
                project_id=project_id,
                stage=stage,
                status=TaskStatus.RUNNING
            )

            # Wrap the coroutine to handle completion
            async def wrapped_coro():
                try:
                    await coro
                    task.status = TaskStatus.COMPLETED
                except Exception as e:
                    task.status = TaskStatus.FAILED
                    task.error = str(e)
                finally:
                    # Clean up after a delay (allow late subscribers to see status)
                    await asyncio.sleep(5)
                    async with self._lock:
                        if room_id in self.active_tasks:
                            del self.active_tasks[room_id]

            # Spawn the task
            task.asyncio_task = asyncio.create_task(wrapped_coro())
            self.active_tasks[room_id] = task

            return task

    async def cancel_task(self, project_id: str, stage: str) -> bool:
        """Cancel a running task."""
        room_id = self.get_room_id(project_id, stage)

        async with self._lock:
            task = self.active_tasks.get(room_id)
            if task and task.asyncio_task:
                task.asyncio_task.cancel()
                task.status = TaskStatus.FAILED
                task.error = "Cancelled"
                del self.active_tasks[room_id]
                return True
            return False


# Global instance
task_manager = BackgroundTaskManager()
