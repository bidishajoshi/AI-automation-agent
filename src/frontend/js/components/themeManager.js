/**
 * Theme Manager - Light/Dark theme switching with persistence
 */

export class ThemeManager {
  constructor() {
    this.storageKey = 'devpulse_theme';
    this._bound = false;
    let savedTheme = null;
    try {
      savedTheme = localStorage.getItem(this.storageKey);
    } catch {
      // LocalStorage disabled or blocked in restricted contexts
    }
    if (savedTheme === 'light' || savedTheme === 'dark') {
      this.currentTheme = savedTheme;
    } else if (
      typeof window !== 'undefined' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-color-scheme: light)').matches
    ) {
      this.currentTheme = 'light';
    } else {
      this.currentTheme = 'dark';
    }
  }

  init() {
    this.applyTheme(this.currentTheme);
    const toggleBtn = typeof document !== 'undefined' ? document.getElementById('themeToggleBtn') : null;
    if (toggleBtn && !this._bound) {
      this._bound = true;
      toggleBtn.addEventListener('click', () => this.toggleTheme());
    }
  }

  toggleTheme() {
    this.currentTheme = this.currentTheme === 'dark' ? 'light' : 'dark';
    this.applyTheme(this.currentTheme);
    try {
      localStorage.setItem(this.storageKey, this.currentTheme);
    } catch {
      // LocalStorage disabled or in private browsing
    }
  }

  applyTheme(theme) {
    const safeTheme = theme === 'light' ? 'light' : 'dark';
    this.currentTheme = safeTheme;
    if (typeof document === 'undefined') return;
    if (document.body) {
      document.body.setAttribute('data-theme', safeTheme);
    }
    const metaTheme = document.querySelector('meta[name="theme-color"]');
    if (metaTheme) {
      metaTheme.setAttribute('content', safeTheme === 'dark' ? '#0f172a' : '#f8fafc');
    }

    const toggleBtn = document.getElementById('themeToggleBtn');
    if (toggleBtn) {
      const nextTheme = safeTheme === 'dark' ? 'light' : 'dark';
      toggleBtn.setAttribute('aria-label', `Switch to ${nextTheme} theme`);
      toggleBtn.setAttribute('aria-pressed', safeTheme === 'light' ? 'true' : 'false');
      toggleBtn.setAttribute('title', `Switch to ${nextTheme === 'dark' ? 'Dark' : 'Light'} Theme`);

      const sunSvg = `<svg class="icon icon-sun" aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="5"></circle><line x1="12" y1="1" x2="12" y2="3"></line><line x1="12" y1="21" x2="12" y2="23"></line><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"></line><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"></line><line x1="1" y1="12" x2="3" y2="12"></line><line x1="21" y1="12" x2="23" y2="12"></line><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"></line><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"></line></svg>`;
      const moonSvg = `<svg class="icon icon-moon" aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path></svg>`;

      toggleBtn.innerHTML = safeTheme === 'dark' ? sunSvg : moonSvg;
    }
  }
}
