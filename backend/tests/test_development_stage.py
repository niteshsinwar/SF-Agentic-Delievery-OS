"""
Comprehensive Test Suite for Development Stage

Tests:
1. VMService - Workspace lifecycle management
2. DevelopmentStage - Processor methods
3. ClaudeCodeAgent - Agent operations
4. GitHub Integration - Branch/PR operations
5. Jira Integration - Ticket fetching
6. End-to-end flow simulation
"""

import os
import sys
import asyncio
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ══════════════════════════════════════════════════════════════════════════════
# TEST CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════

TEST_PROJECT_ID = "test-dev-project-001"
TEST_TICKET_ID = "SCRUM-99"


def print_test(name: str, passed: bool, details: str = ""):
    status = "✅ PASS" if passed else "❌ FAIL"
    print(f"  {status}: {name}")
    if details:
        print(f"         {details}")


def print_section(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 1: VMSERVICE TESTS
# ══════════════════════════════════════════════════════════════════════════════

async def test_vmservice_lifecycle():
    """Test VMService workspace lifecycle operations."""
    print_section("1. VMSERVICE WORKSPACE LIFECYCLE")

    from services.vm import VMService, WorkspaceStatus

    results = []

    # Create service with custom temp directory for isolation
    test_base = tempfile.mkdtemp(prefix="conveyor_test_")
    vm = VMService(base_dir=test_base)

    # Test 1: Create workspace (no repo clone)
    try:
        workspace = await vm.create_workspace(
            project_id=TEST_PROJECT_ID,
            ticket_id=TEST_TICKET_ID,
            branch="feature/test"
        )
        passed = workspace.status == WorkspaceStatus.READY
        print_test("Create workspace (no clone)", passed, f"Status: {workspace.status.value}")
        results.append(passed)
    except Exception as e:
        print_test("Create workspace (no clone)", False, str(e))
        results.append(False)

    # Test 2: Get workspace
    try:
        ws = vm.get_workspace(TEST_PROJECT_ID, TEST_TICKET_ID)
        passed = ws is not None and ws.path.exists()
        print_test("Get existing workspace", passed, f"Path exists: {ws.path.exists() if ws else 'N/A'}")
        results.append(passed)
    except Exception as e:
        print_test("Get existing workspace", False, str(e))
        results.append(False)

    # Test 3: Get workspace path
    try:
        path = vm.get_workspace_path(TEST_PROJECT_ID, TEST_TICKET_ID)
        passed = path is not None and path.exists()
        print_test("Get workspace path", passed, f"Path: {path}")
        results.append(passed)
    except Exception as e:
        print_test("Get workspace path", False, str(e))
        results.append(False)

    # Test 4: Set status
    try:
        vm.set_status(TEST_PROJECT_ID, TEST_TICKET_ID, WorkspaceStatus.ACTIVE)
        ws = vm.get_workspace(TEST_PROJECT_ID, TEST_TICKET_ID)
        passed = ws.status == WorkspaceStatus.ACTIVE
        print_test("Set workspace status", passed, f"Status: {ws.status.value}")
        results.append(passed)
    except Exception as e:
        print_test("Set workspace status", False, str(e))
        results.append(False)

    # Test 5: List workspaces
    try:
        workspaces = vm.list_workspaces(TEST_PROJECT_ID)
        passed = len(workspaces) >= 1
        print_test("List workspaces", passed, f"Found: {len(workspaces)} workspaces")
        results.append(passed)
    except Exception as e:
        print_test("List workspaces", False, str(e))
        results.append(False)

    # Test 6: Get stats
    try:
        stats = vm.get_stats()
        passed = "total_workspaces" in stats and stats["total_workspaces"] >= 1
        print_test("Get VM stats", passed, f"Total workspaces: {stats.get('total_workspaces', 0)}")
        results.append(passed)
    except Exception as e:
        print_test("Get VM stats", False, str(e))
        results.append(False)

    # Test 7: Remove workspace
    try:
        success = await vm.remove_workspace(TEST_PROJECT_ID, TEST_TICKET_ID)
        ws_after = vm.get_workspace(TEST_PROJECT_ID, TEST_TICKET_ID)
        passed = success and ws_after is None
        print_test("Remove workspace", passed, f"Removed: {success}, Verified gone: {ws_after is None}")
        results.append(passed)
    except Exception as e:
        print_test("Remove workspace", False, str(e))
        results.append(False)

    # Test 8: Create multiple and cleanup all
    try:
        await vm.create_workspace(TEST_PROJECT_ID, "SCRUM-100")
        await vm.create_workspace(TEST_PROJECT_ID, "SCRUM-101")
        count_before = len(vm.list_workspaces(TEST_PROJECT_ID))
        removed = await vm.cleanup_all(TEST_PROJECT_ID)
        count_after = len(vm.list_workspaces(TEST_PROJECT_ID))
        passed = removed >= 2 and count_after == 0
        print_test("Cleanup all workspaces", passed, f"Removed: {removed}, Remaining: {count_after}")
        results.append(passed)
    except Exception as e:
        print_test("Cleanup all workspaces", False, str(e))
        results.append(False)

    # Cleanup test directory
    shutil.rmtree(test_base, ignore_errors=True)

    return results


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 2: DEVELOPMENT STAGE PROCESSOR TESTS
# ══════════════════════════════════════════════════════════════════════════════

async def test_development_processor():
    """Test DevelopmentStage processor methods."""
    print_section("2. DEVELOPMENT STAGE PROCESSOR")

    from processors.stage_development.processor import DevelopmentStage

    results = []
    stage = DevelopmentStage()

    # Test 1: Get config
    try:
        config = stage.get_config()
        passed = (
            config.stage_id == "development" and
            config.has_chat is True and
            len(config.views) == 2
        )
        print_test("Get stage config", passed, f"Stage: {config.stage_id}, Views: {len(config.views)}")
        results.append(passed)
    except Exception as e:
        print_test("Get stage config", False, str(e))
        results.append(False)

    # Test 2: Get workspace status (no workspace)
    try:
        status = await stage.get_workspace_status(TEST_PROJECT_ID)
        passed = status.get("status") == "no_workspace"
        print_test("Get workspace status (empty)", passed, f"Status: {status.get('status')}")
        results.append(passed)
    except Exception as e:
        print_test("Get workspace status (empty)", False, str(e))
        results.append(False)

    # Test 3: List workspaces (empty)
    try:
        workspaces = stage.list_workspaces(TEST_PROJECT_ID)
        passed = isinstance(workspaces, list)
        print_test("List workspaces", passed, f"Count: {len(workspaces)}")
        results.append(passed)
    except Exception as e:
        print_test("List workspaces", False, str(e))
        results.append(False)

    # Test 4: Get VM stats
    try:
        stats = stage.get_vm_stats()
        passed = "total_workspaces" in stats and "base_dir" in stats
        print_test("Get VM stats", passed, f"Base dir: {stats.get('base_dir', 'N/A')[:30]}...")
        results.append(passed)
    except Exception as e:
        print_test("Get VM stats", False, str(e))
        results.append(False)

    # Test 5: Detect active ticket (from message)
    try:
        from processors.base import ProcessContext
        context = ProcessContext(
            project_id=TEST_PROJECT_ID,
            stage="development",
            user_message="I need help with SCRUM-42 ticket implementation",
            history=[],
            input_files=[],
            summary=None
        )
        detected = await stage._detect_active_ticket(context)
        passed = detected == "SCRUM-42"
        print_test("Detect ticket from message", passed, f"Detected: {detected}")
        results.append(passed)
    except Exception as e:
        print_test("Detect ticket from message", False, str(e))
        results.append(False)

    # Test 6: Get agent instance
    try:
        agent = stage._get_agent(TEST_PROJECT_ID, "SCRUM-50")
        passed = agent.project_id == TEST_PROJECT_ID and agent.ticket_id == "SCRUM-50"
        print_test("Get agent instance", passed, f"Project: {agent.project_id}, Ticket: {agent.ticket_id}")
        results.append(passed)
    except Exception as e:
        print_test("Get agent instance", False, str(e))
        results.append(False)

    return results


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 3: CLAUDE CODE AGENT TESTS
# ══════════════════════════════════════════════════════════════════════════════

async def test_claude_code_agent():
    """Test ClaudeCodeAgent operations."""
    print_section("3. CLAUDE CODE AGENT")

    from processors.stage_development.agent_config.agent import ClaudeCodeAgent
    from services.vm import VMService, WorkspaceStatus

    results = []

    # Create isolated VM service for testing
    test_base = tempfile.mkdtemp(prefix="conveyor_agent_test_")
    vm = VMService(base_dir=test_base)

    # Create a workspace first
    workspace = await vm.create_workspace(
        project_id=TEST_PROJECT_ID,
        ticket_id=TEST_TICKET_ID,
        branch="feature/test"
    )

    # Test 1: Agent instantiation
    try:
        agent = ClaudeCodeAgent(
            project_id=TEST_PROJECT_ID,
            stage="development",
            ticket_id=TEST_TICKET_ID,
            workspace_path=workspace.path
        )
        passed = agent.project_id == TEST_PROJECT_ID
        print_test("Agent instantiation", passed, f"Project: {agent.project_id}")
        results.append(passed)
    except Exception as e:
        print_test("Agent instantiation", False, str(e))
        results.append(False)

    # Test 2: Workspace path property
    try:
        agent = ClaudeCodeAgent(
            project_id=TEST_PROJECT_ID,
            stage="development",
            ticket_id=TEST_TICKET_ID,
            workspace_path=workspace.path
        )
        path = agent.workspace_path
        passed = path is not None and path == workspace.path
        print_test("Workspace path property", passed, f"Path: {path}")
        results.append(passed)
    except Exception as e:
        print_test("Workspace path property", False, str(e))
        results.append(False)

    # Test 3: Create sandbox wrappers
    try:
        agent = ClaudeCodeAgent(
            project_id=TEST_PROJECT_ID,
            stage="development",
            ticket_id=TEST_TICKET_ID,
            workspace_path=workspace.path
        )
        sandbox_path = workspace.path / ".conveyor_sandbox"
        await agent._create_sandbox_wrappers(str(sandbox_path))

        # Verify forbidden tools exist
        forbidden_tools = ["git", "sf", "sfdx", "gh", "jira"]
        all_exist = all((sandbox_path / tool).exists() for tool in forbidden_tools)
        passed = all_exist
        print_test("Create sandbox wrappers", passed, f"All forbidden tools blocked: {all_exist}")
        results.append(passed)
    except Exception as e:
        print_test("Create sandbox wrappers", False, str(e))
        results.append(False)

    # Test 4: Verify sandbox script content
    try:
        sandbox_path = workspace.path / ".conveyor_sandbox"
        git_wrapper = sandbox_path / "git"
        content = git_wrapper.read_text()
        passed = "[SECURITY CONTROLLER]" in content and "exit 1" in content
        print_test("Sandbox script content", passed, "Contains security message and exit 1")
        results.append(passed)
    except Exception as e:
        print_test("Sandbox script content", False, str(e))
        results.append(False)

    # Test 5: Set history (no-op for Claude Code)
    try:
        agent = ClaudeCodeAgent(
            project_id=TEST_PROJECT_ID,
            stage="development",
            ticket_id=TEST_TICKET_ID,
            workspace_path=workspace.path
        )
        agent.set_history([{"role": "user", "content": "test"}])
        passed = True  # Should not raise
        print_test("Set history (no-op)", passed, "Claude Code manages its own history")
        results.append(passed)
    except Exception as e:
        print_test("Set history (no-op)", False, str(e))
        results.append(False)

    # Test 6: Reset conversation (no-op)
    try:
        agent.reset_conversation()
        passed = True
        print_test("Reset conversation (no-op)", passed, "No-op completed")
        results.append(passed)
    except Exception as e:
        print_test("Reset conversation (no-op)", False, str(e))
        results.append(False)

    # Cleanup
    shutil.rmtree(test_base, ignore_errors=True)

    return results


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 4: GITHUB INTEGRATION TESTS
# ══════════════════════════════════════════════════════════════════════════════

async def test_github_integration():
    """Test GitHub integration for Development stage."""
    print_section("4. GITHUB INTEGRATION")

    results = []

    # Use the real test project from MEMORY.md
    real_project_id = "19fb9a1e-f91c-46e5-a2b7-8a1dbd87295c"  # From previous tests

    # Test 1: Get GitHub service
    try:
        from services.github import get_github_service
        github = await get_github_service(real_project_id)
        passed = github is not None and github.owner is not None
        print_test("Get GitHub service", passed, f"Owner: {github.owner}, Repo: {github.repo}")
        results.append(passed)
    except Exception as e:
        print_test("Get GitHub service", False, str(e))
        results.append(False)

    # Test 2: List branches
    try:
        from services.github import get_github_service
        github = await get_github_service(real_project_id)
        branches = await github.list_branches()
        passed = len(branches) > 0
        branch_names = [b.name for b in branches[:5]]
        print_test("List branches", passed, f"Found: {len(branches)}, Sample: {branch_names}")
        results.append(passed)
    except Exception as e:
        print_test("List branches", False, str(e))
        results.append(False)

    # Test 3: Check branch exists (main)
    try:
        from services.github import get_github_service
        github = await get_github_service(real_project_id)
        exists = await github.branch_exists("main")
        passed = exists is True
        print_test("Check branch exists (main)", passed, f"Exists: {exists}")
        results.append(passed)
    except Exception as e:
        print_test("Check branch exists (main)", False, str(e))
        results.append(False)

    # Test 4: Check branch exists (non-existent)
    try:
        from services.github import get_github_service
        github = await get_github_service(real_project_id)
        exists = await github.branch_exists("non-existent-branch-xyz-123")
        passed = exists is False
        print_test("Check branch exists (fake)", passed, f"Exists: {exists}")
        results.append(passed)
    except Exception as e:
        print_test("Check branch exists (fake)", False, str(e))
        results.append(False)

    # Test 5: Default branch property
    try:
        from services.github import get_github_service
        github = await get_github_service(real_project_id)
        passed = github.default_branch in ["main", "master"]
        print_test("Default branch property", passed, f"Default: {github.default_branch}")
        results.append(passed)
    except Exception as e:
        print_test("Default branch property", False, str(e))
        results.append(False)

    return results


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 5: JIRA INTEGRATION TESTS
# ══════════════════════════════════════════════════════════════════════════════

async def test_jira_integration():
    """Test Jira integration for Development stage."""
    print_section("5. JIRA INTEGRATION")

    results = []

    real_project_id = "19fb9a1e-f91c-46e5-a2b7-8a1dbd87295c"

    # Test 1: Get Jira service
    try:
        from services.jira import get_jira_service
        jira = get_jira_service(real_project_id)
        passed = jira is not None
        print_test("Get Jira service", passed, f"Service created: {jira is not None}")
        results.append(passed)
    except Exception as e:
        print_test("Get Jira service", False, str(e))
        results.append(False)

    # Test 2: Get issues
    try:
        from services.jira import get_jira_service
        jira = get_jira_service(real_project_id)
        issues = await jira.get_issues()
        passed = isinstance(issues, list)
        print_test("Get Jira issues", passed, f"Found: {len(issues)} issues")
        results.append(passed)
    except Exception as e:
        print_test("Get Jira issues", False, str(e))
        results.append(False)

    # Test 3: Get issue details
    try:
        from services.jira import get_jira_service
        jira = get_jira_service(real_project_id)
        issues = await jira.get_issues()
        if issues:
            first_key = issues[0].get("key")
            first_summary = issues[0].get("fields", {}).get("summary", "N/A")
            passed = first_key is not None
            print_test("Get issue details", passed, f"First: {first_key} - {first_summary[:30]}...")
        else:
            passed = True  # No issues is still valid
            print_test("Get issue details", passed, "No issues in project (valid state)")
        results.append(passed)
    except Exception as e:
        print_test("Get issue details", False, str(e))
        results.append(False)

    return results


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 6: KANBAN DATA TESTS
# ══════════════════════════════════════════════════════════════════════════════

async def test_kanban_data():
    """Test Kanban board data generation."""
    print_section("6. KANBAN BOARD DATA")

    results = []
    real_project_id = "19fb9a1e-f91c-46e5-a2b7-8a1dbd87295c"

    from processors.stage_development.processor import DevelopmentStage
    stage = DevelopmentStage()

    # Test 1: Get kanban data structure
    try:
        data = await stage.get_kanban_data(real_project_id)
        passed = "columns" in data and "totalTickets" in data
        print_test("Kanban data structure", passed, f"Has columns: {'columns' in data}, totalTickets: {data.get('totalTickets', 0)}")
        results.append(passed)
    except Exception as e:
        print_test("Kanban data structure", False, str(e))
        results.append(False)

    # Test 2: Kanban columns format
    try:
        data = await stage.get_kanban_data(real_project_id)
        columns = data.get("columns", [])
        expected_statuses = ["todo", "in_progress", "in_review", "done"]
        actual_statuses = [c.get("status") for c in columns]
        passed = all(s in actual_statuses for s in expected_statuses)
        print_test("Kanban columns format", passed, f"Statuses: {actual_statuses}")
        results.append(passed)
    except Exception as e:
        print_test("Kanban columns format", False, str(e))
        results.append(False)

    # Test 3: Ticket format in columns
    try:
        data = await stage.get_kanban_data(real_project_id)
        columns = data.get("columns", [])
        # Find a column with tickets
        sample_ticket = None
        for col in columns:
            if col.get("tickets"):
                sample_ticket = col["tickets"][0]
                break

        if sample_ticket:
            required_fields = ["ticketId", "title", "status", "priority"]
            passed = all(f in sample_ticket for f in required_fields)
            print_test("Ticket format", passed, f"Sample: {sample_ticket.get('ticketId')} - {sample_ticket.get('title', '')[:20]}...")
        else:
            passed = True  # No tickets is valid
            print_test("Ticket format", passed, "No tickets to validate (valid state)")
        results.append(passed)
    except Exception as e:
        print_test("Ticket format", False, str(e))
        results.append(False)

    return results


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 7: INTEGRATION TESTS (Mocked Claude Code)
# ══════════════════════════════════════════════════════════════════════════════

async def test_integration_flow():
    """Test integration flow with mocked Claude Code."""
    print_section("7. INTEGRATION FLOW (Mocked)")

    results = []

    # Test 1: Full process context creation
    try:
        from processors.base import ProcessContext
        context = ProcessContext(
            project_id=TEST_PROJECT_ID,
            stage="development",
            user_message="Create an Apex class for account management",
            history=[
                {"role": "user", "content": "Start development"},
                {"role": "assistant", "content": "Development environment ready"}
            ],
            input_files=["requirements.md", "design.md"],
            summary="Working on account management feature"
        )
        passed = context.project_id == TEST_PROJECT_ID and len(context.history) == 2
        print_test("Process context creation", passed, f"History: {len(context.history)}, Files: {len(context.input_files)}")
        results.append(passed)
    except Exception as e:
        print_test("Process context creation", False, str(e))
        results.append(False)

    # Test 2: Agent with mocked workspace
    try:
        from processors.stage_development.agent_config.agent import ClaudeCodeAgent
        test_base = tempfile.mkdtemp(prefix="conveyor_integration_")
        test_workspace = Path(test_base) / "test_workspace"
        test_workspace.mkdir(parents=True)

        agent = ClaudeCodeAgent(
            project_id=TEST_PROJECT_ID,
            stage="development",
            ticket_id="SCRUM-99",
            workspace_path=test_workspace
        )

        passed = agent.workspace_path == test_workspace
        print_test("Agent with injected workspace", passed, f"Path: {agent.workspace_path}")
        results.append(passed)

        shutil.rmtree(test_base, ignore_errors=True)
    except Exception as e:
        print_test("Agent with injected workspace", False, str(e))
        results.append(False)

    # Test 3: Validate approval (mocked)
    try:
        from processors.stage_development.processor import DevelopmentStage

        # Mock Jira to return all done tickets
        with patch('processors.stage_development.processor.get_jira_service') as mock_jira:
            mock_service = AsyncMock()
            mock_service.get_issues.return_value = [
                {"key": "SCRUM-1", "fields": {"status": {"name": "Done"}}},
                {"key": "SCRUM-2", "fields": {"status": {"name": "Closed"}}}
            ]
            mock_jira.return_value = mock_service

            stage = DevelopmentStage()
            valid, msg = await stage.validate_approval(TEST_PROJECT_ID)
            passed = valid is True and msg is None
            print_test("Validate approval (all done)", passed, f"Valid: {valid}, Message: {msg}")
            results.append(passed)
    except Exception as e:
        print_test("Validate approval (all done)", False, str(e))
        results.append(False)

    # Test 4: Validate approval with incomplete tickets
    try:
        from processors.stage_development.processor import DevelopmentStage

        with patch('processors.stage_development.processor.get_jira_service') as mock_jira:
            mock_service = AsyncMock()
            mock_service.get_issues.return_value = [
                {"key": "SCRUM-1", "fields": {"status": {"name": "Done"}}},
                {"key": "SCRUM-2", "fields": {"status": {"name": "In Progress"}}}
            ]
            mock_jira.return_value = mock_service

            stage = DevelopmentStage()
            valid, msg = await stage.validate_approval(TEST_PROJECT_ID)
            passed = valid is False and "SCRUM-2" in msg
            print_test("Validate approval (incomplete)", passed, f"Valid: {valid}, Incomplete: {msg}")
            results.append(passed)
    except Exception as e:
        print_test("Validate approval (incomplete)", False, str(e))
        results.append(False)

    return results


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 8: PROMPTS AND CLAUDE.MD TEMPLATE TESTS
# ══════════════════════════════════════════════════════════════════════════════

async def test_prompts_and_templates():
    """Test prompts and CLAUDE.md template."""
    print_section("8. PROMPTS AND TEMPLATES")

    results = []

    # Test 1: Import CLAUDE_MD_TEMPLATE
    try:
        from processors.stage_development.agent_config.prompts import CLAUDE_MD_TEMPLATE
        passed = "{project_id}" in CLAUDE_MD_TEMPLATE and "{tickets_context}" in CLAUDE_MD_TEMPLATE
        print_test("CLAUDE_MD_TEMPLATE import", passed, f"Has placeholders: project_id, tickets_context")
        results.append(passed)
    except Exception as e:
        print_test("CLAUDE_MD_TEMPLATE import", False, str(e))
        results.append(False)

    # Test 2: Template formatting
    try:
        from processors.stage_development.agent_config.prompts import CLAUDE_MD_TEMPLATE
        formatted = CLAUDE_MD_TEMPLATE.format(
            project_id="test-project",
            project_name="Test Project",
            project_description="Test description",
            tickets_context="- SCRUM-1: Test ticket",
            requirements_summary="Requirements exist",
            design_summary="Design exists"
        )
        passed = "test-project" in formatted and "SCRUM-1" in formatted
        print_test("Template formatting", passed, f"Length: {len(formatted)} chars")
        results.append(passed)
    except Exception as e:
        print_test("Template formatting", False, str(e))
        results.append(False)

    return results


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 9: SFDX SERVICE TESTS (Unit level)
# ══════════════════════════════════════════════════════════════════════════════

async def test_sfdx_service():
    """Test SFDX service unit-level operations."""
    print_section("9. SFDX SERVICE (Unit Level)")

    results = []

    # Test 1: Import SFDX service
    try:
        from services.salesforce.sfdx_service import SFDXService, DeployStatus, MetadataComponent
        passed = True
        print_test("SFDX service import", passed, "All classes imported")
        results.append(passed)
    except Exception as e:
        print_test("SFDX service import", False, str(e))
        results.append(False)

    # Test 2: DeployStatus enum
    try:
        from services.salesforce.sfdx_service import DeployStatus
        statuses = [DeployStatus.PENDING, DeployStatus.IN_PROGRESS, DeployStatus.SUCCESS, DeployStatus.FAILED]
        passed = len(statuses) == 4
        print_test("DeployStatus enum", passed, f"Statuses: {[s.value for s in statuses]}")
        results.append(passed)
    except Exception as e:
        print_test("DeployStatus enum", False, str(e))
        results.append(False)

    # Test 3: MetadataComponent dataclass
    try:
        from services.salesforce.sfdx_service import MetadataComponent
        comp = MetadataComponent(
            type="ApexClass",
            name="AccountHandler",
            file_path="force-app/main/default/classes/AccountHandler.cls"
        )
        passed = comp.type == "ApexClass" and comp.name == "AccountHandler"
        print_test("MetadataComponent dataclass", passed, f"Type: {comp.type}, Name: {comp.name}")
        results.append(passed)
    except Exception as e:
        print_test("MetadataComponent dataclass", False, str(e))
        results.append(False)

    # Test 4: SFDXService instantiation (with temp workspace)
    try:
        from services.salesforce.sfdx_service import SFDXService
        test_workspace = tempfile.mkdtemp(prefix="sfdx_test_")
        sfdx = SFDXService(workspace_path=test_workspace)
        passed = sfdx.workspace_path == Path(test_workspace)
        print_test("SFDXService instantiation", passed, f"Workspace: {sfdx.workspace_path}")
        results.append(passed)
        shutil.rmtree(test_workspace, ignore_errors=True)
    except Exception as e:
        print_test("SFDXService instantiation", False, str(e))
        results.append(False)

    return results


# ══════════════════════════════════════════════════════════════════════════════
# MAIN TEST RUNNER
# ══════════════════════════════════════════════════════════════════════════════

async def run_all_tests():
    """Run all Development stage tests."""
    print("\n" + "="*60)
    print("  CONVEYOR OS - DEVELOPMENT STAGE TEST SUITE")
    print("="*60)
    print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    all_results = []
    section_results = []

    # Run all test sections
    test_functions = [
        ("VMService", test_vmservice_lifecycle),
        ("DevelopmentStage Processor", test_development_processor),
        ("ClaudeCodeAgent", test_claude_code_agent),
        ("GitHub Integration", test_github_integration),
        ("Jira Integration", test_jira_integration),
        ("Kanban Data", test_kanban_data),
        ("Integration Flow", test_integration_flow),
        ("Prompts/Templates", test_prompts_and_templates),
        ("SFDX Service", test_sfdx_service),
    ]

    for section_name, test_func in test_functions:
        try:
            results = await test_func()
            all_results.extend(results)
            section_results.append((section_name, results))
        except Exception as e:
            print(f"\n❌ SECTION FAILED: {section_name}")
            print(f"   Error: {str(e)}")
            all_results.append(False)
            section_results.append((section_name, [False]))

    # Print summary
    print("\n" + "="*60)
    print("  TEST SUMMARY")
    print("="*60)

    total_passed = sum(all_results)
    total_tests = len(all_results)

    for section_name, results in section_results:
        passed = sum(results)
        total = len(results)
        status = "✅" if passed == total else "⚠️"
        print(f"  {status} {section_name}: {passed}/{total}")

    print("-"*60)
    print(f"  TOTAL: {total_passed}/{total_tests} tests passed")
    print(f"  SUCCESS RATE: {(total_passed/total_tests)*100:.1f}%")
    print("="*60)

    return total_passed == total_tests


if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    sys.exit(0 if success else 1)
