"""Creates and completes modules' config.json files from their DEFAULT_SETTINGS.

A module sets DEFAULT_SETTINGS (a dict) at the top level of the file its class is in. It's
used when the module has no config.json, and to add settings that a newer version of
the module has but the saved config.json doesn't.

The config site's "Reset to defaults" button uses DEFAULT_SETTINGS too. It reads the source
file without running it, so write it as plain values: no variables or function calls.
"""

import copy
import json
import sys
from pathlib import Path

from ModuleUtils import ModuleUtils


def writeJson(json_path: Path, data: dict) -> None:
    json_path.write_text(json.dumps(data, indent=4, ensure_ascii=False) + "\n")


def defaultSettings(module_class: type | None) -> dict | None:
    """A copy of the DEFAULT_SETTINGS in the file module_class comes from, or None if it has none."""
    sourceFile = sys.modules.get(getattr(module_class, "__module__", None))
    defaults = getattr(sourceFile, "DEFAULT_SETTINGS", None)
    return copy.deepcopy(defaults) if isinstance(defaults, dict) else None


def _spots(settings: dict) -> set[tuple[int, int]]:
    """The (row, column) spots a module covers, or none if its settings don't say."""
    try:
        row, column = int(settings["position"]["row"]), int(settings["position"]["column"])
        size = settings.get("size") or {}
        rows, columns = int(size.get("rows", 1)), int(size.get("columns", 1))
    except (AttributeError, KeyError, TypeError, ValueError):
        return set()
    return {(row + i, column + j) for i in range(rows) for j in range(columns)}


def _shownModuleInTheWay(settings: dict, config_path: Path) -> str | None:
    """The name of a module that's already shown in a spot these settings want, if any."""
    for otherPath in sorted(config_path.parent.parent.glob("*/config.json")):
        if otherPath == config_path:
            continue
        try:
            other = json.loads(otherPath.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(other, dict) and other.get("visible") and _spots(other) & _spots(settings):
            return otherPath.parent.name
    return None


def loadModuleSettings(module_name: str, module_class: type | None, config_path: Path) -> dict:
    """The module's settings from config.json, which is created or completed first if needed."""
    savedText = config_path.read_text() if config_path.exists() else ""
    savedSettings = json.loads(savedText) if savedText.strip() else {}
    defaults = defaultSettings(module_class)

    if savedSettings:
        missingSettings = {key: value for key, value in (defaults or {}).items() if key not in savedSettings}
        if not missingSettings:
            return savedSettings
        settings = {**savedSettings, **missingSettings}
        print(f"{module_name}: added new settings to config.json: {', '.join(missingSettings)}", flush=True)
    else:
        template = copy.deepcopy(ModuleUtils.ConfigTemplate)
        if defaults is None:
            # Nothing says where it belongs, so it stays hidden until someone places it
            settings = {**template, "name": module_name, "visible": False}
            print(f"{module_name}: has no config.json or DEFAULT_SETTINGS, so it was added hidden", flush=True)
        else:
            settings = {**template, "name": module_name, **defaults}
            print(f"{module_name}: created config.json from its default settings", flush=True)
            # A module that's new in an update shouldn't cover one that was already there
            inTheWay = _shownModuleInTheWay(settings, config_path) if settings["visible"] else None
            if inTheWay:
                settings["visible"] = False
                print(f"{module_name}: added hidden, because {inTheWay} is already in its spot", flush=True)

    writeJson(config_path, settings)
    return settings
