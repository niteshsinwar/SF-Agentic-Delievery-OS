# Conveyor OS - Agentic Salesforce Delivery Platform

An AI-powered platform that automates the entire Salesforce project delivery lifecycle using specialized AI agents for each stage.

## Overview

Conveyor OS guides Salesforce projects through a structured delivery pipeline:

```
Requirements Gathering → Solution Design → Sprint Planning → Development → Deployment
```

Each stage has a specialized AI agent with domain expertise:
- **Requirements Agent**: Business Analyst mindset, captures BRDs
- **Solution Design Agent**: Salesforce Architect, creates SDDs with platform expertise
- **Sprint Planning Agent**: Scrum Master, creates dependency-ordered Jira tickets
- **Development Agent**: Expert SF Developer, implements with ARCHITECTURE.md continuity

## System Requirements

### Required Software

| Software | Version | Purpose | Installation |
|----------|---------|---------|--------------|
| **Node.js** | 18+ | Frontend runtime | [nodejs.org](https://nodejs.org/) |
| **Python** | 3.11+ | Backend runtime | [python.org](https://www.python.org/) |
| **PostgreSQL** | 14+ | Database (cloud recommended) | [Aiven](https://aiven.io/) or [Supabase](https://supabase.com/) |
| **Salesforce CLI (sf)** | Latest | Deployment to Salesforce orgs | See below |
| **Git** | 2.30+ | Version control | [git-scm.com](https://git-scm.com/) |

### Salesforce CLI Installation

The Development agent uses Salesforce CLI (`sf`) to deploy metadata to your org.

```bash
# macOS (Homebrew)
brew install sf

# Windows (npm)
npm install -g @salesforce/cli

# Linux (npm)
npm install -g @salesforce/cli

# Verify installation
sf --version
```

**Required SF CLI Plugins:**
```bash
sf plugins install @salesforce/plugin-deploy-retrieve
```

### API Keys (At least one LLM required)

| Provider | Get Key | Models |
|----------|---------|--------|
| Anthropic (Recommended) | [console.anthropic.com](https://console.anthropic.com/) | Claude Sonnet 4, Claude Opus 4.5 |
| OpenAI | [platform.openai.com](https://platform.openai.com/) | GPT-4o, GPT-4 Turbo |
| Google | [aistudio.google.com](https://aistudio.google.com/) | Gemini Pro |

## Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/conveyor-os.git
cd conveyor-os
```

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys and database URL
```

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install
```

### 4. Database Setup

Option A: **Cloud PostgreSQL (Recommended)**
- Create a PostgreSQL instance on [Aiven](https://aiven.io/) or [Supabase](https://supabase.com/)
- Copy the connection URL to `backend/.env`

Option B: **Local PostgreSQL**
```bash
# Create database
createdb conveyor_os

# Set in backend/.env
DATABASE_URL=postgres://postgres:password@localhost:5432/conveyor_os
```

### 5. Run the Application

```bash
# Terminal 1: Backend
cd backend
source venv/bin/activate
uvicorn main:app --reload --port 8000

# Terminal 2: Frontend
cd frontend
npm run dev
```

**Access the application:**
- Frontend UI: http://localhost:5173
- Backend API Docs: http://localhost:8000/docs

## Configuration

### Environment Variables

Create `backend/.env` from the example:

```bash
cp backend/.env.example backend/.env
```

Required variables:

| Variable | Description | Example |
|----------|-------------|---------|
| `ANTHROPIC_API_KEY` | Claude API key | `sk-ant-api03-...` |
| `DATABASE_URL` | PostgreSQL connection string | `postgres://user:pass@host:5432/db?sslmode=require` |

Optional variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENAI_API_KEY` | OpenAI API key | - |
| `GEMINI_API_KEY` | Google Gemini API key | - |
| `DEFAULT_LLM_PROVIDER` | Default LLM to use | `anthropic` |

### Per-Project Integrations

Each project requires these integrations (configured via UI):

#### GitHub Integration
- **Repository URL**: Your SFDX project repository
- **Personal Access Token (PAT)**: With `repo` scope
- **Branch**: Default branch (usually `main`)

#### Jira Integration
- **Host**: Your Jira instance (e.g., `yourcompany.atlassian.net`)
- **Project Key**: The project key (e.g., `PROJ`)
- **Email**: Your Atlassian account email
- **API Token**: Generated from [Atlassian API tokens](https://id.atlassian.com/manage-profile/security/api-tokens)

#### Salesforce Integration
- **Username**: Your Salesforce username
- **Instance URL**: Your org URL (e.g., `https://yourorg.my.salesforce.com`)
- **Access Token**: OAuth access token or session ID

## Project Structure

```
conveyor-os/
├── backend/
│   ├── main.py                 # FastAPI entry point
│   ├── requirements.txt        # Python dependencies
│   ├── .env.example           # Environment template
│   ├── processors/            # Stage-specific agents
│   │   ├── stage_requirements_gathering/
│   │   ├── stage_solution_design/
│   │   ├── stage_sprint_planning/
│   │   └── stage_development/
│   └── services/              # Core services
│       ├── agent/             # Base agent architecture
│       ├── github/            # GitHub API service
│       ├── jira/              # Jira API service
│       └── database/          # PostgreSQL service
├── frontend/
│   ├── src/
│   │   ├── components/        # React components
│   │   ├── pages/            # Route pages
│   │   └── hooks/            # Custom hooks
│   └── package.json
└── README.md
```

## Architecture

### Agent Architecture

All stage agents extend `BaseStageAgent` with Claude Code-level capabilities:

```
BaseStageAgent
├── Context Management (token counting, auto-compaction)
├── Goal Tracking (task decomposition)
├── Smart Tools (surgical edits, cross-stage file access)
└── Session Persistence (conversation continuity)
```

### Data Flow

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   PostgreSQL    │────▶│   Backend API   │────▶│   Frontend UI   │
│   (Aiven/etc)   │     │   (FastAPI)     │     │   (React/Vite)  │
└─────────────────┘     └─────────────────┘     └─────────────────┘
         │                      │
         │                      ▼
         │              ┌─────────────────┐
         │              │   LLM APIs      │
         │              │ (Claude/GPT/etc)│
         │              └─────────────────┘
         │                      │
         ▼                      ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   GitHub API    │     │   Jira API      │     │ Salesforce API  │
│   (Code/Files)  │     │   (Tickets)     │     │   (Deployment)  │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

### Stage Pipeline

| Stage | Agent Role | Inputs | Outputs |
|-------|-----------|--------|---------|
| **Requirements** | Business Analyst | Meeting notes, emails, client docs, transcripts | BRD (Business Requirements Doc) |
| **Solution Design** | Salesforce Architect | BRD | SDD (Solution Design Doc), ERD |
| **Sprint Planning** | Scrum Master | SDD | Jira tickets (dependency-ordered) |
| **Development** | SF Developer | Individual tickets | Apex, LWC, Flows, Objects |
| **Deployment** | DevOps | Completed code | Deployed org |

### Requirements Gathering Workflow

The Requirements agent processes **unstructured documents** and synthesizes them into a structured BRD:

```
┌─────────────────────────────────────────────────────────────────┐
│                    INPUT DOCUMENTS                               │
├─────────────────────────────────────────────────────────────────┤
│  📝 Meeting Notes    📧 Email Threads    📄 Client Specs        │
│  💬 Chat Transcripts 📋 Legacy Docs      📊 Spreadsheets        │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                 REQUIREMENTS AGENT                               │
├─────────────────────────────────────────────────────────────────┤
│  1. Read ALL documents                                          │
│  2. Extract & cross-reference information                       │
│  3. Identify conflicts & gaps                                   │
│  4. Ask user to resolve ambiguities                             │
│  5. Synthesize into structured BRD                              │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                    OUTPUT: BRD                                   │
├─────────────────────────────────────────────────────────────────┤
│  • Executive Summary        • Functional Requirements           │
│  • Business Context         • Non-Functional Requirements       │
│  • Stakeholders & Users     • Data Requirements                 │
│  • Scope (In/Out)          • Integration Requirements           │
│  • Assumptions & Risks     • Open Questions                     │
└─────────────────────────────────────────────────────────────────┘
```

## Development

### Running Tests

```bash
cd backend
source venv/bin/activate
pytest
```

### Code Style

```bash
# Backend
pip install black isort
black .
isort .

# Frontend
npm run lint
```

## Deployment

### Production Considerations

1. **Database**: Use managed PostgreSQL (Aiven, Supabase, AWS RDS)
2. **Secrets**: Use environment variables or secret management (AWS Secrets Manager, HashiCorp Vault)
3. **HTTPS**: Always use HTTPS in production
4. **Rate Limiting**: Configure API rate limits

### Docker (Coming Soon)

```bash
docker-compose up
```

## Troubleshooting

### Common Issues

**"Illegal header value" error with GitHub**
- Credentials are encrypted with DATABASE_URL hash
- If you changed DATABASE_URL, re-enter GitHub credentials in the project settings

**"sf: command not found"**
- Install Salesforce CLI: `npm install -g @salesforce/cli`
- Verify: `sf --version`

**Database connection errors**
- Ensure PostgreSQL is running
- Check DATABASE_URL format includes `?sslmode=require` for cloud databases

**LLM API errors**
- Verify API key is correct in `.env`
- Check you have sufficient API credits

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit changes: `git commit -m "Add my feature"`
4. Push to branch: `git push origin feature/my-feature`
5. Open a Pull Request

## License

MIT License - see [LICENSE](LICENSE) for details.

## Support

- **Issues**: [GitHub Issues](https://github.com/your-username/conveyor-os/issues)
- **Documentation**: [Wiki](https://github.com/your-username/conveyor-os/wiki)
