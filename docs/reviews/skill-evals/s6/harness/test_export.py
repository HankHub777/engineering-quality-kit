"""Offline checks for S-6 export. No agent or network required."""

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import export


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.redact = export.make_redactor(Path("/evals"), Path("/work"), Path("/records"))

    def test_decorator_after_newline_and_real_email(self):
        code = "import pytest\n@pytest.fixture\ndef user(): pass"
        row = {"message": [{"text": code}, {"contact": "dev@example.org"}]}
        for name in ("grade.json", "stream.jsonl"):
            result = json.loads(export.redact_record(name, json.dumps(row), self.redact))
            self.assertEqual(result["message"], [{"text": code}, {"contact": "<email>"}])

    def test_structured_secrets_and_multiple_events(self):
        row = {"api_key": "a" * 20, "organization_id": "1" * 20}
        lines = json.dumps(row) + '\n{"text":"line\\u2028break"}\n'
        events = export.redact_record("stream.jsonl", lines, self.redact).splitlines()
        self.assertEqual(len(events), 2)
        self.assertEqual(json.loads(events[0]), {"api_key": "<secret>", "organization_id": "<id>"})
        self.assertEqual(json.loads(events[1])["text"], "line\u2028break")

    def test_corrupt_trace_is_rejected(self):
        with self.assertRaises(json.JSONDecodeError):
            export.redact_record("stream.jsonl", '{}\n{"broken"', self.redact)

    def test_no_domain_exemption_or_scalar_assumption(self):
        src = {
            "user_id": 1234,
            "api_key": ["private"],
            "text": "member@anthropic.com.example",
        }
        result = json.loads(export.redact_record("manifest.json", json.dumps(src), self.redact))
        self.assertEqual(result, {"user_id": "<id>", "api_key": "<secret>", "text": "<email>"})

    def test_duplicate_keys_and_collisions(self):
        for src in ('{"a":1,"a":2}', '{"a@x.org":1,"b@x.org":2}'):
            with self.assertRaises(ValueError):
                export.redact_record("manifest.json", src, self.redact)

    def test_unicode_and_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stream.jsonl"
            path.write_text('{"text":"one\u2028two"}\n{}\n', encoding="utf-8")
            self.assertEqual(len(export.grade.read_events(path)), 2)
            path.write_text("{}\nbroken\n{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                export.grade.read_events(path)

    def test_no_overwrite_or_incomplete_publication(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            base = Path(tmp)
            rec = base / "records" / "123456abcdef"
            rec.mkdir(parents=True)
            manifest = rec / "manifest.json"
            manifest.write_text('{"token":"../escape"}', encoding="utf-8")
            for out in (base, rec / "out"):
                with self.assertRaises(SystemExit):
                    export.main([str(out), str(rec)])
            with self.assertRaises(ValueError):
                export.main([str(base / "out"), str(rec)])
            self.assertFalse((base / "out").exists())
            self.assertTrue(manifest.exists())
            with self.assertRaises(SystemExit):
                export.main([str(base / "out"), str(rec), str(rec)])

    def test_audit_rejects_changed_evidence(self):
        import audit_results as audit

        original = audit.ROOT / "e6"
        if not original.is_dir():
            self.skipTest("requires published E6 evidence")
        row = json.loads((original / "grades.jsonl").read_text(encoding="utf-8").split("\n")[0])
        prompts = {p["id"]: p for p in audit.read(audit.PROMPTS)["prompts"]}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / row["token"]
            shutil.copytree(original / row["token"], folder)
            audit.check_record(folder, row, "e6", prompts)
            manifest = folder / "manifest.json"
            data = audit.read(manifest)
            data["repeat"] += 1
            manifest.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "identity"):
                audit.check_record(folder, row, "e6", prompts)
            (folder / "transcript.md").unlink()
            with self.assertRaisesRegex(ValueError, "attachment"):
                audit.check_record(folder, row, "e6", prompts)
