/**
 * DOM Helper Utilities - Safe DOM manipulation & query wrappers
 */

export const qs = (selector, parent = document) => {
  if (!parent || typeof parent.querySelector !== 'function') return null;
  return parent.querySelector(selector);
};

export const qsa = (selector, parent = document) => {
  if (!parent || typeof parent.querySelectorAll !== 'function') return [];
  return Array.from(parent.querySelectorAll(selector));
};

export const on = (element, event, handler, options = {}) => {
  if (!element || typeof element.addEventListener !== 'function') return;
  element.addEventListener(event, handler, options);
};

export const escapeHTML = (str) => {
  if (str === null || str === undefined) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
};

export const showToast = (message, type = 'success', duration = 3000) => {
  const container = qs('#toastContainer');
  if (!container || typeof document === 'undefined' || typeof document.createElement !== 'function') return;

  while (container.children && container.children.length >= 5) {
    const oldest = container.children[0];
    if (oldest && typeof oldest.remove === 'function') oldest.remove();
    else break;
  }

  const allowedTypes = ['success', 'error', 'info', 'warning'];
  const safeType = allowedTypes.includes(type) ? type : 'info';
  const toast = document.createElement('div');
  toast.className = `toast toast-${safeType}`;
  toast.setAttribute('role', 'status');
  toast.title = 'Click to dismiss';
  toast.textContent = message == null ? '' : String(message);

  let dismissed = false;
  let autoTimer = null;
  const dismissToast = () => {
    if (dismissed) return;
    dismissed = true;
    if (autoTimer) clearTimeout(autoTimer);
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(10px)';
    setTimeout(() => {
      if (typeof toast.remove === 'function') toast.remove();
    }, 250);
  };

  on(toast, 'click', dismissToast);
  container.appendChild(toast);

  const safeDuration = Number.isFinite(duration) && duration > 0 ? duration : 3000;
  autoTimer = setTimeout(dismissToast, safeDuration);
};

export const createElementWithAttributes = (tag, attributes = {}, children = []) => {
  if (typeof tag !== 'string' || !tag.trim()) {
    throw new TypeError('Tag name must be a non-empty string');
  }
  const el = document.createElement(tag.trim());
  if (attributes && typeof attributes === 'object') {
    Object.entries(attributes).forEach(([key, val]) => {
      if (val === undefined || val === null) return;
      const lowerKey = key.toLowerCase();
      if (/^on/i.test(key) || lowerKey === 'innerhtml' || lowerKey === 'outerhtml') return;
      if (key === 'className') el.className = String(val);
      else if (key === 'textContent') el.textContent = String(val);
      else el.setAttribute(key, String(val));
    });
  }
  if (Array.isArray(children)) {
    children.forEach(child => {
      const isDomNode = typeof Node !== 'undefined'
        ? child instanceof Node
        : Boolean(child && typeof child === 'object' && 'nodeType' in child);
      if (typeof child === 'string') el.appendChild(document.createTextNode(child));
      else if (isDomNode) el.appendChild(child);
    });
  }
  return el;
};
