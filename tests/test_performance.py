"""
Performance & File Integrity Unit Tests
"""

import unittest
import ast
import json
import re
import shutil
import subprocess
from pathlib import Path


class TestPerformanceAndIntegrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root_dir = Path(__file__).resolve().parent.parent

    def test_python_syntax_all_files(self):
        """Ensure all Python source files compile without syntax errors."""
        py_files = (
            list(self.root_dir.glob("src/**/*.py"))
            + list(self.root_dir.glob("tests/**/*.py"))
            + list(self.root_dir.glob(".github/agent/*.py"))
        )
        self.assertGreater(len(py_files), 0)
        for py_file in py_files:
            content = py_file.read_text(encoding="utf-8")
            try:
                ast.parse(content, filename=str(py_file))
            except SyntaxError as e:
                self.fail(f"Syntax error in {py_file}: {e}")

    def test_javascript_syntax_all_files(self):
        """Verify all frontend JavaScript modules pass Node syntax checking when Node is available."""
        node_bin = shutil.which("node")
        if not node_bin:
            return
        js_files = list(self.root_dir.glob("src/frontend/js/**/*.js"))
        self.assertGreater(len(js_files), 0)
        for js_file in js_files:
            res = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"JS syntax error in {js_file}: {res.stderr}")

    def test_file_sizes_within_reasonable_bounds(self):
        """Ensure no runaway single file bloat (>500KB) in src/."""
        for file in self.root_dir.glob("src/**/*.*"):
            if file.is_file():
                size_kb = file.stat().st_size / 1024
                self.assertLess(size_kb, 500, f"File {file} exceeds 500KB limit ({size_kb:.2f} KB)")

    def test_agent_json_configs_valid(self):
        """Verify agent configuration and persistent memory files parse cleanly with required keys."""
        config_data = json.loads((self.root_dir / ".github" / "agent" / "config.json").read_text(encoding="utf-8"))
        self.assertIsInstance(config_data, dict)
        self.assertGreater(config_data.get("daily_target_commits", 0), 0)
        self.assertGreaterEqual(
            config_data.get("max_daily_commits", 0), config_data.get("daily_target_commits", 0)
        )
        self.assertIsInstance(config_data.get("protected_paths"), list)
        self.assertIsInstance(config_data.get("scannable_extensions"), list)

        memory_data = json.loads((self.root_dir / ".github" / "agent_memory.json").read_text(encoding="utf-8"))
        self.assertIsInstance(memory_data, dict)
        completed_tasks = memory_data.get("completed_tasks")
        self.assertIsInstance(completed_tasks, list)
        self.assertIsInstance(memory_data.get("inspected_files"), dict)
        self.assertIsInstance(memory_data.get("metrics"), dict)
        self.assertGreaterEqual(memory_data.get("total_runs", -1), 0)
        self.assertGreaterEqual(memory_data.get("total_commits_generated", -1), len(completed_tasks))

        seen_ids = set()
        for entry in completed_tasks:
            self.assertIsInstance(entry, dict)
            for req_key in ("id", "category", "commit_hash", "timestamp"):
                val = entry.get(req_key)
                self.assertIsInstance(val, str, f"Missing/non-str {req_key} in {entry}")
                self.assertTrue(val.strip(), f"Empty {req_key} in {entry}")
            self.assertNotIn(entry["id"], seen_ids, f"Duplicate completed_task id: {entry['id']}")
            seen_ids.add(entry["id"])

    def test_frontend_index_asset_references_exist(self):
        """Verify every local stylesheet and module script linked by index.html exists on disk."""
        frontend_dir = self.root_dir / "src" / "frontend"
        html = (frontend_dir / "index.html").read_text(encoding="utf-8")
        refs = re.findall(r'<(?:link|script)\b[^>]*\b(?:href|src)="([^"]+)"', html, re.IGNORECASE)
        local_refs = [r for r in refs if not r.startswith(("http://", "https://", "data:", "#"))]
        self.assertGreaterEqual(len(local_refs), 5)
        for rel in local_refs:
            asset_path = (frontend_dir / rel).resolve()
            self.assertTrue(asset_path.is_file(), f"Missing asset referenced by index.html: {rel}")

    def test_css_files_balanced_and_non_empty(self):
        """Ensure all CSS stylesheets are non-empty and have balanced rule braces."""
        css_files = list(self.root_dir.glob("src/frontend/css/*.css"))
        self.assertGreaterEqual(len(css_files), 4)
        for css_file in css_files:
            content = css_file.read_text(encoding="utf-8")
            self.assertGreater(len(content.strip()), 0, f"Empty CSS file: {css_file}")
            stripped_comments = re.sub(r"/\*.*?\*/", "", content, flags=re.DOTALL)
            self.assertEqual(
                stripped_comments.count("{"),
                stripped_comments.count("}"),
                f"Unbalanced CSS braces in {css_file}",
            )

    def test_frontend_js_relative_imports_resolve(self):
        """Verify every relative ES module import inside src/frontend/js/ resolves to an existing file."""
        js_root = (self.root_dir / "src" / "frontend" / "js").resolve()
        js_files = list(js_root.glob("**/*.js"))
        self.assertGreaterEqual(len(js_files), 8)
        checked_imports = 0
        for js_file in js_files:
            content = js_file.read_text(encoding="utf-8")
            imports = re.findall(r"""^\s*import\s+.+?\s+from\s+['"](\.[^'"]+)['"]""", content, flags=re.MULTILINE)
            for rel_import in imports:
                target = (js_file.parent / rel_import).resolve()
                self.assertTrue(target.is_relative_to(js_root), f"Import escapes js root: {rel_import} in {js_file}")
                self.assertTrue(target.is_file(), f"Broken relative import {rel_import} in {js_file}")
                checked_imports += 1
        self.assertGreaterEqual(checked_imports, 5)


if __name__ == "__main__":
    unittest.main()
