/**
 * Dashboard Component - Health telemetry, counters, and card updates
 */

import { qs } from '../utils/dom.js';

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

    const healthVal = Number(metrics.health);
    const hasValidHealth = metrics.health !== undefined && Number.isFinite(healthVal);

    if (this.healthElem && hasValidHealth) {
      this.healthElem.textContent = `${healthVal}%`;
    }

    const healthTrend = qs('#cardHealth .stat-trend');
    const pillLabel = qs('#systemHealthPill .status-label');
    const pillDot = qs('#systemHealthPill .status-dot');
    if (healthTrend && hasValidHealth) {
      if (healthVal >= 100) {
        healthTrend.textContent = 'All Tests Passing';
        healthTrend.className = 'stat-trend positive';
        if (pillLabel) pillLabel.textContent = 'Autonomous Agent: Active';
        if (pillDot) pillDot.className = 'status-dot status-healthy';
      } else if (healthVal >= 80) {
        healthTrend.textContent = 'Degraded Health';
        healthTrend.className = 'stat-trend neutral';
        if (pillLabel) pillLabel.textContent = 'Autonomous Agent: Degraded';
        if (pillDot) pillDot.className = 'status-dot status-degraded';
      } else {
        healthTrend.textContent = 'Attention Required';
        healthTrend.className = 'stat-trend negative';
        if (pillLabel) pillLabel.textContent = 'Autonomous Agent: Attention';
        if (pillDot) pillDot.className = 'status-dot status-danger';
      }
    }

    const commitsVal = Number(metrics.commits);
    const targetVal = Number(metrics.target);
    if (this.commitElem && metrics.commits !== undefined && Number.isFinite(commitsVal)) {
      const safeTarget = Number.isFinite(targetVal) && targetVal > 0 ? targetVal : 4;
      this.commitElem.textContent = `${commitsVal} / ${safeTarget}`;
    }

    const a11yVal = Number(metrics.a11yScore);
    if (this.a11yElem && metrics.a11yScore !== undefined && Number.isFinite(a11yVal)) {
      this.a11yElem.textContent = `${a11yVal}%`;
    }

    const latencyVal = Number(metrics.latencyMs);
    if (this.latencyElem && metrics.latencyMs !== undefined && Number.isFinite(latencyVal)) {
      this.latencyElem.textContent = `${latencyVal}ms`;
    }
  }
}
