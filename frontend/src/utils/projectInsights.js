/**
 * projectInsights.js
 * Shared utility for computing timeline urgency and stage-progress
 * from project_details data. Used in ProjectCard and Reports.
 */

const STAGE_ORDER = [
  "requirements_gathering",
  "solution_design",
  "sprint_planning",
  "development",
];

/**
 * Returns timeline urgency info given a project's details.
 * @param {object} details  – ProjectDetails object
 * @returns {{ daysTotal, daysElapsed, daysRemaining, pctElapsed, status, label }}
 *   status: 'on_track' | 'at_risk' | 'critical' | 'overdue' | 'no_data'
 */
export function getTimelineInsight(details) {
  if (!details?.projectStartDate || !details?.timelineToComplete) {
    return {
      status: "no_data",
      pctElapsed: 0,
      daysRemaining: null,
      label: "No timeline set",
    };
  }

  const start = new Date(details.projectStartDate);
  const daysTotal = Number(details.timelineToComplete) * 7;
  const end = new Date(start.getTime() + daysTotal * 86400000);
  const today = new Date();
  const daysElapsed = Math.max(0, Math.floor((today - start) / 86400000));
  const daysRemaining = Math.floor((end - today) / 86400000);
  const pctElapsed = Math.min(100, Math.round((daysElapsed / daysTotal) * 100));

  let status, label;
  if (daysRemaining < 0) {
    status = "overdue";
    label = `${Math.abs(daysRemaining)}d overdue`;
  } else if (pctElapsed >= 85) {
    status = "critical";
    label = `${daysRemaining}d left`;
  } else if (pctElapsed >= 65) {
    status = "at_risk";
    label = `${daysRemaining}d left`;
  } else {
    status = "on_track";
    label = `${daysRemaining}d left`;
  }

  return { daysTotal, daysElapsed, daysRemaining, pctElapsed, status, label };
}

/**
 * Returns stage-based progress % (0-100) and a label.
 * Each of 4 stages is worth 25%. The current incomplete stage
 * gets partial credit based on time elapsed in that stage.
 *
 * @param {object} details  – ProjectDetails object
 * @returns {{ pct: number, completedStages: number, totalStages: number, label: string }}
 */
export function getStageProgress(details) {
  if (!details?.stageHistory?.length) {
    return { pct: 0, completedStages: 0, totalStages: 4, label: "0%" };
  }

  const totalStages = STAGE_ORDER.length; // 4
  const completedStages = details.stageHistory.filter(
    (s) => s.completedAt !== null,
  ).length;

  // Each completed stage = 25%. The active (incomplete) stage gets partial credit
  // based on how much of its typical duration has elapsed (capped at 20% of 25).
  let pct = (completedStages / totalStages) * 100;

  const activeStage = details.stageHistory.find((s) => s.completedAt === null);
  if (activeStage) {
    const stageStart = new Date(activeStage.startedAt);
    const today = new Date();
    const daysInStage = Math.max(
      0,
      Math.floor((today - stageStart) / 86400000),
    );
    // Assume ~7 days per stage on average → partial credit up to 80% of 25%
    const partial = Math.min(20, (daysInStage / 7) * 25 * 0.8);
    pct = Math.min(99, Math.round(pct + partial));
  }

  return {
    pct,
    completedStages,
    totalStages,
    label: `${pct}%`,
  };
}

/** CSS color for a timeline status */
export function timelineStatusColor(status) {
  switch (status) {
    case "on_track":
      return "#16a34a"; // green
    case "at_risk":
      return "#d97706"; // amber
    case "critical":
      return "#dc2626"; // red
    case "overdue":
      return "#7c3aed"; // purple
    default:
      return "#8fa8b2"; // muted grey
  }
}
