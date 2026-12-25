/**
 * API Client - Safe data fetching with automatic retry and local mock fallback
 */

export class ApiClient {

  async fetchWithTimeout(url, options = {}, timeoutMs = 2000) {
    const safeTimeout = Number.isFinite(timeoutMs) && timeoutMs > 0 ? timeoutMs : 2000;
    const externalSignal = options && options.signal ? options.signal : null;
    if (externalSignal && externalSignal.aborted) {
      throw new Error('Request aborted');
    }
    const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    const onExternalAbort = controller && externalSignal ? () => controller.abort() : null;
    if (onExternalAbort) {
      externalSignal.addEventListener('abort', onExternalAbort, { once: true });
    }
    const timer = controller ? setTimeout(() => controller.abort(), safeTimeout) : null;
    try {
      const fetchOpts = controller ? { ...options, signal: controller.signal } : options;
      return await fetch(url, fetchOpts);
    } finally {
      if (timer) clearTimeout(timer);
      if (onExternalAbort) externalSignal.removeEventListener('abort', onExternalAbort);
    }
  }

  _parseRetryAfterMs(headerValue) {
    if (headerValue === null || headerValue === undefined) return null;
    const raw = String(headerValue).trim();
    if (!raw) return null;
    const seconds = Number(raw);
    if (Number.isFinite(seconds)) {
      return seconds > 0 ? seconds * 1000 : null;
    }
    const targetMs = Date.parse(raw);
    if (Number.isFinite(targetMs)) {
      const deltaMs = targetMs - Date.now();
      return deltaMs > 0 ? deltaMs : null;
    }
    return null;
  }

  async fetchWithRetry(url, options = {}, maxRetries = 2, delayMs = 500) {
    const safeOptions = options && typeof options === 'object' ? options : {};
    const { timeoutMs: customTimeoutMs, ...requestOptions } = safeOptions;
    const timeoutMs = Number.isFinite(customTimeoutMs) && customTimeoutMs > 0
      ? Math.min(customTimeoutMs, 30000)
      : 2000;
    const method = (requestOptions.method ? String(requestOptions.method) : 'GET').toUpperCase();
    const canRetryMethod = method === 'GET' || method === 'HEAD';
    const safeMaxRetries = Number.isFinite(maxRetries) ? maxRetries : 2;
    const retries = canRetryMethod ? Math.max(0, Math.min(safeMaxRetries, 5)) : 0;
    const baseDelay = Number.isFinite(delayMs) ? Math.max(10, Math.min(delayMs, 5000)) : 500;

    for (let attempt = 0; attempt <= retries; attempt++) {
      let waitMs = Math.min(baseDelay * Math.pow(2, attempt), 5000);
      try {
        const response = await this.fetchWithTimeout(url, requestOptions, timeoutMs);
        const isTransient = response.status === 408 || response.status === 429 || response.status >= 500;
        if (response.ok || !isTransient) {
          return response;
        }
        const rawRetryAfter =
          response.headers && typeof response.headers.get === 'function'
            ? response.headers.get('Retry-After')
            : null;
        const retryAfterMs = this._parseRetryAfterMs(rawRetryAfter);
        if (Number.isFinite(retryAfterMs) && retryAfterMs > 0) {
          waitMs = Math.max(baseDelay, Math.min(retryAfterMs, 5000));
        }
        if (attempt === retries) throw new Error(`HTTP ${response.status}`);
      } catch (err) {
        if ((requestOptions.signal && requestOptions.signal.aborted) || attempt === retries) {
          throw err;
        }
      }
      await new Promise(r => setTimeout(r, waitMs));
    }
  }

