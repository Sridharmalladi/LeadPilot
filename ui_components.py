"""Native dark widgets: evidence disclosures and a status-driven agent graph."""
import math
import html
from PySide6.QtCore import Qt, QTimer, Signal, QUrl, QPointF, QRectF, QEvent
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame, QLabel, QScrollArea, QToolButton, QToolTip, QVBoxLayout, QWidget,
)
from presentation import STAGES, stage_summary, stage_sections, sections_html, short_text, stage_help


def logo_icon(size=256):
    """A friendly pilot bird with a folded wing, crisp at small icon sizes."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 100, size / 100)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor('#19283f'))
    painter.drawRoundedRect(QRectF(3, 3, 94, 94), 24, 24)
    painter.setBrush(QColor('#223650'))
    painter.drawEllipse(QRectF(19, 19, 65, 65))

    # A short flight trail gives the mark a little lift without animation.
    painter.setPen(QPen(QColor('#7084af'), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    trail = QPainterPath(QPointF(19, 70))
    trail.cubicTo(26, 77, 38, 77, 44, 73)
    painter.drawPath(trail)
    painter.setPen(Qt.PenStyle.NoPen)

    body = QPainterPath(QPointF(29, 49))
    body.cubicTo(34, 34, 46, 29, 57, 34)
    body.cubicTo(66, 30, 76, 37, 76, 47)
    body.cubicTo(77, 61, 64, 71, 50, 68)
    body.cubicTo(41, 68, 35, 64, 31, 58)
    body.lineTo(21, 63)
    body.lineTo(26, 51)
    body.closeSubpath()
    painter.setBrush(QColor('#b7adff'))
    painter.drawPath(body)

    wing = QPainterPath(QPointF(36, 49))
    wing.lineTo(61, 43)
    wing.lineTo(48, 65)
    wing.cubicTo(44, 61, 39, 54, 36, 49)
    painter.setBrush(QColor('#83dfcf'))
    painter.drawPath(wing)

    beak = QPainterPath(QPointF(75, 43))
    beak.lineTo(84, 46)
    beak.lineTo(75, 51)
    beak.closeSubpath()
    painter.setBrush(QColor('#f3be86'))
    painter.drawPath(beak)
    painter.setBrush(QColor('#19283f'))
    painter.drawEllipse(QPointF(66, 43), 2.6, 2.6)
    painter.setBrush(QColor('#ffffff'))
    painter.drawEllipse(QPointF(66.7, 42.2), .8, .8)
    painter.end()
    return QIcon(pixmap)


class FoldSection(QFrame):
    source_clicked = Signal(QUrl)

    def __init__(self, title, preview, details, source_ids=(), parent=None):
        super().__init__(parent)
        self.setObjectName('foldSection')
        self.title = title
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 13, 16, 13)
        self.toggle = QToolButton()
        self.toggle.setText(short_text(title, 9))
        self.toggle.setToolTip(title)
        self.toggle.setCheckable(True)
        self.toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.toggle.setSizePolicy(self.sizePolicy().horizontalPolicy(), self.sizePolicy().verticalPolicy())
        self.toggle.setAccessibleName('Expand ' + title)
        layout.addWidget(self.toggle)
        self.preview = QLabel(preview)
        self.preview.setTextFormat(Qt.TextFormat.PlainText)
        self.preview.setWordWrap(True)
        self.preview.setObjectName('conclusion')
        layout.addWidget(self.preview)
        self.body = QLabel()
        self.body.setWordWrap(True)
        self.body.setTextFormat(Qt.TextFormat.RichText)
        self.body.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.body.setOpenExternalLinks(False)
        self.body.setText(sections_html(details, source_ids))
        self.body.linkActivated.connect(lambda link: self.source_clicked.emit(QUrl(link)))
        self.body.setVisible(False)
        layout.addWidget(self.body)
        self.toggle.toggled.connect(self.set_expanded)
        self.plain_text = title + '\n' + preview + '\n' + '\n'.join(title + '\n' + '\n'.join(items) for title, items in details)

    def set_expanded(self, expanded):
        self.body.setVisible(expanded)
        self.toggle.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)


class StageView(QScrollArea):
    source_clicked = Signal(QUrl)

    def __init__(self, detailed=False, parent=None):
        super().__init__(parent)
        self.detailed = detailed
        self.sections = {}
        self.expanded_states = {}
        self.active_role = None
        self.setWidgetResizable(True)
        self.setMinimumHeight(120)
        self.set_outputs({})

    def set_outputs(self, outputs, sources=(), warnings=(), completed=False, role=None, status='waiting'):
        for section in [*self.sections.values(), *getattr(self, 'extra_sections', [])]:
            self.expanded_states[(self.active_role, section.title)] = section.toggle.isChecked()
        self.active_role = role
        self.sections = {}
        content = QWidget()
        content.setObjectName('viewContent')
        layout = QVBoxLayout(content)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)
        heading = QLabel(STAGES[role][0] if role else 'Run summary')
        heading.setObjectName('sectionTitle')
        layout.addWidget(heading)
        if status == 'collecting' and role not in outputs:
            hint = QLabel('Collecting public evidence. This agent has not started its model call yet.')
        elif not outputs and not sources:
            hint = QLabel('Enter two company websites to begin.\nEach agent’s conclusions will appear here as its real output arrives.')
        elif role and role not in outputs:
            hint = QLabel((STAGES[role][1] if status == 'running' else status.capitalize()) + ' · No output received from this agent yet.')
        else:
            hint = QLabel(('Concise conclusion · Expand findings and evidence below') + ('' if completed else '\nLive stage result · final review pending'))
        hint.setObjectName('muted')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        ids = {source['id'] for source in sources}
        for stage, (title, _) in STAGES.items():
            if role and stage != role:
                continue
            output = outputs.get(stage)
            if output is None:
                continue
            details = stage_sections(stage, output, sources)
            if not self.detailed:
                details = details[:2]
            section = FoldSection('Conclusion' if role else title, stage_summary(stage, output), details[:1] if role and self.detailed else details, ids)
            section.source_clicked.connect(self.source_clicked.emit)
            section.toggle.setChecked(self.expanded_states.get((role, section.title), False))
            self.sections[stage] = section
            layout.addWidget(section)
        self.extra_sections = []
        if role and role in outputs and self.detailed:
            for title, paragraphs in stage_sections(role, outputs[role], sources):
                section = FoldSection(title, short_text(paragraphs[0], 18) if paragraphs else 'No items listed.', [(title, paragraphs)], ids)
                section.source_clicked.connect(self.source_clicked.emit)
                section.toggle.setChecked(self.expanded_states.get((role, title), False))
                self.extra_sections.append(section)
                layout.addWidget(section)
        if warnings and role in (None, 'reviewer'):
            section = FoldSection('Limitations & warnings', f'{len(warnings)} notes to consider before using this report.', [('Warnings', list(warnings))])
            section.source_clicked.connect(self.source_clicked.emit)
            self.extra_sections.append(section)
            layout.addWidget(section)
        if sources and self.detailed:
            details = [(source['id'] + ' · ' + source['title'], [source['url'], source['origin'] + ' · ' + str(source.get('fetched_at') or source.get('provided_at')), '[' + source['id'] + '] Open collected snapshot']) for source in sources]
            section = FoldSection('Source snapshots', 'Original evidence and collection dates', details, ids)
            section.source_clicked.connect(self.source_clicked.emit)
            self.extra_sections.append(section)
            layout.addWidget(section)
        layout.addStretch()
        previous = self.takeWidget()
        self.setWidget(content)
        if previous:
            previous.deleteLater()
        self.empty_text = hint.text()

    def toPlainText(self):
        return self.empty_text + '\n' + '\n'.join(section.plain_text for section in [*self.sections.values(), *self.extra_sections])


class AgentFlow(QWidget):
    """Animate only currently running work. A recorded run is always stationary."""
    selected = Signal(int)
    edges = ((0, 2), (1, 2), (2, 3), (3, 4))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(150)
        self.setMinimumWidth(450)
        self.states = {role: 'waiting' for role in STAGES}
        self.motion_enabled = True
        self.collection_running = False
        self.phase = 0.0
        self.timer = QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self.advance)
        self.setAccessibleName('Agent workflow: seller and prospect in parallel, then opportunities, auditor, writer, reviewer')
        self.setAccessibleDescription('Hover over a node or agent list entry to learn its inputs, tools and purpose.')

    def set_state(self, role, status):
        self.states[role] = status
        self.sync_timer()

    def reset(self, recorded=False):
        self.states = {role: 'recorded' if recorded else 'waiting' for role in STAGES}
        self.collection_running = False
        self.sync_timer()

    def set_motion_enabled(self, enabled):
        self.motion_enabled = enabled
        self.sync_timer()

    def sync_timer(self):
        active = self.collection_running or 'running' in self.states.values()
        if active and self.motion_enabled:
            self.timer.start()
        else:
            self.timer.stop()
        self.update()

    def advance(self):
        self.phase = (self.phase + .025) % 1
        self.update()

    def positions(self):
        width = self.width()
        count = len(self.states)
        return [QPointF(50, 35), QPointF(50, 100)] + [QPointF(155+(width-210)*i/(count-3), 68) for i in range(count-2)]

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        points = self.positions()
        roles = list(self.states)
        for first, last in [(0, 2), (1, 2)] + [(i, i+1) for i in range(2, len(roles)-1)]:
            path = QPainterPath(points[first])
            middle = (points[first].x() + points[last].x()) / 2
            path.cubicTo(QPointF(middle, points[first].y()), QPointF(middle, points[last].y()), points[last])
            connected = self.states[roles[first]] in ('completed', 'recorded')
            painter.setPen(QPen(QColor('#536793' if connected else '#2c364b'), 2))
            painter.drawPath(path)
            if self.states[roles[last]] == 'running' and self.motion_enabled:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor('#a99cff'))
                painter.drawEllipse(path.pointAtPercent(self.phase), 4, 4)
        for index, (role, point) in enumerate(zip(roles, points)):
            state = self.states[role]
            color = '#9eb8ff' if state in ('running', 'completed', 'recorded') else '#62708a'
            if state == 'failed':
                color = '#f39da8'
            painter.setBrush(QColor('#1e2a43' if state != 'waiting' else '#171f2e'))
            painter.setPen(QPen(QColor(color), 2))
            painter.drawEllipse(point, 16, 16)
            if state == 'running' and self.motion_enabled:
                painter.drawArc(QRectF(point.x()-21, point.y()-21, 42, 42), int(self.phase*360*16), 100*16)
            painter.setPen(QColor(color))
            symbol = '✓' if state in ('completed', 'recorded') else ('!' if state == 'failed' else str(index+1))
            painter.drawText(QRectF(point.x()-14, point.y()-14, 28, 28), Qt.AlignmentFlag.AlignCenter, symbol)
            painter.setPen(QColor('#dce5f8'))
            label = {'seller':'Seller', 'prospect':'Prospect', 'opportunities':'Matches', 'auditor':'Audit', 'writer':'Writer', 'reviewer':'Reviewer'}[role]
            painter.drawText(QRectF(point.x()-65, point.y()+20, 130, 22), Qt.AlignmentFlag.AlignCenter, label)
        painter.end()

    def node_at(self, position):
        for index, point in enumerate(self.positions()):
            label = QRectF(point.x()-65, point.y()+20, 130, 22)
            if math.hypot(position.x()-point.x(), position.y()-point.y()) < 26 or label.contains(QPointF(position)):
                return index
        return None

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            index = self.node_at(event.pos())
            if index is not None:
                role = list(self.states)[index]
                explanation = html.escape(stage_help(role)).replace('\n', '<br>')
                point = self.positions()[index]
                area = QRectF(point.x()-65, point.y()-26, 130, 70).toAlignedRect()
                QToolTip.showText(event.globalPos(), '<div style="width: 380px">' + explanation + '</div>', self, area, 30000)
            else:
                QToolTip.hideText()
                event.ignore()
            return True
        return super().event(event)

    def mousePressEvent(self, event):
        index = self.node_at(event.position())
        if index is not None:
            self.selected.emit(list(STAGES).index(list(self.states)[index]))
            return
        super().mousePressEvent(event)
