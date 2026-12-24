"""The setup page phones open while they're on the mirror's hotspot.

It lists the networks the Pi found and takes a password. A choice goes into
`portal.choices` for wifi_setup.py to act on. Any other address (like the
"am I online?" checks phones make on joining a network) gets redirected here,
so most phones open the page by themselves once they join the hotspot.
"""

import html
import queue
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs

templatesDir = Path(__file__).parent / "templates"
maxFormBytes = 4096
otherNetworkValue = "__other__"


def isValidPassword(password: str) -> bool:
    """WPA passwords are 8-63 characters, or a 64-digit hex key."""
    if len(password) == 64:
        return all(character in "0123456789abcdefABCDEF" for character in password)
    return 8 <= len(password) <= 63


def needsPassword(security: str) -> bool:
    return bool(security.strip())


class Portal:
    def __init__(self, address: str, port: int, networks: list[dict], error_message: str = ""):
        self.address = address
        self.port = port
        self.networks = networks
        self.errorMessage = error_message
        self.choices = queue.Queue()  # {"ssid", "password", "hidden", "security"} from the form
        self.lastVisit = time.monotonic()
        self.server = ThreadingHTTPServer((address, port), self.makeHandler())
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        return "http://{}/".format(self.address) if self.port == 80 else "http://{}:{}/".format(self.address, self.port)

    def start(self) -> None:
        self.thread.start()
        print("Setup page running at {}".format(self.url), flush=True)

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def renderSetupPage(self, error_message: str = "") -> str:
        options = []
        for found in self.networks:
            ssid = html.escape(found["ssid"])
            if "802.1X" in found["security"]:
                # Enterprise networks need a username and certificates, which this page doesn't ask for
                options.append('<option disabled>{} (not supported)</option>'.format(ssid))
                continue
            lockIcon = " \U0001F512" if needsPassword(found["security"]) else ""
            options.append('<option value="{}" data-secure="{}">{}{} &middot; {}%</option>'.format(
                ssid, "1" if needsPassword(found["security"]) else "0", ssid, lockIcon, found["signal"]))
        options.append('<option value="{}" data-secure="1">Other (hidden network)…</option>'.format(otherNetworkValue))

        errorHtml = '<p class="error">{}</p>'.format(html.escape(error_message)) if error_message else ""
        return Template((templatesDir / "setup.html").read_text()).substitute(
            options="\n".join(options), error=errorHtml, otherValue=otherNetworkValue)

    def renderConnectingPage(self, ssid: str) -> str:
        return Template((templatesDir / "connecting.html").read_text()).substitute(ssid=html.escape(ssid))

    def readChoice(self, form: dict) -> tuple[dict | None, str]:
        """The choice from a submitted form, or None and what's wrong with it."""
        chosen = form.get("network", [""])[0]
        password = form.get("password", [""])[0]
        isHidden = chosen == otherNetworkValue
        ssid = form.get("otherSsid", [""])[0].strip() if isHidden else chosen

        if not ssid:
            return None, "Choose a network first."
        if len(ssid.encode()) > 32:
            return None, "That network name is too long."
        if isHidden:
            isSecure = bool(password)  # a hidden network with no password is an open one
        else:
            found = next((found for found in self.networks if found["ssid"] == ssid), None)
            if found is None:
                return None, "That network isn't in the list anymore. Pick another one."
            isSecure = needsPassword(found["security"])
        if isSecure and not isValidPassword(password):
            return None, "WiFi passwords are 8 to 63 characters long."
        return {"ssid": ssid, "password": password if isSecure else "", "hidden": isHidden,
                "security": "" if isHidden else found["security"]}, ""

    def makeHandler(self):
        portal = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "PiSideMirrorSetup"

            def log_message(self, format, *args):
                pass  # phones probe constantly; keep the journal readable

            def sendPage(self, page: str, status: HTTPStatus = HTTPStatus.OK) -> None:
                body = page.encode()
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def redirectHome(self) -> None:
                self.send_response(HTTPStatus.FOUND)
                self.send_header("Location", portal.url)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def isForThisPage(self) -> bool:
                host = (self.headers.get("Host") or "").split(":")[0]
                return host == portal.address

            def do_GET(self):
                portal.lastVisit = time.monotonic()
                if self.isForThisPage() and self.path.split("?")[0] == "/":
                    self.sendPage(portal.renderSetupPage(portal.errorMessage))
                else:
                    self.redirectHome()  # captive portal: everything else leads to the setup page

            def do_POST(self):
                portal.lastVisit = time.monotonic()
                if not self.isForThisPage() or self.path != "/connect":
                    self.redirectHome()
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    length = 0
                if not 0 < length <= maxFormBytes:
                    self.sendPage(portal.renderSetupPage("Something went wrong sending the form. Try again."),
                                  HTTPStatus.BAD_REQUEST)
                    return
                form = parse_qs(self.rfile.read(length).decode(errors="replace"), keep_blank_values=True)
                choice, problem = portal.readChoice(form)
                if choice is None:
                    self.sendPage(portal.renderSetupPage(problem), HTTPStatus.BAD_REQUEST)
                    return
                self.sendPage(portal.renderConnectingPage(choice["ssid"]))
                portal.choices.put(choice)

        return Handler
