"""Desktop behavior tests. These never call a model or a public website."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import unittest
from unittest.mock import patch
from PySide6.QtWidgets import QApplication


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        from pathlib import Path
        cls.qt.setStyleSheet(Path('style.qss').read_text())

    def test_empty_window_does_not_offer_a_fake_report(self):
        from app import MainWindow
        window = MainWindow()
        self.assertFalse(window.copy_button.isEnabled())
        self.assertFalse(window.save_button.isEnabled())
        self.assertEqual(window.agent_list.count(), 6)
        self.assertIn("Enter two company websites", window.summary_view.toPlainText())
        window.close()

    def test_settings_key_is_masked_and_local(self):
        from app import SettingsDialog
        from PySide6.QtWidgets import QLineEdit
        dialog = SettingsDialog("", "test/model")
        self.assertEqual(dialog.key_field.echoMode(), QLineEdit.EchoMode.Password)
        self.assertIn("local file", dialog.description.text().lower())
        dialog.close()

    def test_matching_swap_and_completion_do_not_analyze(self):
        from app import MainWindow
        from unittest.mock import patch
        from companies import COMPANIES
        window = MainWindow()
        with patch('requests.post', side_effect=AssertionError('No model calls for suggestions')):
            window.suggest_match()
            self.assertEqual(window.seller_field.text(), 'https://www.braintrust.dev/')
            self.assertEqual(window.prospect_field.text(), '')
            self.assertEqual(set(window.prospect_field.choices.values()), {'https://gamma.app/','https://www.perplexity.ai/'})
            window.prospect_field.setText('https://gamma.app/')
            window.swap_companies()
            self.assertEqual(window.seller_field.text(), 'https://gamma.app/')
            window.seller_field.setText('https://modal.com/')
            window.prospect_field.setText('https://www.perplexity.ai/')
            window.on_company_selected(True)
            self.assertEqual(window.prospect_field.text(), '')
            self.assertEqual(set(window.prospect_field.choices.values()), {'https://gamma.app/','https://www.canva.com/'})
            window.prospect_field.setText('https://custom.example/')
            window.on_company_selected(True)
            self.assertEqual(window.prospect_field.text(), 'https://custom.example/')
            window.seller_field.clear(); window.prospect_field.setText('https://www.notion.com/')
            window.on_company_selected(False)
            self.assertEqual(set(window.seller_field.choices.values()), {'https://langfuse.com/','https://unstructured.io/'})
            window.seller_field.setText('http://localhost')
            window.prospect_field.clear(); window.suggest_match()
            self.assertFalse(window.prospect_field.text())
        self.assertFalse(hasattr(window, 'motion_check'))
        self.assertEqual(window.tabs.count(), 2)
        window.close()

    @patch('company_input.load_recents', return_value=[])
    @patch('app.remember')
    def test_keyboard_company_selection_inserts_url_without_running_agents(self, _remember, _recents):
        from app import MainWindow
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        window = MainWindow(); window.show()
        window.seller_field.refresh(browse=True)
        menu = window.seller_field.menu
        menu.popup().setCurrentIndex(menu.completionModel().index(0, 0))
        QTest.keyClick(menu.popup(), Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertTrue(window.seller_field.text().startswith('https://'))
        self.assertIsNone(window.worker)
        self.assertEqual(set(window.prospect_field.choices.values()), {'https://gamma.app/','https://www.perplexity.ai/'})
        self.assertEqual(window.prospect_field.text(), '')
        menu = window.prospect_field.menu
        menu.popup().setCurrentIndex(menu.completionModel().index(0, 0))
        QTest.keyClick(menu.popup(), Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertEqual(window.prospect_field.text(), 'https://gamma.app/')
        self.assertEqual(window.seller_field.text(), 'https://www.braintrust.dev/')
        self.assertIsNone(window.worker)
        window.close()

    def test_expanded_sources_scroll_instead_of_compressing_input_controls(self):
        from app import MainWindow
        from PySide6.QtTest import QTest
        window = MainWindow()
        window.resize(840, 620)
        window.show()
        window.extras_box.setChecked(True)
        QTest.qWait(30)
        self.assertGreaterEqual(window.selling_context.height(), 30)
        self.assertGreater(window.extras_scroll.verticalScrollBar().maximum(), 0)
        self.assertGreaterEqual(window.summary_view.height(), 100)
        window.close()

    def test_replay_labels_recorded_outputs_and_copy_uses_revised_draft(self):
        from app import MainWindow
        from test_storage import sample_report
        window = MainWindow()
        window.display_report(sample_report(), replay=True)
        self.assertIn("no live agent calls", window.mode_label.text())
        self.assertTrue(window.copy_button.isEnabled())
        window.copy_draft()
        self.assertIn("Inventory discussion", self.qt.clipboard().text())
        window.agent_list.setCurrentRow(0)
        self.assertIn("Inventory software", window.agent_output.toPlainText())
        window.close()

    def test_api_failure_keeps_event_loop_and_previous_report(self):
        import threading
        from unittest.mock import patch
        from PySide6.QtTest import QTest
        from app import MainWindow
        from test_storage import sample_report
        gate = threading.Event()
        def fail(*args, **kwargs):
            gate.wait(2)
            raise ValueError("Provider unavailable")
        window = MainWindow()
        previous = sample_report()
        window.display_report(previous, replay=True)
        window.api_key = "test-session-key"
        window.seller_field.setText("example.com")
        window.prospect_field.setText("buyer.com")
        with patch("app.collect_and_analyze", side_effect=fail):
            window.start_analysis()
            self.assertFalse(window.analyze_button.isEnabled())
            QTest.qWait(30)
            self.assertTrue(window.worker.isRunning())
            gate.set()
            window.worker.wait(3000)
            QTest.qWait(30)
        self.assertIs(window.report, previous)
        self.assertIn("Provider unavailable", window.status_label.text())
        self.assertTrue(window.analyze_button.isEnabled())
        window.close()

    def test_two_views_update_live_and_preserve_raw_stage_output(self):
        from app import MainWindow
        from fixtures import OUTPUTS, SOURCES
        import json
        window = MainWindow()
        self.assertEqual([window.tabs.tabText(i) for i in range(2)], ['Summary', 'Agent output'])
        window.update_progress('collection', 'running', 0, {'role': 'seller', 'sources': SOURCES[:1], 'cached': False})
        window.update_progress('seller', 'running', 0, None)
        self.assertTrue(window.flow.timer.isActive())
        window.update_progress('seller', 'completed', 1.2, OUTPUTS['seller'])
        self.assertIn('Inventory software', window.summary_view.toPlainText())
        self.assertIn('Inventory software', window.summary_view.toPlainText())
        window.agent_list.setCurrentRow(0)
        self.assertEqual(json.loads(window.agent_output.toPlainText()), OUTPUTS['seller'])
        section = window.summary_view.sections['seller']
        section.toggle.setChecked(True)
        self.assertFalse(section.body.isHidden())
        section.toggle.setChecked(False)
        self.assertTrue(section.body.isHidden())
        window.close()

    def test_recorded_run_has_no_animation_and_tabs_follow_selected_agent(self):
        from app import MainWindow
        from test_storage import sample_report
        window = MainWindow()
        window.display_report(sample_report(), replay=True)
        self.assertFalse(window.flow.timer.isActive())
        from agents import ROLES
        for role in sample_report()['agents']:
            index = ROLES.index(role)
            window.tabs.setCurrentIndex(0)
            window.agent_list.setCurrentRow(index)
            self.assertEqual(set(window.summary_view.sections), {role})
            self.assertEqual(set(window.summary_view.sections), {role})
            self.assertEqual(window.tabs.currentIndex(), 0)
        self.assertTrue(all(state == 'recorded' for state in window.flow.states.values()))
        window.flow.set_motion_enabled(False)
        window.update_progress('seller', 'running', 0, None)
        self.assertFalse(window.flow.timer.isActive())
        window.update_progress('seller', 'failed', 1, None)
        window.close()
