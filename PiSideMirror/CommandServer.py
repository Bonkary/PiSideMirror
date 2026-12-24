"""Local socket that lets other programs on the Pi control the running mirror.

Programs send one JSON object per line and get one JSON reply per line:

    {"cmd": "hideModules"}                                   -> {"ok": true, "hidden": true, ...}
    {"cmd": "showModules"}
    {"cmd": "toggleModules"}
    {"cmd": "setModuleVisible", "module": "Clock", "visible": false}
    {"cmd": "status"}
    {"cmd": "showWifiSetup", "network": ..., "password": ..., "joinCode": ..., "url": ..., "message": ...}
    {"cmd": "hideWifiSetup"}

showWifiSetup/hideWifiSetup cover the mirror with the WiFi setup screen;
login_page/wifi_setup.py sends them.

Hiding is temporary: config.json is never changed, and a restart shows the
modules from config.json again. mirrorctl.py sends commands from a shell or
from Python.

The socket is a file in the user's runtime dir ($XDG_RUNTIME_DIR, normally
/run/user/<uid>), readable only by the user running the mirror, so only that
user's programs on the Pi can send commands. Nothing on the network can reach it.
"""

import json
import os
from pathlib import Path
from PySide6.QtCore import QObject
from PySide6.QtNetwork import QLocalServer, QLocalSocket

socketName = "pisidemirror.sock"
maxLineBytes = 64 * 1024  # drop clients that send this much without a newline


def socketPath() -> Path:
    """Where the socket lives. mirrorctl.py works this out the same way."""
    runtimeDir = os.environ.get("XDG_RUNTIME_DIR") or "/run/user/{}".format(os.getuid())
    return Path(runtimeDir) / socketName


class CommandServer(QObject):
    """Accepts connections on the socket and runs each command on the mirror.

    Everything runs on Qt's event loop (the GUI thread), so commands can
    change widgets directly.
    """

    def __init__(self, mirror, parent=None):
        super().__init__(parent)
        self.mirror = mirror
        self.path = socketPath()
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self.acceptConnections)
        self.commands = {
            "hideModules": lambda request: self.mirror.hideModules(),
            "showModules": lambda request: self.mirror.showModules(),
            "toggleModules": lambda request: self.mirror.toggleModules(),
            "setModuleVisible": lambda request: self.mirror.setModuleVisible(
                request.get("module"), request.get("visible")),
            "showWifiSetup": lambda request: self.mirror.showWifiSetup(request),
            "hideWifiSetup": lambda request: self.mirror.hideWifiSetup(),
            "status": lambda request: None,
        }

    def start(self) -> bool:
        """Start listening. Returns False (and the mirror keeps running) if it can't."""
        if self.isAnotherMirrorListening():
            print("Command socket {} is in use by another running mirror; commands are off".format(self.path), flush=True)
            return False
        # A socket file left behind by a crash would make listen() fail
        QLocalServer.removeServer(str(self.path))
        if not self.server.listen(str(self.path)):
            print("Couldn't open command socket {}: {}".format(self.path, self.server.errorString()), flush=True)
            return False
        print("Listening for commands on {}".format(self.path), flush=True)
        return True

    def stop(self) -> None:
        self.server.close()  # also removes the socket file

    def isAnotherMirrorListening(self) -> bool:
        probe = QLocalSocket()
        probe.connectToServer(str(self.path))
        isListening = probe.waitForConnected(200)
        probe.abort()
        return isListening

    def acceptConnections(self) -> None:
        while self.server.hasPendingConnections():
            connection = self.server.nextPendingConnection()
            connection.readyRead.connect(lambda conn=connection: self.readCommands(conn))
            connection.disconnected.connect(connection.deleteLater)

    def readCommands(self, connection: QLocalSocket) -> None:
        while connection.canReadLine():
            line = bytes(connection.readLine()).strip()
            if line:
                reply = self.runCommand(line)
                connection.write((json.dumps(reply) + "\n").encode())
        if connection.bytesAvailable() > maxLineBytes:
            connection.abort()

    def runCommand(self, raw_line: bytes) -> dict:
        try:
            request = json.loads(raw_line)
        except ValueError:
            return {"ok": False, "error": "not valid JSON"}
        if not isinstance(request, dict):
            return {"ok": False, "error": 'send a JSON object like {"cmd": "status"}'}

        commandName = request.get("cmd")
        command = self.commands.get(commandName)
        if command is None:
            return {"ok": False, "error": "unknown cmd {!r}; known: {}".format(
                commandName, ", ".join(self.commands))}
        try:
            command(request)
        except (KeyError, ValueError, TypeError) as error:
            return {"ok": False, "error": str(error).strip("'\"")}
        if commandName != "status":  # wifi_setup.py asks for status every few seconds
            print("Command:", commandName, flush=True)
        return {"ok": True, **self.mirror.status()}
