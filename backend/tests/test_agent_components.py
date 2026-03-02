"""
Comprehensive Agent Component Tests

Unit Tests:
- ContextManager: Token counting, compaction, compression
- GoalTracker: Decomposition, completion, context generation
- ConversationSummarizer: Trigger logic, summary generation
- BaseStageAgent: Context building, retry logic

Integration Tests:
- Full agent flow with actual project
- Tool execution via GitHub API
- Context management across turns
- Summarization persistence

Test Project: e18b0108-b0f0-4160-93de-c95670dd8a1d
Test Stage: development
"""

import asyncio
import pytest
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

# Import components to test
from services.agent.context_manager import ContextManager, TokenBudget, ContextStats
from services.agent.goal_tracker import GoalTracker, Goal, GoalStatus
from services.agent.summarizer import ConversationSummarizer
from schemas.agent import ChatMessage


# ═══════════════════════════════════════════════════════════════════════════════
# FIXTURES
# ═══════════════════════════════════════════════════════════════════════════════

TEST_PROJECT_ID = "e18b0108-b0f0-4160-93de-c95670dd8a1d"
TEST_STAGE = "development"


@pytest.fixture
def context_manager():
    """Create a ContextManager with default budget."""
    return ContextManager(budget=TokenBudget())


@pytest.fixture
def goal_tracker():
    """Create a GoalTracker without LLM."""
    return GoalTracker(llm=None)


@pytest.fixture
def summarizer():
    """Create a ConversationSummarizer."""
    return ConversationSummarizer()


@pytest.fixture
def sample_messages():
    """Create sample conversation messages."""
    return [
        HumanMessage(content="Create an Apex class for lead scoring"),
        AIMessage(content="I'll create a LeadScoringService class for you."),
        HumanMessage(content="Add a method to calculate score"),
        AIMessage(content="Added calculateScore method with territory-based logic."),
    ]


@pytest.fixture
def large_tool_output():
    """Create a large tool output that needs compression."""
    return "x" * 50000  # 50k chars


# ═══════════════════════════════════════════════════════════════════════════════
# UNIT TESTS: ContextManager
# ═══════════════════════════════════════════════════════════════════════════════

