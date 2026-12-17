import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fixtures import SOURCES


class UpdateTests(unittest.TestCase):
    def test_curated_homepages_use_accessible_official_sources_only(self):
        from companies import research_url
        self.assertEqual(research_url('https://www.perplexity.ai/'), 'https://docs.perplexity.ai/')
        self.assertEqual(research_url('https://gamma.app/'), 'https://developers.gamma.app/docs/getting-started')
        self.assertEqual(research_url('https://www.canva.com/'), 'https://www.canva.dev/docs/connect/')
        self.assertEqual(research_url('https://www.canva.com/custom-page'), 'https://www.canva.com/custom-page')
        self.assertEqual(research_url('https://custom.example/'), 'https://custom.example/')

    def test_analysis_uses_official_documentation_and_discloses_narrower_coverage(self):
        from app import collect_and_analyze
        from test_storage import sample_report
        calls = []
        def fetch(url, prefix, **kwargs):
            calls.append(url)
            return {'sources': [{'id': prefix+'1', 'url': url, 'title': 'Official overview', 'text': 'Documented platform capabilities', 'fetched_at': '2026-12-17T00:00:00+00:00', 'origin': 'fetched'}], 'warnings': [], 'cached': False}
        options = {'extras': [], 'pasted': None, 'paste_role': 'seller', 'use_cache': False, 'selling_context': ''}
        with patch('app.fetch_pages', side_effect=fetch), patch('app.run_pipeline', return_value=sample_report()) as pipeline, patch('app.save_report'):
            report = collect_and_analyze('https://modal.com/', 'https://www.canva.com/', 'test-key', 'test/model', options, lambda *a: None)
        self.assertEqual(calls, ['https://modal.com/', 'https://www.canva.dev/docs/connect/'])
        self.assertEqual(pipeline.call_args.args[1][0]['url'], 'https://www.canva.dev/docs/connect/')
        self.assertTrue(any('not the entire company' in w for w in report['warnings']))
        with patch('app.fetch_pages') as fetch:
            with self.assertRaises(ValueError):
                collect_and_analyze('file://gamma.app/', 'https://modal.com/', 'key', 'model', options, lambda *a: None)
            fetch.assert_not_called()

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
        self.assertEqual({c['name'] for c in COMPANIES}, {'Braintrust','Langfuse','Modal','Unstructured','Gamma','Perplexity','Canva','Notion'})
        expected = {'braintrust.dev': {'gamma.app','perplexity.ai'}, 'langfuse.com': {'perplexity.ai','notion.com'}, 'modal.com': {'gamma.app','canva.com'}, 'unstructured.io': {'notion.com','canva.com'}}
        self.assertEqual(len(suggestions(seller=True)), 4)
        self.assertEqual(len(suggestions(seller=False)), 4)
        for seller, buyers in expected.items():
            rows = suggestions('', seller, seller=False, recents=['modal.com','canva.com'])
            self.assertEqual({r['domain'] for r in rows}, buyers)
            self.assertTrue(all(r['reason'] for r in rows))
        for buyer in {'gamma.app','perplexity.ai','canva.com','notion.com'}:
            self.assertEqual({r['domain'] for r in suggestions('', buyer, seller=True)}, {s for s, bs in expected.items() if buyer in bs})
        self.assertEqual(suggestions('canva', 'braintrust.dev', seller=False), [])
        self.assertEqual(suggestions('', 'unknown.invalid'), [])
        self.assertEqual(suggestions('unknown.invalid'), [])
        self.assertEqual(suggestions('', 'https://['), [])
        self.assertEqual(suggestions('braintrust')[0]['url'], 'https://www.braintrust.dev/')
        self.assertEqual(suggestions('', 'https://www.notion.so/', seller=True), suggestions('', 'notion.com', seller=True))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'recent.json'
            remember('https://www.braintrust.dev/', path); remember('https://www.braintrust.dev/', path)
            remember('https://bank.example/', path)
            self.assertEqual(load_recents(path), ['braintrust.dev'])

    def test_persistent_settings_have_private_permissions(self):
        from config import save_settings, load_settings
        with tempfile.TemporaryDirectory() as folder, patch('config.application_dir', return_value=Path(folder)), patch.dict('os.environ', {}, clear=True), patch('config.development_env', return_value=Path(folder)/'absent'):
            save_settings('test-key', 'test/model')
            self.assertEqual(load_settings(), ('test-key', 'test/model'))
            self.assertEqual((Path(folder)/'.env').stat().st_mode & 0o777, 0o600)
