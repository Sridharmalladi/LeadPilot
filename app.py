"""LeadPilot's single window. Network work belongs in background workers."""
import json
import time
from pathlib import Path
import sys

from PySide6.QtCore import Qt, QThread, Signal, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFontDatabase, QPalette, QColor
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QMainWindow, QPushButton, QSplitter,
    QTextBrowser, QVBoxLayout, QWidget, QCheckBox, QComboBox, QFileDialog,
    QPlainTextEdit, QTabWidget, QScrollArea,
)
from agents import ROLES, run_pipeline, test_connection
from config import load_settings, save_settings
from company_input import CompanyInput
from companies import COMPANIES, PAIRINGS, domain, suggestions, remember, research_url
from research import fetch_pages, normalize_url, resolve_public
from storage import application_dir, load_report, report_markdown, save_report
from urllib.parse import urlsplit
from presentation import STAGES, stage_help
from ui_components import AgentFlow, StageView, logo_icon

AGENT_NAMES = [STAGES[r][0] for r in ROLES]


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
        url = normalize_url(url)  # Validate the original input before curated source routing.
        extras = [item["url"] for item in options["extras"] if item["role"] == role]
        pasted = options.get("pasted") if options.get("paste_role") == role else None
        source_url = research_url(url)
        result = fetch_pages(source_url, prefix, extra_urls=extras, pasted=pasted, use_cache=options["use_cache"])
        if source_url != url:
            result['warnings'].append('Source coverage: using official developer documentation at ' + source_url + ' instead of the homepage. This documents platform/API capabilities, not the entire company or its internal needs.')
            result['research_url'] = source_url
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
        self.description = QLabel("Your key is saved in a private local file on this Mac. Model calls may consume OpenRouter credits.")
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
        self.current_sources = []
        self.view_completed = False
        self.view_warnings = []
        self.follow_live = True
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
        self.setWindowIcon(logo_icon())
        mark = QLabel()
        mark.setPixmap(logo_icon().pixmap(42, 42))
        header.addWidget(mark)
        title = QLabel("LeadPilot")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch()
        settings = QPushButton("Settings")
        settings.clicked.connect(self.open_settings)
        header.addWidget(settings)
        layout.addLayout(header)
        fields = QHBoxLayout()
        self.seller_field = CompanyInput(seller=True)
        self.seller_field.setPlaceholderText("Search AI/software companies or enter a URL")
        self.prospect_field = CompanyInput(seller=False)
        self.prospect_field.setPlaceholderText("Search potential software clients or enter a URL")
        for label, field in [("Seller website", self.seller_field), ("Prospect website", self.prospect_field)]:
            column = QVBoxLayout()
            caption = QLabel(label)
            caption.setBuddy(field)
            column.addWidget(caption)
            column.addWidget(field)
            fields.addLayout(column)
        self.seller_field.counterpart = self.prospect_field.text
        self.prospect_field.counterpart = self.seller_field.text
        self.updating_selection = False
        self.seller_field.company_selected.connect(lambda: self.on_company_selected(True))
        self.prospect_field.company_selected.connect(lambda: self.on_company_selected(False))
        self.seller_field.editingFinished.connect(lambda: self.on_company_selected(True, open_popup=False))
        self.prospect_field.editingFinished.connect(lambda: self.on_company_selected(False, open_popup=False))
        self.swap_button = QPushButton('Swap')
        self.swap_button.clicked.connect(self.swap_companies)
        fields.addWidget(self.swap_button)
        layout.addLayout(fields)
        self.extras_box = QPushButton("Additional sources and selling context")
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
        self.match_button = QPushButton('Suggest match')
        self.match_button.clicked.connect(self.suggest_match)
        buttons.addWidget(self.match_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.mode_label = QLabel("Live analysis · Public company sources · Six agent calls")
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
            item = self.agent_list.item(self.agent_list.count()-1)
            help_text = stage_help(ROLES[self.agent_list.count()-1])
            item.setToolTip(help_text)
            item.setWhatsThis(help_text)
            item.setData(Qt.ItemDataRole.AccessibleDescriptionRole, help_text)
        activity_layout.addWidget(self.agent_list)
        splitter.addWidget(activity)
        workspace = QWidget()
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        self.flow = AgentFlow()
        self.extras_box.toggled.connect(self.update_flow_visibility)
        self.flow.selected.connect(self.select_stage)
        workspace_layout.addWidget(self.flow)
        self.summary_view = StageView(detailed=True)
        self.summary_view.source_clicked.connect(self.inspect_source)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.summary_view, "Summary")
        self.agent_output = QPlainTextEdit()
        self.agent_output.setReadOnly(True)
        self.agent_output.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.tabs.addTab(self.agent_output, "Agent output")
        workspace_layout.addWidget(self.tabs, 1)
        splitter.addWidget(workspace)
        splitter.setSizes([230, 800])
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)
        footer = QHBoxLayout()
        self.status_label = QLabel("Ready for live research. Model calls may consume credits." if self.api_key else "Set your API key in Settings to run live research.")
        self.status_label.setWordWrap(True)
        footer.addWidget(self.status_label, 1)
        self.previous_button = QPushButton('Previous report')
        self.previous_button.setVisible(False)
        self.previous_button.clicked.connect(self.show_previous_report)
        footer.addWidget(self.previous_button)
        self.copy_button = QPushButton("Copy draft")
        self.save_button = QPushButton("Save report")
        self.copy_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.copy_button.clicked.connect(self.copy_draft)
        self.save_button.clicked.connect(self.export_report)
        self.agent_list.currentRowChanged.connect(self.inspect_agent)
        self.agent_list.itemClicked.connect(lambda: setattr(self, 'follow_live', False))
        footer.addWidget(self.copy_button)
        footer.addWidget(self.save_button)
        layout.addLayout(footer)
        self.agent_list.setCurrentRow(0)

    def update_flow_visibility(self):
        self.flow.setVisible(self.height() >= 700 and not self.extras_box.isChecked())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'flow'):
            self.update_flow_visibility()

    def open_settings(self):
        dialog = SettingsDialog(self.api_key, self.model, self)
        if dialog.exec():
            self.api_key = dialog.key_field.text().strip()
            self.model = dialog.model_field.text().strip()
            try:
                save_settings(self.api_key, self.model)
                self.status_label.setText('Settings saved locally. Calls may consume credits.')
            except (ValueError, OSError) as error:
                self.status_label.setText('Could not persist settings: ' + str(error))

    def swap_companies(self):
        seller, prospect = self.seller_field.text(), self.prospect_field.text()
        self.seller_field.setText(prospect)
        self.prospect_field.setText(seller)

    def on_company_selected(self, seller, open_popup=True):
        if self.updating_selection:
            return
        source, target = (self.seller_field, self.prospect_field) if seller else (self.prospect_field, self.seller_field)
        company = next((c for c in COMPANIES if c['domain'] == domain(source.text()) and c['role'] == ('seller' if seller else 'prospect')), None)
        if company is None:
            target.refresh(browse=True, show=False)
            return
        self.updating_selection = True
        try:
            pair = (domain(source.text()), domain(target.text())) if seller else (domain(target.text()), domain(source.text()))
            target_known = any(c['domain'] == domain(target.text()) for c in COMPANIES)
            if target_known and pair not in PAIRINGS:
                target.clear()
            target.refresh(browse=True, show=False)
            if target.text():
                self.status_label.setText(PAIRINGS.get(pair, 'Manual pairing; fit has not been assessed.') + ' · Hypothesis to validate.')
            else:
                self.status_label.setText('Choose one of the two complementary companies. Fit is a hypothesis to validate.')
                if open_popup:
                    target.setFocus()
                    target.refresh(browse=True)
        finally:
            self.updating_selection = False

    def suggest_match(self):
        if not self.seller_field.text().strip() and not self.prospect_field.text().strip():
            self.seller_field.setText('https://www.braintrust.dev/')
        seller = bool(self.seller_field.text().strip())
        source, target = (self.seller_field, self.prospect_field) if seller else (self.prospect_field, self.seller_field)
        if not suggestions('', source.text(), seller=not seller):
            self.status_label.setText('No curated counterparts for this role. Enter a custom URL manually or choose a directory company.')
            return
        self.on_company_selected(seller)
        target.setFocus()
        target.refresh(browse=True)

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
        self.current_sources = []
        self.view_completed = False
        self.view_warnings = []
        self.follow_live = True
        self.running_agents = {}
        for index in range(len(ROLES)):
            self.agent_list.item(index).setHidden(False)
        self.flow.reset()
        self.refresh_views()
        self.tabs.setCurrentIndex(0)
        self.previous_button.setVisible(self.report is not None)
        self.agent_list.setCurrentRow(0)
        for index, name in enumerate(AGENT_NAMES):
            self.agent_list.item(index).setText(name + "\nWaiting")
        self.set_busy(True)
        self.mode_label.setText('Live analysis · Outputs appear as each agent completes. ' + ('Previous report is available separately.' if self.report else 'Fetching public company sources.'))
        key, model = self.api_key, self.model
        self.worker = Worker(lambda progress: collect_and_analyze(seller, prospect, key, model, options, progress), self)
        self.worker.progress.connect(self.update_progress)
        self.worker.succeeded.connect(lambda report: self.display_report(report, replay=False))
        self.worker.failed.connect(self.analysis_failed)
        self.worker.finished.connect(lambda: self.set_busy(False))
        self.worker.start()

    def set_busy(self, busy):
        for control in (self.analyze_button, self.load_button, self.seller_field, self.prospect_field, self.extras_box, self.extras_scroll, self.swap_button, self.match_button):
            control.setEnabled(not busy)

    def update_progress(self, role, status, elapsed, output):
        if role == "collection":
            self.flow.collection_running = True
            self.flow.sync_timer()
            if output:
                prefix = 'S' if output['role'] == 'seller' else 'P'
                self.current_sources = [s for s in self.current_sources if not s['id'].startswith(prefix)] + output['sources']
                dates = ", ".join(s["id"] + " " + str(s["fetched_at"]) for s in output["sources"])
                self.status_label.setText(("Using cached snapshots: " if output["cached"] else "Collected sources: ") + dates)
                if output.get('research_url'):
                    self.status_label.setText('Collected official documentation: ' + output['research_url'])
            else:
                self.status_label.setText("Collecting public website pages and checking robots.txt…")
            self.refresh_views()
            return
        index = ROLES.index(role)
        self.flow.collection_running = False
        self.flow.set_state(role, status)
        if self.agent_list.currentRow() == index:
            self.refresh_views()
        if status == "running":
            self.running_agents[role] = time.monotonic()
        else:
            self.running_agents.pop(role, None)
        duration = f" · {elapsed:.1f}s" if status != "running" else ""
        self.agent_list.item(index).setText(AGENT_NAMES[index] + "\n" + status.capitalize() + duration)
        self.status_label.setText((STAGES[role][1] if status == 'running' else AGENT_NAMES[index] + ': ' + status) + duration)
        if output is not None:
            self.outputs[role] = output
            if self.follow_live:
                self.agent_list.setCurrentRow(index)
            self.refresh_views()
            if self.agent_list.currentRow() == index:
                self.update_raw_output(index)

    def refresh_views(self, completed=None, warnings=None):
        if completed is not None:
            self.view_completed = completed
        if warnings is not None:
            self.view_warnings = warnings
        role = ROLES[max(0, self.agent_list.currentRow())]
        sources = [s for s in self.current_sources if s['id'].startswith('S' if role == 'seller' else 'P')] if role in ('seller', 'prospect') else self.current_sources
        for view in (self.summary_view,):
            status = 'collecting' if self.flow.collection_running else self.flow.states[role]
            view.set_outputs(self.outputs, sources, self.view_warnings, self.view_completed, role, status)

    def refresh_elapsed(self):
        for role, started in self.running_agents.items():
            index = ROLES.index(role)
            self.agent_list.item(index).setText(AGENT_NAMES[index] + f"\nRunning · {time.monotonic() - started:.1f}s")

    def analysis_failed(self, error):
        self.flow.collection_running = False
        self.flow.sync_timer()
        safe = error.replace(self.api_key, "[redacted]") if self.api_key else error
        self.status_label.setText(safe + " Retry analysis or load a saved report.")
        self.mode_label.setText("Live analysis failed. " + ("Previous completed report remains available." if self.report else "No completed report was created."))

    def display_report(self, report, replay=False):
        self.report = report
        self.outputs = report["agents"].copy()
        self.current_sources = report['sources']
        self.running_agents = {}
        self.agent_list.setCurrentRow(0)
        self.flow.reset(recorded=replay)
        if 'auditor' not in self.outputs:
            self.flow.states.pop('auditor', None)
        if not replay:
            for role in ROLES:
                self.flow.set_state(role, 'completed')
        self.refresh_views(completed=True, warnings=report['warnings'])
        self.previous_button.setVisible(False)
        if not replay:
            for field in (self.seller_field, self.prospect_field):
                try: remember(field.text())
                except OSError: pass
        self.tabs.setCurrentIndex(0)
        self.copy_button.setEnabled(True)
        self.save_button.setEnabled(True)
        for index, role in enumerate(ROLES):
            self.agent_list.item(index).setHidden(role not in self.outputs)
            if role in self.outputs:
                self.agent_list.item(index).setText(AGENT_NAMES[index] + f"\n{'Recorded' if replay else 'Completed'} · {report['timings'][role]:.1f}s")
        self.mode_label.setText(("Saved run — recorded on " if replay else "Live run completed on ") + report["completed_at"] + ("; no live agent calls." if replay else "; " + report["model"]))
        self.status_label.setText("Saved report opened offline." if replay else "Complete. Report and evidence saved locally.")
        if self.agent_list.currentRow() >= 0:
            self.update_raw_output(self.agent_list.currentRow())

    def select_stage(self, index):
        self.follow_live = False
        self.agent_list.setCurrentRow(index)
        role = ROLES[index]
        if role in self.summary_view.sections:
            section = self.summary_view.sections[role]
            section.toggle.setChecked(True)
            self.summary_view.ensureWidgetVisible(section)

    def inspect_agent(self, index):
        self.update_raw_output(index)
        if index >= 0:
            self.refresh_views()

    def update_raw_output(self, index):
        if index < 0:
            return
        role = ROLES[index]
        output = self.outputs.get(role)
        self.agent_output.setPlainText(json.dumps(output, indent=2, ensure_ascii=False) if output else "This agent has not produced an output for this run.")

    def show_previous_report(self):
        if not self.report:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle('Previous completed report · ' + self.report['completed_at'])
        dialog.resize(850, 650)
        layout = QVBoxLayout(dialog)
        view = StageView(detailed=True)
        view.set_outputs(self.report['agents'], self.report['sources'], self.report['warnings'], completed=True)
        sources = self.report['sources']
        view.source_clicked.connect(lambda link: self.inspect_source(link, sources))
        layout.addWidget(view)
        dialog.exec()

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

    def inspect_source(self, link, sources=None):
        if link.scheme() != "source":
            return
        source = next((s for s in (self.current_sources if sources is None else sources) if s['id'] == link.path()), None)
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
    application.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    application.setStyle('Fusion')
    palette = application.palette()
    for role, color in [(QPalette.ColorRole.Window, '#101722'), (QPalette.ColorRole.WindowText, '#e5ecf9'),
                        (QPalette.ColorRole.Base, '#182233'), (QPalette.ColorRole.Text, '#e5ecf9'),
                        (QPalette.ColorRole.Button, '#202d43'), (QPalette.ColorRole.ButtonText, '#e5ecf9'),
                        (QPalette.ColorRole.Highlight, '#567ac4'), (QPalette.ColorRole.HighlightedText, '#ffffff')]:
        palette.setColor(role, QColor(color))
    application.setPalette(palette)
    application.setWindowIcon(logo_icon())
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
