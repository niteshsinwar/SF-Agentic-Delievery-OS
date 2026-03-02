import React, { useCallback, useState, useMemo, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useProject } from '../../hooks/useProject';
import { useFileUpload } from '../../hooks/useFileUpload';
import { useStages } from '../../hooks/useStages';
import { useStageData } from '../../hooks/useStageData';
import { downloadFile, deleteFile } from '../../api/files';
import { ErrorMessage } from '../../components/common/ErrorMessage';
import { Loader } from '../../components/common/Loader';
import { useToast } from '../../components/common/Toast';
import FileUploader from '../../components/common/FileUploader/FileUploader';
import ChatPanel from '../../components/common/ChatPanel/ChatPanel';
import { useDevelopment } from '../../hooks/useDevelopment';
import { getViewComponent } from '../../stages';
import { STAGE_ORDER, STAGE_LABELS } from '../../utils/constants';
import { getTimelineInsight, getStageProgress, timelineStatusColor } from '../../utils/projectInsights';

import './ProjectWorkspace.css';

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

const DEFAULT_VIEW = 'command_center';

const ProjectWorkspace = () => {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const { project, stageData, loading, error, approving, approveStage, refetch } = useProject(projectId);
  const { stageMap } = useStages();
  const { packageComponents, status: devStatus } = useDevelopment(projectId);
  const { toast, confirm } = useToast();

  const [viewMode, setViewMode] = useState(DEFAULT_VIEW);
  const [selectedTicketId, setSelectedTicketId] = useState(null);
  const [viewingStage, setViewingStage] = useState(null); // null = current stage

  // Sync selectedTicketId with API state on mount/refresh
  useEffect(() => {
    if (devStatus?.active_ticket && !selectedTicketId) {
      setSelectedTicketId(devStatus.active_ticket);
    }
  }, [devStatus?.active_ticket, selectedTicketId]);

  // Calculate stage indexes
  const currentStageIndex = project ? STAGE_ORDER.indexOf(project.currentStage) : -1;
  const viewingStageIndex = viewingStage ? STAGE_ORDER.indexOf(viewingStage) : currentStageIndex;
  const isViewingPastStage = viewingStage !== null && viewingStageIndex < currentStageIndex;

  // Fetch past stage data when viewing a completed stage
  const {
    inputFiles: pastInputFiles,
    outputFiles: pastOutputFiles,
    conversation: pastConversation,
    loading: pastStageLoading
  } = useStageData(projectId, viewingStage, isViewingPastStage);

  // Get current stage config from backend
  const currentStageConfig = useMemo(() => {
    if (!project?.currentStage || !stageMap) return null;
    return stageMap[project.currentStage];
  }, [project?.currentStage, stageMap]);

  // Get viewing stage config
  const viewingStageConfig = useMemo(() => {
    const stage = viewingStage || project?.currentStage;
    if (!stage || !stageMap) return null;
    return stageMap[stage];
  }, [viewingStage, project?.currentStage, stageMap]);

  // Check if current stage has multiple views
  const hasMultipleViews = currentStageConfig?.views?.length > 1;

  const handleUploadSuccess = useCallback(() => {
    refetch();
  }, [refetch]);

  const { uploadFiles, uploading, error: uploadError } = useFileUpload(
    projectId,
    project?.currentStage,
    handleUploadSuccess
  );

  const handleFileGenerated = useCallback(() => {
    refetch();
  }, [refetch]);

  const handleDeleteFile = useCallback(async (category, filename) => {
    if (!project?.currentStage) return;
    try {
      const confirmed = await confirm({
        title: 'Delete File',
        message: `Are you sure you want to delete "${filename}"?`,
        confirmText: 'Delete',
        cancelText: 'Cancel',
        variant: 'danger'
      });
      if (!confirmed) return;

      await deleteFile(projectId, project.currentStage, category, filename);
      toast.success(`File "${filename}" deleted successfully`);
      refetch();
    } catch (err) {
      console.error("Failed to delete file:", err);
      toast.error("Failed to delete file. Please try again.");
    }
  }, [projectId, project?.currentStage, refetch, confirm, toast]);

  const handleApproveStage = useCallback(async () => {
    const success = await approveStage();
    if (success) {
      setViewMode(DEFAULT_VIEW);
    }
  }, [approveStage]);

  if (loading) return <Loader fullScreen text="Loading Project Workspace..." />;
  if (error) return <ErrorMessage error={error} onRetry={refetch} />;
  if (!project) return <ErrorMessage error="Project not found" />;

  const isLastStage = currentStageIndex === STAGE_ORDER.length - 1;

  // Determine which data to show based on whether viewing past stage
  const displayStage = viewingStage || project.currentStage;
  const displayInputFiles = isViewingPastStage ? pastInputFiles : (stageData?.inputFiles || []);
  const displayOutputFiles = isViewingPastStage ? pastOutputFiles : (stageData?.outputFiles || []);
  const hasOutputs = displayOutputFiles.length > 0;

  // Get the custom view component if viewing a non-command-center view
  const customViewConfig = viewMode !== DEFAULT_VIEW ? getViewComponent(viewMode) : null;
  const CustomViewComponent = customViewConfig?.component;

  // Handle stage click - navigate to past stages (read-only)
  const handleStageClick = (stage, index) => {
    if (index < currentStageIndex) {
      // Completed stage - view in read-only mode
      setViewingStage(stage);
      setViewMode(DEFAULT_VIEW);
    } else if (index === currentStageIndex) {
      // Current stage - clear viewingStage to return to active view
      setViewingStage(null);
      setViewMode(DEFAULT_VIEW);
    }
    // Future stages are locked - do nothing
  };

  // Return to current stage
  const handleReturnToCurrent = () => {
    setViewingStage(null);
    setViewMode(DEFAULT_VIEW);
  };

  return (
    <div className="workspace-container">
      
      {/* Enterprise Header Banner */}
      <div className="workspace-banner">
        <div className="workspace-banner-content">
          <div className="breadcrumb-nav">
             <button className="text-btn" onClick={() => navigate('/')}>Dashboard</button>
             <span className="separator">/</span>
             <span className="current-page">{project.projectName}</span>
          </div>
          
          <div className="workspace-header-details">
            <div className="project-info">
              <div className="project-title-row">
                <h1>{project.projectName}</h1>
                <button
                  className="ws-settings-btn"
                  onClick={() => navigate(`/projects/${projectId}/settings`)}
                  title="Project Settings"
                >
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <circle cx="12" cy="12" r="3"/>
                    <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>
                  </svg>
                </button>
              </div>
              <div className="project-metadata-strip">
                <span className="meta-tag">Owner: {project.projectOwner || 'Unassigned'}</span>
                <span className="meta-tag">ID: {projectId.substring(0,8)}</span>
                {project.projectStartDate && (
                  <span className="meta-tag">Started: {formatDate(project.projectStartDate)}</span>
                )}
                {project.timelineToComplete && (
                  <span className="meta-tag">Timeline: {project.timelineToComplete} wks</span>
                )}
              </div>

              {/* ── Timeline Urgency + Progress inline strip ── */}
              {(() => {
                const tl = getTimelineInsight(project);
                const prog = getStageProgress(project);
                const uc = timelineStatusColor(tl.status);
                return (
                  <div className="ws-insight-strip">
                    {/* Delivery progress */}
                    <div className="ws-insight-block">
                      <div className="ws-insight-label">Delivery Progress</div>
                      <div className="ws-progress-track">
                        <div className="ws-progress-fill" style={{ width: `${prog.pct}%` }} />
                      </div>
                      <div className="ws-insight-sub">{prog.label} · {prog.completedStages}/{prog.totalStages} stages</div>
                    </div>

                    {/* Timeline urgency */}
                    {tl.status !== 'no_data' && (
                      <div className="ws-insight-block">
                        <div className="ws-insight-label">
                          {tl.status === 'overdue' ? '🚨' : tl.status === 'critical' ? '⚠️' : '🗓️'} Deadline Tracker
                        </div>
                        <div className="ws-progress-track">
                          <div className="ws-progress-fill" style={{ width: `${tl.pctElapsed}%`, background: uc }} />
                        </div>
                        <div className="ws-insight-sub" style={{ color: uc }}>
                          {tl.pctElapsed}% elapsed ·
                          <strong style={{ marginLeft: 4 }}>{tl.label}</strong>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })()}
            </div>
            
            {/* Stage Actions in Header */}
            <div className="header-actions">
               {isViewingPastStage ? (
                  <button className="primary-btn return-btn" onClick={handleReturnToCurrent}>
                    ← Return to {STAGE_LABELS[project.currentStage]}
                  </button>
                ) : isLastStage ? (
                  <div className="status-badge success-fill">
                    🎉 Project Completed
                  </div>
                ) : (
                  <button
                    className={`primary-btn approve-btn ${!hasOutputs ? 'disabled' : ''}`}
                    onClick={handleApproveStage}
                    disabled={approving || !hasOutputs}
                    title={!hasOutputs ? "Generate outputs first" : "Approve stage"}
                  >
                    {approving ? 'Approving...' : `Approve ${STAGE_LABELS[project.currentStage]}`}
                  </button>
                )}
            </div>
          </div>

          {/* SF Path / Stage Indicator - Interactive */}
          <div className="path-indicator">
            {STAGE_ORDER.map((stage, index) => {
              const isCompleted = index < currentStageIndex;
              const isActive = index === currentStageIndex;
              const isFuture = index > currentStageIndex;
              const isViewing = viewingStage === stage;
              const isClickable = isCompleted || isActive;

              return (
                <div
                  key={stage}
                  className={`path-step ${isCompleted ? 'completed' : ''} ${isActive ? 'active' : ''} ${isFuture ? 'locked' : ''} ${isViewing ? 'viewing' : ''} ${isClickable ? 'clickable' : ''}`}
                  onClick={() => handleStageClick(stage, index)}
                  title={isFuture ? 'Stage not yet reached' : isCompleted ? 'View completed stage (read-only)' : 'Current stage'}
                >
                  <div className="path-label">{STAGE_LABELS[stage]}</div>
                  {isFuture && <span className="lock-icon">🔒</span>}
                  <div className="path-chevron"></div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      <div className="workspace-body-container">
        {/* Read-Only Banner for Past Stages */}
        {isViewingPastStage && (
          <div className="read-only-banner">
            <span className="banner-icon">📋</span>
            <span className="banner-text">
              Viewing <strong>{STAGE_LABELS[viewingStage]}</strong> stage history (read-only)
            </span>
            <button className="banner-close" onClick={handleReturnToCurrent}>
              ✕ Close
            </button>
          </div>
        )}
        {/* Toggle Tabs (Shown when stage has multiple views) */}
        {hasMultipleViews && currentStageConfig?.views && (
          <div className="workspace-tabs">
            {currentStageConfig.views.map((view) => (
              <button
                key={view.id}
                className={`tab-btn ${viewMode === view.id ? 'active' : ''}`}
                onClick={() => setViewMode(view.id)}
              >
                {view.label}
              </button>
            ))}
          </div>
        )}

        {/* Main Content Area */}
        <div className="workspace-main-content">
          {CustomViewComponent && !isViewingPastStage ? (
            <div className="custom-view">
              <CustomViewComponent
                projectId={projectId}
                selectedTicketId={selectedTicketId}
                onSelectTicket={setSelectedTicketId}
              />
            </div>
          ) : (
            <div className="chat-centric-layout">
              {/* Primary Chat Window */}
              <div className="primary-chat-section">
                  {/* Active Ticket Indicator for Development Stage */}
                  {!isViewingPastStage && displayStage === 'development' && selectedTicketId && devStatus?.active_ticket_summary && (
                    <div className="active-ticket-banner">
                      <span className="ticket-icon">🎫</span>
                      <span className="ticket-id">{selectedTicketId}</span>
                      <span className="ticket-summary">{devStatus.active_ticket_summary}</span>
                      <span className="branch-tag">📂 {devStatus.current_branch}</span>
                    </div>
                  )}
                  <ChatPanel
                    key={`${projectId}-${displayStage}`}
                    projectId={projectId}
                    stage={displayStage}
                    onFileGenerated={isViewingPastStage ? undefined : handleFileGenerated}
                    inputFiles={displayInputFiles}
                    onUpload={isViewingPastStage ? undefined : uploadFiles}
                    onDeleteFile={isViewingPastStage ? undefined : (filename) => handleDeleteFile('input', filename)}
                    uploading={uploading}
                    uploadError={uploadError}
                    packageComponents={isViewingPastStage ? [] : packageComponents}
                    chatDisabled={isViewingPastStage || (displayStage === 'development' && !selectedTicketId)}
                    readOnly={isViewingPastStage}
                    historicalMessages={isViewingPastStage ? pastConversation : undefined}
                  />
              </div>

              {/* Outputs Section (below chat) */}
              <div className="outputs-section">
                <section className="dashboard-panel">
                  <div className="panel-header">
                    <h2>{isViewingPastStage ? 'Stage Outputs' : 'Generated Outputs'}</h2>
                    <span className="panel-badge highlight">{displayOutputFiles.length}</span>
                  </div>
                  <div className="panel-body">
                    {displayOutputFiles.length === 0 ? (
                      <div className="empty-panel-state">
                        <span className="empty-icon">{isViewingPastStage ? '📄' : '✨'}</span>
                        <p>{isViewingPastStage ? 'No outputs were generated in this stage.' : "Agent hasn't generated any outputs yet."}</p>
                      </div>
                    ) : (
                      <ul className="clean-file-list">
                        {displayOutputFiles.map(filename => (
                          <li key={filename} className="file-item output">
                            <div className="file-info">
                              <span className="file-icon text-success">✓</span>
                              <span className="file-name">{filename}</span>
                            </div>
                            <div className="file-actions">
                              <button
                                className="icon-btn"
                                onClick={() => downloadFile(projectId, displayStage, 'output', filename)}
                                title="Download File"
                              >
                                ⬇
                              </button>
                              {!isViewingPastStage && (
                                <button
                                  className="icon-btn delete-btn"
                                  onClick={() => handleDeleteFile('output', filename)}
                                  title="Delete File"
                                >
                                  🗑️
                                </button>
                              )}
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </section>
              </div>

            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default ProjectWorkspace;
