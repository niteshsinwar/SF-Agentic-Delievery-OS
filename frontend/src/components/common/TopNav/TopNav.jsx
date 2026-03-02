import React from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import './TopNav.css';

export const TopNav = () => {
  const navigate = useNavigate();
  const location = useLocation();

  const isActive = (path) => location.pathname === path;

  return (
    <nav className="top-nav">
      {/* Brand */}
      <div className="nav-brand" onClick={() => navigate('/')}>
        <div className="brand-logo">
          <div className="logo-icon" />
        </div>
        <div className="brand-text">
          <span className="brand-name">myridius</span>
          <span className="brand-product">Conveyor OS</span>
        </div>
      </div>

      {/* Nav Links */}
      <div className="nav-links">
        <button
          className={`nav-link ${isActive('/') ? 'active' : ''}`}
          onClick={() => navigate('/')}
        >
          Portfolio
        </button>
        <button
          className={`nav-link ${isActive('/reports') ? 'active' : ''}`}
          onClick={() => navigate('/reports')}
        >
          Reports
        </button>
        <button
          className={`nav-link ${isActive('/new-project') ? 'active' : ''}`}
          onClick={() => navigate('/new-project')}
        >
          + New Project
        </button>
      </div>

      {/* Right */}
      <div className="nav-right">
        <div className="nav-avatar" title="Profile">MR</div>
      </div>
    </nav>
  );
};
