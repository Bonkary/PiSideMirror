"""Small web app for editing the PiSideMirror config files.

Uses only the Python standard library so it runs light on a Raspberry Pi 3.

    python3 server.py                      # http://<pi-address>:8080
    python3 server.py --port 9000
    python3 server.py --mirror-dir /home/pi/PiSideMirror/PiSideMirror

Set CONFIG_SITE_PASSWORD (or pass --password) to require a login. The user
name can be anything; only the password is checked.

Some settings are shown but never changed by the site: a module's "name" and
"size" (set by the module's developer) and the screen resolution in the main
config.

Secret values (keys containing "password", "secret", "token" or "apikey") are
never sent to the browser. They show as SECRET_PLACEHOLDER, and saving that
placeholder back keeps the value already on disk.
"""

import argparse
import ast
import base64
import hmac
import json
import os
import re
import shutil
import subprocess
import sys
import time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

SITE_DIR = Path(__file__).resolve().parent
STATIC_DIR = SITE_DIR / "static"
DEFAULT_MIRROR_DIR = SITE_DIR.parent / "PiSideMirror"

MAIN_CONFIG_NAME = "main"
SECRET_PLACEHOLDER = "••••••••"
SECRET_KEY_PATTERN = re.compile(r"password|secret|token|api_?key", re.IGNORECASE)
MODULE_NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
MAX_BODY_BYTES = 1024 * 1024
ICON_ROUTES = {f"/icons/{path.name}" for path in (STATIC_DIR / "icons").glob("icon*")}

# Settings the site shows but never changes; saves always keep what's on disk.
# Each entry is a path of keys into the config.
LOCKED_MAIN_PATHS = (("settings", "screenResolution"),)
# name, size and alts are set by the module's developer; appliedAlt is the mirror's own record
LOCKED_MODULE_PATHS = (("name",), ("size",), ("alts",), ("appliedAlt",))

# Run by the "Restart Mirror" button. The user running this site needs permission
# to restart the unit; see services/50-pisidemirror-restart.rules.
RESTART_COMMAND = ["systemctl", "restart", "PiSideMirror"]
RESTART_TIMEOUT_SECONDS = 30
# Updating restarts this site, so it runs in a service of its own (services/PiSideMirror-update.service)
UPDATE_SERVICE = "PiSideMirror-update.service"
UPDATE_LOG = Path("/run/pisidemirror-update.log")

GRID_COLUMNS = 2
GRID_ROWS = 4


def isSecretKey(key_name) -> bool:
    return isinstance(key_name, str) and bool(SECRET_KEY_PATTERN.search(key_name))