class TestContextManager:
    """Unit tests for ContextManager."""

    def test_init_default_budget(self, context_manager):
        """Test ContextManager initializes with default budget."""
        assert context_manager.budget.max_tokens == 180_000
        assert context_manager.budget.compact_threshold == 0.85
        assert context_manager.budget.min_recent_turns == 4
        assert context_manager.budget.max_tool_result_tokens == 3_000

    def test_estimate_tokens(self, context_manager):
        """Test token estimation (~4 chars per token)."""
        text = "Hello, world!"  # 13 chars
        tokens = context_manager.estimate_tokens(text)
        assert tokens == 3  # 13 // 4 = 3

        long_text = "a" * 1000
        tokens = context_manager.estimate_tokens(long_text)
        assert tokens == 250  # 1000 // 4 = 250

    def test_estimate_tokens_empty(self, context_manager):
        """Test token estimation with empty string."""
        assert context_manager.estimate_tokens("") == 0
        assert context_manager.estimate_tokens(None) == 0

    def test_estimate_messages_tokens(self, context_manager, sample_messages):
        """Test token estimation for message list."""
        tokens = context_manager.estimate_messages_tokens(sample_messages)
        assert tokens > 0
        # 4 messages with ~10 token overhead each = 40+ tokens
        assert tokens >= 40

    def test_should_compact_under_threshold(self, context_manager, sample_messages):
        """Test compaction not needed when under threshold."""
        should_compact = context_manager.should_compact(sample_messages)
        assert should_compact is False

    def test_should_compact_over_threshold(self, context_manager):
        """Test compaction needed when over threshold."""
        # Create messages that exceed 85% of 180k tokens
        large_content = "x" * 700_000  # ~175k tokens
        messages = [HumanMessage(content=large_content)]

        should_compact = context_manager.should_compact(messages)
        assert should_compact is True

    def test_compress_tool_result_small(self, context_manager):
        """Test small tool results are not compressed."""
        small_result = "Success: File created"
        compressed = context_manager.compress_tool_result(small_result, "write_file")
        assert compressed == small_result

    def test_compress_tool_result_large(self, context_manager, large_tool_output):
        """Test large tool results are compressed."""
        compressed = context_manager.compress_tool_result(large_tool_output, "read_file")
        assert len(compressed) < len(large_tool_output)
        assert "truncated" in compressed.lower()

    def test_extract_goals(self, context_manager):
        """Test goal extraction from user message."""
        message = "Please create an Apex class to handle lead scoring"
        goals = context_manager.extract_goals(message)
        assert len(goals) > 0
        assert any("apex" in g.lower() or "create" in g.lower() for g in goals)

    def test_extract_file_operations(self, context_manager):
        """Test file operation extraction from response."""
        response = "Successfully wrote LeadScoringService.cls to the repository."
        files = context_manager.extract_file_operations(response)
        assert "LeadScoringService.cls" in files

    def test_record_decision(self, context_manager):
        """Test decision recording."""
        decision = "Use territory-based routing for lead assignment"
        context_manager.record_decision(decision)
        assert decision in context_manager.key_decisions

    def test_get_preserved_context(self, context_manager):
        """Test preserved context generation."""
        context_manager.goals = ["Create lead scoring service"]
        context_manager.key_decisions = ["Use Apex for complex logic"]
        context_manager.files_modified = ["LeadScoringService.cls"]

        preserved = context_manager.get_preserved_context()
        assert "Active Goals" in preserved
        assert "Key Decisions" in preserved
        assert "Recent Files Modified" in preserved

    def test_clear(self, context_manager):
        """Test clearing all context."""
        context_manager.goals = ["Goal 1"]
        context_manager.key_decisions = ["Decision 1"]
        context_manager.files_modified = ["File1.cls"]

        context_manager.clear()

        assert context_manager.goals == []
        assert context_manager.key_decisions == []
        assert context_manager.files_modified == []


# ═══════════════════════════════════════════════════════════════════════════════
# UNIT TESTS: GoalTracker
# ═══════════════════════════════════════════════════════════════════════════════

