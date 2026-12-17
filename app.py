"""LeadPilot's single window. Network work belongs in background workers."""
import json
import time
from pathlib import Path
import sys

from PySide6.QtCore import Qt, QThread, Signal, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFontDatabase
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QMainWindow, QPushButton, QSplitter,
    QTextBrowser, QVBoxLayout, QWidget, QCheckBox, QComboBox, QFileDialog,
    QPlainTextEdit, QTabWidget, QScrollArea,
)
from agents import ROLES, run_pipeline, test_connection
from config import load_settings
from research import fetch_pages, normalize_url, resolve_public
from storage import application_dir, load_report, report_html, report_markdown, save_report
from urllib.parse import urlsplit

AGENT_NAMES = ["Seller research", "Prospect research", "Opportunity finder", "Sales writer", "Reviewer"]


class Worker(QThread):
    progress = Signal(str, str, float, object)
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, operation, parent=None):
        super().__init__(parent)
        self.operation = operation

    def run(self):
        try:
            self.succeeded.emit(self.operation(self.progress.emit))
        except (ValueError, OSError) as error:
            self.failed.emit(str(error))
        except Exception:
            self.failed.emit("An unexpected error interrupted the run. Retry or load a saved report.")


def collect_and_analyze(seller_url, prospect_url, key, model, options, progress):
    progress("collection", "running", 0.0, None)
    results = []
    for role, url, prefix in (("seller", seller_url, "S"), ("prospect", prospect_url, "P")):
        extras = [item["url"] for item in options["extras"] if item["role"] == role]
        pasted = options.get("pasted") if options.get("paste_role") == role else None
        result = fetch_pages(url, prefix, extra_urls=extras, pasted=pasted, use_cache=options["use_cache"])
        results.append(result)
        progress("collection", "running", 0.0, {"role": role, **result})
    report = run_pipeline(results[0]["sources"], results[1]["sources"], key, model,
                          selling_context=options["selling_context"], progress=progress)
    for result in results:
        report["warnings"].extend(result["warnings"])
        if result["cached"]:
            report["warnings"].append("Cached source snapshots reused, originally collected: " + ", ".join(s["id"] + " " + str(s["fetched_at"]) for s in result["sources"]))
    save_report(report)
    return report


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
        self.test_button.clicked.connect(self.test_model)
        layout.addWidget(self.test_button)
        self.test_status = QLabel("Choose an OpenRouter text model, then test before analyzing.")
        self.test_status.setWordWrap(True)
        layout.addWidget(self.test_status)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.buttons = buttons
        self.worker = None

    def test_model(self):
        key, model = self.key_field.text().strip(), self.model_field.text().strip()
        self.test_button.setEnabled(False)
        self.buttons.setEnabled(False)
        self.test_status.setText("Testing a real model call…")
        self.worker = Worker(lambda progress: test_connection(key, model), self)
        self.worker.succeeded.connect(self.test_status.setText)
        self.worker.failed.connect(self.test_status.setText)
        self.worker.finished.connect(lambda: self.test_button.setEnabled(True))
        self.worker.finished.connect(lambda: self.buttons.setEnabled(True))
        self.worker.start()

    def reject(self):
        if self.worker and self.worker.isRunning():
            return
        super().reject()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.api_key, self.model = load_settings()
        self.report = None
        self.worker = None
        self.outputs = {}
        self.running_agents = {}
        self.elapsed_timer = QTimer(self)
        self.elapsed_timer.setInterval(500)
        self.elapsed_timer.timeout.connect(self.refresh_elapsed)
        self.elapsed_timer.start()
        self.setWindowTitle("LeadPilot")
        self.resize(1150, 760)
        self.setMinimumSize(840, 620)
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(12)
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
        self.extras_box = QPushButton("Additional sources & selling context (optional)")
        self.extras_box.setCheckable(True)
        self.extras_box.setChecked(False)
        layout.addWidget(self.extras_box, alignment=Qt.AlignmentFlag.AlignLeft)
        self.extras_content = QWidget()
        self.extras_content.setObjectName("extraContent")
        form = QFormLayout(self.extras_content)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setContentsMargins(0, 0, 0, 0)
        self.selling_context = QLineEdit()
        self.selling_context.setPlaceholderText("User-supplied context, not website evidence")
        form.addRow("What are we selling?", self.selling_context)
        self.extra_fields = []
        for index in range(2):
            row = QHBoxLayout()
            role = QComboBox()
            role.addItems(["Seller", "Prospect"])
            url = QLineEdit()
            url.setPlaceholderText("Accessible official source URL")
            row.addWidget(role)
            row.addWidget(url, 1)
            form.addRow(f"Extra source {index + 1}", row)
            self.extra_fields.append((role, url))
        row = QHBoxLayout()
        self.paste_role = QComboBox()
        self.paste_role.addItems(["Seller", "Prospect"])
        self.paste_url = QLineEdit()
        self.paste_url.setPlaceholderText("Original public source URL for pasted text")
        row.addWidget(self.paste_role)
        row.addWidget(self.paste_url, 1)
        form.addRow("Paste a source", row)
        self.pasted_text = QPlainTextEdit()
        self.pasted_text.setPlaceholderText("Actual source text only — labeled user-provided, not fetched")
        self.pasted_text.setMaximumHeight(70)
        form.addRow("Source text", self.pasted_text)
        self.cache_check = QCheckBox("Reuse saved source snapshots if available (original dates will be shown)")
        self.cache_check.setToolTip("Cached evidence keeps its original collection date. New agent calls still run.")
        form.addRow(self.cache_check)
        self.extras_scroll = QScrollArea()
        self.extras_scroll.setWidgetResizable(True)
        self.extras_scroll.setWidget(self.extras_content)
        self.extras_scroll.setMinimumHeight(100)
        self.extras_scroll.setMaximumHeight(120)
        self.extras_scroll.setVisible(False)
        self.extras_box.toggled.connect(self.extras_scroll.setVisible)
        layout.addWidget(self.extras_scroll)
        buttons = QHBoxLayout()
        self.analyze_button = QPushButton("Analyze companies")
        self.analyze_button.setObjectName("primary")
        self.analyze_button.clicked.connect(self.start_analysis)
        self.load_button = QPushButton("Load saved report")
        self.load_button.clicked.connect(self.choose_report)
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
        self.report_view.setMinimumHeight(120)
        self.report_view.setOpenExternalLinks(False)
        self.report_view.anchorClicked.connect(self.inspect_source)
        self.report_view.setHtml("<h2>Sales briefing</h2><p>Enter two company websites to begin.</p>"
                                 "<p>Research, opportunities, a meeting brief and an email draft will appear here, with links to their evidence.</p>")
        self.tabs = QTabWidget()
        self.tabs.addTab(self.report_view, "Briefing")
        self.agent_output = QPlainTextEdit()
        self.agent_output.setReadOnly(True)
        self.agent_output.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.tabs.addTab(self.agent_output, "Agent output")
        splitter.addWidget(self.tabs)
        splitter.setSizes([230, 800])
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)
        footer = QHBoxLayout()
        self.status_label = QLabel("Ready for live research. Model calls may consume credits." if self.api_key else "Set your API key in Settings to run live research.")
        self.status_label.setWordWrap(True)
        footer.addWidget(self.status_label, 1)
        self.copy_button = QPushButton("Copy draft")
        self.save_button = QPushButton("Save report")
        self.copy_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.copy_button.clicked.connect(self.copy_draft)
        self.save_button.clicked.connect(self.export_report)
        self.agent_list.currentRowChanged.connect(self.inspect_agent)
        self.seller_field.returnPressed.connect(self.start_analysis)
        self.prospect_field.returnPressed.connect(self.start_analysis)
        footer.addWidget(self.copy_button)
        footer.addWidget(self.save_button)
        layout.addLayout(footer)

    def open_settings(self):
        dialog = SettingsDialog(self.api_key, self.model, self)
        if dialog.exec():
            self.api_key = dialog.key_field.text().strip()
            self.model = dialog.model_field.text().strip()
            self.status_label.setText("Settings updated for this session. Calls may consume credits.")

    def analysis_options(self):
        extras = []
        for role, field in self.extra_fields:
            if field.text().strip():
                extras.append({"role": role.currentText().lower(), "url": normalize_url(field.text())})
        pasted = None
        if self.pasted_text.toPlainText().strip():
            pasted = {"url": normalize_url(self.paste_url.text()), "text": self.pasted_text.toPlainText()}
        return {"extras": extras, "pasted": pasted, "paste_role": self.paste_role.currentText().lower(),
                "use_cache": self.cache_check.isChecked(), "selling_context": self.selling_context.text().strip()[:1000]}

    def start_analysis(self):
        if self.worker and self.worker.isRunning():
            return
        try:
            seller, prospect = normalize_url(self.seller_field.text()), normalize_url(self.prospect_field.text())
            options = self.analysis_options()
            if not self.api_key or not self.model:
                raise ValueError("Set your OpenRouter key and model in Settings or .env first.")
        except ValueError as error:
            self.status_label.setText(str(error))
            return
        self.outputs = {}
        self.running_agents = {}
        self.agent_list.setCurrentRow(-1)
        for index, name in enumerate(AGENT_NAMES):
            self.agent_list.item(index).setText(name + "\nWaiting")
        self.set_busy(True)
        self.mode_label.setText("Live analysis in progress. " + ("Previous completed report remains below." if self.report else "Fetching public company sources."))
        key, model = self.api_key, self.model
        self.worker = Worker(lambda progress: collect_and_analyze(seller, prospect, key, model, options, progress), self)
        self.worker.progress.connect(self.update_progress)
        self.worker.succeeded.connect(lambda report: self.display_report(report, replay=False))
        self.worker.failed.connect(self.analysis_failed)
        self.worker.finished.connect(lambda: self.set_busy(False))
        self.worker.start()

    def set_busy(self, busy):
        for control in (self.analyze_button, self.load_button, self.seller_field, self.prospect_field, self.extras_box):
            control.setEnabled(not busy)

    def update_progress(self, role, status, elapsed, output):
        if role == "collection":
            if output:
                dates = ", ".join(s["id"] + " " + str(s["fetched_at"]) for s in output["sources"])
                self.status_label.setText(("Using cached snapshots: " if output["cached"] else "Collected sources: ") + dates)
            else:
                self.status_label.setText("Collecting public website pages and checking robots.txt…")
            return
        index = ROLES.index(role)
        if status == "running":
            self.running_agents[role] = time.monotonic()
        else:
            self.running_agents.pop(role, None)
        duration = f" · {elapsed:.1f}s" if status != "running" else ""
        self.agent_list.item(index).setText(AGENT_NAMES[index] + "\n" + status.capitalize() + duration)
        self.status_label.setText(AGENT_NAMES[index] + ": " + status + duration)
        if output is not None:
            self.outputs[role] = output
            if self.agent_list.currentRow() == index:
                self.inspect_agent(index)

    def refresh_elapsed(self):
        for role, started in self.running_agents.items():
            index = ROLES.index(role)
            self.agent_list.item(index).setText(AGENT_NAMES[index] + f"\nRunning · {time.monotonic() - started:.1f}s")

    def analysis_failed(self, error):
        safe = error.replace(self.api_key, "[redacted]") if self.api_key else error
        self.status_label.setText(safe + " Retry analysis or load a saved report.")
        self.mode_label.setText("Live analysis failed. " + ("Previous completed report remains available." if self.report else "No completed report was created."))

    def display_report(self, report, replay=False):
        self.report = report
        self.outputs = report["agents"].copy()
        self.report_view.setHtml(report_html(report))
        self.tabs.setCurrentIndex(0)
        self.copy_button.setEnabled(True)
        self.save_button.setEnabled(True)
        for index, role in enumerate(ROLES):
            self.agent_list.item(index).setText(AGENT_NAMES[index] + f"\n{'Recorded' if replay else 'Completed'} · {report['timings'][role]:.1f}s")
        self.mode_label.setText(("Saved run — recorded on " if replay else "Live run completed on ") + report["completed_at"] + ("; no live agent calls." if replay else "; " + report["model"]))
        self.status_label.setText("Saved report opened offline." if replay else "Complete. Report and evidence saved locally.")
        if self.agent_list.currentRow() >= 0:
            self.inspect_agent(self.agent_list.currentRow())
            self.tabs.setCurrentIndex(0)

    def inspect_agent(self, index):
        if index < 0:
            return
        role = ROLES[index]
        output = self.outputs.get(role)
        self.agent_output.setPlainText(json.dumps(output, indent=2, ensure_ascii=False) if output else "This agent has not produced an output for this run.")
        self.tabs.setCurrentIndex(1)

    def choose_report(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open a completed LeadPilot run", str(application_dir() / "reports"), "LeadPilot reports (*.json)")
        if path:
            self.open_report(path)

    def open_report(self, path):
        try:
            self.display_report(load_report(path), replay=True)
        except (ValueError, OSError) as error:
            self.status_label.setText("Could not open saved run: " + str(error))

    def copy_draft(self):
        if self.report:
            draft = self.report["report"]
            QApplication.clipboard().setText("Subject: " + draft["email_subject"] + "\n\n" + draft["email_body"])
            self.status_label.setText("Email draft copied. Review before sending.")

    def export_report(self):
        if not self.report:
            return
        path, selected = QFileDialog.getSaveFileName(self, "Save report", str(Path.home() / "Desktop" / "LeadPilot.json"), "LeadPilot JSON (*.json);;Markdown (*.md)")
        if path:
            try:
                if path.lower().endswith(".md") or selected.startswith("Markdown"):
                    Path(path).with_suffix(".md").write_text(report_markdown(self.report), encoding="utf-8")
                else:
                    save_report(self.report, Path(path).with_suffix(".json"))
                self.status_label.setText("Report exported.")
            except (ValueError, OSError) as error:
                self.status_label.setText("Could not save report: " + str(error))

    def inspect_source(self, link):
        if not self.report or link.scheme() != "source":
            return
        source = next((s for s in self.report["sources"] if s["id"] == link.path()), None)
        if not source:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Evidence · " + source["id"])
        dialog.resize(720, 560)
        layout = QVBoxLayout(dialog)
        info = QLabel(source["title"] + "\n" + source["url"] + "\n" + source["origin"] + " · " + str(source.get("fetched_at") or source.get("provided_at")))
        info.setTextFormat(Qt.TextFormat.PlainText)
        info.setWordWrap(True)
        layout.addWidget(info)
        excerpt = QPlainTextEdit(source["text"])
        excerpt.setReadOnly(True)
        layout.addWidget(excerpt, 1)
        open_button = QPushButton("Open original website")
        open_button.clicked.connect(lambda: self.open_original(source["url"], dialog, open_button))
        layout.addWidget(open_button)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(dialog.reject)
        layout.addWidget(close)
        dialog.exec()

    def open_original(self, url, dialog, button):
        def validate(progress):
            public_url = normalize_url(url)
            parts = urlsplit(public_url)
            resolve_public(parts.hostname, 443 if parts.scheme == "https" else 80)
            return public_url
        button.setEnabled(False)
        dialog.source_worker = Worker(validate, dialog)
        dialog.source_worker.succeeded.connect(lambda value: QDesktopServices.openUrl(QUrl(value)))
        dialog.source_worker.failed.connect(lambda error: self.status_label.setText(error))
        dialog.source_worker.finished.connect(dialog.accept)
        # Keep the worker owned by the main window if the source dialog closes.
        dialog.source_worker.setParent(self)
        dialog.source_worker.start()

    def closeEvent(self, event):
        if any(thread.isRunning() for thread in self.findChildren(Worker)):
            self.status_label.setText("Please wait for the current bounded network request to finish before closing.")
            event.ignore()
        else:
            event.accept()


def main():
    application = QApplication(sys.argv)
    application.styleHints().setColorScheme(Qt.ColorScheme.Light)
    application.setApplicationName("LeadPilot")
    application.setOrganizationName("LeadPilot")
    application.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont))
    style = Path(__file__).with_name("style.qss")
    application.setStyleSheet(style.read_text(encoding="utf-8"))
    window = MainWindow()
    window.show()
    if len(sys.argv) == 3 and sys.argv[1] == "--replay":
        window.open_report(sys.argv[2])
    sys.exit(application.exec())


if __name__ == "__main__":
    main()
