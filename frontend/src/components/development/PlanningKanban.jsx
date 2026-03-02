import React from 'react';
import { useTickets } from '../../hooks/useTickets';
import KanbanBoard from './KanbanBoard';
import { Loader } from '../common/Loader';
import { ErrorMessage } from '../common/ErrorMessage';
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

const PlanningKanban = ({ projectId }) => {
  const { kanbanData, stats, loading: ticketsLoading, error: ticketsError, refetch: refetchTickets, moveTicket } = useTickets(projectId);

  if (ticketsLoading) {
    return <Loader text="Loading sprint backlog..." />;
  }

  if (ticketsError) {
    return <ErrorMessage error={ticketsError} onRetry={refetchTickets} />;
  }

  return (
    <div className="development-summary">
      <div className="summary-header">
        <h2>Sprint Backlog Review</h2>
        <div className="header-actions">
          <button className="refresh-btn" onClick={refetchTickets}>
            🔄 Refresh
          </button>
        </div>
      </div>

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
          updating={false}
          selectedTicketId={null}
          onSelectTicket={() => {}}
        />
      </div>

      {stats && stats.total === 0 && (
        <div className="no-tickets-message">
          <p>No tickets have been created yet.</p>
          <p className="hint">Tickets are generated from the solution design during the planning phase.</p>
        </div>
      )}
    </div>
  );
};

export default PlanningKanban;