  constructor(baseUrl = '') {
    this.baseUrl = baseUrl;
    this.mockTasks = [
      {
        id: 'task-1',
        title: 'Optimize CSS responsive breakpoints for mobile viewport (<480px)',
        category: 'RESPONSIVE_CSS',
        priority: 'HIGH',
        status: 'DONE',
        targetFile: 'src/frontend/css/responsive.css',
        createdAt: '2026-11-20T10:00:00Z',
        updatedAt: '2026-11-20T10:15:00Z'
      },
      {
        id: 'task-2',
        title: 'Add ARIA attributes and focus ring styling to modal dialog',
        category: 'ACCESSIBILITY',
        priority: 'HIGH',
        status: 'DONE',
        targetFile: 'src/frontend/index.html',
        createdAt: '2026-11-20T11:00:00Z',
        updatedAt: '2026-11-20T11:20:00Z'
      },
      {
        id: 'task-3',
        title: 'Add defensive null-check guards in DOM selector helper functions',
        category: 'ERROR_HANDLING',
        priority: 'MEDIUM',
        status: 'IN_PROGRESS',
        targetFile: 'src/frontend/js/utils/dom.js',
        createdAt: '2026-11-20T12:00:00Z',
        updatedAt: '2026-11-20T12:05:00Z'
      },
      {
        id: 'task-4',
        title: 'Implement debounce on global search input to reduce DOM redraws',
        category: 'OPTIMIZATION',
        priority: 'LOW',
        status: 'TODO',
        targetFile: 'src/frontend/js/app.js',
        createdAt: '2026-11-20T13:00:00Z',
        updatedAt: '2026-11-20T13:00:00Z'
      }
    ];
  }

  _isPlainObject(value) {
    return Boolean(value && typeof value === 'object' && !Array.isArray(value));
  }

  async getTasks(filters = {}) {
    const cleanFilters = this._isPlainObject(filters) ? filters : {};
    const status = typeof cleanFilters.status === 'string' ? cleanFilters.status.trim().toUpperCase() : '';
    const priority = typeof cleanFilters.priority === 'string' ? cleanFilters.priority.trim().toUpperCase() : '';
    const q = typeof cleanFilters.q === 'string' ? cleanFilters.q.trim() : '';

    const params = new URLSearchParams();
    if (status && status !== 'ALL') params.set('status', status);
    if (priority && priority !== 'ALL') params.set('priority', priority);
    if (q) params.set('q', q);
    const queryStr = params.toString();
    const url = queryStr ? `${this.baseUrl}/api/tasks?${queryStr}` : `${this.baseUrl}/api/tasks`;

    try {
      const response = await this.fetchWithRetry(url, {}, 1, 300);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      if (!Array.isArray(data)) throw new Error('Invalid tasks payload');
      return data;
    } catch {
      // Fallback to filtered local mock tasks when backend is unreachable
      const normQ = q.toLowerCase();
      return this.mockTasks.filter(task => {
        if (status && status !== 'ALL' && task.status !== status) return false;
        if (priority && priority !== 'ALL' && task.priority !== priority) return false;
        if (!normQ) return true;
        return (
          (typeof task.title === 'string' && task.title.toLowerCase().includes(normQ)) ||
          (typeof task.category === 'string' && task.category.toLowerCase().includes(normQ)) ||
          (typeof task.priority === 'string' && task.priority.toLowerCase().includes(normQ)) ||
          (typeof task.targetFile === 'string' && task.targetFile.toLowerCase().includes(normQ))
        );
      });
    }
  }

  async _throwIfClientError(response) {
    if (response.status === 400 || response.status === 404 || response.status === 422) {
      let message = `HTTP ${response.status}`;
      try {
        const errBody = await response.json();
        if (errBody && errBody.error) message = errBody.error;
      } catch {
        // Keep HTTP status message if error body is non-JSON
      }
      const clientErr = new Error(message);
      clientErr.isValidationError = true;
      throw clientErr;
    }
    throw new Error(`HTTP ${response.status}`);
  }

