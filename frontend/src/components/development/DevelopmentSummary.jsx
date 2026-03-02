import React from 'react';
import { useTickets } from '../../hooks/useTickets';
import KanbanBoard from './KanbanBoard';
import EnvironmentSetup from './EnvironmentSetup';
import { useDevelopment } from '../../hooks/useDevelopment';
import { Loader } from '../common/Loader';
import { ErrorMessage } from '../common/ErrorMessage';
import { useToast } from '../common/Toast';
import { useOutletContext } from 'react-router-dom';
import './DevelopmentSummary.css';

const StatCard = ({ label, value, icon, color }) => (
  <div className="stat-card" style={{ borderLeftColor: color }}>
    <div className="stat-icon">{icon}</div>
    <div className="stat-content">
      <span className="stat-value">{value}</span>
      <span className="stat-label">{label}</span>
    </div>
  </div>
);

const DevelopmentSummary = ({ projectId, selectedTicketId, onSelectTicket }) => {
  const { kanbanData, stats, loading: ticketsLoading, error: ticketsError, updating, refetch: refetchTickets, moveTicket } = useTickets(projectId);
  const { status, loading: devLoading, deployToOrg, deploying, checkoutTicketBranch, raisePR, refetch: refetchStatus, initializeEnvironment } = useDevelopment(projectId);
  const { toast, confirm } = useToast();
  const [deployErrors, setDeployErrors] = React.useState(null);
  const [prLoading, setPrLoading] = React.useState(false);
  const [runTests, setRunTests] = React.useState(false);

  // When a ticket is selected, automatically switch to its feature branch
  React.useEffect(() => {
    if (selectedTicketId) {
      checkoutTicketBranch(selectedTicketId)
        .then(() => refetchStatus())
        .catch(console.error);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedTicketId]);

  const handleTicketSelect = async (ticketId) => {
    if (onSelectTicket) onSelectTicket(ticketId);
    setDeployErrors(null);
    
    // Auto status movement logic: If ticket is in 'todo', move to 'in_progress'
    if (kanbanData) {
      for (const col of kanbanData.columns) {
        if (col.status === 'todo') {
          const t = col.tickets.find(tk => tk.ticketId === ticketId);
          if (t) {
            await moveTicket(ticketId, 'in_progress');
            break;
          }
        }
      }
    }
  };

  const activeBranchTicketId = status?.current_branch?.startsWith('feature/') ? status.current_branch.replace('feature/', '') : null;
  const effectiveTicketId = selectedTicketId || activeBranchTicketId;

  const handleDeploy = async () => {
    try {
      setDeployErrors(null);
      const confirmed = await confirm({
        title: 'Deploy to Salesforce',
        message: `Deploy all ready components to the SFDX Org?${runTests ? '\n\nNote: Running local tests can take a significant amount of time.' : ''}`,
        confirmText: 'Deploy',
        cancelText: 'Cancel',
        variant: 'primary'
      });
      if (!confirmed) return;

      const res = await deployToOrg(null, runTests, false);
      if (res.success) {
        toast.success(res.message);
        refetchStatus(); // Refresh to get updated pr_enabled state
      } else {
        setDeployErrors(res.errors || [res.message]);
      }
    } catch(err) {
      setDeployErrors(["Deployment failed due to network or server error: " + err.message]);
    }
  };

  const handleRaisePR = async () => {
    try {
      const confirmed = await confirm({
        title: 'Create Pull Request',
        message: `Create a Pull Request for ${effectiveTicketId} from feature branch to main?`,
        confirmText: 'Create PR',
        cancelText: 'Cancel',
        variant: 'primary'
      });
      if (!confirmed) return;

      setPrLoading(true);
      const res = await raisePR();
      toast.success(res.message);

      // Auto status movement logic: Move ticket to 'in_review'
      if (effectiveTicketId) {
         await moveTicket(effectiveTicketId, 'in_review');
      }

      refetchStatus(); // Refresh to update pr_enabled state after PR
    } catch (err) {
      toast.error("Failed to raise PR: " + err.message);
    } finally {
      setPrLoading(false);
    }
  };

  if (ticketsLoading) {
    return <Loader text="Loading development tickets..." />;
  }

  if (ticketsError) {
    return <ErrorMessage error={ticketsError} onRetry={refetchTickets} />;
  }

  const isEnvReady = status?.status === 'ready';

  return (
    <div className="development-summary">
      <div className="summary-header">
        <h2>Development Progress</h2>
        <div className="header-actions">
          {status?.pr_enabled && effectiveTicketId && (
            <button
               className="primary-btn complete-btn"
               onClick={handleRaisePR}
               disabled={prLoading || updating}
            >
              {prLoading ? 'Creating PR...' : '📤 Raise PR'}
            </button>
          )}
          <button 
             className="primary-btn deploy-btn" 
             onClick={handleDeploy} 
             disabled={deploying || !isEnvReady || updating || !status?.org_authorized || (!effectiveTicketId && status?.current_branch === 'main')}
             title={!isEnvReady || !status?.org_authorized ? "Environment not fully ready or org not authorized" : (!effectiveTicketId && status?.current_branch === 'main' ? "Select a ticket first" : "Deploy components")}
          >
            {deploying ? 'Deploying...' : '🚀 Deploy to Org'}
          </button>
          <div className="run-tests-toggle" style={{ display: 'flex', alignItems: 'center', marginLeft: '10px', marginRight: '10px'}}>
             <input
               type="checkbox"
               id="runTestsToggle"
               checked={runTests}
               onChange={(e) => setRunTests(e.target.checked)}
               disabled={deploying || updating}
             />
             <label htmlFor="runTestsToggle" style={{marginLeft: '5px', fontSize: '0.9rem', cursor: 'pointer'}}>Run Tests</label>
          </div>
          <button className="refresh-btn" onClick={refetchTickets} disabled={updating}>
            🔄 Refresh
          </button>
        </div>
      </div>

      <EnvironmentSetup 
        projectId={projectId} 
        status={status}
        loading={devLoading}
        initializeEnvironment={initializeEnvironment}
      />

      {deployErrors && deployErrors.length > 0 && (
        <div className="deployment-error-box">
          <h4>⚠️ Deployment Failed</h4>
          <p className="deployment-error-hint">Copy these errors and ask the agent to fix them:</p>
          <pre className="deployment-error-trace">
            {deployErrors.join('\n')}
          </pre>
          <button className="text-btn text-danger" onClick={() => setDeployErrors(null)}>Dismiss</button>
        </div>
      )}

      {stats && (
        <div className="stats-grid">
          <StatCard label="Total Tickets" value={stats.total} icon="📊" color="#6366f1" />
          <StatCard label="To Do" value={stats.todo} icon="📋" color="#94a3b8" />
          <StatCard label="In Progress" value={stats.inProgress} icon="🔄" color="#f59e0b" />
          <StatCard label="Done" value={stats.done} icon="✅" color="#10b981" />
        </div>
      )}

      <div className="kanban-container">
        <KanbanBoard
          kanbanData={kanbanData}
          onMoveTicket={moveTicket}
          updating={updating}
          selectedTicketId={selectedTicketId}
          onSelectTicket={handleTicketSelect}
        />
      </div>

      {stats && stats.total === 0 && (
        <div className="no-tickets-message">
          <p>No tickets have been created yet.</p>
          <p className="hint">Tickets are created during the Solution Design phase.</p>
        </div>
      )}
    </div>
  );
};

export default DevelopmentSummary;
