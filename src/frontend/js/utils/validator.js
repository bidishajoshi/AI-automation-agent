/**
 * Validator Utilities - Form and payload input validation
 */

export const sanitizeInput = (text) => {
  if (typeof text !== 'string') return '';
  return text.replace(/[\u0000-\u001F\u007F<>]/g, '').trim();
};

export const validateTaskInput = (data) => {
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    return {
      isValid: false,
      errors: { form: 'Input payload must be a non-null object' }
    };
  }

  const errors = {};
  const trimmedTitle = typeof data.title === 'string' ? sanitizeInput(data.title) : '';

  if (trimmedTitle.length < 5) {
    errors.title = 'Task title must be at least 5 characters long';
  } else if (trimmedTitle.length > 200) {
    errors.title = 'Task title must be at most 200 characters long';
  }

  const validCategories = [
    'RESPONSIVE_CSS',
    'ACCESSIBILITY',
    'ERROR_HANDLING',
    'UI_POLISH',
    'OPTIMIZATION',
    'BUG_FIX'
  ];

  const normalizedCategory = typeof data.category === 'string' ? data.category.trim().toUpperCase() : '';
  if (!normalizedCategory || !validCategories.includes(normalizedCategory)) {
    errors.category = 'Invalid task category selected';
  }

  const validPriorities = ['HIGH', 'MEDIUM', 'LOW'];
  const normalizedPriority = typeof data.priority === 'string' ? data.priority.trim().toUpperCase() : '';
  if (!normalizedPriority || !validPriorities.includes(normalizedPriority)) {
    errors.priority = 'Invalid task priority';
  }

  if (data.targetFile !== undefined && data.targetFile !== null && data.targetFile !== '') {
    if (typeof data.targetFile !== 'string') {
      errors.targetFile = 'Target file path must be a string';
    } else {
      const trimmed = data.targetFile.trim();
      const hasDotSegment = trimmed.split(/[\\/]/).some(seg => /^\.+$/.test(seg));
      if (trimmed.length > 260) {
        errors.targetFile = 'Target file path must be at most 260 characters long';
      } else if (
        hasDotSegment ||
        trimmed.includes('..') ||
        /^[\\/]/.test(trimmed) ||
        /[\\/]$/.test(trimmed) ||
        /[\u0000-\u001F\u007F<>:"|?*]/.test(trimmed)
      ) {
        errors.targetFile = 'Target file path contains invalid characters or traversal sequence';
      }
    }
  }

  return {
    isValid: Object.keys(errors).length === 0,
    errors
  };
};
