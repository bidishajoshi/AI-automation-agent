/**
 * Task Board (Kanban) Component
 */

import { qs, showToast, escapeHTML } from '../utils/dom.js';
import { formatCategory, formatDate, truncate } from '../utils/formatters.js';

const STAGE_ORDER = ['TODO', 'IN_PROGRESS', 'VALIDATING', 'DONE'];

export class TaskBoard {
  constructor(api) {
    this.api = api;
    this.container = qs('#kanbanContainer');
    this.pendingIds = new Set();
    this._interactionsBound = false;
    this.columns = {
      TODO: qs('#todoCards'),
      IN_PROGRESS: qs('#progressCards'),
      VALIDATING: qs('#validatingCards'),
      DONE: qs('#doneCards')
    };
    this.counters = {
      TODO: qs('#todoCounter'),
      IN_PROGRESS: qs('#progressCounter'),
      VALIDATING: qs('#validatingCounter'),
      DONE: qs('#doneCounter')
    };
  }

  bindInteractions(onTaskUpdated) {
    if (!this.container || this._interactionsBound) return;
    this._interactionsBound = true;

    const handleActivate = async (card) => {
      const taskId = card.dataset.taskId;
      const currentStatus = String(card.dataset.status || 'TODO').trim().toUpperCase();
      if (!taskId || this.pendingIds.has(taskId)) return;

      const idx = STAGE_ORDER.indexOf(currentStatus);
      const nextStatus = STAGE_ORDER[(idx + 1) % STAGE_ORDER.length];

      this.pendingIds.add(taskId);
      card.setAttribute('aria-busy', 'true');
      try {
        await this.api.updateTaskStatus(taskId, nextStatus);
        showToast(`Moved task to ${nextStatus.replace('_', ' ')}`);
        if (typeof onTaskUpdated === 'function') {
          await onTaskUpdated();
        }
      } catch (err) {
        const msg = err && err.message ? err.message : 'Unable to update task status';
        showToast(msg, 'error');
      } finally {
        card.removeAttribute('aria-busy');
        this.pendingIds.delete(taskId);
      }
    };

    this.container.addEventListener('click', (e) => {
      const card = e.target && typeof e.target.closest === 'function' ? e.target.closest('.task-card') : null;
      if (card) handleActivate(card);
    });

    this.container.addEventListener('keydown', (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      const card = e.target && typeof e.target.closest === 'function' ? e.target.closest('.task-card') : null;
      if (card) {
        e.preventDefault();
        handleActivate(card);
      }
    });
  }

  renderTasks(tasks, priorityFilter = 'ALL') {
    if (!Array.isArray(tasks)) {
      tasks = [];
    }

    // Reset columns
    Object.values(this.columns).forEach(col => {
      if (col) col.innerHTML = '';
    });

    const counts = { TODO: 0, IN_PROGRESS: 0, VALIDATING: 0, DONE: 0 };
    const normalizedPriority = typeof priorityFilter === 'string' ? priorityFilter.trim().toUpperCase() : 'ALL';

    const filtered = tasks.filter(task => {
      if (!task || typeof task !== 'object') return false;
      if (normalizedPriority === 'ALL') return true;
      const taskPriority = typeof task.priority === 'string' ? task.priority.trim().toUpperCase() : '';
      return taskPriority === normalizedPriority;
    });

    filtered.forEach(task => {
      const rawStatus = typeof task.status === 'string' ? task.status.trim().toUpperCase() : 'TODO';
      const status = STAGE_ORDER.includes(rawStatus) ? rawStatus : 'TODO';
      counts[status]++;

      const col = this.columns[status];
      if (!col) return;

      const card = document.createElement('div');
      card.className = 'task-card';
      const taskId = task.id != null ? String(task.id).trim() : '';
      const safeTitle = typeof task.title === 'string' && task.title.trim() ? task.title.trim() : 'Untitled Task';
      card.dataset.taskId = taskId;
      card.dataset.status = status;
      if (taskId) {
        card.tabIndex = 0;
        card.setAttribute('role', 'button');
        card.setAttribute('aria-label', `${safeTitle} (${status}), click or press Enter to advance stage`);
      }

      const catInfo = formatCategory(task.category);
      const formattedDate = escapeHTML(formatDate(task.updatedAt || task.createdAt));
      const cleanTargetFile = typeof task.targetFile === 'string' ? task.targetFile.trim() : '';
      const targetFileMarkup = cleanTargetFile
        ? `<div class="task-file"><code>${escapeHTML(truncate(cleanTargetFile, 40))}</code></div>`
        : '';
      const priorityLabel =
        typeof task.priority === 'string' && task.priority.trim() ? task.priority.trim().toUpperCase() : 'MEDIUM';

      card.innerHTML = `
        <span class="task-category ${escapeHTML(catInfo.class)}">${escapeHTML(catInfo.label)}</span>
        <h4 class="task-title">${escapeHTML(safeTitle)}</h4>
        ${targetFileMarkup}
        <div class="task-meta">
          <span>${escapeHTML(priorityLabel)} Priority</span>
          <span>${formattedDate}</span>
        </div>
      `;

      col.appendChild(card);
    });

    // Render empty state if a column has no cards
    Object.keys(this.columns).forEach(status => {
      const col = this.columns[status];
      if (col && counts[status] === 0) {
        const placeholder = document.createElement('div');
        placeholder.className = 'column-empty-state';
        placeholder.textContent = 'No tasks in this stage';
        col.appendChild(placeholder);
      }
    });

    // Update counters
    Object.keys(this.counters).forEach(status => {
      if (this.counters[status]) {
        this.counters[status].textContent = counts[status] || 0;
      }
    });
  }
}
