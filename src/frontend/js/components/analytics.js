/**
 * Analytics and Telemetry Component
 */

import { escapeHTML } from '../utils/dom.js';
import { formatDate, formatCategory } from '../utils/formatters.js';

export class Analytics {
  constructor() {
    this.historyTableBody = document.getElementById('historyTableBody');
  }

  renderHistory(historyEntries, emptyMessage = 'No commit history recorded yet.') {
    const tbody = this.historyTableBody || document.getElementById('historyTableBody');
    if (!tbody) return;
    tbody.innerHTML = '';

    const entries = Array.isArray(historyEntries) ? historyEntries : [];
    if (entries.length === 0) {
      const row = document.createElement('tr');
      const fallbackEmpty = typeof emptyMessage === 'string' && emptyMessage.trim()
        ? emptyMessage.trim()
        : 'No commit history recorded yet.';
      const safeMsg = escapeHTML(fallbackEmpty);
      row.innerHTML = `<td colspan="6" style="text-align:center; color: var(--text-muted); padding: 2rem;">${safeMsg}</td>`;
      tbody.appendChild(row);
      return;
    }

    entries.forEach(entry => {
      if (!entry || typeof entry !== 'object') return;
      const row = document.createElement('tr');
      const rawTimestamp = typeof entry.timestamp === 'string' && entry.timestamp.trim()
        ? entry.timestamp.trim()
        : 'N/A';
      const timestamp = escapeHTML(formatDate(rawTimestamp));
      const rawTimestampEscaped = escapeHTML(rawTimestamp);
      const catInfo = formatCategory(entry.category);
      const cleanDesc = typeof entry.description === 'string' ? entry.description.trim() : '';
      const descCell = cleanDesc ? escapeHTML(cleanDesc) : '<span class="muted-cell">—</span>';
      const cleanFile = typeof entry.filePath === 'string' ? entry.filePath.trim() : '';
      const fileCell = cleanFile ? `<code>${escapeHTML(cleanFile)}</code>` : '<span class="muted-cell">—</span>';
      const rawStatus = typeof entry.status === 'string' && entry.status.trim() ? entry.status.trim().toUpperCase() : 'PASSED';
      const statusClass = rawStatus === 'FAILED' ? 'status-failed' : 'status-passed';
      const rawHash = entry.commitHash != null ? String(entry.commitHash).trim() : '';
      const commitHash = escapeHTML(rawHash ? rawHash.substring(0, 7) : 'pending');

      row.innerHTML = `
        <td title="${rawTimestampEscaped}">${timestamp}</td>
        <td><span class="badge ${escapeHTML(catInfo.class)}">${escapeHTML(catInfo.label)}</span></td>
        <td>${descCell}</td>
        <td>${fileCell}</td>
        <td><span class="${statusClass}">${escapeHTML(rawStatus)}</span></td>
        <td><code>${commitHash}</code></td>
      `;
      tbody.appendChild(row);
    });
  }
}
