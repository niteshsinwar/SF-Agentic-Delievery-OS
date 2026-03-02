"""
Analytics Processor

Aggregates data from all services (Database, Stage History, Conversations, Artifacts,
GitHub, Jira) to generate portfolio-level insights and metrics for the Reports dashboard.

GitHub and Jira are project-specific - we iterate over projects with integrations
and aggregate their metrics.
"""

import logging
from typing import Any, Dict, List

from services.database.database_service import get_database_service, DatabaseService

logger = logging.getLogger(__name__)


class AnalyticsProcessor:
    """
    Aggregates analytics data from multiple sources.

    Sources:
    - DatabaseService: Projects, Stage History, Conversations, Artifacts
    """

    def __init__(self, db_service: DatabaseService):
        self.db = db_service

    async def get_summary(self) -> Dict[str, Any]:
        """
        Get comprehensive analytics summary.

        Returns KPIs, distributions, cycle times, and activity metrics.
        """
        async with self.db.session_factory() as session:
            # Gather all metrics
            # Get project list for integration queries
            projects = await self._get_project_ids(session)

            summary = {
                "kpis": await self._get_kpis(session),
                "stageDistribution": await self._get_stage_distribution(session),
                "stageCycleTimes": await self._get_stage_cycle_times(session),
                "conversationMetrics": await self._get_conversation_metrics(session),
                "artifactMetrics": await self._get_artifact_metrics(session),
                "topActiveProjects": await self._get_top_active_projects(session),
                "recentActivity": await self._get_recent_activity(session),
                "jiraMetrics": await self._get_jira_metrics(projects),
                "githubMetrics": await self._get_github_metrics(projects),
            }

            return summary

    async def _get_project_ids(self, session) -> List[str]:
        """Get list of all project IDs."""
        from sqlalchemy import text
        result = await session.execute(text("SELECT id FROM projects"))
        return [str(row.id) for row in result]

    async def _get_kpis(self, session) -> Dict[str, Any]:
        """Get key performance indicators."""
        from sqlalchemy import text

        # Total projects
        projects_result = await session.execute(text("SELECT COUNT(*) as count FROM projects"))
        total_projects = projects_result.fetchone().count

        # In development
        dev_result = await session.execute(text(
            "SELECT COUNT(*) as count FROM projects WHERE current_stage = 'development'"
        ))
        in_development = dev_result.fetchone().count

        # Total conversations
        conv_result = await session.execute(text("SELECT COUNT(*) as count FROM conversations"))
        total_conversations = conv_result.fetchone().count

        # Completed stages
        completed_result = await session.execute(text(
            "SELECT COUNT(*) as count FROM stage_history WHERE completed_at IS NOT NULL"
        ))
        completed_stages = completed_result.fetchone().count

        # Active stages
        active_result = await session.execute(text(
            "SELECT COUNT(*) as count FROM stage_history WHERE completed_at IS NULL"
        ))
        active_stages = active_result.fetchone().count

        # Total artifacts
        artifacts_result = await session.execute(text("SELECT COUNT(*) as count FROM stage_artifacts"))
        total_artifacts = artifacts_result.fetchone().count

        # Projects at risk (timeline > 75% elapsed)
        at_risk_result = await session.execute(text("""
            SELECT COUNT(*) as count FROM projects
            WHERE start_date IS NOT NULL
            AND timeline_weeks IS NOT NULL
            AND start_date + (timeline_weeks * INTERVAL '7 days') < NOW() + INTERVAL '14 days'
        """))
        at_risk = at_risk_result.fetchone().count

        return {
            "totalProjects": total_projects,
            "inDevelopment": in_development,
            "totalConversations": total_conversations,
            "completedStages": completed_stages,
            "activeStages": active_stages,
            "totalArtifacts": total_artifacts,
            "atRisk": at_risk,
        }

    async def _get_stage_distribution(self, session) -> Dict[str, int]:
        """Get project count per stage."""
        from sqlalchemy import text

        result = await session.execute(text("""
            SELECT current_stage, COUNT(*) as count
            FROM projects
            GROUP BY current_stage
        """))

        return {row.current_stage: row.count for row in result}

    async def _get_stage_cycle_times(self, session) -> List[Dict[str, Any]]:
        """Get average cycle time per stage."""
        from sqlalchemy import text

        result = await session.execute(text("""
            SELECT
                stage_name,
                COUNT(*) as completions,
                AVG(EXTRACT(EPOCH FROM (completed_at - started_at))/3600) as avg_hours,
                MIN(EXTRACT(EPOCH FROM (completed_at - started_at))/3600) as min_hours,
                MAX(EXTRACT(EPOCH FROM (completed_at - started_at))/3600) as max_hours
            FROM stage_history
            WHERE completed_at IS NOT NULL
            GROUP BY stage_name
            ORDER BY
                CASE stage_name
                    WHEN 'requirements_gathering' THEN 1
                    WHEN 'solution_design' THEN 2
                    WHEN 'sprint_planning' THEN 3
                    WHEN 'development' THEN 4
                    ELSE 5
                END
        """))

        return [
            {
                "stage": row.stage_name,
                "completions": row.completions,
                "avgHours": round(row.avg_hours, 2) if row.avg_hours else 0,
                "minHours": round(row.min_hours, 2) if row.min_hours else 0,
                "maxHours": round(row.max_hours, 2) if row.max_hours else 0,
            }
            for row in result
        ]

    async def _get_conversation_metrics(self, session) -> Dict[str, Any]:
        """Get conversation statistics."""
        from sqlalchemy import text

        # By stage
        by_stage_result = await session.execute(text("""
            SELECT stage_name, COUNT(*) as count
            FROM conversations
            GROUP BY stage_name
            ORDER BY count DESC
        """))
        by_stage = {row.stage_name: row.count for row in by_stage_result}

        # By role
        by_role_result = await session.execute(text("""
            SELECT role, COUNT(*) as count
            FROM conversations
            GROUP BY role
        """))
        by_role = {row.role: row.count for row in by_role_result}

        # Recent (last 7 days)
        recent_result = await session.execute(text("""
            SELECT COUNT(*) as count
            FROM conversations
            WHERE created_at > NOW() - INTERVAL '7 days'
        """))
        recent = recent_result.fetchone().count

        return {
            "byStage": by_stage,
            "byRole": by_role,
            "last7Days": recent,
        }

    async def _get_artifact_metrics(self, session) -> Dict[str, Any]:
        """Get artifact statistics."""
        from sqlalchemy import text

        # By type
        by_type_result = await session.execute(text("""
            SELECT file_type, COUNT(*) as count
            FROM stage_artifacts
            GROUP BY file_type
        """))
        by_type = {row.file_type: row.count for row in by_type_result}

        # By stage
        by_stage_result = await session.execute(text("""
            SELECT stage_name, COUNT(*) as count
            FROM stage_artifacts
            GROUP BY stage_name
            ORDER BY count DESC
        """))
        by_stage = {row.stage_name: row.count for row in by_stage_result}

        return {
            "byType": by_type,
            "byStage": by_stage,
            "total": sum(by_type.values()),
        }

    async def _get_top_active_projects(self, session) -> List[Dict[str, Any]]:
        """Get most active projects by conversation count."""
        from sqlalchemy import text

        result = await session.execute(text("""
            SELECT
                c.project_id,
                p.project_name,
                p.current_stage,
                COUNT(*) as msg_count,
                MAX(c.created_at) as last_activity
            FROM conversations c
            JOIN projects p ON c.project_id = p.id
            GROUP BY c.project_id, p.project_name, p.current_stage
            ORDER BY msg_count DESC
            LIMIT 5
        """))

        return [
            {
                "projectId": str(row.project_id),
                "projectName": row.project_name,
                "currentStage": row.current_stage,
                "messageCount": row.msg_count,
                "lastActivity": row.last_activity.isoformat() if row.last_activity else None,
            }
            for row in result
        ]

    async def _get_recent_activity(self, session) -> List[Dict[str, Any]]:
        """Get recent activity timeline."""
        from sqlalchemy import text

        # Get daily conversation counts for last 7 days
        result = await session.execute(text("""
            SELECT
                DATE(created_at) as date,
                COUNT(*) as count
            FROM conversations
            WHERE created_at > NOW() - INTERVAL '7 days'
            GROUP BY DATE(created_at)
            ORDER BY date DESC
        """))

        return [
            {"date": row.date.isoformat(), "count": row.count}
            for row in result
        ]

    async def _get_jira_metrics(self, project_ids: List[str]) -> Dict[str, Any]:
        """
        Aggregate Jira metrics across all projects with Jira integration.
        """
        from services.jira import get_jira_service

        total_tickets = 0
        by_status = {"todo": 0, "in_progress": 0, "in_review": 0, "done": 0}
        projects_with_jira = 0

        for project_id in project_ids:
            try:
                jira = get_jira_service(project_id)
                issues = await jira.get_issues()

                if issues:
                    projects_with_jira += 1
                    total_tickets += len(issues)

                    for issue in issues:
                        status = issue.get("fields", {}).get("status", {}).get("name", "").lower()
                        # Map status to our categories
                        if "done" in status or "closed" in status or "resolved" in status:
                            by_status["done"] += 1
                        elif "progress" in status or "active" in status:
                            by_status["in_progress"] += 1
                        elif "review" in status:
                            by_status["in_review"] += 1
                        else:
                            by_status["todo"] += 1

            except Exception as e:
                # Project doesn't have Jira integration or error occurred
                logger.debug(f"Jira metrics skipped for {project_id}: {e}")
                continue

        return {
            "totalTickets": total_tickets,
            "byStatus": by_status,
            "projectsWithJira": projects_with_jira,
            "velocity": by_status["done"],  # Completed tickets
        }

    async def _get_github_metrics(self, project_ids: List[str]) -> Dict[str, Any]:
        """
        Aggregate GitHub metrics across all projects with GitHub integration.
        """
        from services.github.github_api_service import get_github_service

        total_commits = 0
        projects_with_github = 0
        recent_commits = []

        for project_id in project_ids:
            try:
                github = await get_github_service(project_id)
                repo_info = await github.get_repo_info()

                if repo_info:
                    projects_with_github += 1

                    # Get commit count from default branch
                    commits = await github.get_commits(limit=10)
                    if commits:
                        total_commits += len(commits)
                        # Add to recent commits with project context
                        for commit in commits[:3]:  # Top 3 per project
                            recent_commits.append({
                                "projectId": project_id,
                                "sha": commit.get("sha", "")[:7],
                                "message": commit.get("message", "")[:50],
                                "author": commit.get("author", ""),
                                "date": commit.get("date"),
                            })

            except Exception as e:
                # Project doesn't have GitHub integration or error occurred
                logger.debug(f"GitHub metrics skipped for {project_id}: {e}")
                continue

        # Sort recent commits by date and limit
        recent_commits.sort(key=lambda x: x.get("date", ""), reverse=True)

        return {
            "totalCommits": total_commits,
            "projectsWithGithub": projects_with_github,
            "recentCommits": recent_commits[:10],  # Top 10 across all projects
        }


# Singleton accessor
_processor_instance = None

def get_analytics_processor() -> AnalyticsProcessor:
    """Get or create the analytics processor singleton."""
    global _processor_instance
    if _processor_instance is None:
        db_service = get_database_service()
        _processor_instance = AnalyticsProcessor(db_service)
    return _processor_instance
