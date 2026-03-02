import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useProject } from '../../hooks/useProject';
import { Loader } from '../../components/common/Loader';
import { ErrorMessage } from '../../components/common/ErrorMessage';
import './ProjectSettings.css';

import { SecretInput } from '../../components/common/SecretInput';

export const ProjectSettings = () => {
    const { projectId } = useParams();
    const navigate = useNavigate();
    const { project, loading, error, updateProject, updating } = useProject(projectId);

    const [formData, setFormData] = useState({
        projectName: '',
        projectOwner: '',
        timelineToComplete: '',
        projectStartDate: '',
    });

    const [integrations, setIntegrations] = useState({
        salesforce: { username: '', url: 'https://login.salesforce.com', accessToken: '' },
        git: { repositoryUrl: '', branch: 'main', pat: '' },
        jira: { host: '', projectKey: '', email: '', accessToken: '' }
    });

    const [saveError, setSaveError] = useState(null);
    const [saveSuccess, setSaveSuccess] = useState(false);

    useEffect(() => {
        if (project) {
            setFormData({
                projectName: project.projectName || '',
                projectOwner: project.projectOwner || '',
                timelineToComplete: project.timelineToComplete || '',
                projectStartDate: project.projectStartDate || '',
            });
            if (project.integrations) {
                const sf = project.integrations.salesforce || {};
                const git = project.integrations.git || {};
                const jira = project.integrations.jira || {};
                setIntegrations({
                    salesforce: {
                        username: sf.username || '',
                        url: sf.url || sf.instance_url || 'https://login.salesforce.com',
                        // Never pre-fill the token — show placeholder only
                        accessToken: '',
                    },
                    git: {
                        repositoryUrl: git.repositoryUrl || '',
                        branch: git.branch || 'main',
                        pat: '',
                    },
                    jira: {
                        host: jira.host || '',
                        projectKey: jira.projectKey || '',
                        email: jira.email || '',
                        accessToken: '',
                    },
                });
            }
        }
    }, [project]);

    const handleInputChange = (e) => {
        const { name, value } = e.target;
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
        setSaveError(null);
        setSaveSuccess(false);

        if (!formData.projectName.trim()) {
            setSaveError('Project Name is required.');
            return;
        }

        // Build integrations payload — omit empty token fields so we don't overwrite
        // existing encrypted tokens with blanks
        const sfPayload = {
            username: integrations.salesforce.username,
            url: integrations.salesforce.url,
        };
        if (integrations.salesforce.accessToken.trim()) {
            sfPayload.accessToken = integrations.salesforce.accessToken.trim();
        }

        const gitPayload = {
            repositoryUrl: integrations.git.repositoryUrl,
            branch: integrations.git.branch,
        };
        if (integrations.git.pat.trim()) {
            gitPayload.pat = integrations.git.pat.trim();
        }

        const jiraPayload = {
            host: integrations.jira.host,
            projectKey: integrations.jira.projectKey,
            email: integrations.jira.email,
        };
        if (integrations.jira.accessToken.trim()) {
            jiraPayload.accessToken = integrations.jira.accessToken.trim();
        }

        try {
            await updateProject({
                ...formData,
                integrations: {
                    salesforce: sfPayload,
                    git: gitPayload,
                    jira: jiraPayload,
                },
            });
            setSaveSuccess(true);
            // Clear token fields after save (security hygiene)
            setIntegrations(prev => ({
                salesforce: { ...prev.salesforce, accessToken: '' },
                git: { ...prev.git, pat: '' },
                jira: { ...prev.jira, accessToken: '' },
            }));
            setTimeout(() => setSaveSuccess(false), 4000);
        } catch (err) {
            setSaveError(err.message || 'Failed to save settings. Please try again.');
        }
    };

    if (loading) return <Loader fullScreen text="Loading Project Settings..." />;
    if (error) return <ErrorMessage error={error} onRetry={() => navigate(`/projects/${projectId}`)} />;
    if (!project) return <ErrorMessage error="Project not found" />;

    // Helper: is an integration "connected" = has some data stored
    const sfConnected = !!(project.integrations?.salesforce?.username || project.integrations?.salesforce?.instance_url);
    const gitConnected = !!(project.integrations?.git?.repositoryUrl);
    const jiraConnected = !!(project.integrations?.jira?.host);
    // Is token present: check encrypted versions in raw integrations
    const sfHasToken = !!(project.integrations?.salesforce?.access_token_encrypted);
    const gitHasToken = !!(project.integrations?.git?.pat_encrypted);
    const jiraHasToken = !!(project.integrations?.jira?.access_token_encrypted);

    return (
        <div className="project-settings-page">
            {/* Breadcrumb */}
            <div className="ps-breadcrumb">
                <button onClick={() => navigate('/')}>Dashboard</button>
                <span className="ps-breadcrumb-sep">/</span>
                <button onClick={() => navigate(`/projects/${projectId}`)}>{project.projectName}</button>
                <span className="ps-breadcrumb-sep">/</span>
                <span className="ps-breadcrumb-current">Settings</span>
            </div>

            <div className="ps-layout">
                {/* Sidebar */}
                <div className="ps-sidebar">
                    <div className="ps-sidebar-title">Settings</div>
                    <div className="ps-nav-items">
                        <div className="ps-nav-item active">
                            <span className="ps-nav-icon">
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <circle cx="12" cy="12" r="3"/>
                                    <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>
                                </svg>
                            </span>
                            General
                        </div>
                        <div className="ps-nav-item">
                            <span className="ps-nav-icon">
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <path d="M18 20V10"/><path d="M12 20V4"/><path d="M6 20v-6"/>
                                </svg>
                            </span>
                            Integrations
                        </div>
                    </div>
                </div>

                {/* Main Form */}
                <div className="ps-form-area">
                    <div className="ps-form-header">
                        <h1>Project Settings</h1>
                        <p>Manage project details and integration credentials.</p>
                    </div>

                    {saveError && <div className="ps-error-banner">{saveError}</div>}
                    {saveSuccess && <div className="ps-success-banner">✅ Settings saved successfully! Token fields cleared for security.</div>}

                    <form onSubmit={handleSubmit}>
                        {/* ── Project Details ── */}
                        <div className="ps-section">
                            <div className="ps-section-header">
                                <div className="ps-section-title-group">
                                    <span className="ps-section-icon">
                                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                            <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
                                        </svg>
                                    </span>
                                    <div>
                                        <h3>Project Details</h3>
                                        <p>Basic information about this delivery engagement</p>
                                    </div>
                                </div>
                            </div>
                            <div className="ps-section-body">
                                <div className="ps-fields-grid">
                                    <div className="ps-field full-width">
                                        <label>Project Name <span className="req-star">*</span></label>
                                        <input
                                            type="text"
                                            name="projectName"
                                            value={formData.projectName}
                                            onChange={handleInputChange}
                                            placeholder="e.g. Sales Cloud Phase 2 Implementation"
                                        />
                                    </div>
                                    <div className="ps-fields-row">
                                        <div className="ps-field">
                                            <label>Delivery Lead / Owner</label>
                                            <input
                                                type="text"
                                                name="projectOwner"
                                                value={formData.projectOwner}
                                                onChange={handleInputChange}
                                                placeholder="e.g. Jane Doe"
                                            />
                                        </div>
                                        <div className="ps-field">
                                            <label>Estimated Duration <span style={{fontWeight:400,color:'var(--text-tertiary)'}}>( weeks)</span></label>
                                            <input
                                                type="number"
                                                name="timelineToComplete"
                                                value={formData.timelineToComplete}
                                                onChange={handleInputChange}
                                                placeholder="e.g. 8"
                                                min="1" max="104"
                                            />
                                        </div>
                                        <div className="ps-field">
                                            <label>Project Start Date</label>
                                            <input
                                                type="date"
                                                name="projectStartDate"
                                                value={formData.projectStartDate}
                                                onChange={handleInputChange}
                                            />
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>

                        {/* ── Integrations ── */}
                        <div className="ps-section">
                            <div className="ps-section-header">
                                <div className="ps-section-title-group">
                                    <span className="ps-section-icon">
                                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                            <path d="M18 20V10"/><path d="M12 20V4"/><path d="M6 20v-6"/>
                                        </svg>
                                    </span>
                                    <div>
                                        <h3>Integration Credentials</h3>
                                        <p>Salesforce org, Git repository, and Jira board connections — stored locally per project</p>
                                    </div>
                                </div>
                            </div>
                            <div className="ps-section-body">
                                <div className="ps-integration-cards">

                                    {/* ── Salesforce ── */}
                                    <div className="ps-integration-item">
                                        <div className="ps-integration-top">
                                            <div className="ps-integration-label">
                                                <span className="ps-integration-icon sf">SF</span>
                                                <div>
                                                    <strong>Salesforce Org</strong>
                                                    <div className="ps-integration-status">
                                                        {sfConnected
                                                            ? <><span className="status-dot green"/>Connected · {sfHasToken ? 'Token stored' : 'No token yet'}</>
                                                            : <><span className="status-dot grey"/>Not configured</>}
                                                    </div>
                                                </div>
                                            </div>
                                        </div>
                                        <div className="ps-integration-fields">
                                            <div className="ps-fields-row">
                                                <div className="ps-field">
                                                    <label>Org Username / Email</label>
                                                    <input
                                                        type="text"
                                                        placeholder="admin@myorg.salesforce.com"
                                                        value={integrations.salesforce.username}
                                                        onChange={(e) => handleIntegrationChange('salesforce', 'username', e.target.value)}
                                                    />
                                                </div>
                                                <div className="ps-field">
                                                    <label>Login URL</label>
                                                    <select
                                                        value={integrations.salesforce.url}
                                                        onChange={(e) => handleIntegrationChange('salesforce', 'url', e.target.value)}
                                                    >
                                                        <option value="https://login.salesforce.com">Production / Developer</option>
                                                        <option value="https://test.salesforce.com">Sandbox</option>
                                                    </select>
                                                </div>
                                            </div>
                                            <SecretInput
                                                label={sfHasToken ? "Access Token (leave blank to keep existing)" : "Access Token"}
                                                value={integrations.salesforce.accessToken}
                                                onChange={(e) => handleIntegrationChange('salesforce', 'accessToken', e.target.value)}
                                                placeholder={sfHasToken ? "••••••••  (stored — enter new to replace)" : "00D…  Salesforce OAuth access token"}
                                                hint="Generate via SFDX: sf org display --target-org <alias> --verbose"
                                            />
                                        </div>
                                    </div>

                                    {/* ── Git ── */}
                                    <div className="ps-integration-item">
                                        <div className="ps-integration-top">
                                            <div className="ps-integration-label">
                                                <span className="ps-integration-icon git">GH</span>
                                                <div>
                                                    <strong>Git Repository</strong>
                                                    <div className="ps-integration-status">
                                                        {gitConnected
                                                            ? <><span className="status-dot green"/>Connected · {gitHasToken ? 'PAT stored' : 'No PAT yet'}</>
                                                            : <><span className="status-dot grey"/>Not configured</>}
                                                    </div>
                                                </div>
                                            </div>
                                        </div>
                                        <div className="ps-integration-fields">
                                            <div className="ps-fields-row">
                                                <div className="ps-field">
                                                    <label>Repository URL</label>
                                                    <input
                                                        type="text"
                                                        placeholder="https://github.com/org/sf-project"
                                                        value={integrations.git.repositoryUrl}
                                                        onChange={(e) => handleIntegrationChange('git', 'repositoryUrl', e.target.value)}
                                                    />
                                                </div>
                                                <div className="ps-field">
                                                    <label>Base Branch</label>
                                                    <input
                                                        type="text"
                                                        placeholder="main"
                                                        value={integrations.git.branch}
                                                        onChange={(e) => handleIntegrationChange('git', 'branch', e.target.value)}
                                                    />
                                                </div>
                                            </div>
                                            <SecretInput
                                                label={gitHasToken ? "Personal Access Token (leave blank to keep existing)" : "Personal Access Token (PAT)"}
                                                value={integrations.git.pat}
                                                onChange={(e) => handleIntegrationChange('git', 'pat', e.target.value)}
                                                placeholder={gitHasToken ? "••••••••  (stored — enter new to replace)" : "ghp_… GitHub PAT with repo scope"}
                                                hint="GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic)"
                                            />
                                        </div>
                                    </div>

                                    {/* ── Jira ── */}
                                    <div className="ps-integration-item">
                                        <div className="ps-integration-top">
                                            <div className="ps-integration-label">
                                                <span className="ps-integration-icon jira">JR</span>
                                                <div>
                                                    <strong>Jira Agile Board</strong>
                                                    <div className="ps-integration-status">
                                                        {jiraConnected
                                                            ? <><span className="status-dot green"/>Connected · {jiraHasToken ? 'Token stored' : 'No token yet'}</>
                                                            : <><span className="status-dot grey"/>Not configured</>}
                                                    </div>
                                                </div>
                                            </div>
                                        </div>
                                        <div className="ps-integration-fields">
                                            <div className="ps-fields-row">
                                                <div className="ps-field">
                                                    <label>Jira Host URL</label>
                                                    <input
                                                        type="text"
                                                        placeholder="https://mycompany.atlassian.net"
                                                        value={integrations.jira.host}
                                                        onChange={(e) => handleIntegrationChange('jira', 'host', e.target.value)}
                                                    />
                                                </div>
                                                <div className="ps-field">
                                                    <label>Project Key</label>
                                                    <input
                                                        type="text"
                                                        placeholder="SFDC"
                                                        value={integrations.jira.projectKey}
                                                        onChange={(e) => handleIntegrationChange('jira', 'projectKey', e.target.value)}
                                                    />
                                                </div>
                                            </div>
                                            <div className="ps-field full-width">
                                                <label>Jira Account Email</label>
                                                <input
                                                    type="email"
                                                    placeholder="your-email@company.com"
                                                    value={integrations.jira.email}
                                                    onChange={(e) => handleIntegrationChange('jira', 'email', e.target.value)}
                                                />
                                            </div>
                                            <SecretInput
                                                label={jiraHasToken ? "API Token (leave blank to keep existing)" : "Jira API Token"}
                                                value={integrations.jira.accessToken}
                                                onChange={(e) => handleIntegrationChange('jira', 'accessToken', e.target.value)}
                                                placeholder={jiraHasToken ? "••••••••  (stored — enter new to replace)" : "Atlassian API token from id.atlassian.com"}
                                                hint="Required for Jira API authentication. Generate at id.atlassian.com"
                                            />
                                        </div>
                                    </div>

                                </div>
                            </div>
                        </div>

                        {/* Footer */}
                        <div className="ps-footer">
                            <div className="ps-footer-hint">
                                <span className="ps-hint-icon">
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                        <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
                                        <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
                                    </svg>
                                </span>
                                All tokens are encrypted at rest and stored locally in your project workspace.
                            </div>
                            <div className="ps-footer-actions">
                                <button
                                    type="button"
                                    className="ps-cancel-btn"
                                    onClick={() => navigate(`/projects/${projectId}`)}
                                    disabled={updating}
                                >
                                    Cancel
                                </button>
                                <button type="submit" className="ps-submit-btn" disabled={updating}>
                                    {updating ? 'Saving...' : 'Save Changes'}
                                </button>
                            </div>
                        </div>
                    </form>
                </div>
            </div>
        </div>
    );
};