  async createTask(taskData) {
    try {
      const response = await this.fetchWithTimeout(`${this.baseUrl}/api/tasks`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(taskData)
      });
      if (!response.ok) {
        await this._throwIfClientError(response);
      }
      const created = await response.json();
      if (!this._isPlainObject(created)) throw new Error('Invalid create task payload');
      return created;
    } catch (err) {
      if (err && err.isValidationError) {
        throw err;
      }
      // Local fallback when offline or running statically without API server
      const newTask = {
        ...(taskData && typeof taskData === 'object' ? taskData : {}),
        id: `task-${Date.now()}`,
        status: 'TODO',
        createdAt: new Date().toISOString(),
        updatedAt: new Date().toISOString()
      };
      this.mockTasks.unshift(newTask);
      return newTask;
    }
  }

  async updateTaskStatus(taskId, status) {
    const cleanId = typeof taskId === 'string' || typeof taskId === 'number' ? String(taskId).trim() : '';
    const cleanStatus = typeof status === 'string' ? status.trim().toUpperCase() : '';
    if (!cleanId || !cleanStatus) {
      const err = new Error('Task ID and status are required');
      err.isValidationError = true;
      throw err;
    }

    try {
      const encodedId = encodeURIComponent(cleanId);
      const response = await this.fetchWithTimeout(`${this.baseUrl}/api/tasks/${encodedId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: cleanStatus })
      });
      if (!response.ok) {
        await this._throwIfClientError(response);
      }
      const updated = await response.json();
      if (!this._isPlainObject(updated)) throw new Error('Invalid update task payload');
      return updated;
    } catch (err) {
      if (err && err.isValidationError) {
        throw err;
      }
      // Local fallback when offline or running statically without API server
      const existing = this.mockTasks.find(t => t.id === cleanId);
      if (existing) {
        existing.status = cleanStatus;
        existing.updatedAt = new Date().toISOString();
        return existing;
      }
      return { id: cleanId, status: cleanStatus, updatedAt: new Date().toISOString() };
    }
  }

  async getMetrics() {
    try {
      const response = await this.fetchWithRetry(`${this.baseUrl}/api/metrics`, {}, 1, 300);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      if (!this._isPlainObject(data)) {
        throw new Error('Invalid metrics payload');
      }
      return data;
    } catch {
      return {
        health: 100,
        commits: 4,
        target: 4,
        a11yScore: 98,
        latencyMs: 18
      };
    }
  }

  async getHistory(filters = {}) {
    const cleanFilters = this._isPlainObject(filters) ? filters : {};
    const parsedLimit = Number(cleanFilters.limit);
    const limit = Number.isInteger(parsedLimit) && parsedLimit > 0 ? parsedLimit : null;
    const category = typeof cleanFilters.category === 'string' ? cleanFilters.category.trim().toUpperCase() : '';
    const q = typeof cleanFilters.q === 'string' ? cleanFilters.q.trim() : '';

    const params = new URLSearchParams();
    if (limit !== null) params.set('limit', String(limit));
    if (category && category !== 'ALL') params.set('category', category);
    if (q) params.set('q', q);
    const queryStr = params.toString();
    const url = queryStr ? `${this.baseUrl}/api/history?${queryStr}` : `${this.baseUrl}/api/history`;

    try {
      const response = await this.fetchWithRetry(url, {}, 1, 300);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      if (!Array.isArray(data)) throw new Error('Invalid history payload');
      return data;
    } catch {
      const normQ = q.toLowerCase();
      let entries = [
        {
          timestamp: '2026-11-20 16:20 UTC',
          category: 'RESPONSIVE_CSS',
          description: 'Enforce minimum 44px touch targets for mobile buttons',
          filePath: 'src/frontend/css/responsive.css',
          commitHash: 'cb47af1'
        },
        {
          timestamp: '2026-11-20 16:21 UTC',
          category: 'ACCESSIBILITY',
          description: 'Add aria-expanded state to navigation toggle button',
          filePath: 'src/frontend/index.html',
          commitHash: '8544795'
        },
        {
          timestamp: '2026-11-20 16:22 UTC',
          category: 'ERROR_HANDLING',
          description: 'Add safe createElementWithAttributes helper with null-safe guards',
          filePath: 'src/frontend/js/utils/dom.js',
          commitHash: 'd2fea40'
        },
        {
          timestamp: '2026-11-20 16:23 UTC',
          category: 'ERROR_HANDLING',
          description: 'Implement fetchWithRetry utility with exponential backoff',
          filePath: 'src/frontend/js/api.js',
          commitHash: '2cae392'
        }
      ];
      if (category && category !== 'ALL') {
        entries = entries.filter(e => String(e.category || '').trim().toUpperCase() === category);
      }
      if (normQ) {
        entries = entries.filter(e =>
          [e.description, e.category, e.filePath, e.commitHash].some(
            val => typeof val === 'string' && val.toLowerCase().includes(normQ)
          )
        );
      }
      return limit !== null ? entries.slice(0, limit) : entries;
    }
  }
}
