"""Keyboard-accessible, offline company completion for native URL fields."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QCompleter, QLineEdit
from companies import suggestions, load_recents


class CompanyInput(QLineEdit):
    def __init__(self, seller=True):
        super().__init__()
        self.seller = seller
        self.counterpart = lambda: ''
        self.choices = {}
        self.menu = QCompleter([], self)
        self.menu.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.menu.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self.menu.setMaxVisibleItems(8)
        self.setCompleter(self.menu)
        self.menu.activated.connect(self.choose)
        self.textEdited.connect(lambda: self.refresh())

    def refresh(self, browse=False):
        rows = suggestions('' if browse else self.text(), self.counterpart(), self.seller, load_recents())
        self.choices = {c['name']+' — '+c['domain']+' · '+c['category']: c['url'] for c in rows}
        self.menu.model().setStringList(list(self.choices))
        if self.choices: self.menu.complete()
        else: self.menu.popup().hide()

    def choose(self, label):
        if label in self.choices:
            url = self.choices[label]
            QTimer.singleShot(0, lambda: self.setText(url))

    def focusInEvent(self, event):
        super().focusInEvent(event)
        if event.reason() != Qt.FocusReason.PopupFocusReason:
            self.refresh(browse=True)

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.refresh(browse=True)
