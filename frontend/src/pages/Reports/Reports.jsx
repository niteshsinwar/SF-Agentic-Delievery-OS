import React from 'react';
import { useNavigate } from 'react-router-dom';
import { useProjects } from '../../hooks/useProjects';
import { useAnalytics } from '../../hooks/useAnalytics';
import { getTimelineInsight, getStageProgress, timelineStatusColor } from '../../utils/projectInsights';
import './Reports.css';

const STAGE_LABELS = {
    requirements_gathering: 'Requirements',
    solution_design: 'Solution Design',
    sprint_planning: 'Sprint Planning',
    development: 'Development',
};

const STAGE_COLORS = {
    requirements_gathering: '#194247',
    solution_design: '#D97706',
    sprint_planning: '#3B82F6',
    development: '#52E081',
};

// Format hours to readable duration
const formatDuration = (hours) => {
    if (!hours || hours === 0) return '—';
    if (hours < 1) return `${Math.round(hours * 60)}m`;
    if (hours < 24) return `${Math.round(hours * 10) / 10}h`;
    return `${Math.round(hours / 24 * 10) / 10}d`;
};

// Format date string
const formatDate = (dateStr) => {
    if (!dateStr) return '—';
    try {
        const date = new Date(dateStr);
        return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    } catch {
        return dateStr;
    }
};

