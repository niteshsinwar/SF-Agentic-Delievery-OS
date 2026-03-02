import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useProjects } from '../../hooks/useProjects';
import { ProjectCard } from '../../components/workspace/ProjectCard';
import { Loader } from '../../components/common/Loader';
import { ErrorMessage } from '../../components/common/ErrorMessage';
import './Dashboard.css';

export const Dashboard = () => {
    const { data: projects, isLoading, error, refetch } = useProjects();
    const navigate = useNavigate();

    // Filtering & Sorting State
    const [searchQuery, setSearchQuery] = useState('');
    const [filterStage, setFilterStage] = useState('all');
    const [sortBy, setSortBy] = useState('recent');

    const stats = useMemo(() => {
        if (!projects?.length) return { total: 0, active: 0, pending: 0, done: 0 };
        const total = projects.length;
        const active = projects.filter(p => p.details?.currentStage === 'development').length;
        const pending = projects.filter(p => p.details?.currentStage === 'requirements_gathering' || p.details?.currentStage === 'solution_design').length;
        const done = projects.filter(p => p.details?.currentStage === 'sprint_planning').length;
        return { total, active, pending, done };
    }, [projects]);

    const filteredAndSortedProjects = useMemo(() => {
        if (!projects) return [];

        let result = [...projects];

        // 1. Text Search Filter
        if (searchQuery.trim()) {
            const lowerQuery = searchQuery.toLowerCase();
            result = result.filter(p => 
                p.details?.projectName?.toLowerCase().includes(lowerQuery) ||
                p.details?.projectOwner?.toLowerCase().includes(lowerQuery) ||
                p.details?.currentStage?.toLowerCase().includes(lowerQuery) ||
                p.id.toLowerCase().includes(lowerQuery)
            );
        }

        // 2. Stage Filter
        if (filterStage !== 'all') {
            result = result.filter(p => p.details?.currentStage === filterStage);
        }

        // 3. Sorting
        result.sort((a, b) => {
            if (sortBy === 'recent') {
                // Assuming newer projects have higher IDs or a created_at field. 
                // For now, reverse order so newest is first.
                return b.id.localeCompare(a.id);
            } else if (sortBy === 'name') {
                const nameA = a.details?.projectName || '';
                const nameAString = String(nameA).toLowerCase();
                const nameB = b.details?.projectName || '';
                const nameBString = String(nameB).toLowerCase();
                return nameAString.localeCompare(nameBString);
            } else if (sortBy === 'timeline') {
                const timeA = parseInt(a.details?.estimatedDurationWeeks) || 0;
                const timeB = parseInt(b.details?.estimatedDurationWeeks) || 0;
                return timeA - timeB;
            }
            return 0;
        });

        return result;
    }, [projects, searchQuery, filterStage, sortBy]);

    return (
        <div className="dashboard-wrapper">

            {/* ── HERO ── */}
            <div className="dashboard-hero">
                <div className="dashboard-hero-content">
                    <div className="hero-text">
                        <h1>Conveyor OS</h1>
                        <p>Manage active Salesforce implementations, orchestrate AI agents, and track sprint progress.</p>
                    </div>
                    <div className="hero-actions">
                        <button className="btn-ghost" onClick={() => navigate('/reports')}>
                            📊 View Reports
                        </button>
                        <button className="btn-hero-primary" onClick={() => navigate('/new-project')}>
                            + New Project
                        </button>
                    </div>
                </div>
            </div>

            {/* ── STATS BAR (floats over hero) ── */}
            <div className="dashboard-stats-bar">
                <div className="stat-card">
                    <div className="stat-icon teal">🗂️</div>
                    <div className="stat-info">
                        <span className="stat-value">{isLoading ? '—' : stats.total}</span>
                        <span className="stat-label">Total Projects</span>
                    </div>
                </div>
                <div className="stat-card">
                    <div className="stat-icon green">⚡</div>
                    <div className="stat-info">
                        <span className="stat-value">{isLoading ? '—' : stats.active}</span>
                        <span className="stat-label">In Development</span>
                    </div>
                </div>
                <div className="stat-card">
                    <div className="stat-icon amber">🔄</div>
                    <div className="stat-info">
                        <span className="stat-value">{isLoading ? '—' : stats.pending}</span>
                        <span className="stat-label">Planning Stage</span>
                    </div>
                </div>
                <div className="stat-card">
                    <div className="stat-icon blue">✅</div>
                    <div className="stat-info">
                        <span className="stat-value">{isLoading ? '—' : stats.done}</span>
                        <span className="stat-label">Sprint Ready</span>
                    </div>
                </div>
            </div>

            {/* ── BODY ── */}
            <div className="dashboard-body">
                <div className="section-header">
                    <div className="section-title-group">
                        <h2>Active Projects ({filteredAndSortedProjects.length || 0})</h2>
                        <p>Click a project card to open the AI delivery workspace.</p>
                    </div>
                    <div className="section-controls" style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
                        <select 
                            className="search-input" 
                            style={{ width: 'auto', padding: '0.45rem 1rem' }}
                            value={filterStage}
                            onChange={(e) => setFilterStage(e.target.value)}
                        >
                            <option value="all">All Stages</option>
                            <option value="requirements_gathering">Requirements</option>
                            <option value="solution_design">Design</option>
                            <option value="sprint_planning">Planning</option>
                            <option value="development">Development</option>
                        </select>

                        <select 
                            className="search-input" 
                            style={{ width: 'auto', padding: '0.45rem 1rem' }}
                            value={sortBy}
                            onChange={(e) => setSortBy(e.target.value)}
                        >
                            <option value="recent">Sort by Recent</option>
                            <option value="name">Sort by Name</option>
                            <option value="timeline">Sort by Timeline</option>
                        </select>

                        <input 
                            type="text" 
                            placeholder="🔍  Search projects..." 
                            className="search-input" 
                            value={searchQuery}
                            onChange={(e) => setSearchQuery(e.target.value)}
                        />
                    </div>
                </div>

                {isLoading && <Loader message="Fetching your workspace projects..." />}
                {!isLoading && error && <ErrorMessage error={error} onRetry={refetch} />}

                {!isLoading && !error && projects?.length === 0 && (
                    <div className="empty-state">
                        <div className="empty-icon">🚀</div>
                        <h3>No Projects Yet</h3>
                        <p>Provision your first Agentic Delivery environment to get started.</p>
                        <button className="primary-btn" onClick={() => navigate('/new-project')}>
                            Provision First Project
                        </button>
                    </div>
                )}

                {!isLoading && !error && projects?.length > 0 && filteredAndSortedProjects.length === 0 && (
                    <div className="empty-state" style={{ padding: '3rem 2rem' }}>
                        <h3 style={{ marginTop: 0 }}>No matching projects</h3>
                        <p>No projects match your current search and filter criteria.</p>
                        <button className="btn-ghost" onClick={() => { setSearchQuery(''); setFilterStage('all'); }} style={{ color: 'var(--m-teal)', borderColor: 'var(--m-teal)' }}>
                            Clear Filters
                        </button>
                    </div>
                )}

                {!isLoading && !error && filteredAndSortedProjects.length > 0 && (
                    <div className="projects-grid">
                        {filteredAndSortedProjects.map(project => (
                            <ProjectCard key={project.id} project={project} />
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
};
