import React from 'react';
import './KanbanBoard.css';

const STATUS_CONFIG = {
  todo: { label: 'To Do', color: '#e2e8f0', icon: '📋' },
  in_progress: { label: 'In Progress', color: '#fef3c7', icon: '🔄' },
  in_review: { label: 'In Review', color: '#dbeafe', icon: '👀' },
  done: { label: 'Done', color: '#d1fae5', icon: '✅' },
};

const PRIORITY_COLORS = {
  low: '#94a3b8',
  medium: '#3b82f6',
  high: '#f59e0b',
  critical: '#ef4444',
};

const TicketCard = ({ ticket, isSelected, onClick }) => {
  const handleDragStart = (e) => {
    e.dataTransfer.setData('ticketId', ticket.ticketId);
    e.dataTransfer.setData('currentStatus', ticket.status);
  };

  return (
    <div 
      className={`ticket-card ${isSelected ? 'selected' : ''}`} 
      draggable 
      onDragStart={handleDragStart}
      onClick={() => onClick(ticket.ticketId)}
    >
      <div className="ticket-header">
        <span className="ticket-id">{ticket.ticketId}</span>
        <span
          className="ticket-priority"
          style={{ backgroundColor: PRIORITY_COLORS[ticket.priority] }}
        >
          {ticket.priority}
        </span>
      </div>
      <h4 className="ticket-title">{ticket.title}</h4>
      {ticket.description && (
        <p className="ticket-description">{ticket.description.slice(0, 80)}...</p>
      )}
      <div className="ticket-footer">
        <div className="ticket-labels">
          {ticket.labels?.slice(0, 2).map((label) => (
            <span key={label} className="ticket-label">{label}</span>
          ))}
        </div>
        {ticket.storyPoints && (
          <span className="ticket-points">{ticket.storyPoints} pts</span>
        )}
      </div>
    </div>
  );
};

const KanbanColumn = ({ status, tickets, onDrop, selectedTicketId, onSelectTicket }) => {
  const config = STATUS_CONFIG[status];

  const handleDragOver = (e) => {
    e.preventDefault();
    e.currentTarget.classList.add('drag-over');
  };

  const handleDragLeave = (e) => {
    e.currentTarget.classList.remove('drag-over');
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.currentTarget.classList.remove('drag-over');
    const ticketId = e.dataTransfer.getData('ticketId');
    const currentStatus = e.dataTransfer.getData('currentStatus');
    if (currentStatus !== status) {
      onDrop(ticketId, status);
    }
  };

  return (
    <div
      className="kanban-column"
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
    >
      <div className="column-header" style={{ backgroundColor: config.color }}>
        <span className="column-icon">{config.icon}</span>
        <span className="column-title">{config.label}</span>
        <span className="column-count">{tickets.length}</span>
      </div>
      <div className="column-content">
        {tickets.map((ticket) => (
          <TicketCard 
            key={ticket.ticketId} 
            ticket={ticket} 
            isSelected={ticket.ticketId === selectedTicketId}
            onClick={onSelectTicket}
          />
        ))}
        {tickets.length === 0 && <div className="empty-column">No tickets</div>}
      </div>
    </div>
  );
};

const KanbanBoard = ({ kanbanData, onMoveTicket, updating, selectedTicketId, onSelectTicket }) => {
  if (!kanbanData) {
    return <div className="kanban-empty">No tickets available</div>;
  }

  return (
    <div className={`kanban-board ${updating ? 'updating' : ''}`}>
      {kanbanData.columns.map((column) => (
        <KanbanColumn
          key={column.status}
          status={column.status}
          tickets={column.tickets}
          onDrop={onMoveTicket}
          selectedTicketId={selectedTicketId}
          onSelectTicket={onSelectTicket}
        />
      ))}
    </div>
  );
};

export default KanbanBoard;
