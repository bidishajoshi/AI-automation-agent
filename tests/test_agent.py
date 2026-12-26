"""
Unit Tests for Autonomous Contribution Agent Safeguards & Helpers
"""

import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

AGENT_DIR = Path(__file__).resolve().parent.parent / ".github" / "agent"
sys.path.insert(0, str(AGENT_DIR))

from autonomous_agent import AutonomousContributionAgent, CATEGORY_METRIC_MAP
from heuristics import HeuristicEngine


class TestAutonomousAgent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.agent = AutonomousContributionAgent(dry_run=True)

    def test_protected_paths_blocked(self):
        blocked = [
            ".env",
            ".ENV",
            ".env.production",
            ".git/HEAD",
            "./.Git/config",
            "C:/Windows/System32/drivers/etc/hosts",
            ".github/workflows/autonomous-dev-agent.yml",
            ".github/agent_memory.json",
            "reports/daily/2026-11-25.md",
            "../outside.py",
        ]
        for path in blocked:
            self.assertTrue(self.agent.is_protected_path(path), f"Expected protected path: {path}")

        self.assertFalse(self.agent.is_protected_path("src/frontend/index.html"))
        self.assertFalse(self.agent.is_protected_path("src/backend/handlers.py"))

    def test_meaningful_change_filter(self):
        self.assertFalse(self.agent.is_meaningful_change("const x = 1;", ""))
        self.assertFalse(self.agent.is_meaningful_change("const x = 1;", "const x = 1;"))
        self.assertFalse(self.agent.is_meaningful_change("const x = 1;", "const   x =  1;\n"))
        self.assertTrue(self.agent.is_meaningful_change("const x = 1;", "const x = 2;"))

    def test_parse_json_response_strips_fences(self):
        fenced = '```json\n{"has_improvement": true, "category": "BUG_FIX"}\n```'
        parsed = self.agent._parse_json_response(fenced)
        self.assertIsNotNone(parsed)
        self.assertTrue(parsed["has_improvement"])
        self.assertEqual(parsed["category"], "BUG_FIX")

    def test_validate_syntax_python_and_json(self):
        ok_py, _ = self.agent.validate_syntax(Path("sample.py"), "def add(a, b):\n    return a + b\n")
        self.assertTrue(ok_py)

        bad_py, err_py = self.agent.validate_syntax(Path("sample.py"), "def broken(:\n    pass\n")
        self.assertFalse(bad_py)
        self.assertIn("Python syntax error", err_py)

        bad_json, err_json = self.agent.validate_syntax(Path("sample.json"), "{invalid json}")
        self.assertFalse(bad_json)
        self.assertIn("JSON syntax error", err_json)

    def test_scan_project_files_excludes_protected_and_reports(self):
        files = [f.relative_to(self.agent.workspace_root).as_posix() for f in self.agent.scan_project_files()]
        self.assertGreater(len(files), 5)
        for rel in files:
            self.assertFalse(rel.startswith("reports/"), f"Reports should be excluded: {rel}")
            self.assertFalse(rel.startswith(".github/workflows/"), f"Workflows should be excluded: {rel}")

    def test_gemini_uses_header_auth_not_url_key(self):
        agent_src = (Path(__file__).resolve().parent.parent / ".github" / "agent" / "autonomous_agent.py").read_text(encoding="utf-8")
        self.assertIn('"x-goog-api-key"', agent_src)
        self.assertNotIn("?key={self.api_key_gemini}", agent_src)

    def test_safe_replacement_size_rejects_truncation(self):
        original = "x = 1\n" * 50
        truncated = "x = 2\n" * 10
        safe_update = "x = 2\n" * 48
        self.assertFalse(self.agent._is_safe_replacement_size(original, truncated))
        self.assertTrue(self.agent._is_safe_replacement_size(original, safe_update))

    def test_extract_provider_text_handles_empty_responses(self):
        self.assertEqual(self.agent._extract_gemini_text({}), "")
        self.assertEqual(self.agent._extract_gemini_text({"candidates": []}), "")
        self.assertEqual(
            self.agent._extract_gemini_text({"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}),
            "ok",
        )
        self.assertEqual(self.agent._extract_openai_text({}), "")
        self.assertEqual(
            self.agent._extract_openai_text({"choices": [{"message": {"content": "ok"}}]}),
            "ok",
        )

    def test_extract_provider_text_guards_none_content_and_multiparts(self):
        self.assertEqual(self.agent._extract_gemini_text({"candidates": [{"content": None}]}), "")
        self.assertEqual(self.agent._extract_gemini_text({"candidates": [None]}), "")
        self.assertEqual(
            self.agent._extract_gemini_text(
                {"candidates": [{"content": {"parts": [{"text": "a"}, {"text": "b"}]}}]}
            ),
            "ab",
        )
        self.assertEqual(self.agent._extract_openai_text({"choices": [{"message": None}]}), "")

    def test_parse_json_response_extracts_embedded_json(self):
        prose = 'Here is the JSON:\n{"has_improvement": false, "reason": "ok"}\nDone.'
        parsed = self.agent._parse_json_response(prose)
        self.assertIsNotNone(parsed)
        self.assertFalse(parsed["has_improvement"])
        self.assertIsNone(self.agent._parse_json_response("no json here"))

    def test_execute_task_rolls_back_staged_file_on_commit_failure(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_agent = AutonomousContributionAgent(dry_run=False)
            tmp_agent.workspace_root = Path(tmpdir)
            sample_file = Path(tmpdir) / "sample.py"
            sample_file.write_text("value = 1\n", encoding="utf-8")

            calls = []

            def fake_run(cmd):
                calls.append(cmd)
                if cmd[:2] == ["git", "commit"]:
                    return 1, "", "commit rejected"
                return 0, "", ""

            with patch.object(tmp_agent, "run_test_suite", return_value=(True, "ok")), patch.object(
                tmp_agent, "run_command", side_effect=fake_run
            ):
                ok = tmp_agent.execute_task(
                    {
                        "file_path": "sample.py",
                        "category": "BUG_FIX",
                        "task_summary": "Update value",
                        "commit_message": "fix: update value",
                        "original_snippet": "value = 1",
                        "improved_snippet": "value = 2",
                    }
                )

            self.assertFalse(ok)
            self.assertEqual(sample_file.read_text(encoding="utf-8"), "value = 1\n")
            self.assertIn(["git", "reset", "HEAD", "--", "sample.py"], calls)

    def test_protected_path_blocks_null_bytes_and_non_strings(self):
        self.assertTrue(self.agent.is_protected_path("src/app.js\x00.txt"))
        self.assertTrue(self.agent.is_protected_path(None))
        self.assertTrue(self.agent.is_protected_path(123))

    def test_non_string_snippets_and_corrections_rejected_safely(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_agent = AutonomousContributionAgent(dry_run=True)
            tmp_agent.workspace_root = Path(tmpdir)
            tmp_agent.api_key_gemini = "test-key"
            sample_file = Path(tmpdir) / "sample.py"
            sample_file.write_text("x = 1\n", encoding="utf-8")

            self.assertFalse(
                tmp_agent.execute_task(
                    {
                        "file_path": "sample.py",
                        "category": "BUG_FIX",
                        "task_summary": "Bad snippet types",
                        "original_snippet": ["x = 1"],
                        "improved_snippet": None,
                    }
                )
            )
            with patch.object(
                tmp_agent,
                "call_ai_provider",
                return_value={"success": True, "full_corrected_content": {"bad": "type"}},
            ):
                self.assertFalse(
                    tmp_agent._attempt_self_correction(sample_file, "sample.py", "x = 1\n", "err")
                )

    def test_read_http_error_detail_and_report_pipe_escaping(self):
        class BrokenErr:
            def read(self):
                raise OSError("stream closed")

        class BytesErr:
            def read(self):
                return b'{"error": "rate limit"}'

        self.assertEqual(self.agent._read_http_error_detail(BrokenErr()), "")
        self.assertIn("rate limit", self.agent._read_http_error_detail(BytesErr()))

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_agent = AutonomousContributionAgent(dry_run=False)
            tmp_agent.workspace_root = Path(tmpdir)
            tmp_agent.reports_dir = Path(tmpdir) / "reports"
            tmp_agent.reports_dir.mkdir(parents=True, exist_ok=True)
            (Path(tmpdir) / "README.MD").write_text("# Doc\n", encoding="utf-8")
            scanned = [p.name for p in tmp_agent.scan_project_files()]
            self.assertIn("README.MD", scanned)

            tmp_agent.session_commits = [
                {"hash": "abc1234", "category": "BUG_FIX", "message": "fix: handle a | b pipe", "file": "a.py"}
            ]
            report_path = tmp_agent.generate_daily_report()
            report_text = report_path.read_text(encoding="utf-8")
            self.assertIn("fix: handle a \\| b pipe", report_text)

    def test_scan_prioritizes_agent_code_over_docs_and_handles_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_agent = AutonomousContributionAgent(dry_run=True)
            tmp_agent.workspace_root = Path(tmpdir)
            tmp_agent.memory = {"inspected_files": {}}
            agent_dir = Path(tmpdir) / ".github" / "agent"
            agent_dir.mkdir(parents=True, exist_ok=True)
            (agent_dir / "helper.py").write_text("x = 1\n", encoding="utf-8")
            (Path(tmpdir) / "README.md").write_text("# Doc\n", encoding="utf-8")

            ordered = [p.relative_to(Path(tmpdir)).as_posix() for p in tmp_agent.scan_project_files()]
            self.assertEqual(ordered, [".github/agent/helper.py", "README.md"])

            bad_bytes_file = Path(tmpdir) / "bad.py"
            bad_bytes_file.write_bytes(b"val = 1\n# \xff\xfe\n")
            with patch.object(tmp_agent, "run_test_suite", return_value=(True, "ok")):
                ok = tmp_agent.execute_task(
                    {
                        "file_path": "bad.py",
                        "category": "BUG_FIX",
                        "task_summary": "Update val safely",
                        "commit_message": "fix: update val",
                        "original_snippet": "val = 1",
                        "improved_snippet": "val = 2",
                    }
                )
            self.assertTrue(ok)

    def test_valid_ai_opportunity_filter_and_python_executable_test_runner(self):
        self.assertFalse(self.agent._is_valid_ai_opportunity(None))
        self.assertFalse(self.agent._is_valid_ai_opportunity({"has_improvement": True}))
        self.assertFalse(
            self.agent._is_valid_ai_opportunity(
                {
                    "has_improvement": True,
                    "original_snippet": "x = 1",
                    "improved_snippet": "x = 1",
                    "commit_message": "fix: noop",
                }
            )
        )
        self.assertTrue(
            self.agent._is_valid_ai_opportunity(
                {
                    "has_improvement": True,
                    "original_snippet": "x = 1",
                    "improved_snippet": "x = 2",
                    "commit_message": "fix: update x",
                }
            )
        )

        with patch.object(self.agent, "run_command", return_value=(0, "OK", "")) as mock_run:
            passed, _ = self.agent.run_test_suite()
        self.assertTrue(passed)
        called_cmd = mock_run.call_args[0][0]
        self.assertEqual(called_cmd[0], sys.executable)

    def test_safe_temperature_clamping_and_post_json_helper(self):
        tmp_agent = AutonomousContributionAgent(dry_run=True)
        for bad_val in (None, True, "fast", float("nan"), float("inf")):
            tmp_agent.config = {"temperature": bad_val}
            self.assertEqual(tmp_agent._safe_temperature(), 0.2)
        tmp_agent.config = {"temperature": -1.5}
        self.assertEqual(tmp_agent._safe_temperature(), 0.0)
        tmp_agent.config = {"temperature": 5.0}
        self.assertEqual(tmp_agent._safe_temperature(), 2.0)
        tmp_agent.config = {"temperature": 0.65}
        self.assertEqual(tmp_agent._safe_temperature(), 0.65)

        captured = {}

        class FakeResponse:
            def __init__(self, body: bytes):
                self._body = body

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def read(self) -> bytes:
                return self._body

        def fake_urlopen(req, timeout=45):
            captured["payload"] = json.loads(req.data.decode("utf-8"))
            captured["auth"] = req.get_header("Authorization")
            return FakeResponse(
                json.dumps({"choices": [{"message": {"content": '{"has_improvement": false}'}}]}).encode("utf-8")
            )

        tmp_agent.api_key_openai = "sk-test"
        tmp_agent.config = {"temperature": 3.0, "openai_model": "gpt-4o-mini"}
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            result = tmp_agent.call_openai_api("check code")
        self.assertEqual(result, {"has_improvement": False})
        self.assertEqual(captured["payload"]["temperature"], 2.0)
        self.assertEqual(captured["auth"], "Bearer sk-test")

        http_err = urllib.error.HTTPError(
            "https://api.openai.com/v1/chat/completions", 429, "Rate limit", {}, io.BytesIO(b"quota exceeded")
        )
        try:
            with patch("urllib.request.urlopen", side_effect=http_err):
                self.assertIsNone(tmp_agent._post_json("https://example.invalid", {}, {}, "Test"))
        finally:
            http_err.close()

        with patch("urllib.request.urlopen", return_value=FakeResponse(b"[1, 2, 3]")):
            self.assertIsNone(tmp_agent._post_json("https://example.invalid", {}, {}, "Test"))

    def test_category_normalization_and_metric_mapping(self):
        self.assertEqual(self.agent._normalize_category(" ui improvement "), "UI_IMPROVEMENT")
        self.assertEqual(self.agent._normalize_category("  bug_fix  "), "BUG_FIX")
        self.assertEqual(self.agent._normalize_category(None, default="GENERAL"), "GENERAL")
        self.assertEqual(self.agent._normalize_category("   ", default="OPTIMIZATION"), "OPTIMIZATION")
        self.assertEqual(CATEGORY_METRIC_MAP.get("UI_IMPROVEMENT"), "ui_improvements")
        self.assertEqual(CATEGORY_METRIC_MAP.get("UI_POLISH"), "ui_improvements")

    def test_commit_bounds_invariant_and_whitespace_ai_opportunity_rejected(self):
        zero_bound = AutonomousContributionAgent(target_commits=5, max_commits=0, dry_run=True)
        self.assertEqual(zero_bound.max_commits, 1)
        self.assertEqual(zero_bound.target_commits, 1)

        high_bound = AutonomousContributionAgent(target_commits=50, max_commits=20, dry_run=True)
        self.assertEqual(high_bound.max_commits, 10)
        self.assertEqual(high_bound.target_commits, 10)

        capped = AutonomousContributionAgent(target_commits=8, max_commits=3, dry_run=True)
        self.assertEqual(capped.max_commits, 3)
        self.assertEqual(capped.target_commits, 3)

        self.assertFalse(
            self.agent._is_valid_ai_opportunity(
                {
                    "has_improvement": True,
                    "original_snippet": "x=1",
                    "improved_snippet": "x = 1\n",
                    "commit_message": "style: add spacing",
                }
            )
        )

    def test_execute_task_rejects_directory_and_deduplicates_gemini_models(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_agent = AutonomousContributionAgent(dry_run=True)
            tmp_agent.workspace_root = Path(tmpdir)
            (Path(tmpdir) / "subdir").mkdir()
            ok = tmp_agent.execute_task(
                {
                    "file_path": "subdir",
                    "category": "BUG_FIX",
                    "task_summary": "Should ignore directory target",
                    "original_snippet": "a",
                    "improved_snippet": "b",
                }
            )
            self.assertFalse(ok)

            tmp_agent.model = "gemini-2.5-flash"
            tmp_agent.config = {
                "fallback_models": [
                    "gemini-2.5-flash",
                    " gemini-2.0-flash ",
                    "",
                    None,
                    "gemini-2.0-flash",
                    "gemini-1.5-flash",
                ]
            }
            self.assertEqual(
                tmp_agent._gemini_models_to_try(),
                ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"],
            )

    def test_heuristic_engine_handles_invalid_utf8_and_missing_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            engine = HeuristicEngine(Path(tmpdir))
            self.assertEqual(engine.find_opportunities([]), [])

            resp_path = Path(tmpdir) / "src" / "frontend" / "css" / "responsive.css"
            resp_path.parent.mkdir(parents=True, exist_ok=True)
            resp_path.write_bytes(b"body { color: #fff; }\n/* \xff\xfe */\n")
            opportunities = engine.find_opportunities([])
            self.assertEqual([op["id"] for op in opportunities], ["HEURISTIC_RESPONSIVE_TOUCH_TARGETS"])

    def test_parse_json_bom_and_model_prefix_normalization(self):
        self.assertIsNone(self.agent._parse_json_response(None))
        self.assertIsNone(self.agent._parse_json_response(123))
        parsed = self.agent._parse_json_response('\ufeff{"has_improvement": false, "reason": "ok"}')
        self.assertEqual(parsed, {"has_improvement": False, "reason": "ok"})

        tmp_agent = AutonomousContributionAgent(dry_run=True)
        tmp_agent.model = "models/gemini-2.5-flash"
        tmp_agent.config = {
            "fallback_models": [
                "models/gemini-2.5-flash",
                "models/gemini-2.0-flash",
                "invalid model",
                "bad/path",
            ]
        }
        self.assertEqual(tmp_agent._gemini_models_to_try(), ["gemini-2.5-flash", "gemini-2.0-flash"])

    def test_heuristic_apply_helpers_safe_on_missing_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            engine = HeuristicEngine(Path(tmpdir))
            self.assertFalse(engine._apply_format_relative_time())
            self.assertFalse(engine._apply_dom_null_guards())
            self.assertFalse(engine._apply_skeleton_shimmer())

            dom_path = Path(tmpdir) / "src" / "frontend" / "js" / "utils" / "dom.js"
            dom_path.parent.mkdir(parents=True, exist_ok=True)
            dom_path.write_text("export const qs = (s) => document.querySelector(s);\n", encoding="utf-8")
            self.assertTrue(engine._apply_dom_null_guards())
            self.assertFalse(engine._apply_dom_null_guards())

    def test_self_correction_reverts_on_failure_and_rejects_protected_or_null(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_agent = AutonomousContributionAgent(dry_run=True)
            tmp_agent.workspace_root = Path(tmpdir)
            tmp_agent.api_key_gemini = "test-key"
            target = Path(tmpdir) / "module.py"
            original = "value = 1\n" * 30
            target.write_text(original, encoding="utf-8")

            with patch.object(tmp_agent, "call_ai_provider") as mock_ai:
                self.assertFalse(
                    tmp_agent._attempt_self_correction(target, ".github/workflows/ci.yml", original, "err")
                )
                mock_ai.assert_not_called()

            with patch.object(
                tmp_agent,
                "call_ai_provider",
                return_value={"success": True, "full_corrected_content": original + "\x00"},
            ):
                self.assertFalse(tmp_agent._attempt_self_correction(target, "module.py", original, "err"))

            with patch.object(
                tmp_agent,
                "call_ai_provider",
                return_value={"success": True, "full_corrected_content": "def broken(:\n" + original},
            ):
                self.assertFalse(tmp_agent._attempt_self_correction(target, "module.py", original, "err"))
                self.assertEqual(target.read_text(encoding="utf-8"), original)

            with patch.object(
                tmp_agent,
                "call_ai_provider",
                return_value={"success": True, "full_corrected_content": original.replace("1", "2")},
            ), patch.object(tmp_agent, "run_test_suite", return_value=(False, "test fail")):
                self.assertFalse(tmp_agent._attempt_self_correction(target, "module.py", original, "err"))
                self.assertEqual(target.read_text(encoding="utf-8"), original)

            ok = tmp_agent.execute_task(
                {
                    "file_path": "module.py",
                    "category": "BUG_FIX",
                    "task_summary": "Truncate content illegally",
                    "original_snippet": original,
                    "improved_snippet": "value = 2\n",
                }
            )
            self.assertFalse(ok)
            self.assertEqual(target.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
