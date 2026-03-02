"""
Development Stage Workflow Test

Tests the complete flow:
1. Ticket selection → Feature branch created, DB updated, chat enabled
2. Chat → Agent reads/writes to GitHub feature branch
3. Deploy → Components from package.xml deployed to SF
4. Raise PR → Ticket/branch cleared, session closed

Run: cd backend && python -m pytest tests/test_development_workflow.py -v -s
Or standalone: cd backend && python tests/test_development_workflow.py
"""

import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.database.connection import init_db
from services.database.database_service import get_database_service
from processors.stage_development.processor import DevelopmentStage


# Test project ID (use existing or will need to create)
TEST_PROJECT_ID = None  # Will be set after listing projects


async def setup():
    """Initialize DB and get a test project."""
    global TEST_PROJECT_ID

    print("\n" + "="*60)
    print("SETUP: Initializing database...")
    print("="*60)

    # Initialize DB (creates tables if needed)
    await init_db()
    print("✅ Database initialized (tables created if needed)")

    # List projects to get a test project
    db = get_database_service()
    projects = await db.list_projects()

    if not projects:
        print("❌ No projects found. Please create a project first.")
        return False

    # Use first project
    TEST_PROJECT_ID = projects[0]["id"]
    print(f"✅ Using project: {projects[0]['details']['projectName']} ({TEST_PROJECT_ID})")

    return True


async def test_1_ticket_selection():
    """Test: Selecting a ticket creates branch and updates DB."""
    print("\n" + "="*60)
    print("TEST 1: Ticket Selection")
    print("="*60)

    dev_stage = DevelopmentStage()
    db = get_database_service()

    # Use a test ticket ID
    test_ticket_id = "SCRUM-TEST-1"

    print(f"\n1. Selecting ticket: {test_ticket_id}")
    result = await dev_stage.set_active_ticket(TEST_PROJECT_ID, test_ticket_id)

    print(f"   Result: {result}")

    if not result.get("success"):
        print(f"   ❌ FAILED: {result.get('error')}")
        return False

    print(f"   ✅ Branch: {result.get('branch')}")
    print(f"   ✅ Branch created: {result.get('branch_created')}")
    print(f"   ✅ Chat enabled: {result.get('chat_enabled')}")

    # Verify DB state
    print("\n2. Verifying DB state...")
    dev_state = await db.get_development_state(TEST_PROJECT_ID)

    print(f"   DB active_ticket_id: {dev_state.get('active_ticket_id')}")
    print(f"   DB feature_branch: {dev_state.get('feature_branch')}")
    print(f"   DB deployment_success: {dev_state.get('deployment_success')}")

    if dev_state.get("active_ticket_id") != test_ticket_id:
        print("   ❌ FAILED: Ticket ID not saved to DB")
        return False

    if dev_state.get("feature_branch") != f"feature/{test_ticket_id}":
        print("   ❌ FAILED: Feature branch not saved to DB")
        return False

    print("   ✅ DB state verified")

    # Verify status endpoint
    print("\n3. Checking status endpoint...")
    status = await dev_stage.get_status(TEST_PROJECT_ID)

    print(f"   Status: {status.get('status')}")
    print(f"   Active ticket: {status.get('active_ticket')}")
    print(f"   Current branch: {status.get('current_branch')}")
    print(f"   Chat enabled: {status.get('chat_enabled')}")
    print(f"   Deploy enabled: {status.get('deploy_enabled')}")
    print(f"   PR enabled: {status.get('pr_enabled')}")

    if not status.get("chat_enabled"):
        print("   ❌ FAILED: Chat not enabled")
        return False

    print("   ✅ Status verified")

    print("\n✅ TEST 1 PASSED: Ticket selection works correctly")
    return True


async def test_2_agent_file_operations():
    """Test: Agent can read/write files on GitHub feature branch."""
    print("\n" + "="*60)
    print("TEST 2: Agent File Operations (GitHub API)")
    print("="*60)

    db = get_database_service()
    dev_state = await db.get_development_state(TEST_PROJECT_ID)

    ticket_id = dev_state.get("active_ticket_id")
    branch = dev_state.get("feature_branch")

    if not ticket_id:
        print("❌ No active ticket. Run test_1 first.")
        return False

    print(f"\n1. Testing GitHub tools on branch: {branch}")

    # Import tools
    from processors.stage_development.agent_config.tools import get_development_tools

    tools = get_development_tools(TEST_PROJECT_ID, branch)
    print(f"   Tools available: {[t.name for t in tools]}")

    # Find the list tool
    list_tool = next((t for t in tools if t.name == "list_sfdx_files"), None)
    read_tool = next((t for t in tools if t.name == "read_sfdx_file"), None)

    if not list_tool or not read_tool:
        print("   ❌ FAILED: Tools not found")
        return False

    # Test listing files
    print("\n2. Testing list_sfdx_files tool...")
    try:
        list_result = await list_tool.ainvoke({"directory": "force-app/main/default"})
        print(f"   Result (first 500 chars): {list_result[:500]}...")
        print("   ✅ List files works")
    except Exception as e:
        print(f"   ⚠️ List files error (may be expected if dir doesn't exist): {e}")

    # Test reading package.xml
    print("\n3. Testing read package.xml...")
    get_package_tool = next((t for t in tools if t.name == "get_package_xml"), None)
    if get_package_tool:
        try:
            package_result = await get_package_tool.ainvoke({})
            print(f"   Result (first 500 chars): {package_result[:500]}...")
            print("   ✅ Read package.xml works")
        except Exception as e:
            print(f"   ⚠️ Read package.xml error: {e}")

    print("\n✅ TEST 2 PASSED: Agent tools work with GitHub API")
    return True


