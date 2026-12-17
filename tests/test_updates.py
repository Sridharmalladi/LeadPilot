import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fixtures import SOURCES


class UpdateTests(unittest.TestCase):
    def test_six_agent_report_round_trip_preserves_audit(self):
        from fixtures import OUTPUTS, DRAFT
        from storage import save_report, load_report
        report = {'schema_version': 2, 'started_at': '2026-12-17T00:00:00+00:00', 'completed_at': '2026-12-17T00:01:00+00:00', 'model': 'test/model', 'sources': SOURCES, 'agents': OUTPUTS, 'timings': {r: 1 for r in OUTPUTS}, 'report': DRAFT, 'warnings': [], 'user_supplied_selling_context': ''}
        with tempfile.TemporaryDirectory() as folder:
            path = save_report(report, Path(folder)/'run.json')
            self.assertEqual(load_report(path)['agents']['auditor'], OUTPUTS['auditor'])

    def test_auditor_rejects_invented_quotes_and_missing_evidence(self):
        from agents import validate_output, AgentError
        audit = {'checks': [{'claim': 'Inventory software', 'verdict': 'supported', 'reason': 'Documented', 'evidence': [{'source_id': 'S1', 'quote': 'Seller provides inventory software.'}]}], 'warnings': []}
        validate_output('auditor', audit, SOURCES)
        referenced = copy.deepcopy(audit)
        referenced['checks'][0]['evidence'] = [{'source_id': 'S1', 'quote_id': 'S1Q1'}]
        validate_output('auditor', referenced, SOURCES)
        referenced['checks'][0]['evidence'][0]['quote_id'] = 'S1Q999'
        with self.assertRaises(AgentError): validate_output('auditor', referenced, SOURCES)
        for evidence in [[{'source_id': 'S1', 'quote': 'Invented quotation'}], [], [{'source_id': 'S99', 'quote': 'X'}]]:
            bad = copy.deepcopy(audit); bad['checks'][0]['evidence'] = evidence
            with self.assertRaises(AgentError): validate_output('auditor', bad, SOURCES)

    def test_catalog_is_offline_many_to_many_and_recents_are_bounded(self):
        from companies import COMPANIES, suggestions, remember, load_recents
        self.assertEqual(len(COMPANIES), 20)
        self.assertEqual(suggestions('posthog')[0]['url'], 'https://posthog.com/')
        matches = suggestions('', 'https://posthog.com/')
        self.assertGreaterEqual(len(matches), 3)
        self.assertNotIn('https://posthog.com/', [c['url'] for c in matches])
        self.assertEqual(suggestions('unknown.invalid'), [])
        self.assertTrue(suggestions('', 'https://['))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'recent.json'
            remember('https://posthog.com/', path); remember('https://posthog.com/', path)
            remember('https://bank.example/', path)
            self.assertEqual(load_recents(path), ['posthog.com'])

    def test_persistent_settings_have_private_permissions(self):
        from config import save_settings, load_settings
        with tempfile.TemporaryDirectory() as folder, patch('config.application_dir', return_value=Path(folder)), patch.dict('os.environ', {}, clear=True), patch('config.development_env', return_value=Path(folder)/'absent'):
            save_settings('test-key', 'test/model')
            self.assertEqual(load_settings(), ('test-key', 'test/model'))
            self.assertEqual((Path(folder)/'.env').stat().st_mode & 0o777, 0o600)