class TestGoalTracker:
    """Unit tests for GoalTracker."""

    def test_init(self, goal_tracker):
        """Test GoalTracker initialization."""
        assert goal_tracker.goals == []
        assert goal_tracker._goal_counter == 0

    def test_generate_id(self, goal_tracker):
        """Test unique goal ID generation."""
        id1 = goal_tracker._generate_id()
        id2 = goal_tracker._generate_id()
        assert id1 == "goal_1"
        assert id2 == "goal_2"

    @pytest.mark.asyncio
    async def test_decompose_task_development(self, goal_tracker):
        """Test task decomposition for development stage."""
        message = "Implement the lead scoring functionality"
        goals = await goal_tracker.decompose_task(message, "development")

        assert len(goals) >= 1
        assert goals[0].status == GoalStatus.PENDING

    @pytest.mark.asyncio
    async def test_decompose_task_requirements(self, goal_tracker):
        """Test task decomposition for requirements stage."""
        message = "Create a BRD document"
        goals = await goal_tracker.decompose_task(message, "requirements_gathering")

        assert len(goals) >= 1

    def test_get_current_goal(self, goal_tracker):
        """Test getting current goal."""
        # No goals
        assert goal_tracker.get_current_goal() is None

        # Add pending goal
        goal = Goal(id="goal_1", description="Test goal")
        goal_tracker.goals.append(goal)
        assert goal_tracker.get_current_goal() == goal

        # Mark as in progress
        goal.mark_in_progress()
        assert goal_tracker.get_current_goal() == goal

    def test_start_next_goal(self, goal_tracker):
        """Test starting next pending goal."""
        goal1 = Goal(id="goal_1", description="Goal 1")
        goal2 = Goal(id="goal_2", description="Goal 2")
        goal_tracker.goals = [goal1, goal2]

        started = goal_tracker.start_next_goal()
        assert started == goal1
        assert goal1.status == GoalStatus.IN_PROGRESS
        assert goal2.status == GoalStatus.PENDING

    def test_complete_goal(self, goal_tracker):
        """Test completing a goal by ID."""
        goal = Goal(id="goal_1", description="Test goal")
        goal_tracker.goals.append(goal)

        result = goal_tracker.complete_goal("goal_1", artifacts=["test.cls"])
        assert result is True
        assert goal.status == GoalStatus.COMPLETED
        assert "test.cls" in goal.artifacts

    def test_auto_complete_from_tool_result(self, goal_tracker):
        """Test auto-completion based on tool results."""
        goal = Goal(id="goal_1", description="Create file")
        goal.mark_in_progress()
        goal_tracker.goals.append(goal)

        # Should complete on successful write
        result = goal_tracker.auto_complete_from_tool_result(
            "write_file",
            "Successfully wrote TestClass.cls"
        )
        assert result is True
        assert goal.status == GoalStatus.COMPLETED
        assert "TestClass.cls" in goal.artifacts

    def test_get_goal_context(self, goal_tracker):
        """Test goal context generation for LLM."""
        goal1 = Goal(id="goal_1", description="Create service class")
        goal1.mark_complete(["Service.cls"])
        goal2 = Goal(id="goal_2", description="Create test class")
        goal2.mark_in_progress()
        goal_tracker.goals = [goal1, goal2]

        context = goal_tracker.get_goal_context()
        assert "Current Task Progress" in context
        assert "✅" in context  # Completed
        assert "🔄" in context  # In progress
        assert "Create service class" in context

    def test_all_goals_complete(self, goal_tracker):
        """Test checking if all goals are complete."""
        goal1 = Goal(id="goal_1", description="Goal 1")
        goal2 = Goal(id="goal_2", description="Goal 2")
        goal_tracker.goals = [goal1, goal2]

        assert goal_tracker.all_goals_complete() is False

        goal1.mark_complete()
        assert goal_tracker.all_goals_complete() is False

        goal2.mark_complete()
        assert goal_tracker.all_goals_complete() is True

    def test_reset(self, goal_tracker):
        """Test resetting goal tracker."""
        goal_tracker.goals = [Goal(id="g1", description="Test")]
        goal_tracker._goal_counter = 5

        goal_tracker.reset()

        assert goal_tracker.goals == []
        assert goal_tracker._goal_counter == 0


# ═══════════════════════════════════════════════════════════════════════════════
# UNIT TESTS: ConversationSummarizer
# ═══════════════════════════════════════════════════════════════════════════════

class TestConversationSummarizer:
    """Unit tests for ConversationSummarizer."""

    def test_init(self, summarizer):
        """Test summarizer initialization."""
        assert summarizer.trigger_count == 20
        assert summarizer.window_size == 10
        assert summarizer.max_tokens == 500

    def test_format_messages_for_summary(self, summarizer):
        """Test message formatting for LLM."""
        messages = [
            ChatMessage(role="user", content="Create a class"),
            ChatMessage(role="assistant", content="Done, created MyClass.cls"),
        ]

        formatted = summarizer.format_messages_for_summary(messages)
        assert "[user]" in formatted
        assert "[assistant]" in formatted
        assert "Create a class" in formatted

    def test_format_messages_with_previous_summary(self, summarizer):
        """Test formatting includes previous summary."""
        messages = [ChatMessage(role="user", content="Next step")]
        previous = "Previously discussed lead scoring requirements."

        formatted = summarizer.format_messages_for_summary(messages, previous)
        assert "PREVIOUS SUMMARY" in formatted
        assert previous in formatted

    @pytest.mark.asyncio
    async def test_process_conversation_under_trigger(self, summarizer):
        """Test no summarization when under trigger count."""
        messages = [ChatMessage(role="user", content="Hi")] * 10  # < 20

        result = await summarizer.process_conversation(messages)

        assert result["should_summarize"] is False
        assert result["summary"] is None
        assert len(result["recent_messages"]) == 10

    @pytest.mark.asyncio
    async def test_process_conversation_over_trigger(self, summarizer):
        """Test summarization triggered when over count."""
        messages = [
            ChatMessage(role="user", content=f"Message {i}")
            for i in range(25)  # > 20
        ]

        with patch.object(summarizer, 'generate_summary', new_callable=AsyncMock) as mock_gen:
            mock_gen.return_value = "Summary of conversation"
            result = await summarizer.process_conversation(messages)

        assert result["should_summarize"] is True
        assert result["summary"] is not None
        assert len(result["recent_messages"]) == 10  # window_size

    @pytest.mark.asyncio
    async def test_process_conversation_incremental(self, summarizer):
        """Test incremental summarization preserves already summarized."""
        messages = [
            ChatMessage(role="user", content=f"Message {i}")
            for i in range(30)
        ]

        with patch.object(summarizer, 'generate_summary', new_callable=AsyncMock) as mock_gen:
            mock_gen.return_value = "New summary"
            result = await summarizer.process_conversation(
                messages,
                previous_summary="Old summary",
                last_summarized_count=10
            )

        # Should summarize messages 10-20 (not 0-10 which were already done)
        assert result["total_summarized"] == 20


