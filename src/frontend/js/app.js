/**
 * Main Application Orchestrator - DevPulse
 */

import { qs, on, showToast } from './utils/dom.js';
import { validateTaskInput, sanitizeInput } from './utils/validator.js';
import { ThemeManager } from './components/themeManager.js';
import { Dashboard } from './components/dashboard.js';
import { TaskBoard } from './components/taskBoard.js';
import { Analytics } from './components/analytics.js';
import { ApiClient } from './api.js';

class App {
  constructor() {
    this.api = new ApiClient();
    this.themeManager = new ThemeManager();
    this.dashboard = new Dashboard();
    this.taskBoard = new TaskBoard(this.api);
    this.analytics = new Analytics();
    this.tasks = [];
    this.history = [];
    this._refreshSeq = 0;
  }

  async init() {
    this.themeManager.init();
    this.setupNavigation();
    this.setupModal();
    this.setupSearch();
    this.setupFilters();
    this.setupKeyboardShortcuts();
    this.taskBoard.bindInteractions(() => this.refreshData());
    this._syncViewFromHash();
    if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
      window.addEventListener('hashchange', () => this._syncViewFromHash());
    }
    await this.refreshData();
  }

  _syncViewFromHash() {
    const hashView = typeof window !== 'undefined' && window.location ? window.location.hash.replace(/^#/, '') : '';
    if (['dashboard', 'tasks', 'analytics', 'history'].includes(hashView)) {
      this._setActiveNavLink(hashView);
      this.switchView(hashView);
    }
  }

  _closeSidebar(restoreFocus = false) {
    const toggleBtn = qs('#sidebarToggle');
    const sidebar = qs('#appSidebar');
    if (sidebar && sidebar.classList.contains('sidebar-open')) {
      sidebar.classList.remove('sidebar-open');
      if (toggleBtn) {
        toggleBtn.setAttribute('aria-expanded', 'false');
        if (restoreFocus && typeof toggleBtn.focus === 'function') toggleBtn.focus();
      }
    }
  }

  _setActiveNavLink(view) {
    const navLinks = document.querySelectorAll('.nav-link');
    navLinks.forEach(l => {
      const isMatch = l.dataset && l.dataset.view === view;
      l.classList.toggle('active', isMatch);
      if (isMatch) l.setAttribute('aria-current', 'page');
      else l.removeAttribute('aria-current');
    });
  }

  setupNavigation() {
    // Sidebar responsive toggle
    const toggleBtn = qs('#sidebarToggle');
    const sidebar = qs('#appSidebar');
    const backdrop = qs('#sidebarBackdrop');

    if (toggleBtn && sidebar) {
      on(toggleBtn, 'click', () => {
        const isOpen = sidebar.classList.toggle('sidebar-open');
        toggleBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
      });
    }

    if (backdrop) {
      on(backdrop, 'click', () => this._closeSidebar(false));
    }

    // View switching
    const navLinks = document.querySelectorAll('.nav-link');
    navLinks.forEach(link => {
      on(link, 'click', (e) => {
        e.preventDefault();
        const view = link.dataset.view;
        this._setActiveNavLink(view);
        this.switchView(view);
        if (typeof window !== 'undefined' && window.history && typeof window.history.replaceState === 'function') {
          window.history.replaceState(null, '', `#${view}`);
        }
        this._closeSidebar(false);
      });
    });

    const refreshBtn = qs('#refreshDataBtn');
    if (refreshBtn) {
      on(refreshBtn, 'click', async () => {
        refreshBtn.disabled = true;
        try {
          await this.refreshData();
          showToast('Data synced with cloud agent');
        } catch {
          showToast('Failed to sync telemetry data', 'error');
        } finally {
          refreshBtn.disabled = false;
        }
      });
    }
  }

  switchView(view) {
    const dashboardSection = qs('#dashboardSection');
    const historySection = qs('#historySection');
    const mainContent = qs('#mainContent');

    if (view === 'dashboard' || view === 'tasks') {
      if (dashboardSection) {
        dashboardSection.style.display = 'block';
        dashboardSection.classList.add('active');
      }
      if (historySection) {
        historySection.style.display = 'none';
        historySection.classList.remove('active');
      }
      if (view === 'tasks') {
        const kanban = qs('#kanbanContainer');
        if (kanban && typeof kanban.scrollIntoView === 'function') {
          const reduceMotion =
            typeof window !== 'undefined' &&
            typeof window.matchMedia === 'function' &&
            window.matchMedia('(prefers-reduced-motion: reduce)').matches;
          kanban.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
        }
      } else if (mainContent) {
        mainContent.scrollTop = 0;
      }
    } else if (view === 'history' || view === 'analytics') {
      if (dashboardSection) {
        dashboardSection.style.display = 'none';
        dashboardSection.classList.remove('active');
      }
      if (historySection) {
        historySection.style.display = 'block';
        historySection.classList.add('active');
        const historyHeading = qs('#historySection .section-title');
        if (historyHeading) {
          historyHeading.textContent = view === 'analytics'
            ? 'Analytics & Execution Telemetry'
            : 'Autonomous Execution Log';
        }
        if (mainContent) mainContent.scrollTop = 0;
        this.applyTaskFilters();
      }
    }
  }

  setupModal() {
    const openBtn = qs('#openNewTaskModalBtn');
    const closeBtn = qs('#closeModalBtn');
    const cancelBtn = qs('#cancelModalBtn');
    const modal = qs('#taskModal');
    const form = qs('#taskForm');
    const titleInput = qs('#taskTitleInput');
    const titleError = qs('#titleError');
    const targetFileInput = qs('#taskTargetFile');
    const targetFileError = qs('#targetFileError');
    const saveBtn = qs('#saveTaskBtn');

    const clearErrors = () => {
      if (titleError) titleError.textContent = '';
      if (titleInput) titleInput.removeAttribute('aria-invalid');
      if (targetFileError) targetFileError.textContent = '';
      if (targetFileInput) targetFileInput.removeAttribute('aria-invalid');
    };

    const openModal = () => {
      if (modal) {
        this._closeSidebar(false);
        clearErrors();
        modal.classList.add('open');
        modal.setAttribute('aria-hidden', 'false');
        if (titleInput) titleInput.focus();
      }
    };

    const closeModal = (restoreFocus = true) => {
      if (modal) {
        if (
          typeof document !== 'undefined' &&
          document.activeElement &&
          typeof modal.contains === 'function' &&
          modal.contains(document.activeElement) &&
          typeof document.activeElement.blur === 'function'
        ) {
          document.activeElement.blur();
        }
        modal.classList.remove('open');
        modal.setAttribute('aria-hidden', 'true');
        clearErrors();
        if (form) form.reset();
        if (restoreFocus && openBtn) openBtn.focus();
      }
    };

    this._closeTaskModal = closeModal;

    if (openBtn) on(openBtn, 'click', openModal);
    if (closeBtn) on(closeBtn, 'click', () => closeModal(true));
    if (cancelBtn) on(cancelBtn, 'click', () => closeModal(true));
    if (modal) {
      on(modal, 'click', (e) => {
        if (e.target === modal) closeModal(true);
      });
    }

    if (form) {
      on(form, 'submit', async (e) => {
        e.preventDefault();
        clearErrors();

        const categorySelect = qs('#taskCategorySelect');
        const prioritySelect = qs('#taskPrioritySelect');

        const payload = {
          title: sanitizeInput(titleInput ? titleInput.value : ''),
          category: categorySelect ? categorySelect.value : 'RESPONSIVE_CSS',
          priority: prioritySelect ? prioritySelect.value : 'MEDIUM',
          targetFile: sanitizeInput(targetFileInput ? targetFileInput.value : '')
        };

        const validation = validateTaskInput(payload);
        if (!validation.isValid) {
          const msg = validation.errors.title || validation.errors.targetFile || 'Please fill required fields';
          if (titleError && validation.errors.title) {
            titleError.textContent = validation.errors.title;
            if (titleInput) titleInput.setAttribute('aria-invalid', 'true');
          }
          if (targetFileError && validation.errors.targetFile) {
            targetFileError.textContent = validation.errors.targetFile;
            if (targetFileInput) targetFileInput.setAttribute('aria-invalid', 'true');
          }
          showToast(msg, 'error');
          return;
        }

        if (saveBtn) saveBtn.disabled = true;
        try {
          await this.api.createTask(payload);
          showToast('Task queued successfully!');
          closeModal();
          await this.refreshData();
        } catch (err) {
          const errMsg = err && err.message ? err.message : 'Unable to save task';
          if (/target\s*file/i.test(errMsg) && targetFileError) {
            targetFileError.textContent = errMsg;
            if (targetFileInput) targetFileInput.setAttribute('aria-invalid', 'true');
          } else {
            if (titleError) titleError.textContent = errMsg;
            if (titleInput) titleInput.setAttribute('aria-invalid', 'true');
          }
          showToast(errMsg, 'error');
        } finally {
          if (saveBtn) saveBtn.disabled = false;
        }
      });
    }
  }

  applyTaskFilters() {
    const searchInput = qs('#globalSearch');
    const priorityFilter = qs('#priorityFilter');
    const query = searchInput ? searchInput.value.toLowerCase().trim() : '';
    const priority = priorityFilter ? priorityFilter.value : 'ALL';

    const filteredTasks = this.tasks.filter(t => {
      if (!query) return true;
      const title = typeof t.title === 'string' ? t.title.toLowerCase() : '';
      const category = typeof t.category === 'string' ? t.category.toLowerCase() : '';
      const targetFile = typeof t.targetFile === 'string' ? t.targetFile.toLowerCase() : '';
      const taskPriority = typeof t.priority === 'string' ? t.priority.toLowerCase() : '';
      return title.includes(query) || category.includes(query) || targetFile.includes(query) || taskPriority.includes(query);
    });

    this.taskBoard.renderTasks(filteredTasks, priority);

    if (Array.isArray(this.history)) {
      const filteredHistory = !query
        ? this.history
        : this.history.filter(entry => {
            const desc = typeof entry.description === 'string' ? entry.description.toLowerCase() : '';
            const cat = typeof entry.category === 'string' ? entry.category.toLowerCase() : '';
            const filePath = typeof entry.filePath === 'string' ? entry.filePath.toLowerCase() : '';
            const hash = typeof entry.commitHash === 'string' ? entry.commitHash.toLowerCase() : '';
            return desc.includes(query) || cat.includes(query) || filePath.includes(query) || hash.includes(query);
          });
      this.analytics.renderHistory(
        filteredHistory,
        query ? 'No matching commit history entries.' : undefined
      );
    }
  }

  setupSearch() {
    const searchInput = qs('#globalSearch');
    if (searchInput) {
      let debounceTimer = null;
      on(searchInput, 'input', () => {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => this.applyTaskFilters(), 200);
      });
      on(searchInput, 'search', () => {
        clearTimeout(debounceTimer);
        this.applyTaskFilters();
      });
    }
  }

  setupKeyboardShortcuts() {
    document.addEventListener('keydown', (e) => {
      const activeEl = document.activeElement;
      const activeTag = activeEl ? activeEl.tagName : '';
      const isEditable = activeTag === 'INPUT' || activeTag === 'TEXTAREA' || activeTag === 'SELECT' || (activeEl && activeEl.isContentEditable);
      const modal = qs('#taskModal');
      const isModalOpen = Boolean(modal && modal.classList.contains('open'));

      if (e.key === 'Tab' && isModalOpen) {
        const focusable = Array.from(
          modal.querySelectorAll('button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')
        );
        if (focusable.length > 0) {
          const first = focusable[0];
          const last = focusable[focusable.length - 1];
          if (e.shiftKey && (activeEl === first || !modal.contains(activeEl))) {
            e.preventDefault();
            last.focus();
          } else if (!e.shiftKey && (activeEl === last || !modal.contains(activeEl))) {
            e.preventDefault();
            first.focus();
          }
        }
        return;
      }

      if (e.key === 'Escape') {
        if (isModalOpen) {
          if (typeof this._closeTaskModal === 'function') {
            this._closeTaskModal(true);
          } else {
            modal.classList.remove('open');
            modal.setAttribute('aria-hidden', 'true');
          }
        } else if (activeEl && activeEl.id === 'globalSearch' && activeEl.value) {
          e.preventDefault();
          activeEl.value = '';
          this.applyTaskFilters();
        }
        this._closeSidebar(true);
      } else if (e.key === '/' && !isEditable && !isModalOpen) {
        const search = qs('#globalSearch');
        if (search && search.offsetParent !== null) {
          e.preventDefault();
          search.focus();
        }
      }
    });
  }

  setupFilters() {
    const priorityFilter = qs('#priorityFilter');
    if (priorityFilter) {
      on(priorityFilter, 'change', () => this.applyTaskFilters());
    }
  }

  async refreshData() {
    const reqSeq = ++this._refreshSeq;
    try {
      const [tasks, metrics, history] = await Promise.all([
        this.api.getTasks(),
        this.api.getMetrics(),
        this.api.getHistory()
      ]);
      if (reqSeq !== this._refreshSeq) {
        return;
      }
      this.tasks = Array.isArray(tasks) ? tasks : [];
      this.history = Array.isArray(history) ? history : [];
      this.applyTaskFilters();
      this.dashboard.updateMetrics(metrics);
    } catch (err) {
      if (reqSeq !== this._refreshSeq) {
        return;
      }
      console.error('Data refresh failed:', err);
      showToast('Failed to refresh dashboard data', 'error');
    }
  }
}

// Bootstrap application on DOM ready
document.addEventListener('DOMContentLoaded', () => {
  const app = new App();
  app.init().catch(err => console.error('App init error:', err));
});
