import json
from pathlib import Path

from CoreWidgets import *
from QModuleCore import QModule
from PySide6.QtCore import QDate, QRect, QTimer, QUrl
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from PySide6.QtWidgets import QSizePolicy

# Readings come from freehoroscopeapi.com (free, no API key).
# Set "sign" in this module's config.json, such as "Leo".
CONFIG_PATH = Path(__file__).parent / "config.json"
DEFAULT_SETTINGS = {
    "name": "Horoscope",
    "position": {"row": 1, "column": 1},
    "size": {"rows": 1, "columns": 1},
    # The built-in modules already fill the grid, so this waits until someone makes room for it
    "visible": False,
    "sign": "Aries",
}

READING_URL = "https://freehoroscopeapi.com/api/v1/get-horoscope/daily?sign={}&day=today"
REFRESH_MS = 30 * 60 * 1000
RETRY_MS = 60 * 1000
TIMEOUT_MS = 20 * 1000

FONT_FAMILIES = ["Helvetica Neue", "Segoe UI", "DejaVu Sans"]
TEXT_COLOR = "#ffffff"
MUTED_COLOR = "#8e99a8"
SYMBOL_COLOR = "#c4a7ff"

# \ufe0e asks for the plain symbol instead of a colored emoji
SIGNS = {
    "aries": "♈\ufe0e",
    "taurus": "♉\ufe0e",
    "gemini": "♊\ufe0e",
    "cancer": "♋\ufe0e",
    "leo": "♌\ufe0e",
    "virgo": "♍\ufe0e",
    "libra": "♎\ufe0e",
    "scorpio": "♏\ufe0e",
    "sagittarius": "♐\ufe0e",
    "capricorn": "♑\ufe0e",
    "aquarius": "♒\ufe0e",
    "pisces": "♓\ufe0e",
}


class Horoscope(QModule):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.gridSize = (1, 1)
        self.setBackgroundColor('black')

        self.sign = self._loadSign()
        self.readingDate: QDate | None = None

        self._buildUi()

        if self.sign not in SIGNS:
            self.signLabel.setText("HOROSCOPE")
            self._setReading(f"\"{self.sign}\" isn't a zodiac sign. Choose one in the Horoscope settings.")
            return

        self.symbolLabel.setText(SIGNS[self.sign])
        self.signLabel.setText(self.sign.upper())
        self._setReading("Loading horoscope…")

        self.network = QNetworkAccessManager(self)
        self.refreshTimer = QTimer(self)
        self.refreshTimer.timeout.connect(self.refresh)
        self.refreshTimer.start(REFRESH_MS)
        self.retryTimer = QTimer(self)
        self.retryTimer.setSingleShot(True)
        self.retryTimer.timeout.connect(self.refresh)
        QTimer.singleShot(0, self.refresh)

    # ----- setup -----

    @staticmethod
    def _loadSign() -> str:
        try:
            data = json.loads(CONFIG_PATH.read_text())
        except (OSError, ValueError):
            data = {}
        return str(data.get("sign") or DEFAULT_SETTINGS["sign"]).strip().lower()

    def _buildUi(self):
        self.symbolLabel = QLabel(self)
        self.signLabel = QLabel(self)
        self.dateLabel = QLabel(self)
        for label in (self.symbolLabel, self.signLabel, self.dateLabel):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.readingLabel = QLabel(self)
        self.readingLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.readingLabel.setTextFormat(Qt.TextFormat.PlainText)
        self.readingLabel.setWordWrap(True)
        # A long reading shrinks to fit instead of stretching the mirror's grid
        self.readingLabel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)

        self.layoutMain = CoreVBoxLayout()
        self.layoutMain.setAlignment(Qt.AlignmentFlag(0))
        self.layoutMain.addWidget(self.symbolLabel)
        self.layoutMain.addWidget(self.signLabel)
        self.layoutMain.addWidget(self.dateLabel)
        self.layoutMain.addWidget(self.readingLabel, 1)
        self.setLayout(self.layoutMain)

    @staticmethod
    def _font(pixel_size: float, weight: QFont.Weight = QFont.Weight.Light) -> QFont:
        font = QFont(FONT_FAMILIES)
        font.setPixelSize(max(1, int(pixel_size)))
        font.setWeight(weight)
        return font

    def _applySizes(self):
        # Scale against the module's design size (a 480x340 grid cell)
        unit = max(0.05, min(self.width() / 480, self.height() / 340))
        margin = int(16 * unit)
        self.layoutMain.setContentsMargins(margin, margin, margin, margin)
        self.layoutMain.setSpacing(int(4 * unit))

        self.symbolLabel.setFont(self._font(46 * unit))
        self.symbolLabel.setStyleSheet(f"color: {SYMBOL_COLOR}; background: transparent;")

        signFont = self._font(19 * unit, QFont.Weight.Normal)
        signFont.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 4 * unit)
        self.signLabel.setFont(signFont)
        self.signLabel.setStyleSheet(f"color: {TEXT_COLOR}; background: transparent;")

        self.dateLabel.setFont(self._font(14 * unit))
        self.dateLabel.setStyleSheet(f"color: {MUTED_COLOR}; background: transparent;")

        self.readingLabel.setStyleSheet(f"color: {TEXT_COLOR}; background: transparent;")
        self.layoutMain.activate()
        self._fitReading(unit)

    def _fitReading(self, unit: float):
        """Uses the largest text size that fits the space left for the reading."""
        space = self.readingLabel.contentsRect()
        flags = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap
        smallest = max(1, int(9 * unit))
        for pixelSize in range(max(smallest, int(24 * unit)), smallest - 1, -1):
            font = self._font(pixelSize)
            needed = QFontMetrics(font).boundingRect(
                QRect(0, 0, space.width(), 100000), flags, self.readingLabel.text())
            if needed.height() <= space.height() and needed.width() <= space.width():
                break
        self.readingLabel.setFont(font)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._applySizes()

    def _setReading(self, text: str):
        self.readingLabel.setText(text)
        self._applySizes()

    # ----- networking -----

    def refresh(self):
        request = QNetworkRequest(QUrl(READING_URL.format(self.sign)))
        request.setTransferTimeout(TIMEOUT_MS)
        reply = self.network.get(request)
        reply.finished.connect(lambda: self._onReply(reply))

    def _onReply(self, reply: QNetworkReply):
        try:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                raise ValueError(reply.errorString())
            data = json.loads(bytes(reply.readAll()).decode())["data"]
            reading = str(data["horoscope"] or "").strip()
            readingDate = QDate.fromString(data["date"], "yyyy-MM-dd")
            if not reading or not readingDate.isValid():
                raise ValueError("The service sent an empty reading")
            self._showReading(reading, readingDate)
        except (ValueError, KeyError, TypeError) as error:
            print(f"Horoscope: couldn't get a reading: {error}", flush=True)
            # Keep an earlier reading up; its date shows which day it's for
            if self.readingDate is None:
                self._setReading("Horoscope unavailable")
            self.retryTimer.start(RETRY_MS)
        finally:
            reply.deleteLater()

    def _showReading(self, reading: str, reading_date: QDate):
        # The service's day can start before ours does. Keep today's reading until midnight here.
        today = QDate.currentDate()
        if self.readingDate == today and reading_date > today:
            return
        self.readingDate = reading_date
        self.dateLabel.setText(reading_date.toString("dddd, MMMM d"))
        self._setReading(reading)
