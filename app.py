"""LeadPilot's single window. Network work belongs in background workers."""
import os
from pathlib import Path
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QMainWindow, QPushButton, QSplitter,
    QTextBrowser, QVBoxLayout, QWidget,
)

AGENT_NAMES = ["Seller research", "Prospect research", "Opportunity finder", "Sales writer", "Reviewer"]


class SettingsDialog(QDialog):
    def __init__(self, key, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("LeadPilot settings")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        self.description = QLabel("Your key stays in this session. Model calls may consume OpenRouter credits.")
        self.description.setWordWrap(True)
        layout.addWidget(self.description)
        form = QFormLayout()
        self.key_field = QLineEdit(key)
        self.key_field.setEchoMode(QLineEdit.EchoMode.Password)
        self.model_field = QLineEdit(model)
        form.addRow("API key", self.key_field)
        form.addRow("Model", self.model_field)
        layout.addLayout(form)
        self.test_button = QPushButton("Test connection")
        self.test_button.setEnabled(False)
        layout.addWidget(self.test_button)
        self.test_status = QLabel("Choose an OpenRouter text model, then test before analyzing.")
        self.test_status.setWordWrap(True)
        layout.addWidget(self.test_status)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.api_key = os.environ.get("OPENROUTER_API_KEY", "")
        self.model = os.environ.get("OPENROUTER_MODEL", "openai/gpt-4.1-mini")
        self.report = None
        self.setWindowTitle("LeadPilot")
        self.resize(1150, 760)
        self.setMinimumSize(840, 620)
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)
        header = QHBoxLayout()
        title = QLabel("LeadPilot")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch()
        settings = QPushButton("Settings")
        settings.clicked.connect(self.open_settings)
        header.addWidget(settings)
        layout.addLayout(header)
        fields = QHBoxLayout()
        self.seller_field = QLineEdit()
        self.seller_field.setPlaceholderText("interface.ai")
        self.prospect_field = QLineEdit()
        self.prospect_field.setPlaceholderText("regions.com")
        for label, field in [("Seller website", self.seller_field), ("Prospect website", self.prospect_field)]:
            column = QVBoxLayout()
            caption = QLabel(label)
            caption.setBuddy(field)
            column.addWidget(caption)
            column.addWidget(field)
            fields.addLayout(column)
        layout.addLayout(fields)
        buttons = QHBoxLayout()
        self.analyze_button = QPushButton("Analyze companies")
        self.analyze_button.setObjectName("primary")
        self.analyze_button.setEnabled(False)
        self.load_button = QPushButton("Load saved report")
        self.load_button.setEnabled(False)
        buttons.addWidget(self.analyze_button)
        buttons.addWidget(self.load_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.mode_label = QLabel("Live analysis · Public company sources · Five agent calls")
        self.mode_label.setWordWrap(True)
        layout.addWidget(self.mode_label)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        activity = QWidget()
        activity_layout = QVBoxLayout(activity)
        activity_layout.setContentsMargins(0, 0, 12, 0)
        activity_layout.addWidget(QLabel("Agent activity"))
        self.agent_list = QListWidget()
        for name in AGENT_NAMES:
            self.agent_list.addItem(f"{name}\nWaiting")
        activity_layout.addWidget(self.agent_list)
        splitter.addWidget(activity)
        self.report_view = QTextBrowser()
        self.report_view.setOpenExternalLinks(False)
        self.report_view.setHtml("<h2>Sales briefing</h2><p>Enter two company websites to begin.</p>"
                                 "<p>Research, opportunities, a meeting brief and an email draft will appear here, with links to their evidence.</p>")
        splitter.addWidget(self.report_view)
        splitter.setSizes([230, 800])
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)
        footer = QHBoxLayout()
        self.status_label = QLabel("Set your API key in Settings to run live research.")
        self.status_label.setWordWrap(True)
        footer.addWidget(self.status_label, 1)
        self.copy_button = QPushButton("Copy draft")
        self.save_button = QPushButton("Save report")
        self.copy_button.setEnabled(False)
        self.save_button.setEnabled(False)
        footer.addWidget(self.copy_button)
        footer.addWidget(self.save_button)
        layout.addLayout(footer)

    def open_settings(self):
        dialog = SettingsDialog(self.api_key, self.model, self)
        if dialog.exec():
            self.api_key = dialog.key_field.text().strip()
            self.model = dialog.model_field.text().strip()


def main():
    application = QApplication(sys.argv)
    application.setApplicationName("LeadPilot")
    application.setOrganizationName("LeadPilot")
    style = Path(__file__).with_name("style.qss")
    application.setStyleSheet(style.read_text(encoding="utf-8"))
    window = MainWindow()
    window.show()
    sys.exit(application.exec())


if __name__ == "__main__":
    main()
