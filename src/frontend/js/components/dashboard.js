/**
 * Dashboard Component - Health telemetry, counters, and card updates
 */

import { qs } from '../utils/dom.js';

const HEALTH_TIERS = [
  { min: 100, trend: 'All Tests Passing', trendClass: 'stat-trend positive', pill: 'Autonomous Agent: Active', dotClass: 'status-dot status-healthy' },
  { min: 80, trend: 'Degraded Health', trendClass: 'stat-trend neutral', pill: 'Autonomous Agent: Degraded', dotClass: 'status-dot status-degraded' },
  { min: 0, trend: 'Attention Required', trendClass: 'stat-trend negative', pill: 'Autonomous Agent: Attention', dotClass: 'status-dot status-danger' }
];

const parseFiniteMetric = (value) => {
  if (typeof value === 'number') {
    return Number.isFinite(value) ? value : null;
  }
  if (typeof value === 'string' && value.trim() !== '') {
    const num = Number(value);
    return Number.isFinite(num) ? num : null;
  }
  return null;
};

export class Dashboard {
  constructor() {
    this.healthElem = qs('#systemHealthVal');
    this.commitElem = qs('#dailyCommitVal');
    this.a11yElem = qs('#a11yScoreVal');
    this.latencyElem = qs('#uiLatencyVal');
  }

  updateMetrics(metrics) {
    if (!metrics || typeof metrics !== 'object') {
      return;
    }

    const rawHealth = parseFiniteMetric(metrics.health);
    const hasValidHealth = rawHealth !== null;
    const healthVal = hasValidHealth ? Math.min(100, Math.max(0, rawHealth)) : 0;

    if (this.healthElem && hasValidHealth) {
      this.healthElem.textContent = `${healthVal}%`;
    }

    const healthTrend = qs('#cardHealth .stat-trend');
    const pillLabel = qs('#systemHealthPill .status-label');
    const pillDot = qs('#systemHealthPill .status-dot');
    if (healthTrend && hasValidHealth) {
      const tier = HEALTH_TIERS.find(t => healthVal >= t.min) || HEALTH_TIERS[HEALTH_TIERS.length - 1];
      healthTrend.textContent = tier.trend;
      healthTrend.className = tier.trendClass;
      if (pillLabel) pillLabel.textContent = tier.pill;
      if (pillDot) pillDot.className = tier.dotClass;
    }

    const commitsVal = parseFiniteMetric(metrics.commits);
    const targetVal = parseFiniteMetric(metrics.target);
    if (this.commitElem && commitsVal !== null) {
      const safeCommits = Math.max(0, Math.floor(commitsVal));
      const safeTarget = targetVal !== null && targetVal > 0 ? Math.floor(targetVal) : 4;
      this.commitElem.textContent = `${safeCommits} / ${safeTarget}`;
    }

    const a11yVal = parseFiniteMetric(metrics.a11yScore);
    if (this.a11yElem && a11yVal !== null) {
      const safeA11y = Math.min(100, Math.max(0, a11yVal));
      this.a11yElem.textContent = `${safeA11y}%`;
    }

    const latencyVal = parseFiniteMetric(metrics.latencyMs);
    if (this.latencyElem && latencyVal !== null) {
      const safeLatency = Math.max(0, latencyVal);
      this.latencyElem.textContent = `${safeLatency}ms`;
    }
  }
}
