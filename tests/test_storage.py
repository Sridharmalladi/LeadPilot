import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fixtures import OUTPUTS, SOURCES, DRAFT


def sample_report():
    return {"schema_version": 1, "started_at": "2026-12-16T12:00:00+00:00", "completed_at": "2026-12-16T12:01:00+00:00",
            "model": "test/model", "sources": copy.deepcopy(SOURCES), "agents": {k: copy.deepcopy(v) for k,v in OUTPUTS.items() if k != "auditor"},
            "timings": {role: 1.2 for role in OUTPUTS if role != "auditor"}, "report": copy.deepcopy(DRAFT), "warnings": [],
            "user_supplied_selling_context": ""}


class StorageTests(unittest.TestCase):
    def test_report_round_trip_needs_no_network_or_key(self):
        from storage import save_report, load_report, report_markdown
        with tempfile.TemporaryDirectory() as folder, patch("requests.post", side_effect=AssertionError("offline")), patch("requests.Session.get", side_effect=AssertionError("offline")):
            path = save_report(sample_report(), Path(folder) / "run.json")
            report = load_report(path)
        self.assertEqual(report["agents"]["writer"], OUTPUTS["writer"])
        self.assertIn("https://seller.example.com/", report_markdown(report))
        self.assertIn("recorded", report_markdown(report).lower())

    def test_credentials_and_incomplete_or_modified_reports_cannot_be_saved(self):
        from storage import save_report
        for mutate in [lambda r: r.update(api_key="private"), lambda r: r["agents"].pop("reviewer"), lambda r: r["report"].update(pitch="tampered")]:
            report = sample_report()
            mutate(report)
            with tempfile.TemporaryDirectory() as folder, self.assertRaises(ValueError):
                save_report(report, Path(folder) / "run.json")
            self.assertFalse(Path(folder, "run.json").exists())

    def test_report_rendering_escapes_untrusted_html_and_model_links(self):
        from storage import report_html
        report = sample_report()
        report["agents"]["seller"]["summary"] = '<img src="file:///etc/passwd"><script>bad()</script> [S1]'
        html = report_html(report)
        self.assertNotIn("<img", html)
        self.assertIn("&lt;img", html)
        self.assertIn('href="source:S1"', html)
