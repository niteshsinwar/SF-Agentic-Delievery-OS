import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useProjects } from '../../hooks/useProjects';
import { SecretInput } from '../../components/common/SecretInput';
import { useToast } from '../../components/common/Toast';
import './NewProject.css';

const STEPS = [
    { id: 1, label: 'Project Details', desc: 'Name, owner & timeline' },
    { id: 2, label: 'Salesforce', desc: 'Org credentials' },
    { id: 3, label: 'Git Repository', desc: 'Codebase source' },
    { id: 4, label: 'Jira Board', desc: 'Agile ticket board' },
];

export const NewProject = () => {
    const { createProject } = useProjects();
    const navigate = useNavigate();
    const { toast } = useToast();

    const [isSubmitting, setIsSubmitting] = useState(false);
    const [error, setError] = useState(null);

    const [formData, setFormData] = useState({
        projectName: '',
        projectOwner: '',
        timelineToComplete: '',   // integer (weeks) — kept as empty string for controlled input
        projectStartDate: '',
    });

    const [integrations, setIntegrations] = useState({
        salesforce: { username: '', url: 'https://login.salesforce.com' },
        git: { repositoryUrl: '', branch: 'main' },
        jira: { host: '', projectKey: '', email: '' }
    });

    const handleInputChange = (e) => {
        const { name, value } = e.target;
        // Parse timelineToComplete as a positive integer (weeks)
        if (name === 'timelineToComplete') {
            setFormData(prev => ({ ...prev, [name]: value === '' ? '' : parseInt(value, 10) || '' }));
        } else {
            setFormData(prev => ({ ...prev, [name]: value }));
        }
    };

    const handleIntegrationChange = (platform, field, value) => {
        setIntegrations(prev => ({ ...prev, [platform]: { ...prev[platform], [field]: value } }));
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setError(null);
        if (!formData.projectName.trim()) { setError("Project Name is required."); return; }

        setIsSubmitting(true);
        try {
            const newProject = await createProject({ ...formData, integrations });
            if (newProject?.project?.projectId) {
                navigate(`/projects/${newProject.project.projectId}`);
            }
        } catch (err) {
            setError(err.message || 'Failed to provision workspace. Please try again.');
        } finally {
            setIsSubmitting(false);
        }
    };

    return (
        <div className="new-project-page">
            {/* Breadcrumb */}
            <div className="np-breadcrumb">
                <button onClick={() => navigate('/')}>Portfolio</button>
                <span className="np-breadcrumb-sep">›</span>
                <span className="np-breadcrumb-current">New Project Onboarding</span>
            </div>

            <div className="np-layout">
                {/* ── Left Step Tracker ── */}
                <div className="np-stepper">
                    <div className="np-stepper-title">Onboarding Steps</div>
                    <div className="np-steps">
                        {STEPS.map((step) => (
                            <div key={step.id} className="np-step active">
                                <div className="np-step-num">{step.id}</div>
                                <div className="np-step-info">
                                    <span className="np-step-label">{step.label}</span>
                                    <span className="np-step-desc">{step.desc}</span>
                                </div>
                            </div>
                        ))}
                    </div>
                </div>

                {/* ── Right Form Area ── */}
                <div className="np-form-area">
                    <div className="np-form-header">
                        <h1>Provision Delivery Environment</h1>
                        <p>Connect your Salesforce org, Git repository, and Jira board to activate the Agentic Delivery OS.</p>
                    </div>

                    {error && <div className="np-error-banner">⚠️ {error}</div>}

                    <form onSubmit={handleSubmit}>

                        {/* ── Section 1: Project Details ── */}
                        <div className="np-section">
                            <div className="np-section-header">
                                <div className="np-section-title-group">
                                    <span className="np-section-icon">📋</span>
                                    <div>
                                        <h3>Project Details</h3>
                                        <p>Basic metadata for this delivery engagement</p>
                                    </div>
                                </div>
                                <span className="np-badge-required">Required</span>
                            </div>
                            <div className="np-section-body">
                                <div className="np-fields-grid">
                                    <div className="np-field full-width">
                                        <label>Project Name <span className="req-star">*</span></label>
                                        <input type="text" name="projectName" value={formData.projectName}
                                            onChange={handleInputChange} placeholder="e.g. Sales Cloud Phase 2 Implementation" autoFocus />
                                    </div>
                                    <div className="np-fields-row">
                                        <div className="np-field">
                                            <label>Delivery Lead / Owner</label>
                                            <input type="text" name="projectOwner" value={formData.projectOwner}
                                                onChange={handleInputChange} placeholder="e.g. Jane Doe" />
                                        </div>
                                        <div className="np-field">
                                            <label>Estimated Duration <span style={{fontWeight:400, color:'var(--text-tertiary)'}}>(weeks)</span></label>
                                            <input
                                                type="number" name="timelineToComplete"
                                                value={formData.timelineToComplete}
                                                onChange={handleInputChange}
                                                placeholder="e.g. 8"
                                                min="1"
                                                max="104" />
                                        </div>
                                        <div className="np-field">
                                            <label>Project Start Date</label>
                                            <input type="date" name="projectStartDate" value={formData.projectStartDate}
                                                onChange={handleInputChange} />
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>

                        {/* ── Section 2: Integrations ── */}
                        <div className="np-section">
                            <div className="np-section-header">
                                <div className="np-section-title-group">
                                    <span className="np-section-icon">🔌</span>
                                    <div>
                                        <h3>Core Integrations</h3>
                                        <p>Connect your Salesforce, Git, and Jira ecosystems</p>
                                    </div>
                                </div>
                                <span className="np-badge-optional">Save Now, Validate Later</span>
                            </div>
                            <div className="np-section-body">
                                <div className="np-integration-cards">

                                    {/* Salesforce */}
                                    <div className="np-integration-item">
                                        <div className="np-integration-top">
                                            <div className="np-integration-label">
                                                <span>☁️</span>
                                                <strong>Salesforce Org</strong>
                                            </div>
                                            <button type="button" className="np-auth-btn" onClick={() => toast.info('OAuth flow — coming soon')}>
                                                Authorize Org
                                            </button>
                                        </div>
                                        <div className="np-integration-fields">
                                            <div className="np-fields-row">
                                                <div className="np-field">
                                                    <label>Org Username / Email</label>
                                                    <input type="text" placeholder="admin@myorg.salesforce.com"
                                                        value={integrations.salesforce.username}
                                                        onChange={(e) => handleIntegrationChange('salesforce', 'username', e.target.value)} />
                                                </div>
                                                <div className="np-field">
                                                    <label>Login URL</label>
                                                    <select value={integrations.salesforce.url}
                                                        onChange={(e) => handleIntegrationChange('salesforce', 'url', e.target.value)}>
                                                        <option value="https://login.salesforce.com">Production / Developer</option>
                                                        <option value="https://test.salesforce.com">Sandbox</option>
                                                    </select>
                                                </div>
                                            </div>
                                            <SecretInput
                                                label="Access Token (Optional for OAuth)"
                                                value={integrations.salesforce.accessToken || ''}
                                                onChange={(e) => handleIntegrationChange('salesforce', 'accessToken', e.target.value)}
                                                placeholder="Paste SFDX access token..."
                                                hint="Leave blank if using 'Authorize Org'. To find your token manually, run: sf org display --json"
                                            />
                                        </div>
                                    </div>

                                    {/* Git */}
                                    <div className="np-integration-item">
                                        <div className="np-integration-top">
                                            <div className="np-integration-label">
                                                <span>🐙</span>
                                                <strong>Git Repository</strong>
                                            </div>
                                            <button type="button" className="np-auth-btn" onClick={() => toast.info('GitHub OAuth — coming soon')}>
                                                Connect GitHub
                                            </button>
                                        </div>
                                        <div className="np-integration-fields">
                                            <div className="np-fields-row">
                                                <div className="np-field">
                                                    <label>Repository URL</label>
                                                    <input type="text" placeholder="https://github.com/org/sf-project"
                                                        value={integrations.git.repositoryUrl}
                                                        onChange={(e) => handleIntegrationChange('git', 'repositoryUrl', e.target.value)} />
                                                </div>
                                                <div className="np-field">
                                                    <label>Base Branch</label>
                                                    <input type="text" placeholder="main"
                                                        value={integrations.git.branch}
                                                        onChange={(e) => handleIntegrationChange('git', 'branch', e.target.value)} />
                                                </div>
                                            </div>
                                            <SecretInput
                                                label="Personal Access Token (PAT)"
                                                value={integrations.git.pat || ''}
                                                onChange={(e) => handleIntegrationChange('git', 'pat', e.target.value)}
                                                placeholder="ghp_..."
                                                hint="Requires generic read/write repository scopes."
                                            />
                                        </div>
                                    </div>

                                    {/* Jira */}
                                    <div className="np-integration-item">
                                        <div className="np-integration-top">
                                            <div className="np-integration-label">
                                                <span>🎫</span>
                                                <strong>Jira Agile Board</strong>
                                            </div>
                                            <button type="button" className="np-auth-btn" onClick={() => toast.info('Jira OAuth — coming soon')}>
                                                Link Jira Board
                                            </button>
                                        </div>
                                        <div className="np-integration-fields">
                                            <div className="np-fields-row">
                                                <div className="np-field">
                                                    <label>Jira Host URL</label>
                                                    <input type="text" placeholder="https://mycompany.atlassian.net"
                                                        value={integrations.jira.host}
                                                        onChange={(e) => handleIntegrationChange('jira', 'host', e.target.value)} />
                                                </div>
                                                <div className="np-field">
                                                    <label>Project Key</label>
                                                    <input type="text" placeholder="SFDC"
                                                        value={integrations.jira.projectKey}
                                                        onChange={(e) => handleIntegrationChange('jira', 'projectKey', e.target.value)} />
                                                </div>
                                            </div>
                                            <div className="np-field full-width">
                                                <label>Jira Account Email</label>
                                                <input type="email" placeholder="your-email@company.com"
                                                    value={integrations.jira.email}
                                                    onChange={(e) => handleIntegrationChange('jira', 'email', e.target.value)} />
                                            </div>
                                            <SecretInput
                                                label="API Token"
                                                value={integrations.jira.accessToken || ''}
                                                onChange={(e) => handleIntegrationChange('jira', 'accessToken', e.target.value)}
                                                placeholder="Paste Jira API Token..."
                                                hint="Required for Jira API authentication. Generate at id.atlassian.com"
                                            />
                                        </div>
                                    </div>

                                </div>
                            </div>
                        </div>

                        {/* ── Footer Actions ── */}
                        <div className="np-footer">
                            <div className="np-footer-hint">
                                🔒 Credentials are stored locally to your workspace.
                            </div>
                            <div className="np-footer-actions">
                                <button type="button" className="np-cancel-btn" onClick={() => navigate('/')} disabled={isSubmitting}>
                                    Cancel
                                </button>
                                <button type="submit" className="np-submit-btn" disabled={isSubmitting}>
                                    {isSubmitting ? '⏳ Provisioning...' : 'Provision Workspace →'}
                                </button>
                            </div>
                        </div>

                    </form>
                </div>
            </div>
        </div>
    );
};
