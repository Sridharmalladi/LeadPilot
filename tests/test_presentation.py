import unittest
from fixtures import OUTPUTS


class PresentationTests(unittest.TestCase):
    def test_each_stage_has_a_short_conclusion_without_mutating_outputs(self):
        import copy
        from presentation import stage_summary, stage_sections
        original = copy.deepcopy(OUTPUTS)
        for role, output in OUTPUTS.items():
            with self.subTest(role=role):
                self.assertTrue(stage_summary(role, output))
                self.assertLessEqual(len(stage_summary(role, output).split()), 55)
                self.assertTrue(stage_sections(role, output))
        self.assertIn('Inventory software', stage_summary('seller', OUTPUTS['seller']))
        self.assertIn('hypothes', stage_summary('opportunities', OUTPUTS['opportunities']).lower())
        self.assertIn('1', stage_summary('reviewer', OUTPUTS['reviewer']))
        self.assertEqual(OUTPUTS, original)
        seller = {**OUTPUTS['seller'], 'summary': 'Broad company conclusion covering all products.'}
        self.assertEqual(stage_summary('seller', seller), 'Broad company conclusion covering all products.')

    def test_details_preserve_every_stage_field_and_escape_model_html(self):
        from presentation import stage_sections, rich_text
        sections = stage_sections('writer', OUTPUTS['writer'])
        text = str(sections)
        for field in ['meeting_brief', 'pitch', 'email_subject', 'email_body']:
            self.assertIn(OUTPUTS['writer'][field], text)
        self.assertIn('No evidence', str(stage_sections('reviewer', {
            **OUTPUTS['reviewer'], 'checks': [{'claim': 'Unproven', 'reason': 'No evidence', 'supported': False, 'source_ids': []}]})))
        rendered = rich_text('<img src="file:///secret"> [S1] [P99]', {'S1'})
        self.assertNotIn('<img', rendered)
        self.assertIn('href="source:S1"', rendered)
        self.assertNotIn('href="source:P99"', rendered)
