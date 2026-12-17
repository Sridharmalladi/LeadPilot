"""Desktop behavior tests. These never call a model or a public website."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import unittest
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
        self.assertEqual(window.agent_list.count(), 5)
        self.assertIn("Enter two company websites", window.report_view.toPlainText())
        window.close()

    def test_settings_key_is_masked_and_session_only(self):
        from app import SettingsDialog
        from PySide6.QtWidgets import QLineEdit
        dialog = SettingsDialog("", "test/model")
        self.assertEqual(dialog.key_field.echoMode(), QLineEdit.EchoMode.Password)
        self.assertIn("session", dialog.description.text().lower())
        dialog.close()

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
        self.assertGreaterEqual(window.report_view.height(), 100)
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

    def test_three_views_update_live_and_preserve_raw_stage_output(self):
        from app import MainWindow
        from fixtures import OUTPUTS, SOURCES
        import json
        window = MainWindow()
        self.assertEqual([window.tabs.tabText(i) for i in range(3)], ['Summary', 'Briefing', 'Agent output'])
        window.update_progress('collection', 'running', 0, {'role': 'seller', 'sources': SOURCES[:1], 'cached': False})
        window.update_progress('seller', 'running', 0, None)
        self.assertTrue(window.flow.timer.isActive())
        window.update_progress('seller', 'completed', 1.2, OUTPUTS['seller'])
        self.assertIn('Inventory software', window.summary_view.toPlainText())
        self.assertIn('Inventory software', window.report_view.toPlainText())
        window.agent_list.setCurrentRow(0)
        self.assertEqual(json.loads(window.agent_output.toPlainText()), OUTPUTS['seller'])
        section = window.report_view.sections['seller']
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
        for index, role in enumerate(sample_report()['agents']):
            window.tabs.setCurrentIndex(0)
            window.agent_list.setCurrentRow(index)
            self.assertEqual(set(window.report_view.sections), {role})
            self.assertEqual(set(window.summary_view.sections), {role})
            self.assertEqual(window.tabs.currentIndex(), 0)
        self.assertTrue(all(state == 'recorded' for state in window.flow.states.values()))
        window.flow.set_motion_enabled(False)
        window.update_progress('seller', 'running', 0, None)
        self.assertFalse(window.flow.timer.isActive())
        window.update_progress('seller', 'failed', 1, None)
        window.close()
