import { createBrowserRouter } from 'react-router-dom';
import App from '../App';
import { Dashboard } from '../pages/Dashboard/Dashboard';
import ProjectWorkspace from '../pages/ProjectWorkspace/ProjectWorkspace';
import { NewProject } from '../pages/NewProject/NewProject';
import { Reports } from '../pages/Reports/Reports';
import { ProjectSettings } from '../pages/ProjectSettings/ProjectSettings';
import { ErrorBoundary } from '../components/common/ErrorBoundary';

// Create the router configuration
const router = createBrowserRouter([
  {
    path: '/',
    element: <App />,
    errorElement: <ErrorBoundary><div style={{padding: '2rem'}}>Page Not Found or Failed to Load Route</div></ErrorBoundary>,
    children: [
      {
        index: true,
        element: <Dashboard />,
      },
      {
        path: 'new-project',
        element: <NewProject />
      },
      {
        path: 'reports',
        element: <Reports />
      },
      {
        path: 'projects/:projectId',
        element: <ProjectWorkspace />,
      },
      {
        path: 'projects/:projectId/settings',
        element: <ProjectSettings />,
      },
    ],
  },
]);

export default router;
