import React from 'react';
import { useNavigate } from 'react-router-dom';
import { getTimelineInsight, getStageProgress, timelineStatusColor } from '../../utils/projectInsights';
import './ProjectCard.css';

// Format ISO date string to readable format (e.g., "Mar 1, 2026")
const formatDate = (dateStr) => {
  if (!dateStr) return null;
  try {
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  } catch {
    return dateStr;
  }
};

export const ProjectCard = ({ project }) => {
  const navigate = useNavigate();
  const { id, details } = project;
  const name = details?.projectName || id;

  const timeline = details ? getTimelineInsight(details) : null;
  const progress = details ? getStageProgress(details) : null;

  return (
    <div className="project-card" onClick={() => navigate(`/projects/${id}`)}>

      {/* ── Header: name on top, stage badge below ── */}
      <div className="project-header">
        <div className="project-title-row">
          <div className="project-icon">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" />
            </svg>
          </div>
          <h3 className="project-name-text">{name}</h3>
          <button
            className="settings-icon-btn"
            onClick={(e) => { e.stopPropagation(); navigate(`/projects/${id}/settings`); }}
            title="Project Settings"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="3"/>
              <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>
            </svg>
          </button>
        </div>
        {details?.currentStage && (
          <div className="stage-row">
            <div className="status-badge">
              <span className="status-dot" />
              {details.currentStage.replace(/_/g, ' ')}
            </div>
          </div>
        )}
      </div>

      {/* ── Body ── */}
      <div className="project-body">
        {details ? (
          <>
            {/* Meta 2×2 grid */}
            <div className="project-meta">
              <div className="meta-item">
                <span className="meta-label">Owner</span>
                <span className="meta-value">{details.projectOwner || 'Unassigned'}</span>
              </div>
              <div className="meta-item">
                <span className="meta-label">Timeline</span>
                <span className="meta-value">
                  {details.timelineToComplete
                    ? (typeof details.timelineToComplete === 'number'
                        ? `${details.timelineToComplete} wks`
                        : details.timelineToComplete)
                    : 'TBD'}
                </span>
              </div>
              <div className="meta-item">
                <span className="meta-label">Start Date</span>
                <span className="meta-value">{formatDate(details.projectStartDate) || 'Unknown'}</span>
              </div>
              <div className="meta-item">
                <span className="meta-label">Stages Done</span>
                <span className="meta-value">
                  {progress ? `${progress.completedStages} / ${progress.totalStages}` : '—'}
                </span>
              </div>
            </div>

            {/* ── Delivery Progress ── */}
            {progress && (
              <div className="pc-progress-section">
                <div className="pc-progress-header">
                  <span className="pc-progress-label">Delivery Progress</span>
                  <span className="pc-progress-pct">{progress.label}</span>
                </div>
                <div className="pc-progress-track">
                  <div className="pc-progress-fill" style={{ width: `${progress.pct}%` }} />
                </div>
                <div className="pc-progress-hint">
                  {progress.completedStages} of {progress.totalStages} stages completed
                </div>
              </div>
            )}

            {/* ── Timeline Urgency ── */}
            {timeline && timeline.status !== 'no_data' && (
              <div className="pc-timeline-section">
                <div className="pc-timeline-header">
                  <span className="pc-timeline-label">
                    {timeline.status === 'overdue' ? '🚨' : timeline.status === 'critical' ? '⚠️' : '🗓️'}
                    {' '}Deadline Tracker
                  </span>
                  <span
                    className="pc-timeline-badge"
                    style={{
                      color: timelineStatusColor(timeline.status),
                      background: `${timelineStatusColor(timeline.status)}14`,
                      borderColor: `${timelineStatusColor(timeline.status)}30`,
                    }}
                  >
                    {timeline.label}
                  </span>
                </div>
                <div className="pc-timeline-track">
                  <div
                    className="pc-timeline-fill"
                    style={{
                      width: `${timeline.pctElapsed}%`,
                      background: timelineStatusColor(timeline.status),
                    }}
                  />
                </div>
                <div className="pc-timeline-sub">
                  {timeline.pctElapsed}% of timeline elapsed · {timeline.daysTotal}d total
                </div>
              </div>
            )}
          </>
        ) : (
          <div className="no-details-warning">
            <span>⚠</span> Cannot load project configuration details.
          </div>
        )}
      </div>

      {/* ── Footer ── */}
      <div className="project-footer">
        <div className="project-id-hint">ID: {id.substring(0, 8)}...</div>
        <button
          className="sm-btn"
          onClick={(e) => { e.stopPropagation(); navigate(`/projects/${id}`); }}
        >
          Open Workspace →
        </button>
      </div>
    </div>
  );
};
