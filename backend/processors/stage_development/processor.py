"""
Development Stage Processor - GitHub API-Driven

Final stage in the workflow. Handles:
- Agentic development via LangGraph (NO local workspace)
- All file operations via GitHub API
- Tracking development progress via Jira tickets
- Deployment via temp clone + SF CLI

Flow:
1. User selects ticket → Create feature branch on GitHub
2. Chat with agent → Agent reads/writes directly to GitHub
3. Deploy → Temp clone from GitHub → SF deploy → Delete temp
4. Raise PR → Create PR on GitHub
"""

from typing import AsyncGenerator, Optional, Dict, Any
import tempfile
import shutil
import subprocess
from pathlib import Path

from core.enums import ProjectStage
from services.jira import get_jira_service
from services.github import get_github_service
from services.database import get_database_service

from processors.base import BaseStage, StageConfig, ProcessContext

from .agent_config import DevelopmentAgent


class DevelopmentStage(BaseStage):
    """
    Development stage processor - GitHub API-driven.

    Features:
    - NO local workspace (VMService eliminated)
    - Agent operates directly on GitHub via API
    - Temp clone only for SF deployment
    - WebSocket streaming support
    - DB-backed state (active ticket, deployment status)
    """

    stage = ProjectStage.DEVELOPMENT

    def __init__(self):
        pass  # All state is now in DB

    async def _get_dev_state(self, project_id: str) -> Dict[str, Any]:
        """Get development state from DB."""
        db = get_database_service()
        return await db.get_development_state(project_id)

    def _get_agent(
        self,
        project_id: str,
        ticket_id: Optional[str] = None,
        ticket_summary: Optional[str] = None,
        feature_branch: Optional[str] = None
    ) -> DevelopmentAgent:
        """Get Development agent instance with project/ticket context."""
        return DevelopmentAgent(
            project_id=project_id,
            stage=self.stage.value,
            ticket_id=ticket_id,
            ticket_summary=ticket_summary,
            feature_branch=feature_branch
        )

    def get_config(self) -> StageConfig:
        return StageConfig(
            stage_id=self.stage.value,
            display_name="Development",
            description="AI-powered Salesforce development",
            icon="💻",
            views=[
                {"id": "command_center", "label": "Command Center"},
                {"id": "development_summary", "label": "Kanban Board"}
            ],
            requires_output_for_approval=False,
            approval_button_label="Complete Project",
            has_chat=True,
            has_file_upload=False,  # Files managed via GitHub
            has_output_files=True,
        )

    async def process(self, context: ProcessContext) -> AsyncGenerator[str, None]:
        """
        Process development message using LangGraph agent.

        Agent reads/writes directly to GitHub - no local workspace.
        Session persistence handled by AgentService (identical to other stages).
        """
        # Get development state from DB
        dev_state = await self._get_dev_state(context.project_id)
        ticket_id = dev_state.get("active_ticket_id")
        ticket_summary = dev_state.get("active_ticket_summary")
        feature_branch = dev_state.get("feature_branch")

        if not ticket_id:
            yield "[SYSTEM:NEW_BUBBLE]"
            yield "⚠️ **No ticket selected.** Please select a ticket from the Kanban board to start development.\n\n"
            yield "Once you select a ticket, I'll be able to help you with:\n"
            yield "- Creating Apex classes and triggers\n"
            yield "- Building Lightning Web Components\n"
            yield "- Managing your Salesforce metadata\n"
            return

        # Get agent with ticket context (including ticket summary for LLM awareness)
        agent = self._get_agent(context.project_id, ticket_id, ticket_summary, feature_branch)

        # Inject the historical chat to maintain the LLM's cross-turn memory
        # (Session persistence handled by AgentService - identical to other stages)
        if hasattr(agent, "set_history"):
            agent.set_history(context.history)

        if hasattr(agent, "session_summary"):
            agent.session_summary = context.summary

        # Stream response from agent
        async for chunk in agent.stream_response(context.user_message):
            yield chunk

    async def set_active_ticket(self, project_id: str, ticket_id: str) -> Dict[str, Any]:
        """
        Set the active ticket for development.

        Creates feature branch if it doesn't exist.
        Stores state in DB.
        """
        branch_name = f"feature/{ticket_id}"

        try:
            github = await get_github_service(project_id)

            # Create feature branch if it doesn't exist
            if not await github.branch_exists(branch_name):
                await github.create_branch(branch_name, from_branch=github.default_branch)
                branch_created = True
            else:
                branch_created = False

            # Get ticket summary from Jira for context
            ticket_summary = None
            try:
                jira = get_jira_service(project_id)
                issues = await jira.get_issues(jql=f"key = {ticket_id}")
                if issues:
                    ticket_summary = issues[0]["fields"]["summary"]
            except Exception:
                pass  # Non-critical

            # Store in DB
            db = get_database_service()
            await db.set_active_ticket(
                project_id=project_id,
                ticket_id=ticket_id,
                ticket_summary=ticket_summary,
                feature_branch=branch_name
            )

            # Transition ticket to "In Progress" in Jira
            try:
                jira = get_jira_service(project_id)
                await jira.transition_issue(ticket_id, "In Progress")
            except Exception:
                pass  # Non-critical - ticket may already be in progress

            return {
                "success": True,
                "ticket_id": ticket_id,
                "ticket_summary": ticket_summary,
                "branch": branch_name,
                "branch_created": branch_created,
                "chat_enabled": True,
                "message": f"Ready to work on {ticket_id}"
            }
        except Exception as e:
            return {
                "success": False,
                "ticket_id": ticket_id,
                "error": str(e),
                "chat_enabled": False
            }

    async def clear_active_ticket(self, project_id: str) -> Dict[str, Any]:
        """Clear the active ticket (after PR is raised)."""
        # Get current state before clearing
        dev_state = await self._get_dev_state(project_id)
        ticket_id = dev_state.get("active_ticket_id")

        # Clear in DB
        db = get_database_service()
        await db.clear_active_ticket(project_id)

        return {
            "success": True,
            "cleared_ticket": ticket_id,
            "chat_enabled": False
        }

    async def get_kanban_data(self, project_id: str) -> Dict[str, Any]:
        """Fetch Kanban board data from Jira."""
        try:
            jira = get_jira_service(project_id)
            issues = await jira.get_issues()

            # Get active ticket from DB
            dev_state = await self._get_dev_state(project_id)

            columns = {
                "todo": {"id": "todo", "status": "todo", "title": "To Do", "tickets": []},
                "in_progress": {"id": "in_progress", "status": "in_progress", "title": "In Progress", "tickets": []},
                "in_review": {"id": "in_review", "status": "in_review", "title": "In Review", "tickets": []},
                "done": {"id": "done", "status": "done", "title": "Done", "tickets": []},
            }

            for issue in issues:
                fields = issue.get("fields", {})
                raw_status = fields.get("status", {}).get("name", "To Do").lower()

                status_map = {
                    "to do": "todo",
                    "open": "todo",
                    "in progress": "in_progress",
                    "in review": "in_review",
                    "done": "done",
                    "closed": "done"
                }

                mapped_status = status_map.get(raw_status, "todo")
                if mapped_status not in columns:
                    mapped_status = "todo"

                columns[mapped_status]["tickets"].append({
                    "ticketId": issue.get("key"),
                    "title": fields.get("summary"),
                    "status": mapped_status,
                    "priority": fields.get("priority", {}).get("name", "Medium").lower()
                })

            return {
                "totalTickets": len(issues),
                "columns": list(columns.values()),
                "activeTicket": dev_state.get("active_ticket_id"),
                "activeBranch": dev_state.get("feature_branch"),
                "deploymentSuccess": dev_state.get("deployment_success", False),
                "prUrl": dev_state.get("pr_url"),
            }
        except Exception as e:
            return {"totalTickets": 0, "columns": [], "error": str(e)}

    async def validate_approval(self, project_id: str) -> tuple[bool, str]:
        """Validate that project can be completed."""
        try:
            jira = get_jira_service(project_id)
            issues = await jira.get_issues()

            incomplete = []
            for issue in issues:
                status = issue.get("fields", {}).get("status", {}).get("name", "").lower()
                if status not in ["done", "closed"]:
                    incomplete.append(issue.get("key", ""))

            if incomplete:
                return False, f"Cannot complete project. Incomplete tickets: {', '.join(incomplete)}"

            return True, None
        except Exception as e:
            return False, f"Jira integration error: {str(e)}"

    # ═══════════════════════════════════════════════════════════════════════════
    # STATUS & INFO ENDPOINTS
    # ═══════════════════════════════════════════════════════════════════════════

    async def get_status(self, project_id: str) -> Dict[str, Any]:
        """Get current development status from DB."""
        # Get state from DB
        dev_state = await self._get_dev_state(project_id)
        active_ticket = dev_state.get("active_ticket_id")
        feature_branch = dev_state.get("feature_branch")
        deployment_success = dev_state.get("deployment_success", False)

        try:
            github = await get_github_service(project_id)
            repo_accessible = await github.is_repo_accessible()

            if feature_branch:
                branch = feature_branch
                branch_exists = await github.branch_exists(branch)
            else:
                branch = github.default_branch
                branch_exists = True

            return {
                "status": "ready" if repo_accessible else "error",
                "active_ticket": active_ticket,
                "active_ticket_summary": dev_state.get("active_ticket_summary"),
                "current_branch": branch if branch_exists else github.default_branch,
                "chat_enabled": active_ticket is not None,
                "deploy_enabled": active_ticket is not None,
                "pr_enabled": deployment_success,  # Enabled after successful deploy
                "deployment_success": deployment_success,
                "last_deployment_at": dev_state.get("last_deployment_at"),
                "last_deployment_message": dev_state.get("last_deployment_message"),
                "pr_url": dev_state.get("pr_url"),
                "pr_number": dev_state.get("pr_number"),
                "git_initialized": repo_accessible,
                "sfdx_initialized": True,  # Assumed - project structure in repo
                "org_authorized": True  # Will be checked during deploy
            }
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "active_ticket": active_ticket,
                "chat_enabled": False,
                "deploy_enabled": False,
                "pr_enabled": False
            }

    async def get_branches(self, project_id: str) -> Dict[str, Any]:
        """Get available branches from GitHub."""
        try:
            github = await get_github_service(project_id)
            branches = await github.list_branches()

            # Get current branch from DB
            dev_state = await self._get_dev_state(project_id)
            current_branch = dev_state.get("feature_branch") or github.default_branch

            return {
                "branches": [b.name for b in branches],
                "current": current_branch,
                "default": github.default_branch
            }
        except Exception as e:
            return {"branches": [], "current": "main", "error": str(e)}

    # ═══════════════════════════════════════════════════════════════════════════
    # DEPLOYMENT (Temp Clone Approach)
    # ═══════════════════════════════════════════════════════════════════════════

    async def deploy_to_org(
        self,
        project_id: str,
        run_tests: bool = True,
        check_only: bool = False
    ) -> Dict[str, Any]:
        """
        Deploy to Salesforce org.

        Flow:
        1. Clone feature branch to temp directory
        2. Run sf project deploy start
        3. Delete temp directory
        4. Update deployment status in DB
        5. Return result
        """
        # Get state from DB
        dev_state = await self._get_dev_state(project_id)
        active_ticket = dev_state.get("active_ticket_id")
        branch = dev_state.get("feature_branch")

        if not active_ticket or not branch:
            return {
                "success": False,
                "message": "No active ticket. Select a ticket first."
            }

        temp_dir = None
        db = get_database_service()

        try:
            # Get GitHub credentials
            github = await get_github_service(project_id)
            repo_url = f"https://{github.token}@github.com/{github.owner}/{github.repo}.git"

            # Create temp directory and clone
            temp_dir = tempfile.mkdtemp(prefix="conveyor_deploy_")

            # Clone specific branch
            clone_result = subprocess.run(
                ["git", "clone", "--depth", "1", "--single-branch", "--branch", branch, repo_url, temp_dir],
                capture_output=True,
                text=True,
                timeout=60
            )

            if clone_result.returncode != 0:
                return {
                    "success": False,
                    "message": f"Failed to clone repository: {clone_result.stderr}"
                }

            # Get Salesforce credentials from DB
            db = get_database_service()
            sf_creds = await db.get_integration(project_id, "salesforce")

            if not sf_creds:
                return {
                    "success": False,
                    "message": "Salesforce org not configured. Add in project settings."
                }

            # Get target org identifier - prefer alias, fall back to username
            sf_alias = sf_creds.get("alias")
            sf_username = sf_creds.get("username")
            target_org = sf_alias or sf_username

            if not target_org:
                return {
                    "success": False,
                    "message": "Salesforce org alias or username not configured."
                }

            # Parse package.xml to get specific components to deploy
            # This avoids deploying the entire force-app (which may have broken files)
            import xml.etree.ElementTree as ET

            package_xml_path = Path(temp_dir) / "manifest" / "package.xml"
            source_paths = []

            if package_xml_path.exists():
                try:
                    tree = ET.parse(package_xml_path)
                    root = tree.getroot()
                    ns = {"sf": "http://soap.sforce.com/2006/04/metadata"}

                    # Map metadata types to directories
                    type_to_dir = {
                        "ApexClass": "classes",
                        "ApexTrigger": "triggers",
                        "LightningComponentBundle": "lwc",
                        "AuraDefinitionBundle": "aura",
                        "CustomObject": "objects",
                        "CustomField": "objects",  # Fields are in object folders
                        "Flow": "flows",
                        "FlowDefinition": "flowDefinitions",
                        "Layout": "layouts",
                        "PermissionSet": "permissionsets",
                        "Profile": "profiles",
                        "StaticResource": "staticresources",
                        "CustomLabel": "labels",
                        "CustomMetadata": "customMetadata",
                    }

                    for types_elem in root.findall("sf:types", ns):
                        type_name_elem = types_elem.find("sf:name", ns)
                        if type_name_elem is None:
                            continue
                        type_name = type_name_elem.text
                        dir_name = type_to_dir.get(type_name)

                        if not dir_name:
                            continue

                        for member in types_elem.findall("sf:members", ns):
                            member_name = member.text
                            if not member_name or member_name == "*":
                                continue

                            # Handle CustomField specially (Object.Field format)
                            if type_name == "CustomField" and "." in member_name:
                                obj_name, field_name = member_name.split(".", 1)
                                field_path = f"force-app/main/default/objects/{obj_name}/fields/{field_name}.field-meta.xml"
                                if (Path(temp_dir) / field_path).exists():
                                    source_paths.append(field_path)
                            else:
                                # Standard component path
                                component_dir = f"force-app/main/default/{dir_name}/{member_name}"
                                if (Path(temp_dir) / component_dir).exists():
                                    source_paths.append(component_dir)
                                # Also check for single file (e.g., .cls for ApexClass)
                                elif type_name == "ApexClass":
                                    cls_path = f"force-app/main/default/classes/{member_name}.cls"
                                    if (Path(temp_dir) / cls_path).exists():
                                        source_paths.append(cls_path)
                                elif type_name == "ApexTrigger":
                                    trigger_path = f"force-app/main/default/triggers/{member_name}.trigger"
                                    if (Path(temp_dir) / trigger_path).exists():
                                        source_paths.append(trigger_path)
                except Exception as e:
                    # Fallback to deploying force-app if parsing fails
                    source_paths = ["force-app"]

            if not source_paths:
                source_paths = ["force-app"]

            # Build deploy command with specific source paths
            deploy_cmd = [
                "sf", "project", "deploy", "start",
                "--target-org", target_org,
                "--wait", "30",
                "--json"
            ]

            # Add each source path
            for src_path in source_paths:
                deploy_cmd.extend(["--source-dir", src_path])

            if run_tests:
                deploy_cmd.extend(["--test-level", "RunLocalTests"])
            else:
                deploy_cmd.extend(["--test-level", "NoTestRun"])

            if check_only:
                deploy_cmd.append("--dry-run")

            # Step 3: Run deployment
            # Set LANG to fix SF CLI localization bug in older versions
            import os
            deploy_env = os.environ.copy()
            deploy_env["LANG"] = "en_US.UTF-8"
            deploy_env["LC_ALL"] = "en_US.UTF-8"

            deploy_result = subprocess.run(
                deploy_cmd,
                cwd=temp_dir,
                capture_output=True,
                text=True,
                timeout=300,  # 5 minute timeout
                env=deploy_env
            )

            # Parse result
            import json
            try:
                result_json = json.loads(deploy_result.stdout)
                status = result_json.get("status", 1)
                result_data = result_json.get("result", {})

                if status == 0:
                    msg = f"Deployed {result_data.get('numberComponentsDeployed', 0)} components successfully."
                    # Update DB - deployment success
                    await db.update_deployment_status(project_id, success=True, message=msg)
                    return {
                        "success": True,
                        "message": msg,
                        "components_deployed": result_data.get("numberComponentsDeployed", 0),
                        "pr_enabled": True  # Enable PR button after success
                    }
                else:
                    errors = []
                    details = result_data.get("details", {})

                    # Component failures
                    for failure in details.get("componentFailures", []):
                        errors.append(f"[{failure.get('problemType')}] {failure.get('fileName')}: {failure.get('problem')}")

                    # Test failures
                    for failure in details.get("runTestResult", {}).get("failures", []):
                        errors.append(f"[Test] {failure.get('name')}.{failure.get('methodName')}: {failure.get('message')}")

                    error_msg = f"Deployment failed with {len(errors)} error(s)."
                    # Update DB - deployment failure
                    await db.update_deployment_status(project_id, success=False, message=error_msg)
                    return {
                        "success": False,
                        "message": error_msg,
                        "errors": errors or [result_json.get("message", "Unknown error")]
                    }

            except json.JSONDecodeError:
                return {
                    "success": False,
                    "message": "Failed to parse deployment result.",
                    "errors": [deploy_result.stderr or deploy_result.stdout]
                }

        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "message": "Deployment timed out after 5 minutes."
            }
        except Exception as e:
            return {
                "success": False,
                "message": f"Deployment error: {str(e)}"
            }
        finally:
            # Always cleanup temp directory
            if temp_dir and Path(temp_dir).exists():
                shutil.rmtree(temp_dir, ignore_errors=True)

    # ═══════════════════════════════════════════════════════════════════════════
    # PULL REQUEST
    # ═══════════════════════════════════════════════════════════════════════════

    async def create_pull_request(self, project_id: str) -> Dict[str, Any]:
        """Create a PR for the current feature branch."""
        # Get state from DB
        dev_state = await self._get_dev_state(project_id)
        active_ticket = dev_state.get("active_ticket_id")
        branch_name = dev_state.get("feature_branch")

        if not active_ticket or not branch_name:
            return {"success": False, "error": "No active ticket. Select a ticket first."}

        # Check deployment success
        if not dev_state.get("deployment_success"):
            return {"success": False, "error": "Deploy to Salesforce first before creating a PR."}

        try:
            github = await get_github_service(project_id)

            if not await github.branch_exists(branch_name):
                return {"success": False, "error": f"Branch {branch_name} does not exist."}

            # Get ticket title for PR
            ticket_summary = dev_state.get("active_ticket_summary")
            if not ticket_summary:
                jira = get_jira_service(project_id)
                issues = await jira.get_issues(jql=f"key = {active_ticket}")
                ticket_summary = issues[0]["fields"]["summary"] if issues else "Feature implementation"

            title = f"[{active_ticket}] {ticket_summary}"

            pr = await github.create_pull_request(
                title=title,
                head_branch=branch_name,
                base_branch=github.default_branch,
                body=f"Implements ticket {active_ticket}\n\nGenerated by Conveyor OS"
            )

            # Update DB with PR info
            db = get_database_service()
            await db.set_pr_created(project_id, pr.url, pr.number)

            # Clear active ticket after PR
            await self.clear_active_ticket(project_id)

            # Move ticket to "In Review" in Jira
            jira = get_jira_service(project_id)
            try:
                await jira.transition_issue(active_ticket, "In Review")
            except Exception:
                pass  # Non-critical

            return {
                "success": True,
                "pr_number": pr.number,
                "pr_url": pr.url,
                "title": pr.title,
                "message": f"PR #{pr.number} created successfully!"
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def on_enter(self, project_id: str) -> None:
        """Called when entering Development stage."""
        pass

    async def on_exit(self, project_id: str) -> None:
        """Called when exiting Development stage."""
        # Clear active ticket in DB
        db = get_database_service()
        await db.clear_active_ticket(project_id)
