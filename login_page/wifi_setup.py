"""Gets the mirror onto WiFi when it has no connection.

Every few seconds this checks NetworkManager. If the Pi has been offline for
a while (no WiFi or Ethernet connection), or right away if it has no saved
networks, it:

  1. scans for nearby networks,
  2. starts a hotspot whose password is made fresh and shown only on the mirror,
  3. tells the mirror (over its command socket) to show two QR codes:
     one to join that hotspot, one to open the setup page,
  4. waits for someone to pick a network on the page, then drops the hotspot
     and joins that network with nmcli. NetworkManager saves it, so the Pi
     rejoins it by itself after a reboot,
  5. restarts the mirror, so its modules load right away.

If the password was wrong, the hotspot comes back with the reason on the
mirror. If nobody uses the page for a while and the Pi has saved networks,
it takes the hotspot down now and then to see if one of them is back (say,
after a router restart).

Run as root (nmcli needs it to change connections, and the page uses port 80).
See README.md for installing it as a service.
"""

import argparse
import queue
import secrets
import subprocess
import sys
import time
from pathlib import Path

import network
from portal import Portal

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from mirrorctl import getSocketPath, sendMirrorCommand  # noqa: E402

hotspotName = "PiSideMirror-Setup"  # the hotspot's network name and its NetworkManager profile
mirrorService = "PiSideMirror.service"
checkSeconds = 3
passwordLetters = "abcdefghjkmnpqrstuvwxyz23456789"  # nothing that looks alike (l/1, o/0)
overlayFields = ("network", "password", "joinCode", "url", "message")


def log(text: str) -> None:
    print(text, flush=True)


def wifiQrText(ssid: str, password: str) -> str:
    """The text a phone camera reads as "join this WiFi network"."""
    def escape(value: str) -> str:
        for special in "\\;,:\"":
            value = value.replace(special, "\\" + special)
        return value
    return "WIFI:T:WPA;S:{};P:{};;".format(escape(ssid), escape(password))


def restartMirror() -> None:
    """Restart the mirror so every module loads its data now, not at its next refresh. Leaves a stopped mirror stopped."""
    log("Restarting the mirror")
    try:
        subprocess.run(["systemctl", "try-restart", mirrorService], capture_output=True, text=True, timeout=30, check=True)
    except subprocess.CalledProcessError as error:
        log("Couldn't restart the mirror: {}".format(error.stderr.strip()))
    except (OSError, subprocess.TimeoutExpired) as error:
        log("Couldn't restart the mirror: {}".format(error))


class MirrorScreen:
    """Keeps the mirror's WiFi setup screen matching what this service wants shown.

    The mirror may start after this service or restart while setup is showing,
    so sync() checks its status and resends the screen whenever they differ.
    """

    def __init__(self):
        self.wanted = None  # None hides the setup screen
        self.isReachable = None

    def show(self, **fields) -> None:
        self.wanted = {field: str(fields.get(field) or "") for field in overlayFields}
        self.sync()

    def hide(self) -> None:
        self.wanted = None
        self.sync()

    def sync(self) -> None:
        try:
            current = sendMirrorCommand("status").get("wifiSetup")
            if current != self.wanted:
                if self.wanted is None:
                    sendMirrorCommand("hideWifiSetup")
                else:
                    sendMirrorCommand("showWifiSetup", **self.wanted)
            if self.isReachable is not True:
                log("Talking to the mirror at {}".format(getSocketPath()))
            self.isReachable = True
        except (OSError, ValueError) as error:
            if self.isReachable is not False:
                log("Can't reach the mirror at {} ({}); will keep trying".format(getSocketPath(), error))
            self.isReachable = False


