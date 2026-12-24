import json
from pathlib import Path

from CoreWidgets import *
from QModuleCore import QModule
from PySide6.QtCore import QTimer, QDateTime

# "use24Hour" in this module's config.json switches between 1:05 PM and 13:05
CONFIG_PATH = Path(__file__).parent / "config.json"
DEFAULT_SETTINGS = {
    "name": "Clock",
    "position": {"row": 0, "column": 0},
    "size": {"rows": 1, "columns": 1},
    "visible": True,
    "use24Hour": False,
}

FONT_FAMILY = "'Helvetica Neue', 'Segoe UI', 'DejaVu Sans', sans-serif"
TIME_COLOR = "#ffffff"
SECONDS_COLOR = "#7a7a7a"
DATE_COLOR = "#b0b0b0"
CONTENT_HEIGHT = 0.42  # how tall the time and date are together, as a share of the width they need

class Clock(QModule):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.gridSize = (1, 1)
        self.setBackgroundColor('black')
        self.use24Hour = self._loadSettings()

        self.timeLabel = QLabel(self)
        self.timeLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.timeLabel.setTextFormat(Qt.TextFormat.RichText)

        self.dateLabel = QLabel(self)
        self.dateLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout = CoreVBoxLayout()
        layout.addStretch(1)
        layout.addWidget(self.timeLabel)
        layout.addWidget(self.dateLabel)
        layout.addStretch(1)
        self.setLayout(layout)

        self._applyFontSizes()
        self._tick()

        # Align to the system second so the display never lags behind
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self._tick)
        self.timer.start(250)

    @staticmethod
    def _loadSettings() -> bool:
        try:
            data = json.loads(CONFIG_PATH.read_text())
        except (OSError, ValueError):
            data = {}
        return bool(data.get("use24Hour", DEFAULT_SETTINGS["use24Hour"]))

    def _applyFontSizes(self):
        # Everything scales with the module, using its height when it's too short for its width
        base = max(20, min(self.width(), self.height() / CONTENT_HEIGHT))
        timePx = int(base * 0.25)
        datePx = int(base * 0.058)

        self._timePx = timePx
        self.timeLabel.setStyleSheet(
            f"color: {TIME_COLOR}; font-family: {FONT_FAMILY}; "
            f"font-weight: 200; font-size: {timePx}px; background: transparent;"
        )
        self.dateLabel.setStyleSheet(
            f"color: {DATE_COLOR}; font-family: {FONT_FAMILY}; "
            f"font-weight: 300; font-size: {datePx}px; letter-spacing: {max(1, round(base * 0.006))}px; "
            f"background: transparent; padding-top: {int(datePx * 0.4)}px;"
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._applyFontSizes()
        self._tick()

    def _tick(self):
        now = QDateTime.currentDateTime()
        time = now.time()

        hour = time.hour()
        if not self.use24Hour:
            hour = hour % 12 or 12
        hours = f"{hour:02d}" if self.use24Hour else str(hour)

        secondsPx = int(self._timePx * 0.32)
        meridiem = "" if self.use24Hour else f"&nbsp;{'AM' if time.hour() < 12 else 'PM'}"

        self.timeLabel.setText(
            f"{hours}:{time.minute():02d}"
            f"<span style='color:{SECONDS_COLOR}; font-size:{secondsPx}px;'>"
            f"&nbsp;{time.second():02d}{meridiem}</span>"
        )

        self.dateLabel.setText(now.toString("dddd, MMMM d").upper())
