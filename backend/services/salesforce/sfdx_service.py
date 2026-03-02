"""
SFDX Service

Handles all Salesforce DX CLI operations:
- Project creation and setup
- Org authorization
- Metadata retrieval
- Deployment
- Test execution
"""

import subprocess
import json
import asyncio
from pathlib import Path
from typing import Optional, List, Dict, Any, AsyncGenerator
from dataclasses import dataclass
from enum import Enum

from .credentials import SalesforceCredentialManager, SalesforceCredentials


class DeployStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class MetadataComponent:
    """Represents a Salesforce metadata component"""
    type: str                # ApexClass, LightningComponentBundle, etc.
    name: str                # Component API name
    file_path: Optional[str] = None


@dataclass
class DeployResult:
    """Deployment result"""
    status: DeployStatus
    job_id: Optional[str] = None
    components_deployed: int = 0
    components_failed: int = 0
    errors: List[str] = None
    warnings: List[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.warnings is None:
            self.warnings = []


@dataclass
class TestResult:
    """Apex test result"""
    passed: int
    failed: int
    skipped: int
    coverage_percent: float
    failures: List[Dict[str, str]] = None

    def __post_init__(self):
        if self.failures is None:
            self.failures = []


class SFDXService:
    """
    Salesforce DX CLI operations.

    Manages:
    - SFDX project creation
    - Org authorization
    - Metadata retrieve/deploy
    - Apex testing
    """

    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path)
        self.credential_manager = SalesforceCredentialManager(workspace_path)

    def _get_project_path(self, project_id: str) -> Path:
        """SFDX project lives in development/sf-project"""
        return self.workspace_path / project_id / "development" / "sf-project"

    def _run_sf(
        self,
        project_id: str,
        *args: str,
        json_output: bool = True
    ) -> Dict[str, Any]:
        """Execute sf CLI command."""
        project_path = self._get_project_path(project_id)

        cmd = ["sf"] + list(args)
        if json_output:
            cmd.append("--json")

        env = os.environ.copy()
        creds = self.credential_manager.get(project_id)
        if creds:
            env["SF_ACCESS_TOKEN"] = creds.access_token
            env["SF_TARGET_ORG"] = creds.username
            
            # Strip --target-org from the command so SF CLI natively falls back to SF_TARGET_ORG
            new_cmd = []
            skip_next = False
            for arg in cmd:
                if skip_next:
                    skip_next = False
                    continue
                if arg in ("--target-org", "-o"):
                    skip_next = True
                    continue
                new_cmd.append(arg)
            cmd = new_cmd

        result = subprocess.run(
            cmd,
            cwd=str(project_path),
            env=env,
            capture_output=True,
            text=True
        )

        if json_output and result.stdout:
            try:
                return json.loads(result.stdout)
            except json.JSONDecodeError:
                pass

        return {
            "status": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr
        }

    async def _run_sf_async(
        self,
        project_id: str,
        *args: str
    ) -> AsyncGenerator[str, None]:
        """Execute sf CLI command with streaming output."""
        project_path = self._get_project_path(project_id)
        cmd = ["sf"] + list(args)

        env = os.environ.copy()
        creds = self.credential_manager.get(project_id)
        if creds:
            env["SF_ACCESS_TOKEN"] = creds.access_token
            env["SF_TARGET_ORG"] = creds.username
            
            new_cmd = []
            skip_next = False
            for arg in cmd:
                if skip_next:
                    skip_next = False
                    continue
                if arg in ("--target-org", "-o"):
                    skip_next = True
                    continue
                new_cmd.append(arg)
            cmd = new_cmd

        process = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=str(project_path),
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )

        async for line in process.stdout:
            yield line.decode().strip()

        await process.wait()

    # === Project Setup ===

    def create_project(self, project_id: str, project_name: str = "force-app") -> bool:
        """
        Create SFDX project structure with manifest.

        Creates:
        - sfdx-project.json
        - manifest/package.xml
        - force-app/main/default/ folders
        """
        project_path = self._get_project_path(project_id)

        # Check if already exists
        if (project_path / "sfdx-project.json").exists():
            return True

        project_path.mkdir(parents=True, exist_ok=True)

        # Create project using SF CLI
        result = subprocess.run(
            ["sf", "project", "generate",
             "--name", project_name,
             "--manifest",
             "--output-dir", str(project_path.parent)],
            capture_output=True,
            text=True
        )

        # CLI creates folder with project name, we want it directly in sf-project
        # Move contents if needed
        generated_path = project_path.parent / project_name
        if generated_path.exists() and generated_path != project_path:
            import shutil
            for item in generated_path.iterdir():
                dest = project_path / item.name
                if dest.exists():
                    if dest.is_dir():
                        shutil.rmtree(dest)
                    else:
                        dest.unlink()
                shutil.move(str(item), str(project_path))
            generated_path.rmdir()

        return (project_path / "sfdx-project.json").exists()

    def is_project_initialized(self, project_id: str) -> bool:
        """Check if SFDX project exists."""
        return (self._get_project_path(project_id) / "sfdx-project.json").exists()

    # === Org Authorization ===

    def authorize_org(
        self,
        project_id: str,
        instance_url: str,
        access_token: str,
        alias: str = "dev"
    ) -> bool:
        """
        Authorize org using access token.

        Uses sf org login access-token command.
        """
        project_path = self._get_project_path(project_id)

        result = subprocess.run(
            ["sf", "org", "login", "access-token",
             "--instance-url", instance_url,
             "--alias", alias,
             "--set-default",
             "--no-prompt"],
            cwd=str(project_path),
            capture_output=True,
            text=True,
            input=access_token  # Token via stdin
        )

        return result.returncode == 0

    def authorize_org_jwt(
        self,
        project_id: str,
        client_id: str,
        username: str,
        jwt_key_file: str,
        instance_url: str,
        alias: str = "dev"
    ) -> bool:
        """Authorize org using JWT flow (Connected App)."""
        project_path = self._get_project_path(project_id)

        result = subprocess.run(
            ["sf", "org", "login", "jwt",
             "--client-id", client_id,
             "--jwt-key-file", jwt_key_file,
             "--username", username,
             "--instance-url", instance_url,
             "--alias", alias,
             "--set-default"],
            cwd=str(project_path),
            capture_output=True,
            text=True
        )

        return result.returncode == 0

    def get_org_info(self, project_id: str, alias: str = "dev") -> Optional[Dict[str, Any]]:
        """Get org information."""
        result = self._run_sf(project_id, "org", "display", "--target-org", alias)

        if result.get("status") == 0:
            return result.get("result", {})
        return None

    def list_orgs(self, project_id: str) -> List[Dict[str, Any]]:
        """List all authorized orgs."""
        result = self._run_sf(project_id, "org", "list")
        return result.get("result", {}).get("nonScratchOrgs", [])

    # === Metadata Operations ===

    def retrieve_metadata(
        self,
        project_id: str,
        manifest_path: str = "manifest/package.xml",
        target_org: str = "dev"
    ) -> bool:
        """
        Retrieve metadata from org.

        Uses package.xml to determine what to retrieve.
        """
        result = self._run_sf(
            project_id,
            "project", "retrieve", "start",
            "--manifest", manifest_path,
            "--target-org", target_org,
            "--wait", "10"
        )

        return result.get("status") == 0

    def retrieve_all_metadata(
        self,
        project_id: str,
        metadata_types: List[str] = None,
        target_org: str = "dev"
    ) -> bool:
        """
        Retrieve specific metadata types from org.

        Default types: ApexClass, ApexTrigger, LightningComponentBundle, etc.
        """
        if metadata_types is None:
            metadata_types = [
                "ApexClass",
                "ApexTrigger",
                "LightningComponentBundle",
                "FlexiPage",
                "Flow",
                "CustomObject",
                "CustomField",
                "PermissionSet",
                "Profile"
            ]

        result = self._run_sf(
            project_id,
            "project", "retrieve", "start",
            "--metadata", ",".join(metadata_types),
            "--target-org", target_org,
            "--wait", "10"
        )

        return result.get("status") == 0

    def list_metadata(
        self,
        project_id: str,
        metadata_type: str,
        target_org: str = "dev"
    ) -> List[MetadataComponent]:
        """List metadata of a specific type in the org."""
        result = self._run_sf(
            project_id,
            "org", "list", "metadata",
            "--metadata-type", metadata_type,
            "--target-org", target_org
        )

        components = []
        for item in result.get("result", []):
            components.append(MetadataComponent(
                type=metadata_type,
                name=item.get("fullName", "")
            ))

        return components

    # === Deployment ===

    def deploy(
        self,
        project_id: str,
        manifest_path: str = "manifest/package.xml",
        target_org: str = "dev",
        run_tests: bool = True,
        check_only: bool = False
    ) -> DeployResult:
        """
        Deploy metadata to org.

        Args:
            manifest_path: Path to package.xml
            target_org: Org alias
            run_tests: Run Apex tests during deployment
            check_only: Validate only, don't deploy
        """
        cmd = [
            "project", "deploy", "start",
            "--manifest", manifest_path,
            "--target-org", target_org,
            "--wait", "30"
        ]

        if run_tests:
            cmd.extend(["--test-level", "RunLocalTests"])
        else:
            cmd.extend(["--test-level", "NoTestRun"])

        if check_only:
            cmd.append("--dry-run")

        result = self._run_sf(project_id, *cmd)

        if result.get("status") == 0:
            deploy_result = result.get("result", {})
            return DeployResult(
                status=DeployStatus.SUCCESS,
                job_id=deploy_result.get("id"),
                components_deployed=deploy_result.get("numberComponentsDeployed", 0),
                components_failed=deploy_result.get("numberComponentErrors", 0)
            )
        else:
            errors = []
            deploy_result = result.get("result", {})
            
            # Trap MetadataTransferError (known bug in SF CLI v2.x locale resolution)
            if result.get("name") == "MetadataTransferError" and result.get("data", {}).get("id"):
                job_id = result.get("data", {}).get("id")
                # Attempt to poll the actual status instead of failing due to the CLI node error
                import time
                time.sleep(3) # Give Salesforce a moment to register the job
                fallback_status = self.get_deploy_status(project_id, job_id)
                if fallback_status.status in [DeployStatus.SUCCESS, DeployStatus.IN_PROGRESS]:
                    return fallback_status
            
            # Check for component failures
            details = deploy_result.get("details", {})
            
            component_failures = details.get("componentFailures", [])
            if isinstance(component_failures, dict):
                component_failures = [component_failures]
                
            for failure in component_failures:
                problem_type = failure.get("problemType", "Error")
                file_name = failure.get("fileName", "Unknown File")
                problem = failure.get("problem", "Unknown Error")
                errors.append(f"[{problem_type}] {file_name}: {problem}")
                
            # Check for test failures
            run_test_result = details.get("runTestResult", {})
            test_failures = run_test_result.get("failures", [])
            if isinstance(test_failures, dict):
                test_failures = [test_failures]
                
            for failure in test_failures:
                name = failure.get("name", "Unknown Class")
                method = failure.get("methodName", "Unknown Method")
                message = failure.get("message", "Unknown Error")
                stack = failure.get("stackTrace", "")
                errors.append(f"[Test Error] {name}.{method}: {message} \n{stack}")

            if not errors:
                base_msg = result.get("message")
                if base_msg:
                    errors.append(base_msg)
                elif result.get("stderr"):
                    errors.append(result.get("stderr"))
                else:
                    errors.append("Deployment failed with unknown errors.")

            return DeployResult(
                status=DeployStatus.FAILED,
                job_id=deploy_result.get("id"),
                components_deployed=deploy_result.get("numberComponentsDeployed", 0),
                components_failed=deploy_result.get("numberComponentErrors", len(errors)),
                errors=errors
            )

    def get_deploy_status(
        self,
        project_id: str,
        job_id: str
    ) -> DeployResult:
        """Check deployment status."""
        result = self._run_sf(
            project_id,
            "project", "deploy", "report",
            "--job-id", job_id
        )

        status_map = {
            "Succeeded": DeployStatus.SUCCESS,
            "InProgress": DeployStatus.IN_PROGRESS,
            "Pending": DeployStatus.PENDING,
            "Failed": DeployStatus.FAILED,
            "Canceled": DeployStatus.CANCELLED
        }

        deploy_data = result.get("result", {})
        status_str = deploy_data.get("status", "Failed")

        return DeployResult(
            status=status_map.get(status_str, DeployStatus.FAILED),
            job_id=job_id,
            components_deployed=deploy_data.get("numberComponentsDeployed", 0),
            components_failed=deploy_data.get("numberComponentErrors", 0)
        )

    def cancel_deploy(self, project_id: str, job_id: str) -> bool:
        """Cancel in-progress deployment."""
        result = self._run_sf(
            project_id,
            "project", "deploy", "cancel",
            "--job-id", job_id
        )
        return result.get("status") == 0

    # === Package.xml Management ===

    def update_package_xml(
        self,
        project_id: str,
        components: List[MetadataComponent],
        api_version: str = "59.0"
    ) -> bool:
        """
        Update package.xml with new components.

        Preserves existing components and adds new ones.
        """
        manifest_path = self._get_project_path(project_id) / "manifest" / "package.xml"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)

        # Group by type
        by_type: Dict[str, List[str]] = {}
        for comp in components:
            if comp.type not in by_type:
                by_type[comp.type] = []
            if comp.name not in by_type[comp.type]:
                by_type[comp.type].append(comp.name)

        # Build XML
        xml_lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<Package xmlns="http://soap.sforce.com/2006/04/metadata">'
        ]

        for type_name, members in sorted(by_type.items()):
            xml_lines.append("  <types>")
            for member in sorted(members):
                xml_lines.append(f"    <members>{member}</members>")
            xml_lines.append(f"    <name>{type_name}</name>")
            xml_lines.append("  </types>")

        xml_lines.append(f"  <version>{api_version}</version>")
        xml_lines.append("</Package>")

        manifest_path.write_text("\n".join(xml_lines))
        return True

    def get_package_components(self, project_id: str) -> List[MetadataComponent]:
        """Parse package.xml and return components."""
        manifest_path = self._get_project_path(project_id) / "manifest" / "package.xml"

        if not manifest_path.exists():
            return []

        import xml.etree.ElementTree as ET
        tree = ET.parse(manifest_path)
        root = tree.getroot()

        ns = {"sf": "http://soap.sforce.com/2006/04/metadata"}
        components = []

        for types_elem in root.findall("sf:types", ns):
            type_name = types_elem.find("sf:name", ns)
            if type_name is None:
                continue

            for member in types_elem.findall("sf:members", ns):
                components.append(MetadataComponent(
                    type=type_name.text,
                    name=member.text
                ))

        return components

    # === Testing ===

    def run_tests(
        self,
        project_id: str,
        test_classes: List[str] = None,
        target_org: str = "dev"
    ) -> TestResult:
        """
        Run Apex tests.

        If test_classes not specified, runs all local tests.
        """
        cmd = ["apex", "run", "test", "--target-org", target_org, "--wait", "10"]

        if test_classes:
            cmd.extend(["--tests", ",".join(test_classes)])
        else:
            cmd.extend(["--test-level", "RunLocalTests"])

        result = self._run_sf(project_id, *cmd)
        test_data = result.get("result", {})
        summary = test_data.get("summary", {})

        return TestResult(
            passed=summary.get("passing", 0),
            failed=summary.get("failing", 0),
            skipped=summary.get("skipped", 0),
            coverage_percent=float(summary.get("testRunCoverage", "0%").rstrip("%") or 0),
            failures=[
                {"class": f.get("ApexClass", {}).get("Name", ""), "message": f.get("Message", "")}
                for f in test_data.get("tests", []) if f.get("Outcome") == "Fail"
            ]
        )

    # === Credentials ===

    def store_credentials(self, project_id: str, credentials: SalesforceCredentials) -> bool:
        """Store Salesforce credentials."""
        return self.credential_manager.store(project_id, credentials)

    def get_credentials(self, project_id: str) -> Optional[SalesforceCredentials]:
        """Get stored credentials."""
        return self.credential_manager.get(project_id)

    def has_credentials(self, project_id: str) -> bool:
        """Check if credentials exist."""
        return self.credential_manager.exists(project_id)

    def is_org_authorized(self, project_id: str, target_org: str = "Personal-org") -> bool:
        """
        Check if this specific project has a valid Salesforce credential stored.

        IMPORTANT: We deliberately do NOT fall back to the global `sf org list`
        machine state. That list reflects orgs authorized on the developer's
        laptop (via `sf org login`), not orgs that belong to THIS project.
        Mixing them causes every project to show "Org Authorized" even when
        no credentials have been entered for that project.

        True authorization means the project's own integrations block contains
        a non-empty access_token that was stored via the OAuth flow.
        """
        return self.credential_manager.is_authorized(project_id)



class SFDXError(Exception):
    """SFDX operation error."""
    pass
