"""
WebSocket Agent Handler

Handles real-time chat communication with the AI agent.
AI processing runs as background tasks, decoupled from WebSocket lifecycle.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query

from core.config import settings
from core.enums import ProjectStage
from schemas.agent import AgentResponse, ChatMessage
from ws.manager import manager
from ws.task_manager import task_manager
from services.agent.agent_service import AgentService
from services.database.database_service import get_database_service, DatabaseService


router = APIRouter()

# Maximum chars for tool outputs saved to history (prevents context bloat)
MAX_TOOL_OUTPUT_CHARS = 2000


def truncate_tool_output(content: str) -> str:
    """Truncate tool outputs in assistant messages to prevent context bloat."""
    # Check if this is a tool output (contains Tool [...]:)
    if "**Tool [" not in content:
        return content

    # Truncate content between ``` blocks (tool output)
    import re
    def truncate_block(match):
        block_content = match.group(1)
        if len(block_content) > MAX_TOOL_OUTPUT_CHARS:
            truncated = block_content[:MAX_TOOL_OUTPUT_CHARS]
            return f"```\n{truncated}\n... [truncated {len(block_content) - MAX_TOOL_OUTPUT_CHARS} chars]\n```"
        return match.group(0)

    return re.sub(r'```\n?([\s\S]*?)```', truncate_block, content)


def create_services():
    """Create required services."""
    db_service = get_database_service()
    agent_service = AgentService(db_service)
    return agent_service, db_service


async def process_message_task(
    project_id: str,
    stage_enum: ProjectStage,
    user_message: str,
    history: list,
    agent_service: AgentService,
    db_service: DatabaseService
):
    """
    Background task that processes AI response and broadcasts to all connected clients.

    IMPORTANT: Messages are saved to DB incrementally as each bubble completes.
    This ensures persistence even if the connection drops mid-processing.
    """
    try:
        # Get current input files for context from Database
        artifacts = await db_service.get_artifacts(project_id, stage_enum.value, file_type="input")
        input_file_names = [a["fileName"] for a in artifacts]

        # Track bubbles for history - start with user message
        current_bubble_text = ""
        bubble_messages = []

        # Immediately save the user message to DB
        current_history = history + [ChatMessage(role="user", content=user_message)]
        await agent_service.save_conversation(project_id, stage_enum, current_history)

        async for chunk in agent_service.process_message(
            project_id=project_id,
            stage=stage_enum,
            user_message=user_message,
            input_files=input_file_names,
            history=history,
            save_messages=False  # agent_handler manages all saving to avoid conflicts
        ):
            # Check for system commands
            stripped_chunk = chunk.strip()

            if stripped_chunk.startswith("[SYSTEM:FILE_GENERATED:"):
                filename = stripped_chunk.split(":")[-1].replace("]", "").strip()
                await manager.broadcast(
                    AgentResponse(type="output_ready", data=filename).model_dump_json(),
                    project_id,
                    stage_enum.value
                )
                continue

            # Sentinel: close current bubble and start a fresh one
            if stripped_chunk == "[SYSTEM:NEW_BUBBLE]":
                if current_bubble_text.strip():
                    # Truncate tool outputs before saving to prevent context bloat
                    truncated_content = truncate_tool_output(current_bubble_text.strip())
                    new_msg = ChatMessage(role="assistant", content=truncated_content)
                    bubble_messages.append(new_msg)
                    current_bubble_text = ""

                    # INCREMENTAL SAVE: Persist to DB after each bubble completes
                    current_history = history + [ChatMessage(role="user", content=user_message)] + bubble_messages
                    await agent_service.save_conversation(project_id, stage_enum, current_history)

                await manager.broadcast(
                    AgentResponse(type="message_end", data="").model_dump_json(),
                    project_id,
                    stage_enum.value
                )
                continue

            # Accumulate into the current bubble and broadcast
            current_bubble_text += chunk
            await manager.broadcast(
                AgentResponse(type="text_chunk", data=chunk).model_dump_json(),
                project_id,
                stage_enum.value
            )

        # Close the final bubble (with truncation)
        if current_bubble_text.strip():
            truncated_content = truncate_tool_output(current_bubble_text.strip())
            bubble_messages.append(
                ChatMessage(role="assistant", content=truncated_content)
            )

        if not bubble_messages:
            raise Exception("The agent failed to generate a response. Please try again.")

        # Signal overall message complete
        await manager.broadcast(
            AgentResponse(type="message_end", data="").model_dump_json(),
            project_id,
            stage_enum.value
        )

        # Final save to ensure last bubble is persisted
        full_history = history + [ChatMessage(role="user", content=user_message)] + bubble_messages
        await agent_service.save_conversation(project_id, stage_enum, full_history)

        # Trigger summarization check after successful save
        # This is critical for context management - prevents context bloat
        from services.agent.summarizer import conversation_summarizer
        metadata = await db_service.get_conversation_metadata(project_id, stage_enum.value)
        summary_state = await conversation_summarizer.process_conversation(
            full_conversation=full_history,
            previous_summary=metadata.get("summary"),
            last_summarized_count=metadata.get("last_summarized_count", 0)
        )
        if summary_state["should_summarize"]:
            await db_service.update_conversation_metadata(
                project_id=project_id,
                stage=stage_enum.value,
                summary=summary_state["summary"],
                last_summarized_count=summary_state["total_summarized"]
            )

    except Exception as e:
        import traceback
        traceback.print_exc()
        await manager.broadcast(
            AgentResponse(type="error", data=str(e)).model_dump_json(),
            project_id,
            stage_enum.value
        )
        # Save whatever we have so far
        if bubble_messages or user_message:
            partial_history = history + [ChatMessage(role="user", content=user_message)] + bubble_messages
            await agent_service.save_conversation(project_id, stage_enum, partial_history)


@router.websocket("/{project_id}/chat")
async def agent_chat_endpoint(
    websocket: WebSocket,
    project_id: str,
    stage: str = Query(..., description="Project stage")
):
    """ WebSocket endpoint for agent chat. """
    try:
        stage_enum = ProjectStage(stage)
    except ValueError:
        await websocket.close(code=1008, reason=f"Invalid stage: {stage}")
        return

    agent_service, db_service = create_services()
    await manager.connect(websocket, project_id, stage_enum.value)

    # Load and send previous conversation on connect
    history = await agent_service.load_conversation(project_id, stage_enum)
    if history:
        for msg in history:
            payload = AgentResponse(type="history", data=msg.model_dump_json())
            await websocket.send_text(payload.model_dump_json())

    # Check for active task
    if await task_manager.has_active_task(project_id, stage_enum.value):
        await websocket.send_text(
            AgentResponse(type="status", data="processing").model_dump_json()
        )
    else:
        await websocket.send_text(
            AgentResponse(type="status", data="connected").model_dump_json()
        )

    try:
        while True:
            data = await websocket.receive_text()

            if await task_manager.has_active_task(project_id, stage_enum.value):
                await websocket.send_text(
                    AgentResponse(type="error", data="Already processing a message. Please wait.").model_dump_json()
                )
                continue

            # Reload history
            history = await agent_service.load_conversation(project_id, stage_enum)

            await task_manager.start_task(
                project_id=project_id,
                stage=stage_enum.value,
                coro=process_message_task(
                    project_id=project_id,
                    stage_enum=stage_enum,
                    user_message=data,
                    history=history,
                    agent_service=agent_service,
                    db_service=db_service
                )
            )

    except WebSocketDisconnect:
        manager.disconnect(websocket, project_id, stage_enum.value)
    except Exception as e:
        import traceback
        traceback.print_exc()
        try:
            await websocket.send_text(AgentResponse(type="error", data=str(e)).model_dump_json())
            await websocket.close(code=1011, reason=str(e))
        except:
            pass
        manager.disconnect(websocket, project_id, stage_enum.value)