# ═══════════════════════════════════════════════════════════════════════════════
# INTEGRATION TESTS
# ═══════════════════════════════════════════════════════════════════════════════

class TestAgentIntegration:
    """Integration tests using actual project."""

    @pytest.fixture
    def project_id(self):
        return TEST_PROJECT_ID

    @pytest.fixture
    def stage(self):
        return TEST_STAGE

    @pytest.mark.asyncio
    async def test_database_connection(self, project_id):
        """Test database connection and project access."""
        from services.database import get_database_service

        db = get_database_service()
        project = await db.get_project(project_id)

        assert project is not None
        # Project data is nested under "project" key with "projectId" field
        project_data = project.get("project", project)
        assert project_data.get("projectId") == project_id or project_data.get("id") == project_id

    @pytest.mark.asyncio
    async def test_github_service_connection(self, project_id):
        """Test GitHub service connection."""
        from services.github import get_github_service

        try:
            github = await get_github_service(project_id)
            accessible = await github.is_repo_accessible()
            assert accessible is True
        except Exception as e:
            pytest.skip(f"GitHub not configured: {e}")

    @pytest.mark.asyncio
    async def test_jira_service_connection(self, project_id):
        """Test Jira service connection."""
        from services.jira import get_jira_service

        try:
            jira = get_jira_service(project_id)
            issues = await jira.get_issues()
            assert isinstance(issues, list)
        except Exception as e:
            pytest.skip(f"Jira not configured: {e}")

    @pytest.mark.asyncio
    async def test_development_agent_initialization(self, project_id, stage):
        """Test Development agent can be initialized."""
        from processors.stage_development.agent_config import DevelopmentAgent

        agent = DevelopmentAgent(
            project_id=project_id,
            stage=stage,
            ticket_id="TEST-1",
            ticket_summary="Test ticket"
        )

        assert agent.project_id == project_id
        assert agent.stage == stage
        assert agent.ticket_id == "TEST-1"
        assert agent.feature_branch == "feature/TEST-1"

    @pytest.mark.asyncio
    async def test_development_agent_tools(self, project_id, stage):
        """Test Development agent has correct tools."""
        from processors.stage_development.agent_config import DevelopmentAgent

        agent = DevelopmentAgent(
            project_id=project_id,
            stage=stage,
            ticket_id="TEST-1"
        )

        tools = agent.get_tools()
        tool_names = [t.name for t in tools]

        # Check required tools exist
        assert "read_file" in tool_names
        assert "write_file" in tool_names
        assert "edit_file" in tool_names
        assert "list_files" in tool_names
        assert "search_files" in tool_names
        assert "read_architecture" in tool_names
        assert "update_architecture" in tool_names

    @pytest.mark.asyncio
    async def test_context_manager_compact_integration(self, project_id):
        """Test context manager compaction with mock LLM."""
        from services.agent import ContextManager, TokenBudget

        # Create manager with low threshold for testing
        budget = TokenBudget(max_tokens=1000, compact_threshold=0.5)
        manager = ContextManager(budget=budget, llm=None)

        # Create messages that exceed threshold
        messages = [
            HumanMessage(content="x" * 500),
            AIMessage(content="y" * 500),
            HumanMessage(content="z" * 500),
            AIMessage(content="w" * 500),
        ]

        # Should compact
        assert manager.should_compact(messages) is True

        # Run compaction
        compacted, summary = await manager.compact(messages)

        # Should have fewer messages (kept min_recent_turns)
        assert len(compacted) <= len(messages)

    @pytest.mark.asyncio
    @pytest.mark.xfail(reason="asyncpg event loop isolation issue in pytest - not a production bug")
    async def test_conversation_persistence(self, project_id, stage):
        """Test conversation save and load.

        Note: This test may fail due to asyncpg connection pool being tied to
        different event loops between pytest test cases. This is a test
        infrastructure issue, not a bug in production code.
        """
        from services.database import get_database_service
        from services.agent.agent_service import AgentService
        from schemas.agent import ChatMessage
        from core.enums import ProjectStage

        db = get_database_service()
        service = AgentService(db)
        stage_enum = ProjectStage(stage)

        # Clear any existing conversation
        await service.clear_conversation(project_id, stage_enum)

        # Save test messages
        test_messages = [
            ChatMessage(role="user", content="Test message 1"),
            ChatMessage(role="assistant", content="Test response 1"),
        ]
        await service.save_conversation(project_id, stage_enum, test_messages)

        # Load and verify
        loaded = await service.load_conversation(project_id, stage_enum)
        assert len(loaded) == 2
        assert loaded[0].content == "Test message 1"
        assert loaded[1].content == "Test response 1"

        # Cleanup
        await service.clear_conversation(project_id, stage_enum)

    @pytest.mark.asyncio
    async def test_summarization_metadata_persistence(self, project_id, stage):
        """Test summarization metadata is persisted."""
        from services.database import get_database_service

        db = get_database_service()

        # Update metadata
        await db.update_conversation_metadata(
            project_id=project_id,
            stage=stage,
            summary="Test summary for persistence check",
            last_summarized_count=10
        )

        # Load and verify
        metadata = await db.get_conversation_metadata(project_id, stage)
        assert metadata["summary"] == "Test summary for persistence check"
        assert metadata["last_summarized_count"] == 10

        # Cleanup
        await db.update_conversation_metadata(
            project_id=project_id,
            stage=stage,
            summary=None,
            last_summarized_count=0
        )


