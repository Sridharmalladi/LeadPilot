"""Desktop behavior tests. These never call a model or a public website."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import unittest
from PySide6.QtWidgets import QApplication


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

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
