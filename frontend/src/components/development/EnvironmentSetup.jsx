import React, { useEffect } from 'react';
import { useDevelopment } from '../../hooks/useDevelopment';
import { Loader } from '../common/Loader';
import { ErrorMessage } from '../common/ErrorMessage';
import './EnvironmentSetup.css';

const EnvironmentSetup = ({ projectId, status, loading, error, initializeEnvironment, onEnvironmentReady }) => {

  // Auto-init on load if pending
  useEffect(() => {
    if (!loading && status && status.status === 'pending') {
      initializeEnvironment();
    }
  }, [loading, status, initializeEnvironment]);

  // Callback when ready
  useEffect(() => {
    if (status?.status === 'ready' && onEnvironmentReady) {
      onEnvironmentReady();
    }
  }, [status, onEnvironmentReady]);

  if (loading) {
    return <Loader text="Initializing Salesforce SFDX and Git Environment..." />;
  }

  if (error) {
    return (
      <div className="environment-setup-container">
        <h3>Environment Setup Failed</h3>
        <ErrorMessage error={error} onRetry={initializeEnvironment} />
      </div>
    );
  }

  if (!status) return null;

  return (
    <div className="environment-setup-container">
      <h3>🚀 Development Environment</h3>

      <div className="status-grid">
        <div className={`status-item ${status.git_initialized ? 'ready' : 'pending'}`}>
          <div className="status-icon">{status.git_initialized ? '✅' : '⏳'}</div>
          <div>
            <strong>Git Repository</strong>
            <p>{status.git_initialized ? 'Initialized' : 'Pending'}</p>
          </div>
        </div>

        <div className={`status-item ${status.sfdx_initialized ? 'ready' : 'pending'}`}>
          <div className="status-icon">{status.sfdx_initialized ? '✅' : '⏳'}</div>
          <div>
            <strong>SFDX Project</strong>
            <p>{status.sfdx_initialized ? 'Initialized' : 'Pending'}</p>
          </div>
        </div>

        <div className={`status-item ${status.org_authorized ? 'ready' : 'warning'}`}>
          <div className="status-icon">{status.org_authorized ? '✅' : '⚠️'}</div>
          <div>
            <strong>Salesforce Org</strong>
            <p>{status.org_authorized ? 'Authorized' : 'Not Configured'}</p>
          </div>
        </div>
      </div>

      <div className="branch-info">
        <span className="branch-label">Current Branch:</span>
        <code className="branch-name">{status.current_branch}</code>
      </div>

      {status.status !== 'ready' && (
        <button 
          className="primary-btn mt-4" 
          onClick={initializeEnvironment}
          disabled={loading}
        >
          {loading ? 'Initializing...' : 'Retry Initialization'}
        </button>
      )}
    </div>
  );
};

export default EnvironmentSetup;
