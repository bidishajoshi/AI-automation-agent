/**
 * Analytics and Telemetry Component
 */

import { escapeHTML } from '../utils/dom.js';
import { formatDate } from '../utils/formatters.js';

export class Analytics {
  constructor() {
    this.historyTableBody = document.getElementById('historyTableBody');
  }

  renderHistory(historyEntries) {
    if (!this.historyTableBody) return;
    this.historyTableBody.innerHTML = '';

    const entries = Array.isArray(historyEntries) ? historyEntries : [];
    if (entries.length === 0) {
      const row = document.createElement('tr');
      row.innerHTML = '<td colspan="6" style="text-align:center; color: var(--text-muted); padding: 2rem;">No commit history recorded yet.</td>';
      this.historyTableBody.appendChild(row);
      return;
    }

    entries.forEach(entry => {
      if (!entry || typeof entry !== 'object') return;
      const row = document.createElement('tr');
      const rawTimestamp = entry.timestamp || 'N/A';
      const timestamp = escapeHTML(formatDate(rawTimestamp));
      const rawTimestampEscaped = escapeHTML(rawTimestamp);
      const category = escapeHTML(entry.category || 'GENERAL');
      const description = escapeHTML(entry.description || '');
      const filePath = escapeHTML(entry.filePath || '');
      const rawHash = entry.commitHash != null ? String(entry.commitHash).trim() : '';
      const commitHash = escapeHTML(rawHash ? rawHash.substring(0, 7) : 'pending');

      row.innerHTML = `
        <td title="${rawTimestampEscaped}">${timestamp}</td>
        <td><span class="badge">${category}</span></td>
        <td>${description}</td>
        <td><code>${filePath}</code></td>
        <td><span style="color: var(--success); font-weight:600;">PASSED</span></td>
        <td><code>${commitHash}</code></td>
      `;
      this.historyTableBody.appendChild(row);
    });
  }
}
