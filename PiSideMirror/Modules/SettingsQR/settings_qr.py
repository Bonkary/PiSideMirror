import json
import socket
from pathlib import Path

from CoreWidgets import *
from QModuleCore import QModule
from WifiSetupOverlay import QrCode, segno
from PySide6.QtCore import QTimer

# A QR code that opens the config website (config_site/) on a phone on the same network.
# Set "port" in this module's config.json if the website doesn't use 8080.
CONFIG_PATH = Path(__file__).parent / "config.json"
DEFAULT_SETTINGS = {
    "name": "SettingsQR",
    "position": {"row": 1, "column": 1},
    "size": {"rows": 1, "columns": 1},
    "visible": True,
    "port": 8080,
}

REFRESH_MS = 30 * 1000  # the Pi's address can change, or arrive after the mirror starts

FONT_FAMILY = "'Helvetica Neue', 'Segoe UI', 'DejaVu Sans', sans-serif"
TEXT_COLOR = "#ffffff"
MUTED_COLOR = "#8e99a8"


def _localAddress() -> str | None:
    """The Pi's address on the local network, or None when it isn't connected."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            # Sends nothing: this only asks the system which of its addresses it would use
            probe.connect(("192.0.2.1", 9))
            return probe.getsockname()[0]
    except OSError:
        return None


class SettingsQR(QModule):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.gridSize = (1, 1)
        self.setBackgroundColor('black')
        self.port = self._loadPort()

        self.titleLabel = QLabel(self)
        self.qrCode = QrCode(self)
        self.addressLabel = QLabel(self)
        for label in (self.titleLabel, self.addressLabel):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.layoutMain = CoreVBoxLayout()
        self.layoutMain.addStretch(1)
        self.layoutMain.addWidget(self.titleLabel)
        self.layoutMain.addWidget(self.qrCode, 0, Qt.AlignmentFlag.AlignHCenter)
        self.layoutMain.addWidget(self.addressLabel)
        self.layoutMain.addStretch(1)
        self.setLayout(self.layoutMain)

        self._applySizes()
        self.refresh()

        self.refreshTimer = QTimer(self)
        self.refreshTimer.timeout.connect(self.refresh)
        self.refreshTimer.start(REFRESH_MS)

    @staticmethod
    def _loadPort() -> int:
        try:
            port = int(json.loads(CONFIG_PATH.read_text())["port"])
        except (OSError, ValueError, KeyError, TypeError):
            return DEFAULT_SETTINGS["port"]
        return port if 1 <= port <= 65535 else DEFAULT_SETTINGS["port"]

    def refresh(self):
        address = _localAddress()
        self.qrCode.setVisible(address is not None and segno is not None)
        if address is None:
            self.titleLabel.setText("Not connected to a network")
            self.addressLabel.setText("")
            return

        url = f"http://{address}:{self.port}"
        self.qrCode.setText(url)
        self.titleLabel.setText("Scan to open the app" if segno else "Open the app at")
        self.addressLabel.setText(url)

    def _applySizes(self):
        # Scale against the module's design size (a 480x340 grid cell)
        unit = max(0.05, min(self.width() / 480, self.height() / 340))
        self.layoutMain.setSpacing(int(12 * unit))
        qrSide = max(1, int(220 * unit))
        self.qrCode.setFixedSize(qrSide, qrSide)
        self.titleLabel.setStyleSheet(
            f"color: {TEXT_COLOR}; font-family: {FONT_FAMILY}; font-weight: 300; "
            f"font-size: {max(1, int(22 * unit))}px; background: transparent;")
        self.addressLabel.setStyleSheet(
            f"color: {MUTED_COLOR}; font-family: {FONT_FAMILY}; font-weight: 300; "
            f"font-size: {max(1, int(16 * unit))}px; background: transparent;")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._applySizes()