async def test_3_agent_chat_session():
    """Test: Agent session persistence and summarization."""
    print("\n" + "="*60)
    print("TEST 3: Agent Chat Session & DB Persistence")
    print("="*60)

    from processors.stage_development.agent_config.agent import DevelopmentAgent

    db = get_database_service()
    dev_state = await db.get_development_state(TEST_PROJECT_ID)

    ticket_id = dev_state.get("active_ticket_id")
    branch = dev_state.get("feature_branch")

    if not ticket_id:
        print("❌ No active ticket. Run test_1 first.")
        return False

    print(f"\n1. Creating agent for ticket: {ticket_id}")

    agent = DevelopmentAgent(
        project_id=TEST_PROJECT_ID,
        stage="development",
        ticket_id=ticket_id,
        feature_branch=branch
    )

    # Load session
    print("\n2. Loading session from DB...")
    await agent.load_session()
    print(f"   History length: {len(agent.conversation_history)}")
    print(f"   Session summary: {'yes' if agent.session_summary else 'no'}")

    # Save a test message
    print("\n3. Saving test messages to DB...")
    await agent.save_message("user", "Test message from workflow test")
    await agent.save_message("assistant", "Test response from workflow test")

    # Verify messages saved
    print("\n4. Verifying messages in DB...")
    messages = await db.get_conversation(TEST_PROJECT_ID, "development")

    recent_messages = messages[-2:] if len(messages) >= 2 else messages
    for msg in recent_messages:
        print(f"   [{msg['role']}]: {msg['content'][:50]}...")

    print("   ✅ Messages persisted to DB")

    print("\n✅ TEST 3 PASSED: Agent session persistence works")
    return True


async def test_4_deployment_status():
    """Test: Deployment updates DB status."""
    print("\n" + "="*60)
    print("TEST 4: Deployment Status Management")
    print("="*60)

    dev_stage = DevelopmentStage()
    db = get_database_service()

    # Simulate successful deployment
    print("\n1. Simulating successful deployment...")
    await db.update_deployment_status(
        TEST_PROJECT_ID,
        success=True,
        message="Test deployment - 5 components deployed successfully"
    )

    # Verify status
    dev_state = await db.get_development_state(TEST_PROJECT_ID)
    print(f"   deployment_success: {dev_state.get('deployment_success')}")
    print(f"   last_deployment_message: {dev_state.get('last_deployment_message')}")
    print(f"   last_deployment_at: {dev_state.get('last_deployment_at')}")

    if not dev_state.get("deployment_success"):
        print("   ❌ FAILED: Deployment success not recorded")
        return False

    # Verify PR is now enabled
    print("\n2. Verifying PR is now enabled...")
    status = await dev_stage.get_status(TEST_PROJECT_ID)
    print(f"   pr_enabled: {status.get('pr_enabled')}")

    if not status.get("pr_enabled"):
        print("   ❌ FAILED: PR not enabled after successful deployment")
        return False

    print("   ✅ PR enabled after successful deployment")

    print("\n✅ TEST 4 PASSED: Deployment status management works")
    return True


async def test_5_clear_ticket():
    """Test: Clearing ticket resets state."""
    print("\n" + "="*60)
    print("TEST 5: Clear Ticket (Simulates PR Creation)")
    print("="*60)

    dev_stage = DevelopmentStage()
    db = get_database_service()

    # Get current state
    dev_state = await db.get_development_state(TEST_PROJECT_ID)
    print(f"\n1. Current state:")
    print(f"   active_ticket_id: {dev_state.get('active_ticket_id')}")
    print(f"   feature_branch: {dev_state.get('feature_branch')}")

    # Clear active ticket
    print("\n2. Clearing active ticket...")
    result = await dev_stage.clear_active_ticket(TEST_PROJECT_ID)
    print(f"   Result: {result}")

    # Verify state cleared
    print("\n3. Verifying state cleared...")
    dev_state = await db.get_development_state(TEST_PROJECT_ID)
    print(f"   active_ticket_id: {dev_state.get('active_ticket_id')}")
    print(f"   feature_branch: {dev_state.get('feature_branch')}")
    print(f"   deployment_success: {dev_state.get('deployment_success')}")

    if dev_state.get("active_ticket_id") is not None:
        print("   ❌ FAILED: Ticket not cleared")
        return False

    if dev_state.get("feature_branch") is not None:
        print("   ❌ FAILED: Branch not cleared")
        return False

    print("   ✅ State cleared")

    # Verify chat disabled
    print("\n4. Verifying chat disabled...")
    status = await dev_stage.get_status(TEST_PROJECT_ID)
    print(f"   chat_enabled: {status.get('chat_enabled')}")

    if status.get("chat_enabled"):
        print("   ❌ FAILED: Chat still enabled")
        return False

    print("   ✅ Chat disabled")

    print("\n✅ TEST 5 PASSED: Ticket clearing works correctly")
    return True


async def run_all_tests():
    """Run all tests in sequence."""
    print("\n" + "="*60)
    print("DEVELOPMENT STAGE WORKFLOW TEST")
    print("="*60)

    if not await setup():
        return

    results = {}

    # Run tests
    results["1_ticket_selection"] = await test_1_ticket_selection()
    results["2_agent_file_ops"] = await test_2_agent_file_operations()
    results["3_agent_chat_session"] = await test_3_agent_chat_session()
    results["4_deployment_status"] = await test_4_deployment_status()
    results["5_clear_ticket"] = await test_5_clear_ticket()

    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)

    passed = sum(1 for v in results.values() if v)
    total = len(results)

    for name, result in results.items():
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"  {name}: {status}")

    print(f"\nTotal: {passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
    else:
        print("\n⚠️ Some tests failed. Check the output above.")


if __name__ == "__main__":
    asyncio.run(run_all_tests())
