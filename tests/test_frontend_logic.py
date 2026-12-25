"""
Frontend Logic & Validation Unit Tests
Ensures frontend data formatting and validation constraints are upheld.
"""

import shutil
import subprocess
import unittest
from pathlib import Path


class TestFrontendLogic(unittest.TestCase):
    def test_frontend_files_exist(self):
        base_dir = Path(__file__).resolve().parent.parent / "src" / "frontend"
        expected_files = [
            "index.html",
            "css/base.css",
            "css/layout.css",
            "css/components.css",
            "css/responsive.css",
            "js/app.js",
            "js/api.js",
            "js/utils/dom.js",
            "js/utils/formatters.js",
            "js/utils/validator.js",
            "js/components/dashboard.js",
            "js/components/taskBoard.js",
            "js/components/themeManager.js"
        ]
        for rel_path in expected_files:
            file_path = base_dir / rel_path
            self.assertTrue(file_path.exists(), f"Missing required file: {rel_path}")

    def test_validator_js_rules(self):
        validator_path = Path(__file__).resolve().parent.parent / "src" / "frontend" / "js" / "utils" / "validator.js"
        content = validator_path.read_text(encoding="utf-8")
        self.assertIn("validateTaskInput", content)
        self.assertIn("sanitizeInput", content)
        self.assertIn("Input payload must be a non-null object", content)
        self.assertIn("RESPONSIVE_CSS", content)
        self.assertIn("ACCESSIBILITY", content)
        self.assertIn("/^[\\\\/]/", content)



    def test_formatters_presence(self):
        fmt_path = Path(__file__).resolve().parent.parent / "src" / "frontend" / "js" / "utils" / "formatters.js"
        content = fmt_path.read_text(encoding="utf-8")
        self.assertIn("formatRelativeTime", content)
        self.assertIn("formatCategory", content)
        self.assertIn("Number.isNaN", content)

    def test_taskboard_escapes_interpolated_fields(self):
        board_path = Path(__file__).resolve().parent.parent / "src" / "frontend" / "js" / "components" / "taskBoard.js"
        content = board_path.read_text(encoding="utf-8")
        self.assertIn("escapeHTML(formatDate", content)
        self.assertIn("escapeHTML(catInfo.class)", content)
        self.assertIn("bindInteractions", content)
        self.assertIn("card.tabIndex = 0", content)

    def test_analytics_sanitizes_history_entries(self):
        analytics_path = Path(__file__).resolve().parent.parent / "src" / "frontend" / "js" / "components" / "analytics.js"
        content = analytics_path.read_text(encoding="utf-8")
        self.assertIn("escapeHTML", content)
        self.assertIn("Array.isArray", content)

    def test_js_runtime_validator_formatters_and_escaping(self):
        """Execute ES modules in Node to verify real runtime validation and escaping behavior."""
        node_bin = shutil.which("node")
        if not node_bin:
            return

        js_root = Path(__file__).resolve().parent.parent / "src" / "frontend" / "js"
        val_uri = (js_root / "utils" / "validator.js").as_uri()
        fmt_uri = (js_root / "utils" / "formatters.js").as_uri()
        dom_uri = (js_root / "utils" / "dom.js").as_uri()

        script = f"""
import assert from 'node:assert/strict';
import {{ validateTaskInput, sanitizeInput }} from '{val_uri}';
import {{ formatDate, formatRelativeTime, truncate, formatCategory }} from '{fmt_uri}';
import {{ escapeHTML, createElementWithAttributes, showToast }} from '{dom_uri}';

assert.equal(sanitizeInput('  <b>hi</b>  '), 'bhi/b');
assert.equal(sanitizeInput('clean\\u0000\\u0007text'), 'cleantext');
assert.equal(sanitizeInput(null), '');

const ok = validateTaskInput({{
  title: 'Improve mobile accessibility contrast',
  category: 'accessibility',
  priority: ' high ',
  targetFile: 'src/frontend/css/base.css'
}});
assert.equal(ok.isValid, true);

assert.equal(validateTaskInput(null).isValid, false);
assert.equal(validateTaskInput([]).isValid, false);
assert.equal(validateTaskInput({{ title: 'abc', category: 'ACCESSIBILITY', priority: 'HIGH' }}).isValid, false);
assert.equal(validateTaskInput({{ title: 'a\\u0000b\\u0007c', category: 'ACCESSIBILITY', priority: 'HIGH' }}).isValid, false);
assert.equal(validateTaskInput({{ title: 'a'.repeat(201), category: 'ACCESSIBILITY', priority: 'HIGH' }}).isValid, false);
assert.equal(validateTaskInput({{ title: 'Valid task title', category: 'ACCESSIBILITY', priority: 'HIGH', targetFile: '/etc/passwd' }}).isValid, false);
assert.equal(validateTaskInput({{ title: 'Valid task title', category: 'ACCESSIBILITY', priority: 'HIGH', targetFile: '../secret.env' }}).isValid, false);
assert.equal(validateTaskInput({{ title: 'Valid task title', category: 'ACCESSIBILITY', priority: 'HIGH', targetFile: '.' }}).isValid, false);
assert.equal(validateTaskInput({{ title: 'Valid task title', category: 'ACCESSIBILITY', priority: 'HIGH', targetFile: 'src/./app.js' }}).isValid, false);
assert.equal(validateTaskInput({{ title: 'Valid task title', category: 'ACCESSIBILITY', priority: 'HIGH', targetFile: '.gitignore' }}).isValid, true);
assert.equal(validateTaskInput({{ title: 'Valid task title', category: 'ACCESSIBILITY', priority: 'HIGH', targetFile: 'src/frontend/' }}).isValid, false);
assert.equal(validateTaskInput({{ title: 'Valid task title', category: 'ACCESSIBILITY', priority: 'HIGH', targetFile: 'src/bad\\u0000file.js' }}).isValid, false);

assert.notEqual(formatDate('not-a-date'), 'Invalid Date');
assert.equal(formatDate('   '), 'N/A');
assert.equal(formatDate(true), 'N/A');
assert.equal(formatRelativeTime('not-a-date'), 'recently');
assert.equal(formatRelativeTime('   '), 'just now');
assert.equal(formatRelativeTime(true), 'just now');
assert.equal(truncate('abcdef', 3), 'abc...');
assert.equal(truncate('abcdef', -5), 'abcdef');
assert.equal(truncate('abcdef', Number.NaN), 'abcdef');
assert.equal(truncate(12345, 3), '123...');
assert.equal(truncate(null, 5), '');
assert.equal(truncate({{ bad: true }}, 10), '');
assert.equal(truncate(['a', 'b'], 10), '');
assert.equal(formatCategory(' accessibility ').label, 'Accessibility');
assert.equal(formatCategory('UI_IMPROVEMENT').label, 'UI Improvement');
assert.equal(formatCategory('test_expansion').label, 'Test Expansion');
assert.equal(formatCategory(' security ').label, 'Security');
assert.equal(formatCategory({{}}).label, 'General');

assert.equal(escapeHTML(0), '0');
assert.equal(escapeHTML('<script>"x"</script>'), '&lt;script&gt;&quot;x&quot;&lt;/script&gt;');
globalThis.document = {{
  createElement: () => ({{ attrs: {{}}, children: [], setAttribute(k, v) {{ this.attrs[k] = v; }}, appendChild(c) {{ this.children.push(c); }} }}),
  createTextNode: (t) => t
}};
const safeEl = createElementWithAttributes('span', {{ className: 'badge', onclick: 'alert(1)', innerHTML: 'x', 'data-id': '42' }}, [{{ nodeType: 1 }}]);
assert.equal(safeEl.className, 'badge');
assert.equal(safeEl.attrs['data-id'], '42');
assert.equal(safeEl.attrs.onclick, undefined);
assert.equal(safeEl.attrs.innerHTML, undefined);
assert.equal(safeEl.children.length, 1);

const toastContainer = {{ children: [], appendChild(c) {{ this.children.push(c); }} }};
let clickDismiss = null;
globalThis.document.querySelector = (sel) => (sel === '#toastContainer' ? toastContainer : null);
globalThis.document.createElement = () => ({{
  style: {{}},
  attrs: {{}},
  setAttribute(k, v) {{ this.attrs[k] = v; }},
  addEventListener(ev, fn) {{ if (ev === 'click') clickDismiss = fn; }}
}});
showToast('Saved safely', 'success', 20);
assert.equal(toastContainer.children.length, 1);
assert.equal(toastContainer.children[0].className, 'toast toast-success');
if (clickDismiss) clickDismiss();
await new Promise(r => setTimeout(r, 270));
console.log('JS_RUNTIME_OK');
"""
        res = subprocess.run([node_bin, "--input-type=module", "-e", script], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"Node runtime assertion failed:\n{res.stderr}\n{res.stdout}")
        self.assertIn("JS_RUNTIME_OK", res.stdout)

    def test_app_preserves_history_filter_and_sanitizes_inputs(self):
        app_path = Path(__file__).resolve().parent.parent / "src" / "frontend" / "js" / "app.js"
        content = app_path.read_text(encoding="utf-8")
        self.assertIn("sanitizeInput", content)
        self.assertNotIn("this.analytics.renderHistory(this.history);", content)

    def test_js_runtime_api_client_retry_and_validation(self):
        """Execute ApiClient in Node with mocked fetch to verify retry and validation behavior."""
        node_bin = shutil.which("node")
        if not node_bin:
            return

        api_uri = (Path(__file__).resolve().parent.parent / "src" / "frontend" / "js" / "api.js").as_uri()
        script = f"""
import assert from 'node:assert/strict';
import {{ ApiClient }} from '{api_uri}';

const client = new ApiClient('http://localhost:8000');

let attempts = 0;
globalThis.fetch = async () => {{
  attempts += 1;
  if (attempts === 1) {{
    return new Response(JSON.stringify({{ error: 'rate limited' }}), {{
      status: 429,
      headers: {{ 'Retry-After': '0.02' }}
    }});
  }}
  return new Response(JSON.stringify({{ ok: true }}), {{ status: 200 }});
}};

const retryResp = await client.fetchWithRetry('http://localhost:8000/api/tasks', {{}}, 2, 10);
assert.equal(retryResp.status, 200);
assert.equal(attempts, 2);

const futureHttpDate = new Date(Date.now() + 2000).toUTCString();
assert.ok(client._parseRetryAfterMs(futureHttpDate) > 0);
assert.equal(client._parseRetryAfterMs('invalid-date'), null);
assert.equal(client._parseRetryAfterMs('   '), null);

let timeoutAborts = 0;
let forwardedHasTimeoutProp = true;
globalThis.fetch = (_url, opts) => new Promise((_resolve, reject) => {{
  forwardedHasTimeoutProp = Object.prototype.hasOwnProperty.call(opts || {{}}, 'timeoutMs');
  if (opts && opts.signal) {{
    opts.signal.addEventListener('abort', () => {{
      timeoutAborts += 1;
      reject(new Error('Aborted due to timeout'));
    }}, {{ once: true }});
  }}
}});
await assert.rejects(() => client.fetchWithRetry('http://localhost:8000/api/tasks', {{ timeoutMs: 25 }}, 1, 10));
assert.equal(timeoutAborts, 2);
assert.equal(forwardedHasTimeoutProp, false);

globalThis.fetch = async () => new Response(JSON.stringify({{ unexpected: true }}), {{ status: 200 }});
const fallbackTasks = await client.getTasks();
assert.ok(Array.isArray(fallbackTasks) && fallbackTasks.length >= 1);
const fallbackHistory = await client.getHistory();
assert.ok(Array.isArray(fallbackHistory) && fallbackHistory.length >= 1);
globalThis.fetch = async () => new Response(JSON.stringify(['bad-metrics']), {{ status: 200 }});
const fallbackMetrics = await client.getMetrics();
assert.equal(fallbackMetrics.health, 100);

let postAttempts = 0;
globalThis.fetch = async () => {{
  postAttempts += 1;
  return new Response(JSON.stringify({{ error: 'server err' }}), {{ status: 503 }});
}};
await assert.rejects(() => client.fetchWithRetry('http://localhost:8000/api/tasks', {{ method: 'POST' }}, 2, 10));
assert.equal(postAttempts, 1);

globalThis.fetch = async () => new Response(JSON.stringify({{ error: 'Bad title' }}), {{ status: 400 }});
await assert.rejects(
  () => client.createTask({{ title: 'x' }}),
  (err) => err.isValidationError === true && err.message === 'Bad title'
);

await assert.rejects(
  () => client.updateTaskStatus('   ', 'DONE'),
  (err) => err.isValidationError === true
);

let patchUrl = '';
globalThis.fetch = async (url) => {{
  patchUrl = url;
  return new Response(JSON.stringify({{ id: 'task-104', status: 'DONE' }}), {{ status: 200 }});
}};
const updated = await client.updateTaskStatus('task-104', ' done ');
assert.equal(updated.status, 'DONE');
assert.ok(patchUrl.endsWith('/api/tasks/task-104'));

let filteredTasksUrl = '';
globalThis.fetch = async (url) => {{
  filteredTasksUrl = url;
  return new Response(JSON.stringify([{{ id: 't-10', title: 'Filtered' }}]), {{ status: 200 }});
}};
const queried = await client.getTasks({{ status: ' done ', priority: 'high', q: 'responsive' }});
assert.equal(queried.length, 1);
assert.ok(filteredTasksUrl.includes('status=DONE'));
assert.ok(filteredTasksUrl.includes('priority=HIGH'));
assert.ok(filteredTasksUrl.includes('q=responsive'));

globalThis.fetch = async () => {{ throw new Error('offline'); }};
const offlineHigh = await client.getTasks({{ priority: 'HIGH', q: 'accessibility' }});
assert.equal(offlineHigh.length, 1);
assert.equal(offlineHigh[0].id, 'task-2');

globalThis.fetch = async () => new Response(JSON.stringify(['invalid-array']), {{ status: 201 }});
const fallbackCreated = await client.createTask({{ title: 'Offline fallback create' }});
assert.equal(fallbackCreated.status, 'TODO');

let histUrl = '';
globalThis.fetch = async (url) => {{
  histUrl = url;
  return new Response(JSON.stringify([{{ category: 'BUG_FIX', commitHash: 'abc1234' }}]), {{ status: 200 }});
}};
const histRes = await client.getHistory({{ limit: 2, category: ' bug_fix ', q: 'retry' }});
assert.equal(histRes.length, 1);
assert.ok(histUrl.includes('limit=2'));
assert.ok(histUrl.includes('category=BUG_FIX'));
assert.ok(histUrl.includes('q=retry'));

globalThis.fetch = async () => {{ throw new Error('offline'); }};
const offlineHist = await client.getHistory({{ category: 'ERROR_HANDLING', limit: 1 }});
assert.equal(offlineHist.length, 1);
assert.equal(offlineHist[0].category, 'ERROR_HANDLING');
console.log('API_CLIENT_OK');
"""
        res = subprocess.run([node_bin, "--input-type=module", "-e", script], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"Node ApiClient runtime failed:\n{res.stderr}\n{res.stdout}")
        self.assertIn("API_CLIENT_OK", res.stdout)

    def test_js_runtime_components_normalize_and_clamp(self):
        """Execute TaskBoard, Dashboard, and Analytics in Node with minimal DOM mocks."""
        node_bin = shutil.which("node")
        if not node_bin:
            return

        js_root = Path(__file__).resolve().parent.parent / "src" / "frontend" / "js"
        board_uri = (js_root / "components" / "taskBoard.js").as_uri()
        dash_uri = (js_root / "components" / "dashboard.js").as_uri()
        analytics_uri = (js_root / "components" / "analytics.js").as_uri()

        script = f"""
import assert from 'node:assert/strict';

const makeEl = () => ({{
  children: [],
  dataset: {{}},
  attributes: {{}},
  textContent: '',
  _innerHTML: '',
  get innerHTML() {{ return this._innerHTML; }},
  set innerHTML(v) {{ this._innerHTML = String(v); if (v === '') this.children = []; }},
  className: '',
  appendChild(child) {{ this.children.push(child); }},
  setAttribute(k, v) {{ this.attributes[k] = String(v); }},
  removeAttribute(k) {{ delete this.attributes[k]; }},
  addEventListener() {{}}
}});

const bySelector = new Map();
['#kanbanContainer', '#todoCards', '#progressCards', '#validatingCards', '#doneCards',
 '#todoCounter', '#progressCounter', '#validatingCounter', '#doneCounter',
 '#systemHealthVal', '#dailyCommitVal', '#a11yScoreVal', '#uiLatencyVal',
 '#cardHealth .stat-trend', '#systemHealthPill .status-label', '#systemHealthPill .status-dot']
  .forEach(sel => bySelector.set(sel, makeEl()));

const historyBody = makeEl();
globalThis.document = {{
  querySelector: (sel) => bySelector.get(sel) || null,
  querySelectorAll: () => [],
  getElementById: (id) => (id === 'historyTableBody' ? historyBody : null),
  createElement: () => makeEl()
}};

const {{ TaskBoard }} = await import('{board_uri}');
const {{ Dashboard }} = await import('{dash_uri}');
const {{ Analytics }} = await import('{analytics_uri}');

const board = new TaskBoard({{}});
let boundListeners = 0;
bySelector.get('#kanbanContainer').addEventListener = () => {{ boundListeners += 1; }};
board.bindInteractions();
board.bindInteractions();
assert.equal(boundListeners, 2);
board.renderTasks([
  {{ id: 't-1', title: 'Lowercase task', status: 'done', priority: 'high', targetFile: 'src/frontend/css/base.css' }},
  {{ id: '', title: '   ', status: 'UNKNOWN', priority: 'HIGH' }}
], 'high');
assert.equal(bySelector.get('#doneCounter').textContent, 1);
assert.equal(bySelector.get('#todoCounter').textContent, 1);
assert.ok(bySelector.get('#doneCards').children[0].innerHTML.includes('src/frontend/css/base.css'));
assert.ok(bySelector.get('#todoCards').children[0].innerHTML.includes('Untitled Task'));
assert.equal(bySelector.get('#doneCards').children[0].attributes.role, 'button');
assert.equal(bySelector.get('#todoCards').children[0].attributes.role, undefined);
assert.equal(bySelector.get('#progressCards').children[0].attributes.role, 'status');

let lateUpdates = 0;
const lateContainer = makeEl();
const lateTodoCol = makeEl();
const lateTodoCount = makeEl();
const lateHandlers = {{}};
lateContainer.addEventListener = (evt, fn) => {{ lateHandlers[evt] = fn; }};
const prevBoardQuery = globalThis.document.querySelector;
globalThis.document.querySelector = () => null;
const lateBoard = new TaskBoard({{ updateTaskStatus: async () => {{ lateUpdates += 1; }} }});
globalThis.document.querySelector = (sel) => (
  sel === '#kanbanContainer' ? lateContainer :
  sel === '#todoCards' ? lateTodoCol :
  sel === '#todoCounter' ? lateTodoCount : null
);
lateBoard.bindInteractions();
lateBoard.renderTasks([{{ id: 't-late', title: 'Late mounted', status: 'TODO', priority: 'MEDIUM' }}]);
assert.equal(lateTodoCount.textContent, 1);
assert.equal(lateTodoCol.children.length, 1);
await lateHandlers.click({{ target: {{ closest: () => ({{ dataset: {{ taskId: '   ', status: 'TODO' }}, setAttribute() {{}}, removeAttribute() {{}} }}) }} }});
assert.equal(lateUpdates, 0);
globalThis.document.querySelector = prevBoardQuery;

const dash = new Dashboard();
dash.updateMetrics({{ health: 140, commits: -3, target: 0, a11yScore: 105, latencyMs: -9 }});
assert.equal(bySelector.get('#systemHealthVal').textContent, '100%');
assert.equal(bySelector.get('#dailyCommitVal').textContent, '0 / 4');
assert.equal(bySelector.get('#a11yScoreVal').textContent, '100%');
assert.equal(bySelector.get('#uiLatencyVal').textContent, '0ms');
dash.updateMetrics({{ health: null, commits: '', target: false, a11yScore: 'bad', latencyMs: null }});
assert.equal(bySelector.get('#systemHealthVal').textContent, '100%');
assert.equal(bySelector.get('#cardHealth .stat-trend').textContent, 'All Tests Passing');
assert.equal(bySelector.get('#dailyCommitVal').textContent, '0 / 4');
assert.equal(bySelector.get('#uiLatencyVal').textContent, '0ms');

const latePill = makeEl();
const lateHealth = makeEl();
const prevQuery = globalThis.document.querySelector;
globalThis.document.querySelector = () => null;
const lateDash = new Dashboard();
globalThis.document.querySelector = (sel) => (sel === '#systemHealthVal' ? lateHealth : sel === '#systemHealthPill' ? latePill : prevQuery(sel));
lateDash.updateMetrics({{ health: 85 }});
assert.equal(lateHealth.textContent, '85%');
assert.ok(latePill.attributes['aria-label'].includes('85% health'));
globalThis.document.querySelector = prevQuery;

const analytics = new Analytics();
analytics.renderHistory([
  {{ timestamp: '   ', category: 'BUG_FIX', description: 'Test', filePath: 'a.js', commitHash: '   ' }},
  {{ timestamp: '2026-12-15', category: 'ui_improvement', description: '   ', filePath: '', status: 'FAILED', commitHash: '123456789' }}
]);
assert.equal(historyBody.children.length, 2);
assert.ok(historyBody.children[0].innerHTML.includes('title="N/A"'));
assert.ok(historyBody.children[0].innerHTML.includes('badge cat-error'));
assert.ok(historyBody.children[0].innerHTML.includes('Bug Fix'));
assert.ok(historyBody.children[0].innerHTML.includes('<code>pending</code>'));
assert.ok(historyBody.children[0].innerHTML.includes('status-passed'));
assert.ok(historyBody.children[1].innerHTML.includes('badge cat-polish'));
assert.ok(historyBody.children[1].innerHTML.includes('UI Improvement'));
assert.ok(historyBody.children[1].innerHTML.includes('status-failed'));
assert.ok(historyBody.children[1].innerHTML.includes('<code>1234567</code>'));
assert.ok(historyBody.children[1].innerHTML.includes('muted-cell'));
analytics.renderHistory([], '   ');
assert.ok(historyBody.children[0].innerHTML.includes('No commit history recorded yet.'));
analytics.renderHistory([], 'No matching <items>');
assert.ok(historyBody.children[0].innerHTML.includes('No matching &lt;items&gt;'));
console.log('COMPONENTS_RUNTIME_OK');
"""
        res = subprocess.run([node_bin, "--input-type=module", "-e", script], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"Node component runtime failed:\n{res.stderr}\n{res.stdout}")
        self.assertIn("COMPONENTS_RUNTIME_OK", res.stdout)

    def test_js_runtime_theme_manager_and_app_guards(self):
        """Execute ThemeManager in Node with restricted storage and verify App race/error guards."""
        app_content = (Path(__file__).resolve().parent.parent / "src" / "frontend" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("this._refreshSeq", app_content)
        self.assertIn("targetFileError.textContent", app_content)
        self.assertIn("t.targetFile", app_content)
        self.assertIn("_closeSidebar", app_content)
        self.assertIn("_setActiveNavLink", app_content)
        self.assertIn("_syncViewFromHash", app_content)
        self.assertIn("hashchange", app_content)
        self.assertIn("e.key === 'Tab' && isModalOpen", app_content)
        self.assertIn("on(searchInput, 'search'", app_content)
        self.assertIn("classList.add('active')", app_content)
        self.assertIn("this.history = [];", app_content)
        self.assertIn("prefers-reduced-motion: reduce", app_content)
        self.assertIn("document.activeElement.blur()", app_content)

        node_bin = shutil.which("node")
        if not node_bin:
            return

        theme_uri = (
            Path(__file__).resolve().parent.parent / "src" / "frontend" / "js" / "components" / "themeManager.js"
        ).as_uri()
        script = f"""
import assert from 'node:assert/strict';

const bodyAttrs = {{}};
const btnAttrs = {{}};
const metaAttrs = {{}};
let toggleListenerCount = 0;
const toggleBtn = {{
  innerHTML: '',
  setAttribute: (k, v) => {{ btnAttrs[k] = v; }},
  addEventListener: () => {{ toggleListenerCount += 1; }}
}};
globalThis.document = {{
  body: {{ setAttribute: (k, v) => {{ bodyAttrs[k] = v; }} }},
  querySelector: (sel) => (sel.includes('theme-color') ? {{ setAttribute: (k, v) => {{ metaAttrs[k] = v; }} }} : null),
  getElementById: (id) => (id === 'themeToggleBtn' ? toggleBtn : null)
}};
globalThis.localStorage = {{
  getItem: () => {{ throw new Error('blocked'); }},
  setItem: () => {{ throw new Error('blocked'); }}
}};

const {{ ThemeManager }} = await import('{theme_uri}');
const tm = new ThemeManager();
assert.equal(tm.currentTheme, 'dark');
tm.init();
tm.init();
assert.equal(toggleListenerCount, 1);
tm.applyTheme('bogus-theme');
assert.equal(bodyAttrs['data-theme'], 'dark');
assert.equal(btnAttrs['aria-pressed'], 'false');
tm.toggleTheme();
assert.equal(bodyAttrs['data-theme'], 'light');
assert.equal(btnAttrs['aria-pressed'], 'true');
assert.equal(metaAttrs['content'], '#f8fafc');
assert.ok(toggleBtn.innerHTML.includes('aria-hidden="true"'));

globalThis.window = {{ matchMedia: () => ({{ matches: true }}) }};
const osLightTm = new ThemeManager();
assert.equal(osLightTm.currentTheme, 'light');
console.log('THEME_MANAGER_OK');
"""
        res = subprocess.run([node_bin, "--input-type=module", "-e", script], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"Node ThemeManager runtime failed:\n{res.stderr}\n{res.stdout}")
        self.assertIn("THEME_MANAGER_OK", res.stdout)


if __name__ == "__main__":
    unittest.main()
