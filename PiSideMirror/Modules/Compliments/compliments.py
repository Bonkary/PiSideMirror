import json
import random
from datetime import datetime
from pathlib import Path

from CoreWidgets import *
from QModuleCore import QModule
from PySide6.QtCore import QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtWidgets import QGraphicsOpacityEffect

# Compliments are set in this module's config.json under "compliments".
# It can be a plain list of strings, or an object with time-of-day lists:
#   "anytime"   - can show at any hour
#   "morning"   - 05:00 to 11:59
#   "afternoon" - 12:00 to 16:59
#   "evening"   - 17:00 to 04:59
# "secondsPerCompliment" sets the pace and "shuffle" picks them in random order.
# The config is re-read on every rotation, so edits show up without a restart.
CONFIG_PATH = Path(__file__).parent / "config.json"
DEFAULT_SETTINGS = {
    "name": "Compliments",
    "position": {"row": 3, "column": 0},
    "size": {"rows": 1, "columns": 2},
    "visible": True,
    "secondsPerCompliment": 30,
    "shuffle": True,
    "compliments": {
        "anytime": ["You look great today!", "You're doing amazing.", "You make this place better."],
        "morning": ["Good morning, sunshine!", "Today is going to be a good day."],
        "afternoon": ["Keep it up, you're crushing it.", "Looking sharp!"],
        "evening": ["You did great today.", "Time to relax, you earned it."],
    },
}

FADE_MS = 800

FONT_FAMILY = "'Helvetica Neue', 'Segoe UI', 'DejaVu Sans', sans-serif"
TEXT_COLOR = "#ffffff"


def _timeOfDay(hour: int) -> str:
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 17:
        return "afternoon"
    return "evening"


def _cleanList(items) -> list[str]:
    if not isinstance(items, list):
        return []
    return [str(item).strip() for item in items if str(item).strip()]


class Compliments(QModule):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.gridSize = (1, 2)
        self.setBackgroundColor('black')

        self.unit = 1.0
        self.current = ""
        self.queue: list[str] = []
        self.pool: list[str] = []

        self.complimentLabel = QLabel(self)
        self.complimentLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.complimentLabel.setWordWrap(True)

        self.opacity = QGraphicsOpacityEffect(self.complimentLabel)
        self.opacity.setOpacity(1.0)
        self.complimentLabel.setGraphicsEffect(self.opacity)

        self.fade = QPropertyAnimation(self.opacity, b"opacity", self)
        self.fade.setDuration(FADE_MS)
        self.fade.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self.fade.finished.connect(self._onFadeFinished)

        self.layoutMain = CoreVBoxLayout()
        self.layoutMain.setAlignment(Qt.AlignmentFlag(0))
        self.layoutMain.addWidget(self.complimentLabel, 1)
        self.setLayout(self.layoutMain)

        secondsPerCompliment = self._loadSettings()
        self.complimentLabel.setText(self._nextCompliment())
        self._applySizes()

        self.rotateTimer = QTimer(self)
        self.rotateTimer.timeout.connect(self._rotate)
        self.rotateTimer.start(secondsPerCompliment * 1000)

    # ----- setup -----

    def _loadSettings(self) -> int:
        """Reads config.json, updates the compliment pool and returns the seconds per compliment."""
        try:
            data = json.loads(CONFIG_PATH.read_text())
        except (OSError, ValueError):
            data = {}

        compliments = data.get("compliments", DEFAULT_SETTINGS["compliments"])
        if isinstance(compliments, dict):
            pool = _cleanList(compliments.get("anytime"))
            pool += _cleanList(compliments.get(_timeOfDay(datetime.now().hour)))
        else:
            pool = _cleanList(compliments)

        self.shuffle = bool(data.get("shuffle", DEFAULT_SETTINGS["shuffle"]))
        if pool != self.pool:
            # The list changed (edit or new time of day): start a fresh cycle
            self.pool = pool
            self.queue = []

        try:
            return max(1, int(data.get("secondsPerCompliment", DEFAULT_SETTINGS["secondsPerCompliment"])))
        except (TypeError, ValueError):
            return DEFAULT_SETTINGS["secondsPerCompliment"]

    def _nextCompliment(self) -> str:
        if not self.pool:
            return "Add compliments in\nCompliments/config.json"

        # Go through the whole list before repeating, and avoid showing the same one twice in a row
        if not self.queue:
            self.queue = list(self.pool)
            if self.shuffle:
                random.shuffle(self.queue)
                if len(self.queue) > 1 and self.queue[0] == self.current:
                    self.queue.append(self.queue.pop(0))
        self.current = self.queue.pop(0)
        return self.current

    def _applySizes(self):
        # Scale against the module's design size (a 480x340 grid cell)
        self.unit = max(0.05, min(self.width() / 480, self.height() / 340))
        u = self.unit
        margin = int(32 * u)
        self.layoutMain.setContentsMargins(margin, margin, margin, margin)

        # Shrink long compliments so they still fit the cell
        length = len(self.complimentLabel.text())
        fontPx = 38 if length <= 40 else 32 if length <= 80 else 26
        self.complimentLabel.setStyleSheet(
            f"color: {TEXT_COLOR}; font-family: {FONT_FAMILY}; font-weight: 300; "
            f"font-size: {int(fontPx * u)}px; background: transparent;")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._applySizes()

    # ----- rotation -----

    def _rotate(self):
        self.rotateTimer.setInterval(self._loadSettings() * 1000)
        self.fade.stop()
        self.fade.setStartValue(self.opacity.opacity())
        self.fade.setEndValue(0.0)
        self.fade.start()

    def _onFadeFinished(self):
        if self.opacity.opacity() > 0.0:
            return
        self.complimentLabel.setText(self._nextCompliment())
        self._applySizes()
        self.fade.setStartValue(0.0)
        self.fade.setEndValue(1.0)
        self.fade.start()