class WifiSetup:
    def __init__(self, options: argparse.Namespace):
        self.options = options
        self.screen = MirrorScreen()
        self.interface = None

    def waitForInterface(self) -> None:
        while self.interface is None:
            try:
                self.interface = network.wifiInterface()
            except network.NetworkError as error:
                log("NetworkManager isn't ready: {}".format(error))
            if self.interface is None:
                time.sleep(10)
        log("Using WiFi device {}".format(self.interface))

    def isOnline(self, if_unsure: bool = True) -> bool:
        """Whether the Pi has a connection. if_unsure is the answer when nmcli fails, so a hiccup changes nothing."""
        try:
            return network.isOnline(hotspotName)
        except network.NetworkError as error:
            log("Couldn't check the connection: {}".format(error))
            return if_unsure

    def hasSavedNetworks(self) -> bool:
        try:
            return bool(network.savedWifiNetworks(hotspotName))
        except network.NetworkError:
            return False

    def canSkipGrace(self) -> bool:
        """Whether waiting is pointless: no saved network could come back, and nothing is connecting."""
        try:
            return not network.savedWifiNetworks(hotspotName) and network.isWaitingForSetup(self.interface)
        except network.NetworkError:
            return False

    def run(self) -> None:
        self.waitForInterface()
        network.stopHotspot(hotspotName)  # left over if this service was killed mid-setup
        offlineSince = None
        while True:
            if self.isOnline():
                offlineSince = None
            else:
                if offlineSince is None:
                    log("No connection; starting setup within {} s unless it comes back".format(self.options.grace))
                    offlineSince = time.monotonic()
                # Give NetworkManager time to join a saved network on its own first (e.g. at boot)
                if self.canSkipGrace() or time.monotonic() - offlineSince >= self.options.grace:
                    self.runSetup()
                    offlineSince = None
            self.screen.sync()
            time.sleep(checkSeconds)

    def runSetup(self) -> None:
        """Run the hotspot and setup page until the Pi is online again."""
        log("Starting WiFi setup")
        self.screen.show(message="Starting WiFi setup…")  # scanning and the hotspot take a few seconds
        hotspotPassword = "".join(secrets.choice(passwordLetters) for _ in range(8))
        errorMessage = ""
        while True:
            portal = self.startHotspot(hotspotPassword, errorMessage)
            if portal is None:
                time.sleep(30)  # couldn't start the hotspot; the mirror says so
                if self.isOnline():
                    break
                continue

            outcome = self.waitForChoice(portal)
            portal.stop()
            network.stopHotspot(hotspotName)

            if outcome == "online":
                break
            if outcome == "retrySaved":
                self.screen.show(message="Looking for saved WiFi networks…")
                if network.tryAutoconnect(self.interface) and self.isOnline():
                    break
                errorMessage = ""
                continue

            choice = outcome
            self.screen.show(message="Connecting to {}…".format(choice["ssid"]))
            log("Connecting to {!r}".format(choice["ssid"]))
            problem = network.connectWifi(self.interface, choice["ssid"], choice["password"], choice["hidden"],
                                          choice["security"])
            if problem is None and self.isOnline():
                self.screen.show(message="Connected to {}".format(choice["ssid"]))
                time.sleep(4)
                break
            errorMessage = "Couldn't connect to {}: {}".format(choice["ssid"], problem or "no connection afterwards")
            log(errorMessage)

        log("Online again; setup finished")
        restartMirror()
        self.screen.hide()

    def startHotspot(self, hotspot_password: str, error_message: str) -> Portal | None:
        try:
            # Scan first: the Pi's WiFi chip can't scan well while it's running a hotspot
            networks = network.scanNetworks(self.interface)
        except network.NetworkError as error:
            log("Scan failed: {}".format(error))
            networks = []
        try:
            address = network.startHotspot(self.interface, hotspotName, hotspot_password)
            portal = Portal(address, self.options.port, networks, error_message)
        except (network.NetworkError, OSError) as error:
            log("Couldn't start the setup hotspot: {}".format(error))
            network.stopHotspot(hotspotName)
            self.screen.show(message="The mirror is offline and couldn't start its setup hotspot. Retrying…")
            return None
        portal.start()
        log("Hotspot {} is up ({} networks found)".format(hotspotName, len(networks)))

        message = "{}. Join again and try once more.".format(error_message.rstrip(".")) if error_message else ""
        self.screen.show(
            network=hotspotName, password=hotspot_password,
            joinCode=wifiQrText(hotspotName, hotspot_password), url=portal.url, message=message,
        )
        return portal

    def waitForChoice(self, portal: Portal):
        """A choice from the page, "online" if a connection appeared, or "retrySaved" to look for saved networks."""
        while True:
            try:
                return portal.choices.get(timeout=checkSeconds)
            except queue.Empty:
                pass  # nothing submitted yet
            if self.isOnline(if_unsure=False):
                return "online"  # e.g. an Ethernet cable was plugged in
            isIdle = time.monotonic() - portal.lastVisit >= self.options.retry_saved
            if isIdle and self.hasSavedNetworks():
                return "retrySaved"
            self.screen.sync()


def parse_options() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=80, help="port for the setup page (default 80)")
    parser.add_argument("--grace", type=int, default=30,
                        help="seconds offline before setup starts, if there are saved networks to wait for (default 30)")
    parser.add_argument("--retry-saved", type=int, default=300,
                        help="seconds without anyone on the page before checking saved networks again (default 300)")
    return parser.parse_args()


if __name__ == "__main__":
    setup = WifiSetup(parse_options())
    try:
        setup.run()
    except KeyboardInterrupt:
        pass
    finally:
        network.stopHotspot(hotspotName)
        setup.screen.hide()
