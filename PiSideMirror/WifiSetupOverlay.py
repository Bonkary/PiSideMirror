"""Full-screen WiFi setup screen, shown by login_page/wifi_setup.py through the
showWifiSetup / hideWifiSetup commands (see CommandServer.py).

With a hotspot it shows two QR codes: one joins the mirror's hotspot, the other
opens the setup page. With only a message (like "Connecting to Home…"), it
shows just that.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QBoxLayout
from CoreWidgets import *

try:
    import segno
except ImportError:  # QR codes need segno (pip install segno); the text still shows without it
    segno = None

FONT_FAMILY = "'Helvetica Neue', 'Segoe UI', 'DejaVu Sans', sans-serif"
fields = ("network", "password", "joinCode", "url", "message")


class QrCode(QWidget):
    """Draws a QR code as black squares on a white card (white on black doesn't scan on every phone)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.matrix = None

    def setText(self, text: str) -> None:
        self.matrix = segno.make(text, error="m", boost_error=False).matrix if segno and text else None
        self.update()

    def paintEvent(self, event):
        if not self.matrix:
            return
        painter = QPainter(self)
        side = min(self.width(), self.height())
        left = (self.width() - side) // 2
        top = (self.height() - side) // 2
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("white"))
        painter.drawRoundedRect(left, top, side, side, side * 0.04, side * 0.04)

        quietZone = 3  # blank border, in modules, that scanners need around the code
        moduleCount = len(self.matrix) + 2 * quietZone
        moduleSize = side / moduleCount
        painter.setBrush(QColor("black"))
        for rowIndex, row in enumerate(self.matrix):
            for columnIndex, isDark in enumerate(row):
                if isDark:
                    x = left + (columnIndex + quietZone) * moduleSize
                    y = top + (rowIndex + quietZone) * moduleSize
                    # Round outward so neighbouring squares overlap instead of leaving hairline gaps
                    painter.fillRect(int(x), int(y), int(x + moduleSize + 1) - int(x), int(y + moduleSize + 1) - int(y),
                                     QColor("black"))
        painter.end()


class SetupStep(QWidget):
    """One numbered step: a heading, its QR code and the details under it."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.heading = QLabel(self)
        self.heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.qrCode = QrCode(self)
        self.details = QLabel(self)
        self.details.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.details.setTextFormat(Qt.TextFormat.RichText)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.heading)
        layout.addWidget(self.qrCode, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.details)

    def applySizes(self, qr_side: int, heading_px: int, detail_px: int) -> None:
        self.qrCode.setFixedSize(qr_side, qr_side)
        self.layout().setSpacing(int(qr_side * 0.06))
        self.heading.setStyleSheet(
            f"color: #ffffff; font-family: {FONT_FAMILY}; font-weight: 300; font-size: {heading_px}px;")
        self.details.setStyleSheet(
            f"color: #b0b0b0; font-family: {FONT_FAMILY}; font-weight: 300; font-size: {detail_px}px;")


class WifiSetupOverlay(CoreWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setBackgroundColor("black")
        self.payload = None  # what's showing, as last sent; None while hidden

        self.title = QLabel("Let's get the mirror online", self)
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.joinStep = SetupStep(self)
        self.pageStep = SetupStep(self)
        self.steps = QWidget(self)
        # applySizes stacks the steps in portrait
        stepsLayout = QHBoxLayout(self.steps)
        stepsLayout.setContentsMargins(0, 0, 0, 0)
        stepsLayout.addWidget(self.joinStep)
        stepsLayout.addWidget(self.pageStep)

        self.message = QLabel(self)
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)  # network names are typed by strangers; never render them as HTML

        layout = CoreVBoxLayout()
        layout.addStretch(1)
        layout.addWidget(self.title)
        layout.addWidget(self.steps, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.message)
        layout.addStretch(1)
        self.setLayout(layout)
        self.hide()

    def applySizes(self) -> None:
        shortSide = max(min(self.width(), self.height()), 40)
        isPortrait = self.height() > self.width()
        self.layout().setSpacing(int(shortSide * 0.055))
        self.steps.layout().setDirection(
            QBoxLayout.Direction.TopToBottom if isPortrait else QBoxLayout.Direction.LeftToRight)
        self.steps.layout().setSpacing(int(shortSide * 0.11))
        self.title.setStyleSheet(
            f"color: #ffffff; font-family: {FONT_FAMILY}; font-weight: 200; font-size: {int(shortSide * 0.06)}px;")
        self.message.setStyleSheet(
            f"color: #ffffff; font-family: {FONT_FAMILY}; font-weight: 300; font-size: {int(shortSide * 0.04)}px;")
        self.message.setFixedWidth(int(self.width() * 0.85))  # a wrapping label is otherwise only as wide as a few words
        for step in (self.joinStep, self.pageStep):
            step.applySizes(int(shortSide * 0.36), int(shortSide * 0.034), int(shortSide * 0.026))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.applySizes()

    def showSetup(self, request: dict) -> None:
        payload = {field: str(request.get(field) or "") for field in fields}
        hasHotspot = bool(payload["joinCode"])
        if not hasHotspot and not payload["message"]:
            raise ValueError('showWifiSetup needs "joinCode" and "url", or a "message"')

        self.title.setVisible(hasHotspot)
        self.steps.setVisible(hasHotspot)
        if hasHotspot:
            self.joinStep.heading.setText("1. Scan to join the mirror's WiFi")
            self.joinStep.qrCode.setText(payload["joinCode"])
            self.joinStep.details.setText(
                "Network <b style='color:#fff'>{}</b><br>Password <b style='color:#fff'>{}</b>".format(
                    escapeHtml(payload["network"]), escapeHtml(payload["password"])))
            self.pageStep.heading.setText("2. Scan to choose your WiFi")
            self.pageStep.qrCode.setText(payload["url"])
            self.pageStep.details.setText(
                "or open <b style='color:#fff'>{}</b>".format(escapeHtml(payload["url"])))
            if segno is None:
                self.title.setText("Let's get the mirror online (install segno to show QR codes)")
        self.message.setText(payload["message"])
        self.message.setVisible(bool(payload["message"]))

        self.payload = payload
        self.setGeometry(self.parentWidget().rect())
        self.applySizes()
        self.raise_()
        self.show()

    def hideSetup(self) -> None:
        self.payload = None
        self.hide()


def escapeHtml(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