export const Reports = () => {
    const navigate = useNavigate();
    const { data: projects, isLoading: projectsLoading } = useProjects();
    const { analytics, isLoading: analyticsLoading } = useAnalytics();

    const isLoading = projectsLoading || analyticsLoading;

    // Derive stage breakdown from analytics or projects
    const stageBreakdown = React.useMemo(() => {
        if (analytics?.stageDistribution) {
            const total = Object.values(analytics.stageDistribution).reduce((a, b) => a + b, 0);
            return Object.entries(analytics.stageDistribution).map(([stage, count]) => ({
                stage,
                count,
                label: STAGE_LABELS[stage] || stage,
                color: STAGE_COLORS[stage] || '#9ca3af',
                pct: total > 0 ? Math.round((count / total) * 100) : 0,
            }));
        }
        if (!projects?.length) return [];
        const counts = {};
        projects.forEach(p => {
            const stage = p.details?.currentStage || 'unknown';
            counts[stage] = (counts[stage] || 0) + 1;
        });
        return Object.entries(counts).map(([stage, count]) => ({
            stage,
            count,
            label: STAGE_LABELS[stage] || stage,
            color: STAGE_COLORS[stage] || '#9ca3af',
            pct: Math.round((count / projects.length) * 100),
        }));
    }, [analytics, projects]);

    // KPIs from analytics or fallback
    const kpis = analytics?.kpis || {};
    const totalProjects = kpis.totalProjects ?? projects?.length ?? 0;
    const inDev = kpis.inDevelopment ?? projects?.filter(p => p.details?.currentStage === 'development').length ?? 0;
    const totalConversations = kpis.totalConversations ?? 0;
    const totalArtifacts = kpis.totalArtifacts ?? 0;
    const completedStages = kpis.completedStages ?? 0;
    const atRisk = kpis.atRisk ?? projects?.filter(p => {
        const t = getTimelineInsight(p.details);
        return t.status === 'critical' || t.status === 'overdue' || t.status === 'at_risk';
    }).length ?? 0;

    // Stage cycle times from analytics
    const stageCycleTimes = analytics?.stageCycleTimes || [];

    // Conversation metrics
    const convMetrics = analytics?.conversationMetrics || {};

    // Top active projects
    const topProjects = analytics?.topActiveProjects || [];

    // Jira metrics
    const jiraMetrics = analytics?.jiraMetrics || {};
    const totalTickets = jiraMetrics.totalTickets ?? 0;
    const ticketsByStatus = jiraMetrics.byStatus || {};

    // GitHub metrics
    const githubMetrics = analytics?.githubMetrics || {};
    const totalCommits = githubMetrics.totalCommits ?? 0;
    const recentCommits = githubMetrics.recentCommits || [];

    return (
        <div className="reports-page">
            {/* Breadcrumb */}
            <div className="reports-breadcrumb">
                <button onClick={() => navigate('/')}>Portfolio</button>
                <span>›</span>
                <span className="reports-breadcrumb-current">Reports & Analytics</span>
            </div>

            {/* Hero */}
            <div className="reports-hero">
                <div className="reports-hero-content">
                    <div>
                        <h1>Delivery Analytics</h1>
                        <p>Portfolio-level KPIs, project health, and Agentic OS activity overview.</p>
                    </div>
                    <button className="reports-new-btn" onClick={() => navigate('/new-project')}>
                        + New Project
                    </button>
                </div>
            </div>

            <div className="reports-body">

                {/* ── KPI Row ── */}
                <div className="reports-kpis">
                    <div className="kpi-card">
                        <div className="kpi-icon" style={{ background: 'rgba(25,66,71,0.1)' }}>🗂️</div>
                        <div className="kpi-info">
                            <div className="kpi-value">{isLoading ? '—' : totalProjects}</div>
                            <div className="kpi-label">Total Projects</div>
                        </div>
                    </div>
                    <div className="kpi-card">
                        <div className="kpi-icon" style={{ background: 'rgba(82,224,129,0.12)' }}>⚡</div>
                        <div className="kpi-info">
                            <div className="kpi-value">{isLoading ? '—' : inDev}</div>
                            <div className="kpi-label">In Development</div>
                        </div>
                    </div>
                    <div className="kpi-card">
                        <div className="kpi-icon" style={{ background: 'rgba(59,130,246,0.1)' }}>💬</div>
                        <div className="kpi-info">
                            <div className="kpi-value">{isLoading ? '—' : totalConversations}</div>
                            <div className="kpi-label">Agent Messages</div>
                        </div>
                    </div>
                    <div className="kpi-card">
                        <div className="kpi-icon" style={{ background: 'rgba(168,85,247,0.1)' }}>📄</div>
                        <div className="kpi-info">
                            <div className="kpi-value">{isLoading ? '—' : totalArtifacts}</div>
                            <div className="kpi-label">Artifacts Generated</div>
                        </div>
                    </div>
                    <div className="kpi-card">
                        <div className="kpi-icon" style={{ background: 'rgba(16,185,129,0.1)' }}>✅</div>
                        <div className="kpi-info">
                            <div className="kpi-value">{isLoading ? '—' : completedStages}</div>
                            <div className="kpi-label">Stages Completed</div>
                        </div>
                    </div>
                    <div className="kpi-card">
                        <div className="kpi-icon" style={{ background: 'rgba(220,38,38,0.1)' }}>🚨</div>
                        <div className="kpi-info">
                            <div className="kpi-value" style={{ color: atRisk > 0 ? '#dc2626' : 'var(--text-primary)' }}>
                                {isLoading ? '—' : atRisk}
                            </div>
                            <div className="kpi-label">At Risk</div>
                        </div>
                    </div>
                </div>

                {/* ── Main Grid ── */}
                <div className="reports-grid">

                    {/* Stage Distribution */}
                    <div className="report-card">
                        <div className="report-card-header">
                            <h3>Stage Distribution</h3>
                            <span className="report-badge">Live</span>
                        </div>
                        <div className="report-card-body">
                            {isLoading ? (
                                <div className="report-empty">Loading...</div>
                            ) : stageBreakdown.length === 0 ? (
                                <div className="report-empty">No projects yet. <button onClick={() => navigate('/new-project')}>Create one →</button></div>
                            ) : (
                                <div className="stage-bars">
                                    {stageBreakdown.map(({ stage, label, count, color, pct }) => (
                                        <div key={stage} className="stage-bar-row">
                                            <div className="stage-bar-label">
                                                <span className="stage-dot" style={{ background: color }}></span>
                                                {label}
                                            </div>
                                            <div className="stage-bar-track">
                                                <div className="stage-bar-fill" style={{ width: `${pct}%`, background: color }}></div>
                                            </div>
                                            <div className="stage-bar-count">{count}</div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Stage Cycle Times */}
                    <div className="report-card">
                        <div className="report-card-header">
                            <h3>Stage Cycle Times</h3>
                            <span className="report-badge">Live</span>
                        </div>
                        <div className="report-card-body">
                            {isLoading ? (
                                <div className="report-empty">Loading...</div>
                            ) : stageCycleTimes.length === 0 ? (
                                <div className="report-empty">No completed stages yet.</div>
                            ) : (
                                <div className="cycle-times-list">
                                    {stageCycleTimes.map(({ stage, avgHours, minHours, maxHours, completions }) => (
                                        <div key={stage} className="cycle-time-row">
                                            <div className="cycle-stage">
                                                <span className="stage-dot" style={{ background: STAGE_COLORS[stage] || '#9ca3af' }}></span>
                                                {STAGE_LABELS[stage] || stage}
                                            </div>
                                            <div className="cycle-stats">
                                                <div className="cycle-stat">
                                                    <span className="cycle-value">{formatDuration(avgHours)}</span>
                                                    <span className="cycle-label">avg</span>
                                                </div>
                                                <div className="cycle-stat">
                                                    <span className="cycle-value">{formatDuration(minHours)}</span>
                                                    <span className="cycle-label">min</span>
                                                </div>
                                                <div className="cycle-stat">
                                                    <span className="cycle-value">{formatDuration(maxHours)}</span>
                                                    <span className="cycle-label">max</span>
                                                </div>
                                                <div className="cycle-stat">
                                                    <span className="cycle-value">{completions}</span>
                                                    <span className="cycle-label">done</span>
                                                </div>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Agent Activity by Stage */}
                    <div className="report-card">
                        <div className="report-card-header">
                            <h3>Agent Activity</h3>
                            <span className="report-badge">Live</span>
                        </div>
                        <div className="report-card-body">
                            {isLoading ? (
                                <div className="report-empty">Loading...</div>
                            ) : !convMetrics.byStage || Object.keys(convMetrics.byStage).length === 0 ? (
                                <div className="report-empty">No conversations yet.</div>
                            ) : (
                                <div className="activity-breakdown">
                                    <div className="activity-section">
                                        <div className="activity-title">Messages by Stage</div>
                                        {Object.entries(convMetrics.byStage).map(([stage, count]) => (
                                            <div key={stage} className="activity-row">
                                                <span className="activity-label">
                                                    <span className="stage-dot" style={{ background: STAGE_COLORS[stage] || '#9ca3af' }}></span>
                                                    {STAGE_LABELS[stage] || stage}
                                                </span>
                                                <span className="activity-value">{count}</span>
                                            </div>
                                        ))}
                                    </div>
                                    {convMetrics.byRole && (
                                        <div className="activity-section">
                                            <div className="activity-title">Messages by Role</div>
                                            {Object.entries(convMetrics.byRole).map(([role, count]) => (
                                                <div key={role} className="activity-row">
                                                    <span className="activity-label">
                                                        {role === 'user' ? '👤 User' : '🤖 Agent'}
                                                    </span>
                                                    <span className="activity-value">{count}</span>
                                                </div>
                                            ))}
                                        </div>
                                    )}
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Top Active Projects */}
                    <div className="report-card">
                        <div className="report-card-header">
                            <h3>Most Active Projects</h3>
                            <span className="report-badge">Live</span>
                        </div>
                        <div className="report-card-body">
                            {isLoading ? (
                                <div className="report-empty">Loading...</div>
                            ) : topProjects.length === 0 ? (
                                <div className="report-empty">No activity yet.</div>
                            ) : (
                                <div className="top-projects-list">
                                    {topProjects.map((proj, idx) => (
                                        <div
                                            key={proj.projectId}
                                            className="top-project-row"
                                            onClick={() => navigate(`/projects/${proj.projectId}`)}
                                        >
                                            <span className="top-rank">#{idx + 1}</span>
                                            <div className="top-project-info">
                                                <span className="top-project-name">{proj.projectName}</span>
                                                <span className="top-project-stage">
                                                    {STAGE_LABELS[proj.currentStage] || proj.currentStage}
                                                </span>
                                            </div>
                                            <div className="top-project-stats">
                                                <span className="top-msg-count">{proj.messageCount} msgs</span>
                                                {proj.lastActivity && (
                                                    <span className="top-last-activity">
                                                        Last: {formatDate(proj.lastActivity)}
                                                    </span>
                                                )}
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Jira Metrics */}
                    <div className="report-card">
                        <div className="report-card-header">
                            <h3>Jira Backlog</h3>
                            <span className="report-badge">Live</span>
                        </div>
                        <div className="report-card-body">
                            {isLoading ? (
                                <div className="report-empty">Loading...</div>
                            ) : totalTickets === 0 ? (
                                <div className="report-empty">No Jira tickets found.</div>
                            ) : (
                                <div className="jira-metrics">
                                    <div className="jira-total">
                                        <span className="jira-total-value">{totalTickets}</span>
                                        <span className="jira-total-label">Total Tickets</span>
                                    </div>
                                    <div className="jira-status-grid">
                                        <div className="jira-status-item">
                                            <span className="status-icon todo">📋</span>
                                            <span className="status-count">{ticketsByStatus.todo || 0}</span>
                                            <span className="status-label">To Do</span>
                                        </div>
                                        <div className="jira-status-item">
                                            <span className="status-icon progress">🔄</span>
                                            <span className="status-count">{ticketsByStatus.in_progress || 0}</span>
                                            <span className="status-label">In Progress</span>
                                        </div>
                                        <div className="jira-status-item">
                                            <span className="status-icon review">👀</span>
                                            <span className="status-count">{ticketsByStatus.in_review || 0}</span>
                                            <span className="status-label">In Review</span>
                                        </div>
                                        <div className="jira-status-item">
                                            <span className="status-icon done">✅</span>
                                            <span className="status-count">{ticketsByStatus.done || 0}</span>
                                            <span className="status-label">Done</span>
                                        </div>
                                    </div>
                                </div>
                            )}
                        </div>
                    </div>

                    {/* GitHub Metrics */}
                    <div className="report-card">
                        <div className="report-card-header">
                            <h3>GitHub Activity</h3>
                            <span className="report-badge">Live</span>
                        </div>
                        <div className="report-card-body">
                            {isLoading ? (
                                <div className="report-empty">Loading...</div>
                            ) : totalCommits === 0 ? (
                                <div className="report-empty">No GitHub commits found.</div>
                            ) : (
                                <div className="github-metrics">
                                    <div className="github-summary">
                                        <span className="github-icon">📦</span>
                                        <span className="github-total">{totalCommits} commits</span>
                                    </div>
                                    {recentCommits.length > 0 && (
                                        <div className="commits-list">
                                            <div className="commits-title">Recent Commits</div>
                                            {recentCommits.slice(0, 5).map((commit, idx) => (
                                                <div key={idx} className="commit-row">
                                                    <span className="commit-sha">{commit.sha}</span>
                                                    <span className="commit-message">{commit.message}</span>
                                                    <span className="commit-author">{commit.author}</span>
                                                </div>
                                            ))}
                                        </div>
                                    )}
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Projects Table */}
                    <div className="report-card full-width">
                        <div className="report-card-header">
                            <h3>All Projects</h3>
                            <span className="report-badge">Live</span>
                        </div>
                        <div className="report-card-body">
                            {projectsLoading ? (
                                <div className="report-empty">Loading...</div>
                            ) : !projects?.length ? (
                                <div className="report-empty">No projects found.</div>
                            ) : (
                                <table className="projects-table">
                                    <thead>
                                        <tr>
                                            <th>Project</th>
                                            <th>Owner</th>
                                            <th>Stage</th>
                                            <th>Start</th>
                                            <th>Timeline</th>
                                            <th>Delivery %</th>
                                            <th>Deadline</th>
                                            <th></th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {projects.map(p => {
                                            const tl = getTimelineInsight(p.details);
                                            const prog = getStageProgress(p.details);
                                            const urgencyColor = timelineStatusColor(tl.status);
                                            return (
                                            <tr key={p.id} onClick={() => navigate(`/projects/${p.id}`)} className="project-row">
                                                <td className="project-name-cell">
                                                    <span className="project-name">{p.details?.projectName || p.id}</span>
                                                    <span className="project-id-hint">{p.id.substring(0, 8)}...</span>
                                                </td>
                                                <td>{p.details?.projectOwner || '—'}</td>
                                                <td>
                                                    <span className="stage-pill" style={{
                                                        background: `${STAGE_COLORS[p.details?.currentStage] || '#9ca3af'}18`,
                                                        color: STAGE_COLORS[p.details?.currentStage] || '#9ca3af',
                                                    }}>
                                                        {STAGE_LABELS[p.details?.currentStage] || p.details?.currentStage}
                                                    </span>
                                                </td>
                                                <td>{formatDate(p.details?.projectStartDate)}</td>
                                                <td>
                                                    {p.details?.timelineToComplete
                                                        ? (typeof p.details.timelineToComplete === 'number'
                                                            ? `${p.details.timelineToComplete} wks`
                                                            : p.details.timelineToComplete)
                                                        : '—'}
                                                </td>
                                                <td>
                                                    <div className="rpt-prog-wrap">
                                                        <div className="rpt-prog-track">
                                                            <div className="rpt-prog-fill" style={{ width: `${prog.pct}%` }} />
                                                        </div>
                                                        <span className="rpt-prog-label">{prog.label}</span>
                                                    </div>
                                                </td>
                                                <td>
                                                    {tl.status === 'no_data' ? <span style={{color:'var(--text-tertiary)'}}>—</span> : (
                                                        <span className="rpt-urgency-badge" style={{
                                                            color: urgencyColor,
                                                            background: `${urgencyColor}12`,
                                                            border: `1px solid ${urgencyColor}30`,
                                                        }}>
                                                            {tl.status === 'overdue' ? '🚨' : tl.status === 'critical' ? '⚠️' : '🗓️'} {tl.label}
                                                        </span>
                                                    )}
                                                </td>
                                                <td>
                                                    <button className="table-open-btn" onClick={(e) => { e.stopPropagation(); navigate(`/projects/${p.id}`); }}>
                                                        Open →
                                                    </button>
                                                </td>
                                            </tr>
                                            );
                                        })}
                                    </tbody>
                                </table>
                            )}
                        </div>
                    </div>

                </div>
            </div>
        </div>
    );
};
