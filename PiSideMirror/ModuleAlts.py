"""Alternate versions of a module ("alts").

A module can ship other versions of itself in Modules/<Module>/alts/<Alt>/, each a
package with its own class (named <Alt>) and config.json. The module's config.json
lists them in "alts" and picks one with "selectedAlt" (null for the module itself).

When an alt is in use, its settings are laid over the module's config.json. So that
switching back works, the module's own settings are kept in config.base.json while
an alt is applied, and "appliedAlt" records which alt the current config came from.
"""

import importlib
import json
from pathlib import Path

from constants import Dirs
from ModuleSettings import defaultSettings, writeJson
from ModuleUtils import LoggingUtils

# Settings that belong to the module's spot on the mirror, not to whichever version fills it
SLOT_KEYS = ("position", "visible", "alts", "selectedAlt", "appliedAlt")
BASE_FILE_NAME = "config.base.json"


def _readJson(json_path: Path) -> dict | None:
    try:
        data = json.loads(json_path.read_text() or "{}")
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _settingsOnly(module_data: dict) -> dict:
    return {key: value for key, value in module_data.items() if key not in SLOT_KEYS}


def _inOrder(new_data: dict, old_data: dict) -> dict:
    """new_data with its keys in old_data's order (new keys at the end), so files don't reshuffle."""
    order = [key for key in old_data if key in new_data] + [key for key in new_data if key not in old_data]
    return {key: new_data[key] for key in order}


def _altDir(module_name: str, alt_name: str) -> Path:
    return Dirs.Modules / module_name / "alts" / str(alt_name)


def loadAltClass(module_name: str, alt_name: str, alt_names: list) -> type | None:
    """The alt's class, or None (after logging why) if it can't be used."""
    if alt_name not in alt_names or not (_altDir(module_name, alt_name) / "__init__.py").exists():
        LoggingUtils.addToLog(f"selectedAlt '{alt_name}' isn't in alts or has no folder. Using the main module.", module=module_name)
        return None
    try:
        altPackage = importlib.import_module(f"Modules.{module_name}.alts.{alt_name}")
        return getattr(altPackage, alt_name)
    except (ImportError, AttributeError) as error:
        LoggingUtils.addToLog(f"Couldn't load alt '{alt_name}': {error}. Using the main module.", module=module_name)
        return None


def resolveAlt(module_name: str, module_data: dict) -> tuple[dict, type | None]:
    """Applies (or removes) the module's selected alt.

    Returns the config the module should use (also saved to its config.json) and the
    alt's class, or None to use the module's own class.
    """
    moduleDir = Dirs.Modules / module_name
    configPath = moduleDir / "config.json"
    basePath = moduleDir / BASE_FILE_NAME

    appliedAlt = module_data.get("appliedAlt")
    selectedAlt = module_data.get("selectedAlt")
    altNames = module_data.get("alts") if isinstance(module_data.get("alts"), list) else []

    # 1. Work out the module's own settings.
    if appliedAlt:
        # config.json came from an alt last time. Save any edits made since then where they
        # belong: settings the alt provides go to the alt, everything else to the base copy.
        ownSettings = _readJson(basePath) or {}
        appliedPath = _altDir(module_name, appliedAlt) / "config.json"
        appliedSettings = _readJson(appliedPath)
        for key, value in _settingsOnly(module_data).items():
            if appliedSettings is not None and key in appliedSettings:
                appliedSettings[key] = value
            else:
                ownSettings[key] = value
        if appliedSettings is not None:
            writeJson(appliedPath, appliedSettings)
    else:
        ownSettings = _settingsOnly(module_data)

    # 2. Lay the selected alt over them, or go back to the module's own settings.
    altClass = loadAltClass(module_name, selectedAlt, altNames) if selectedAlt else None
    slot = {key: module_data[key] for key in SLOT_KEYS if key in module_data and key != "appliedAlt"}

    if altClass is not None:
        altPath = _altDir(module_name, selectedAlt) / "config.json"
        altDefaults = defaultSettings(altClass)
        if altDefaults and not altPath.exists():
            writeJson(altPath, altDefaults)
        altSettings = _settingsOnly(_readJson(altPath) or {})
        # Keep a copy of the module's own settings so switching back restores them
        writeJson(basePath, ownSettings)
        newData = {**ownSettings, **altSettings, **slot, "appliedAlt": selectedAlt}
    else:
        newData = {**ownSettings, **slot}
        if basePath.exists():
            # Back to the module itself: its own settings are in config.json again
            basePath.unlink()

    newData = _inOrder(newData, module_data)
    if newData != module_data:
        writeJson(configPath, newData)
    return newData, altClass