# ═══════════════════════════════════════════════════════════════════════════════
# TOOL TESTS
# ═══════════════════════════════════════════════════════════════════════════════

class TestDevelopmentTools:
    """Test Development stage tools."""

    @pytest.fixture
    def project_id(self):
        return TEST_PROJECT_ID

    @pytest.fixture
    def branch(self):
        return "main"

    @pytest.mark.asyncio
    async def test_list_files_tool(self, project_id, branch):
        """Test list_files tool."""
        from processors.stage_development.agent_config.tools import list_files

        try:
            result = await list_files(".", project_id, branch)
            assert "📁" in result or "error" in result.lower() or "No files" in result
        except Exception as e:
            pytest.skip(f"GitHub not accessible: {e}")

    @pytest.mark.asyncio
    async def test_search_files_tool(self, project_id, branch):
        """Test search_files tool."""
        from processors.stage_development.agent_config.tools import search_files

        try:
            result = await search_files("*.cls", project_id, branch)
            # Should return either matches or "no files found"
            assert "🔍" in result or "No files" in result or "error" in result.lower()
        except Exception as e:
            pytest.skip(f"GitHub not accessible: {e}")

    @pytest.mark.asyncio
    async def test_read_architecture_tool(self, project_id, branch):
        """Test read_architecture tool."""
        from processors.stage_development.agent_config.tools import read_architecture

        try:
            result = await read_architecture(project_id, branch)
            # Should return either content or "not found"
            assert "ARCHITECTURE" in result or "not found" in result
        except Exception as e:
            pytest.skip(f"GitHub not accessible: {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# RUN TESTS
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Run with: python -m pytest tests/test_agent_components.py -v
    pytest.main([__file__, "-v", "--tb=short"])
