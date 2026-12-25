/**
 * Formatters - Formatting helpers for metrics, dates, and badges
 */

export const formatDate = (isoString) => {
  if (isoString === null || isoString === undefined || typeof isoString === 'boolean') return 'N/A';
  const clean = typeof isoString === 'string' ? isoString.trim() : isoString;
  if (clean === '') return 'N/A';
  try {
    const d = new Date(clean);
    if (Number.isNaN(d.getTime())) return String(clean);
    return d.toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  } catch {
    return String(clean);
  }
};

export const formatCategory = (category) => {
  const map = {
    RESPONSIVE_CSS: { label: 'CSS / Responsive', class: 'cat-responsive' },
    ACCESSIBILITY: { label: 'Accessibility', class: 'cat-a11y' },
    ERROR_HANDLING: { label: 'Error Handling', class: 'cat-error' },
    UI_POLISH: { label: 'UI Polish', class: 'cat-polish' },
    UI_IMPROVEMENT: { label: 'UI Improvement', class: 'cat-polish' },
    OPTIMIZATION: { label: 'Optimization', class: 'cat-opt' },
    BUG_FIX: { label: 'Bug Fix', class: 'cat-error' },
    TEST_EXPANSION: { label: 'Test Expansion', class: 'cat-a11y' },
    SECURITY: { label: 'Security', class: 'cat-error' },
    DOCUMENTATION: { label: 'Documentation', class: 'cat-polish' }
  };
  const key = typeof category === 'string' ? category.trim().toUpperCase() : '';
  return map[key] || { label: key || 'General', class: 'cat-polish' };
};

export const truncate = (text, maxLength = 60) => {
  if (text === null || text === undefined || text === '') return '';
  if (typeof text !== 'string' && typeof text !== 'number' && typeof text !== 'boolean') return '';
  const str = String(text);
  const limit = Number.isFinite(maxLength) && maxLength > 0 ? Math.floor(maxLength) : 60;
  return str.length > limit ? str.slice(0, limit) + '...' : str;
};

export const formatRelativeTime = (isoString) => {
  if (!isoString || typeof isoString === 'boolean') return 'just now';
  if (typeof isoString === 'string' && !isoString.trim()) return 'just now';
  try {
    const parsedMs = new Date(typeof isoString === 'string' ? isoString.trim() : isoString).getTime();
    if (Number.isNaN(parsedMs)) return 'recently';
    const diffMs = Date.now() - parsedMs;
    if (diffMs < 0) return 'just now';
    const diffSec = Math.floor(diffMs / 1000);
    if (diffSec < 60) return `${Math.max(1, diffSec)}s ago`;
    const diffMin = Math.floor(diffSec / 60);
    if (diffMin < 60) return `${diffMin}m ago`;
    const diffHr = Math.floor(diffMin / 60);
    if (diffHr < 24) return `${diffHr}h ago`;
    return `${Math.floor(diffHr / 24)}d ago`;
  } catch {
    return 'recently';
  }
};
