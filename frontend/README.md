# Conveyor OS - Frontend

React-based frontend for the Conveyor OS platform.

## Tech Stack

- **React 19** - UI library
- **Vite 7** - Build tool & dev server
- **React Router 7** - Client-side routing
- **TanStack Query** - Data fetching & caching

## Quick Start

```bash
# Install dependencies
npm install

# Start development server
npm run dev
```

The app will be available at http://localhost:5173

## Scripts

| Script | Description |
|--------|-------------|
| `npm run dev` | Start development server |
| `npm run build` | Build for production |
| `npm run preview` | Preview production build |
| `npm run lint` | Run ESLint |

## Project Structure

```
src/
├── components/     # Reusable UI components
├── pages/          # Route pages
├── hooks/          # Custom React hooks
├── api/            # API service functions
└── styles/         # CSS/styling
```

## Environment Variables

Create `.env` if needed (currently no frontend env vars required):

```bash
# Optional: Override API URL
VITE_API_URL=http://localhost:8000/api
```

## Connecting to Backend

The frontend connects to the FastAPI backend at `http://localhost:8000/api`.

Make sure the backend is running before starting the frontend.
