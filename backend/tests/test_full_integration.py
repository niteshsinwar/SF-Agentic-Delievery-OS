"""
Full Integration Tests for Agent Components

Tests with REAL integrations:
- GitHub API (actual repository operations)
- Jira API (actual ticket operations)
- Anthropic API (actual LLM calls)
- PostgreSQL (actual database operations)

Project: e18b0108-b0f0-4160-93de-c95670dd8a1d
Stage: development
"""

import pytest
import asyncio
import os
import sys

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Test configuration
TEST_PROJECT_ID = "e18b0108-b0f0-4160-93de-c95670dd8a1d"
TEST_STAGE = "development"


# ═══════════════════════════════════════════════════════════════════════════════
# GITHUB INTEGRATION TESTS
# ═══════════════════════════════════════════════════════════════════════════════

class TestGitHubIntegration:
    """Test GitHub service with real API calls."""

    @pytest.fixture
    def project_id(self):
        return TEST_PROJECT_ID

    @pytest.mark.asyncio
    async def test_github_service_initialization(self, project_id):
        """Test GitHub service can be initialized with project credentials."""
        from services.github import get_github_service

        github = await get_github_service(project_id)
        assert github is not None
        print(f"✅ GitHub service initialized for project {project_id}")

    @pytest.mark.asyncio
    async def test_list_repository_files(self, project_id):
        """Test listing files from the repository."""
        from services.github import get_github_service

        github = await get_github_service(project_id)

        # List root directory
        files = await github.list_files("")
        assert files is not None
        assert len(files) > 0
        print(f"✅ Listed {len(files)} files/folders in repository root")

        # Print first few files
        for f in files[:5]:
            print(f"   - {f.get('name', f.get('path', str(f)))}")

    @pytest.mark.asyncio
    async def test_list_conveyor_folder(self, project_id):
        """Test listing .conveyor folder (stage artifacts)."""
        from services.github import get_github_service

        github = await get_github_service(project_id)

        try:
            files = await github.list_files(".conveyor")
            print(f"✅ .conveyor folder has {len(files)} items")
            for f in files[:10]:
                print(f"   - {f.get('name', f.get('path', str(f)))}")
        except Exception as e:
            if "404" in str(e) or "not found" in str(e).lower():
                print("⚠️ .conveyor folder doesn't exist yet (expected for new projects)")
            else:
                raise

    @pytest.mark.asyncio
    async def test_read_file_content(self, project_id):
        """Test reading a file from the repository."""
        from services.github import get_github_service

        github = await get_github_service(project_id)

        # Try to read common files
        test_files = ["README.md", "sfdx-project.json", "package.xml"]

        for filename in test_files:
            try:
                content = await github.get_file_content(filename)
                if content:
                    print(f"✅ Read {filename}: {len(content)} characters")
                    print(f"   Preview: {content[:100]}...")
                    break
            except Exception as e:
                print(f"⚠️ Could not read {filename}: {e}")
                continue

    @pytest.mark.asyncio
    async def test_search_repository(self, project_id):
        """Test searching within repository."""
        from services.github import get_github_service

        github = await get_github_service(project_id)

        # Search for Apex classes
        try:
            # Try listing force-app folder
            files = await github.list_files("force-app/main/default/classes")
            if files:
                print(f"✅ Found {len(files)} Apex classes")
                for f in files[:5]:
                    print(f"   - {f.get('name', f.get('path', str(f)))}")
        except Exception as e:
            print(f"⚠️ No Apex classes found or folder doesn't exist: {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# JIRA INTEGRATION TESTS
# ═══════════════════════════════════════════════════════════════════════════════

class TestJiraIntegration:
    """Test Jira service with real API calls."""

    @pytest.fixture
    def project_id(self):
        return TEST_PROJECT_ID

    @pytest.mark.asyncio
    async def test_jira_service_initialization(self, project_id):
        """Test Jira service can be initialized with project credentials."""
        from services.jira import get_jira_service

        jira = await get_jira_service(project_id)
        assert jira is not None
        print(f"✅ Jira service initialized for project {project_id}")

    @pytest.mark.asyncio
    async def test_list_project_tickets(self, project_id):
        """Test listing tickets from Jira project."""
        from services.jira import get_jira_service

        jira = await get_jira_service(project_id)

        tickets = await jira.list_tickets()
        print(f"✅ Found {len(tickets)} tickets in Jira project")

        # Print first few tickets
        for ticket in tickets[:5]:
            key = ticket.get('key', 'N/A')
            summary = ticket.get('fields', {}).get('summary', ticket.get('summary', 'N/A'))
            status = ticket.get('fields', {}).get('status', {}).get('name', 'N/A')
            print(f"   - {key}: {summary[:50]}... [{status}]")

    @pytest.mark.asyncio
    async def test_get_ticket_stats(self, project_id):
        """Test getting ticket statistics."""
        from services.jira import get_jira_service

        jira = await get_jira_service(project_id)

        try:
            stats = await jira.get_ticket_stats()
            print(f"✅ Ticket statistics:")
            print(f"   - Total: {stats.get('total', 0)}")
            print(f"   - By Status: {stats.get('by_status', {})}")
            print(f"   - By Type: {stats.get('by_type', {})}")
        except AttributeError:
            # Fallback: count tickets manually
            tickets = await jira.list_tickets()
            print(f"✅ Total tickets: {len(tickets)}")


# ═══════════════════════════════════════════════════════════════════════════════
# AGENT STREAMING TESTS
# ═══════════════════════════════════════════════════════════════════════════════

class TestAgentStreaming:
    """Test agent streaming with real Anthropic API."""

    @pytest.fixture
    def project_id(self):
        return TEST_PROJECT_ID

    @pytest.fixture
    def stage(self):
        return TEST_STAGE

    @pytest.mark.asyncio
    async def test_development_agent_simple_query(self, project_id, stage):
        """Test Development agent with a simple query."""
        from processors.stage_development.agent_config.agent import DevelopmentAgent

        agent = DevelopmentAgent(project_id=project_id, stage=stage)

        # Simple query that doesn't require tool use
        test_message = "What tools do you have available? List them briefly."

        print(f"\n🤖 Testing Development Agent with: '{test_message}'")
        print("-" * 60)

        response_chunks = []
        async for chunk in agent.stream_response(test_message):
            response_chunks.append(chunk)
            # Print first 500 chars of response as it streams
            if len("".join(response_chunks)) < 500:
                print(chunk, end="", flush=True)

        full_response = "".join(response_chunks)
        print(f"\n\n✅ Received response: {len(full_response)} characters")

        # Verify response mentions tools
        assert len(full_response) > 50
        assert any(word in full_response.lower() for word in ["tool", "file", "read", "write", "list"])

    @pytest.mark.asyncio
    async def test_development_agent_with_tool_use(self, project_id, stage):
        """Test Development agent using tools."""
        from processors.stage_development.agent_config.agent import DevelopmentAgent

        agent = DevelopmentAgent(project_id=project_id, stage=stage)

        # Query that should trigger tool use
        test_message = "List the files in the root of the repository."

        print(f"\n🤖 Testing tool use with: '{test_message}'")
        print("-" * 60)

        response_chunks = []
        tool_used = False

        async for chunk in agent.stream_response(test_message):
            response_chunks.append(chunk)
            if "**Tool" in chunk or "list_files" in chunk.lower():
                tool_used = True
            # Print as it streams
            if len("".join(response_chunks)) < 1000:
                print(chunk, end="", flush=True)

        full_response = "".join(response_chunks)
        print(f"\n\n✅ Response: {len(full_response)} chars, Tool used: {tool_used}")

    @pytest.mark.asyncio
    async def test_requirements_agent_initialization(self, project_id):
        """Test Requirements Gathering agent initialization."""
        from processors.stage_requirements_gathering.agent_config.agent import RequirementsGatheringAgent

        agent = RequirementsGatheringAgent(project_id=project_id, stage="requirements_gathering")

        assert agent is not None
        assert agent.project_id == project_id
        print(f"✅ Requirements agent initialized with {len(agent.get_tools())} tools")

    @pytest.mark.asyncio
    async def test_solution_design_agent_initialization(self, project_id):
        """Test Solution Design agent initialization."""
        from processors.stage_solution_design.agent_config.agent import SolutionDesignAgent

        agent = SolutionDesignAgent(project_id=project_id, stage="solution_design")

        assert agent is not None
        assert agent.project_id == project_id
        print(f"✅ Solution Design agent initialized with {len(agent.get_tools())} tools")

    @pytest.mark.asyncio
    async def test_sprint_planning_agent_initialization(self, project_id):
        """Test Sprint Planning agent initialization."""
        from processors.stage_sprint_planning.agent_config.agent import SprintPlanningAgent

        agent = SprintPlanningAgent(project_id=project_id, stage="sprint_planning")

        assert agent is not None
        assert agent.project_id == project_id
        print(f"✅ Sprint Planning agent initialized with {len(agent.get_tools())} tools")


# ═══════════════════════════════════════════════════════════════════════════════
# CONTEXT MANAGEMENT INTEGRATION TESTS
# ═══════════════════════════════════════════════════════════════════════════════

class TestContextManagementIntegration:
    """Test context management in realistic scenarios."""

    @pytest.fixture
    def project_id(self):
        return TEST_PROJECT_ID

    @pytest.fixture
    def stage(self):
        return TEST_STAGE

    @pytest.mark.asyncio
    async def test_multi_turn_conversation(self, project_id, stage):
        """Test multi-turn conversation with context tracking."""
        from processors.stage_development.agent_config.agent import DevelopmentAgent

        agent = DevelopmentAgent(project_id=project_id, stage=stage)

        # Simulate multi-turn conversation
        messages = [
            "Hi, I'm working on a Salesforce project.",
            "What stage artifacts are available?",
            "Can you summarize what we've discussed?",
        ]

        print("\n🔄 Testing multi-turn conversation")
        print("=" * 60)

        for i, msg in enumerate(messages):
            print(f"\n[Turn {i+1}] User: {msg}")
            print("-" * 40)

            response_chunks = []
            async for chunk in agent.stream_response(msg):
                response_chunks.append(chunk)
                if len("".join(response_chunks)) < 300:
                    print(chunk, end="", flush=True)

            print(f"\n...({len(''.join(response_chunks))} chars total)")

            # Check context stats
            stats = agent.context_manager.get_stats()
            print(f"[Context] Messages: {stats.message_count}, Tokens: ~{stats.total_tokens}")

        print("\n✅ Multi-turn conversation completed")

    @pytest.mark.asyncio
    async def test_goal_tracking_integration(self, project_id, stage):
        """Test goal tracking during agent execution."""
        from processors.stage_development.agent_config.agent import DevelopmentAgent

        agent = DevelopmentAgent(project_id=project_id, stage=stage)

        # Task that should decompose into goals
        task = "Review the project structure and identify key components."

        print(f"\n🎯 Testing goal tracking with: '{task}'")

        response_chunks = []
        async for chunk in agent.stream_response(task):
            response_chunks.append(chunk)

        # Check if goals were tracked
        current_goal = agent.goal_tracker.get_current_goal()
        all_complete = agent.goal_tracker.all_goals_complete()

        print(f"\n✅ Goal tracking status:")
        print(f"   - Current goal: {current_goal}")
        print(f"   - All complete: {all_complete}")
        print(f"   - Total goals: {len(agent.goal_tracker.goals)}")


# ═══════════════════════════════════════════════════════════════════════════════
# DATABASE INTEGRATION TESTS
# ═══════════════════════════════════════════════════════════════════════════════

class TestDatabaseIntegration:
    """Test database operations for conversations and metadata."""

    @pytest.fixture
    def project_id(self):
        return TEST_PROJECT_ID

    @pytest.fixture
    def stage(self):
        return TEST_STAGE

    @pytest.mark.asyncio
    async def test_conversation_crud(self, project_id, stage):
        """Test conversation CRUD operations."""
        from services.database import get_database_service
        from schemas.agent import ChatMessage

        db = get_database_service()

        # Create test messages
        test_messages = [
            ChatMessage(role="user", content="Integration test message"),
            ChatMessage(role="assistant", content="Integration test response"),
        ]

        # Save
        await db.save_conversation(project_id, stage, test_messages)
        print("✅ Saved test conversation")

        # Load
        loaded = await db.load_conversation(project_id, stage)
        assert len(loaded) >= 2
        print(f"✅ Loaded conversation with {len(loaded)} messages")

        # Update metadata
        await db.update_conversation_metadata(
            project_id=project_id,
            stage=stage,
            summary="Integration test summary",
            last_summarized_count=2
        )
        print("✅ Updated conversation metadata")

        # Verify metadata
        metadata = await db.get_conversation_metadata(project_id, stage)
        assert metadata.get("summary") == "Integration test summary"
        print(f"✅ Verified metadata: {metadata}")

    @pytest.mark.asyncio
    async def test_project_integrations_retrieval(self, project_id):
        """Test retrieving project integrations."""
        from services.database import get_database_service

        db = get_database_service()

        # Get project with integrations
        project = await db.get_project(project_id)
        assert project is not None

        project_data = project.get("project", project)
        integrations = project_data.get("integrations", [])

        print(f"✅ Project has {len(integrations)} integrations:")
        for integration in integrations:
            int_type = integration.get("type", "unknown")
            print(f"   - {int_type}")


# ═══════════════════════════════════════════════════════════════════════════════
# TOOL EXECUTION TESTS
# ═══════════════════════════════════════════════════════════════════════════════

class TestToolExecution:
    """Test actual tool execution with real services."""

    @pytest.fixture
    def project_id(self):
        return TEST_PROJECT_ID

    @pytest.fixture
    def stage(self):
        return TEST_STAGE

    @pytest.mark.asyncio
    async def test_list_files_tool_execution(self, project_id, stage):
        """Test list_files tool with real GitHub."""
        from processors.stage_development.agent_config.tools import DevelopmentToolsFactory

        factory = DevelopmentToolsFactory(project_id=project_id, stage=stage)
        tools = factory.get_tools()

        # Find list_files tool
        list_files_tool = None
        for tool in tools:
            if tool.name == "list_files":
                list_files_tool = tool
                break

        assert list_files_tool is not None
        print(f"✅ Found list_files tool")

        # Execute tool
        result = await list_files_tool.ainvoke({"path": "", "stage": "current"})
        print(f"✅ list_files result: {result[:500] if len(result) > 500 else result}")

    @pytest.mark.asyncio
    async def test_read_file_tool_execution(self, project_id, stage):
        """Test read_file tool with real GitHub."""
        from processors.stage_development.agent_config.tools import DevelopmentToolsFactory

        factory = DevelopmentToolsFactory(project_id=project_id, stage=stage)
        tools = factory.get_tools()

        # Find read_file tool
        read_file_tool = None
        for tool in tools:
            if tool.name == "read_file":
                read_file_tool = tool
                break

        assert read_file_tool is not None

        # Try to read a file
        try:
            result = await read_file_tool.ainvoke({"path": "sfdx-project.json"})
            print(f"✅ read_file result: {result[:300]}...")
        except Exception as e:
            print(f"⚠️ read_file error (expected if file doesn't exist): {e}")

    @pytest.mark.asyncio
    async def test_search_files_tool_execution(self, project_id, stage):
        """Test search_files tool with real GitHub."""
        from processors.stage_development.agent_config.tools import DevelopmentToolsFactory

        factory = DevelopmentToolsFactory(project_id=project_id, stage=stage)
        tools = factory.get_tools()

        # Find search_files tool
        search_tool = None
        for tool in tools:
            if tool.name == "search_files":
                search_tool = tool
                break

        assert search_tool is not None

        # Execute search
        result = await search_tool.ainvoke({"query": "class", "file_pattern": "*.cls"})
        print(f"✅ search_files result: {result[:500] if len(result) > 500 else result}")


# ═══════════════════════════════════════════════════════════════════════════════
# RUN ALL TESTS
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Run with verbose output
    pytest.main([
        __file__,
        "-v",
        "-s",  # Show print statements
        "--tb=short",
        "-x",  # Stop on first failure
    ])
