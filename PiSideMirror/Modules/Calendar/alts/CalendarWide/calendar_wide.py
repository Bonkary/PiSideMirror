import calendar as monthMath
from datetime import date, timedelta

from CoreWidgets import *
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QFont, QPainter

from ...calendar import Calendar, DIM_COLOR, FONT_FAMILY, MUTED_COLOR, TEXT_COLOR

# A 2-column alt of Calendar: the whole month on the left, upcoming events on the right.
# It fetches and lists events exactly like Calendar. Its config.json only holds what differs
# from Calendar's (size, daysAhead, maxEvents); the app merges that into Calendar's
# config.json before this module starts, so it reads its settings, including the iCloud
# login, from there like Calendar does.

# Only what differs from Calendar's
DEFAULT_SETTINGS = {
    "name": "CalendarWide",
    "size": {"rows": 1, "columns": 2},
    "daysAhead": 31,
    "maxEvents": 8,
}

DIVIDER_COLOR = "#232a33"
LEFT_SHARE = 0.42  # how much of the width the month grid gets


class MonthGrid(QWidget):
    """This month as a grid of days, with today circled and dots under days that have events."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.today = date.today()
        self.dots: dict[date, list[str]] = {}
        self.unit = 1.0
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def setData(self, today: date, dots: dict[date, list[str]]):
        self.today = today
        self.dots = dots
        self.update()

    def setUnit(self, unit: float):
        self.unit = unit
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        u = self.unit
        today = self.today
        firstDay = today.replace(day=1)
        daysInMonth = monthMath.monthrange(today.year, today.month)[1]
        leadingBlanks = (firstDay.weekday() + 1) % 7  # weeks start on Sunday
        weekCount = (leadingBlanks + daysInMonth + 6) // 7

        headerHeight = 22 * u
        columnWidth = self.width() / 7
        rowHeight = (self.height() - headerHeight) / weekCount
        radius = min(columnWidth, rowHeight) * 0.34

        letterFont = QFont("DejaVu Sans")
        letterFont.setPixelSize(max(1, int(12 * u)))
        numberFont = QFont("DejaVu Sans")
        numberFont.setPixelSize(max(1, int(min(rowHeight * 0.36, 19 * u))))

        painter.setFont(letterFont)
        painter.setPen(QColor(MUTED_COLOR))
        for i in range(7):
            painter.drawText(QRectF(columnWidth * i, 0, columnWidth, headerHeight),
                             Qt.AlignmentFlag.AlignCenter, "SMTWTFS"[i])

        for dayNumber in range(1, daysInMonth + 1):
            day = firstDay.replace(day=dayNumber)
            slot = leadingBlanks + dayNumber - 1
            cx = columnWidth * (slot % 7 + 0.5)
            # Leave a little room under the number for the event dots
            cy = headerHeight + rowHeight * (slot // 7) + rowHeight * 0.42
            isToday = day == today

            if isToday:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(TEXT_COLOR))
                painter.drawEllipse(QPointF(cx, cy), radius, radius)

            painter.setFont(numberFont)
            painter.setPen(QColor("#000000" if isToday else DIM_COLOR if day < today else TEXT_COLOR))
            painter.drawText(QRectF(cx - radius, cy - radius, radius * 2, radius * 2),
                             Qt.AlignmentFlag.AlignCenter, str(dayNumber))

            colors = self.dots.get(day, [])[:3]
            dotRadius = 2.4 * u
            spacing = dotRadius * 3
            x = cx - spacing * (len(colors) - 1) / 2
            dotY = cy + radius + dotRadius + 2 * u
            painter.setPen(Qt.PenStyle.NoPen)
            for color in colors:
                painter.setBrush(QColor(color))
                painter.drawEllipse(QPointF(x, dotY), dotRadius, dotRadius)
                x += spacing

        painter.end()


class CalendarWide(Calendar):
    GRID_SIZE = (1, 2)

    # ----- setup -----

    def _buildLayout(self):
        self.monthLabel = QLabel(self)
        self.monthGrid = MonthGrid(self)

        self.leftPanel = QWidget(self)
        leftLayout = CoreVBoxLayout()
        leftLayout.setAlignment(Qt.AlignmentFlag(0))
        leftLayout.addWidget(self.monthLabel)
        leftLayout.addWidget(self.monthGrid, 1)
        self.leftPanel.setLayout(leftLayout)

        self.divider = QWidget(self)
        self.divider.setStyleSheet(f"background: {DIVIDER_COLOR};")

        self.agendaTitle = QLabel("UP NEXT", self)
        self.agenda = CoreVBoxLayout()
        self.agenda.setAlignment(Qt.AlignmentFlag.AlignTop)
        agendaWidget = QWidget(self)
        agendaWidget.setLayout(self.agenda)

        rightPanel = QWidget(self)
        rightLayout = CoreVBoxLayout()
        rightLayout.setAlignment(Qt.AlignmentFlag(0))
        rightLayout.addWidget(self.agendaTitle)
        rightLayout.addWidget(agendaWidget, 1)
        rightPanel.setLayout(rightLayout)

        self.layoutMain = CoreHBoxLayout()
        # Fill the whole cell instead of shrinking to the middle
        self.layoutMain.setAlignment(Qt.AlignmentFlag(0))
        self.layoutMain.addWidget(self.leftPanel)
        self.layoutMain.addWidget(self.divider)
        self.layoutMain.addWidget(rightPanel, 1)
        self.setLayout(self.layoutMain)

    def _applySizes(self):
        # Scale against the height of a grid cell (340 tall in the design size)
        self.unit = max(0.05, min(self.width() / 960, self.height() / 340))
        u = self.unit
        margin = int(28 * u)
        self.layoutMain.setContentsMargins(margin, int(16 * u), margin, int(12 * u))
        self.layoutMain.setSpacing(int(28 * u))
        self.agenda.setSpacing(int(4 * u))

        innerWidth = self.width() - 2 * margin
        self.leftPanel.setFixedWidth(max(1, int(innerWidth * LEFT_SHARE)))
        self.divider.setFixedWidth(max(1, int(u)))

        headingStyle = (
            f"color: {MUTED_COLOR}; font-family: {FONT_FAMILY}; font-weight: 400; "
            f"font-size: {int(15 * u)}px; letter-spacing: {max(1, round(4 * u))}px; background: transparent; "
            f"padding-bottom: {int(8 * u)}px;")
        self.monthLabel.setStyleSheet(headingStyle)
        self.agendaTitle.setStyleSheet(headingStyle)
        self.monthGrid.setUnit(u)

    # ----- drawing -----

    def _renderHeader(self, today: date, events: list[dict]):
        self.monthLabel.setText(today.strftime("%B %Y").upper())
        self.monthGrid.setData(today, self._eventDots(events, today))

    def _agendaHeight(self) -> int:
        margins = self.layoutMain.contentsMargins()
        self.agendaTitle.ensurePolished()
        return (self.height() - margins.top() - margins.bottom()
                - self.agendaTitle.sizeHint().height())
