/**
 * Frontend Stages Module
 *
 * Provides stage configuration and view component registry.
 * Works in conjunction with the backend stage system.
 *
 * Usage:
 *   import { getViewComponent, hasCustomView } from '../stages';
 *   import { useStages } from '../hooks/useStages';
 *
 *   // Get view component for a stage view
 *   const viewConfig = getViewComponent('development_summary');
 *   if (viewConfig) {
 *     const ViewComponent = viewConfig.component;
 *     return <ViewComponent projectId={projectId} />;
 *   }
 */

export {
  getViewComponent,
  hasCustomView,
  registerView,
} from './registry';