def hideSecrets(value):
    """Copies the data with every non-empty secret replaced by the placeholder."""
    if isinstance(value, dict):
        return {
            key: (SECRET_PLACEHOLDER if isSecretKey(key) and isinstance(item, str) and item else hideSecrets(item))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [hideSecrets(item) for item in value]
    return value


def restoreSecrets(new_value, old_value):
    """Puts the on-disk secret back wherever the browser sent the placeholder."""
    if isinstance(new_value, dict):
        oldDict = old_value if isinstance(old_value, dict) else {}
        restored = {}
        for key, item in new_value.items():
            if isSecretKey(key) and item == SECRET_PLACEHOLDER:
                restored[key] = oldDict.get(key, "")
            else:
                restored[key] = restoreSecrets(item, oldDict.get(key))
        return restored
    if isinstance(new_value, list):
        oldList = old_value if isinstance(old_value, list) else []
        return [restoreSecrets(item, oldList[i] if i < len(oldList) else None)
                for i, item in enumerate(new_value)]
    return new_value


def keepLockedPaths(new_data: dict, old_data, locked_paths) -> dict:
    """Throws away any change to a locked setting, keeping the value (or absence) on disk."""
    result = json.loads(json.dumps(new_data))
    for path in locked_paths:
        oldParent = old_data
        for key in path[:-1]:
            oldParent = oldParent.get(key) if isinstance(oldParent, dict) else None
        lastKey = path[-1]
        hasOld = isinstance(oldParent, dict) and lastKey in oldParent

        newParent = result
        for key in path[:-1]:
            if not isinstance(newParent.get(key), dict):
                if not hasOld:
                    newParent = None
                    break
                newParent[key] = {}
            newParent = newParent[key]
        if newParent is None:
            continue

        if hasOld:
            newParent[lastKey] = oldParent[lastKey]
        else:
            newParent.pop(lastKey, None)

    # Keep the file's top-level key order so restored settings don't jump to the bottom
    oldKeys = list(old_data) if isinstance(old_data, dict) else []
    order = [key for key in oldKeys if key in result] + [key for key in result if key not in oldKeys]
    return {key: result[key] for key in order}


def readDefaultSettings(module_dir: Path) -> dict | None:
    """The DEFAULT_SETTINGS dict in a module's source files, or None if there isn't one.

    It's read without running the module, since this site doesn't need PySide6 installed.
    """
    for sourcePath in sorted(module_dir.glob("*.py")):
        try:
            statements = ast.parse(sourcePath.read_text(encoding="utf-8")).body
        except (OSError, ValueError, SyntaxError):
            continue
        for statement in statements:
            if isinstance(statement, ast.Assign):
                targets = statement.targets
            elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
                targets = [statement.target]
            else:
                continue
            if not any(isinstance(target, ast.Name) and target.id == "DEFAULT_SETTINGS" for target in targets):
                continue
            try:
                defaults = ast.literal_eval(statement.value)
            except (ValueError, TypeError):
                return None  # built with variables or function calls
            return defaults if isinstance(defaults, dict) else None
    return None


class ConfigStore:
    def __init__(self, mirror_dir: Path):
        self.mirrorDir = mirror_dir.resolve()
        self.modulesDir = self.mirrorDir / "Modules"

    def moduleNames(self) -> list[str]:
        if not self.modulesDir.is_dir():
            return []
        return sorted(
            entry.name for entry in self.modulesDir.iterdir()
            if entry.is_dir() and MODULE_NAME_PATTERN.match(entry.name)
            and (entry / "__init__.py").exists()
        )

    def pathFor(self, config_name: str) -> Path | None:
        if config_name == MAIN_CONFIG_NAME:
            return self.mirrorDir / "config.json"
        # Only folders that really are modules, so a name can't point anywhere else
        if config_name in self.moduleNames():
            return self.modulesDir / config_name / "config.json"
        return None

    @staticmethod
    def read(config_path: Path):
        try:
            text = config_path.read_text()
        except FileNotFoundError:
            return {}
        return json.loads(text) if text.strip() else {}

    def write(self, config_path: Path, new_data, locked_paths=()):
        oldData = None
        if config_path.exists():
            try:
                oldData = self.read(config_path)
            except ValueError:
                pass
            shutil.copy2(config_path, config_path.with_name("config.json.bak"))

        finalData = restoreSecrets(new_data, oldData)
        finalData = keepLockedPaths(finalData, oldData, locked_paths)
        # Write to a temp file and swap it in, so a power cut can't leave half a file
        tempPath = config_path.with_name("config.json.tmp")
        tempPath.write_text(json.dumps(finalData, indent=4, ensure_ascii=False) + "\n")
        os.replace(tempPath, config_path)

    def canReset(self, config_name: str) -> bool:
        return config_name in self.moduleNames() and readDefaultSettings(self.modulesDir / config_name) is not None

    def resetModule(self, module_name: str):
        """Puts a module and its alts back to their DEFAULT_SETTINGS, keeping its spot and whether it's shown."""
        moduleDir = self.modulesDir / module_name
        configPath = moduleDir / "config.json"
        newData = {"name": module_name, "position": {"row": 0, "column": 0}, "visible": True,
                   **readDefaultSettings(moduleDir)}
        try:
            oldData = self.read(configPath)
        except ValueError:
            oldData = {}  # resetting is also a way out of a broken file
        if isinstance(oldData, dict):
            newData.update({key: oldData[key] for key in ("position", "visible") if key in oldData})

        # Changes made while an alt is in use are saved in the alt's own config.json
        for altDir in sorted((moduleDir / "alts").glob("*/")):
            altDefaults = readDefaultSettings(altDir)
            if altDefaults is not None:
                self.write(altDir / "config.json", altDefaults)
        self.write(configPath, newData)

    def summary(self) -> dict:
        modules = []
        for name in self.moduleNames():
            entry = {"name": name, "position": None, "size": {"rows": 1, "columns": 1},
                     "visible": None, "error": None}
            try:
                data = self.read(self.modulesDir / name / "config.json")
                data = data if isinstance(data, dict) else {}
                position = data.get("position")
                if isinstance(position, dict):
                    entry["position"] = {"row": position.get("row"), "column": position.get("column")}
                size = data.get("size")
                if isinstance(size, dict):
                    entry["size"] = {"rows": size.get("rows", 1), "columns": size.get("columns", 1)}
                entry["visible"] = data.get("visible")
            except ValueError as error:
                entry["error"] = f"config.json is not valid JSON: {error}"
            modules.append(entry)
        return {
            "main": MAIN_CONFIG_NAME,
            "modules": modules,
            "grid": {"rows": GRID_ROWS, "columns": GRID_COLUMNS},
        }


class UpdateError(Exception):
    pass


def runSystemctl(args: list[str]) -> str:
    try:
        result = subprocess.run(["systemctl", *args], capture_output=True, text=True, timeout=RESTART_TIMEOUT_SECONDS)
    except FileNotFoundError:
        raise UpdateError("systemctl isn't available on this machine")
    except subprocess.TimeoutExpired:
        raise UpdateError("systemctl took too long")
    if result.returncode != 0:
        raise UpdateError((result.stderr or result.stdout).strip() or f"systemctl exited with code {result.returncode}")
    return result.stdout


def updateServiceState() -> dict:
    """The update service's LoadState, ActiveState and InvocationID (new each time it runs)."""
    output = runSystemctl(["show", UPDATE_SERVICE, "-p", "LoadState", "-p", "ActiveState", "-p", "InvocationID"])
    return dict(line.split("=", 1) for line in output.splitlines() if "=" in line)


def isUpdating(service_state: dict) -> bool:
    return service_state.get("ActiveState") not in ("inactive", "failed", None)


def startUpdate() -> None:
    before = updateServiceState()
    if before.get("LoadState") != "loaded":
        raise UpdateError("Updating from here isn't set up yet. Run 'bash update.sh' on the Pi once.")
    if isUpdating(before):
        return
    runSystemctl(["start", "--no-block", UPDATE_SERVICE])
    # Wait until it has really started, so the page doesn't mistake the last update's result for this one's
    for _ in range(20):
        if updateServiceState().get("InvocationID") != before.get("InvocationID"):
            return
        time.sleep(0.1)


def updateStatus() -> dict:
    """How the current or last update is going: {"state": "running", "failed" or "done", ...}."""
    serviceState = updateServiceState()
    try:
        lines = UPDATE_LOG.read_text(errors="replace").splitlines()
    except OSError:
        lines = []
    steps = [line.removeprefix("==> ") for line in lines if line.startswith("==> ")]
    if isUpdating(serviceState):
        return {"state": "running", "step": steps[-1] if steps else ""}
    if serviceState.get("ActiveState") == "failed":
        errors = [line.removeprefix("Error: ") for line in lines if line.startswith("Error: ")]
        return {"state": "failed", "error": errors[-1] if errors else
                "The update failed. To see why, run 'journalctl -u PiSideMirror-update -n 50' on the Pi."}
    return {"state": "done", "upToDate": "Already up to date" in steps}


class Handler(SimpleHTTPRequestHandler):
    store: ConfigStore
    password: str | None = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    # ----- helpers -----

    def log_message(self, format, *args):
        # Keep the console quiet except for errors
        pass

    def _sendJson(self, status_code: int, payload):
        if status_code >= 500 and isinstance(payload, dict):
            # Failed saves and restarts show up in "journalctl -u pisidemirror-config"
            print(f"{self.command} {self.path}: {payload.get('error')}", file=sys.stderr, flush=True)
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _isAuthorized(self) -> bool:
        if not self.password:
            return True
        header = self.headers.get("Authorization", "")
        if not header.startswith("Basic "):
            return False
        try:
            _, _, given = base64.b64decode(header[6:]).decode().partition(":")
        except (ValueError, UnicodeDecodeError):
            return False
        return hmac.compare_digest(given.encode(), self.password.encode())

    def _requireAuth(self) -> bool:
        if self._isAuthorized():
            return True
        self.send_response(HTTPStatus.UNAUTHORIZED)
        self.send_header("WWW-Authenticate", 'Basic realm="PiSideMirror config"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def _configName(self) -> str | None:
        parts = urlparse(self.path).path.split("/")
        # /api/config/<name>
        if len(parts) == 4 and parts[1] == "api" and parts[2] == "config":
            return unquote(parts[3])
        return None

    # ----- routes -----

    def do_GET(self):
        route = urlparse(self.path).path
        # Phones often fetch these without the password when adding the site to the home screen
        if route in ICON_ROUTES:
            super().do_GET()
            return
        if not self._requireAuth():
            return

        if route == "/api/summary":
            self._sendJson(HTTPStatus.OK, self.store.summary())
            return

        if route == "/api/update":
            try:
                self._sendJson(HTTPStatus.OK, updateStatus())
            except UpdateError as error:
                self._sendJson(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(error)})
            return

        configName = self._configName()
        if configName is not None:
            configPath = self.store.pathFor(configName)
            if configPath is None:
                self._sendJson(HTTPStatus.NOT_FOUND, {"error": f"No config named {configName}"})
                return
            try:
                data = self.store.read(configPath)
            except ValueError as error:
                # Hand back the raw text so it can be fixed in the JSON editor
                self._sendJson(HTTPStatus.OK, {"name": configName, "data": None,
                                               "raw": configPath.read_text(), "error": str(error),
                                               "canReset": self.store.canReset(configName)})
                return
            self._sendJson(HTTPStatus.OK, {"name": configName, "data": hideSecrets(data),
                                           "canReset": self.store.canReset(configName)})
            return

        if route.startswith("/api/"):
            self._sendJson(HTTPStatus.NOT_FOUND, {"error": "Unknown endpoint"})
            return
        super().do_GET()

    def _readJsonBody(self):
        """Returns the parsed request body, or None after sending an error."""
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY_BYTES:
            self._sendJson(HTTPStatus.BAD_REQUEST, {"error": "Missing or oversized body"})
            return None
        try:
            return json.loads(self.rfile.read(length))
        except ValueError as error:
            self._sendJson(HTTPStatus.BAD_REQUEST, {"error": f"Not valid JSON: {error}"})
            return None

    def _movePositions(self):
        """Saves new grid positions from the Layout page: {"moves": [{"name", "row", "column"}]}."""
        body = self._readJsonBody()
        if body is None:
            return
        moves = body.get("moves") if isinstance(body, dict) else None
        if not isinstance(moves, list) or not moves:
            self._sendJson(HTTPStatus.BAD_REQUEST, {"error": "Nothing to move"})
            return

        # Check every move before writing anything, so a swap never half-happens
        knownModules = self.store.moduleNames()
        updates = []
        for move in moves:
            name = move.get("name") if isinstance(move, dict) else None
            row = move.get("row") if isinstance(move, dict) else None
            column = move.get("column") if isinstance(move, dict) else None
            if name not in knownModules:
                self._sendJson(HTTPStatus.BAD_REQUEST, {"error": f"No module called {name}"})
                return
            if (type(row) is not int or type(column) is not int
                    or not 0 <= row < GRID_ROWS or not 0 <= column < GRID_COLUMNS):
                self._sendJson(HTTPStatus.BAD_REQUEST, {"error": f"{name}: that spot is off the grid"})
                return
            configPath = self.store.modulesDir / name / "config.json"
            try:
                data = self.store.read(configPath)
            except ValueError as error:
                self._sendJson(HTTPStatus.BAD_REQUEST, {"error": f"{name}'s config.json isn't valid JSON: {error}"})
                return
            if not isinstance(data, dict):
                self._sendJson(HTTPStatus.BAD_REQUEST, {"error": f"{name}'s config.json isn't a JSON object"})
                return
            # Replacing the value in place keeps the file's key order
            data["position"] = {"row": row, "column": column}
            updates.append((configPath, data))

        try:
            for configPath, data in updates:
                self.store.write(configPath, data, LOCKED_MODULE_PATHS)
        except OSError as error:
            self._sendJson(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Could not save: {error}"})
            return
        self._sendJson(HTTPStatus.OK, self.store.summary())

    def _resetModule(self, module_name: str):
        if not self.store.canReset(module_name):
            self._sendJson(HTTPStatus.NOT_FOUND, {"error": f"{module_name} has no default settings"})
            return
        try:
            self.store.resetModule(module_name)
        except OSError as error:
            self._sendJson(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Could not reset: {error}"})
            return
        self._sendJson(HTTPStatus.OK, {"reset": True})

    def _startUpdate(self):
        # Other websites can't send this type without the browser asking first, so they can't start an update
        if self.headers.get_content_type() != "application/json":
            self._sendJson(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Expected JSON"})
            return
        try:
            startUpdate()
        except UpdateError as error:
            self._sendJson(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Couldn't start the update: {error}"})
            return
        self._sendJson(HTTPStatus.OK, {"started": True})

    def do_POST(self):
        if not self._requireAuth():
            return
        route = urlparse(self.path).path
        if route == "/api/positions":
            self._movePositions()
            return
        if route.startswith("/api/reset/"):
            self._resetModule(unquote(route.removeprefix("/api/reset/")))
            return
        if route == "/api/update":
            self._startUpdate()
            return
        if route != "/api/restart":
            self._sendJson(HTTPStatus.NOT_FOUND, {"error": "Unknown endpoint"})
            return

        try:
            result = subprocess.run(RESTART_COMMAND, capture_output=True, text=True,
                                    timeout=RESTART_TIMEOUT_SECONDS)
        except FileNotFoundError:
            self._sendJson(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "systemctl isn't available on this machine"})
            return
        except subprocess.TimeoutExpired:
            self._sendJson(HTTPStatus.GATEWAY_TIMEOUT, {"error": "The mirror took too long to restart"})
            return

        if result.returncode != 0:
            message = (result.stderr or result.stdout).strip() or f"systemctl exited with code {result.returncode}"
            self._sendJson(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Couldn't restart the mirror: {message}"})
            return
        self._sendJson(HTTPStatus.OK, {"restarted": True})

    def do_PUT(self):
        if not self._requireAuth():
            return
        configName = self._configName()
        configPath = self.store.pathFor(configName) if configName is not None else None
        if configPath is None:
            self._sendJson(HTTPStatus.NOT_FOUND, {"error": "Unknown config"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY_BYTES:
            self._sendJson(HTTPStatus.BAD_REQUEST, {"error": "Missing or oversized body"})
            return

        try:
            newData = json.loads(self.rfile.read(length))
        except ValueError as error:
            self._sendJson(HTTPStatus.BAD_REQUEST, {"error": f"Not valid JSON: {error}"})
            return
        if not isinstance(newData, dict):
            self._sendJson(HTTPStatus.BAD_REQUEST, {"error": "A config must be a JSON object"})
            return

        try:
            lockedPaths = LOCKED_MAIN_PATHS if configName == MAIN_CONFIG_NAME else LOCKED_MODULE_PATHS
            self.store.write(configPath, newData, lockedPaths)
        except OSError as error:
            self._sendJson(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Could not save: {error}"})
            return
        self._sendJson(HTTPStatus.OK, {"name": configName, "data": hideSecrets(self.store.read(configPath))})


def main():
    parser = argparse.ArgumentParser(description="Web editor for PiSideMirror config files")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--mirror-dir", type=Path, default=DEFAULT_MIRROR_DIR,
                        help="the folder holding main.py, config.json and Modules/")
    parser.add_argument("--password", default=os.environ.get("CONFIG_SITE_PASSWORD"))
    args = parser.parse_args()

    Handler.store = ConfigStore(args.mirror_dir)
    Handler.password = args.password or None

    if not (Handler.store.mirrorDir / "Modules").is_dir():
        parser.error(f"No Modules folder in {Handler.store.mirrorDir}; set --mirror-dir")

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"PiSideMirror config site on http://{args.host}:{args.port}  (editing {Handler.store.mirrorDir})")
    if not Handler.password:
        print("No password set: anyone on your network can edit the configs. Set CONFIG_SITE_PASSWORD to require one.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
