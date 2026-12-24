import json
from dataclasses import dataclass
from constants import SettingNames, ConfigOptions, Files
from typing import ClassVar

def _loadConfig() -> dict:
    """The main config, with anything missing filled in from the defaults and saved."""
    savedText = Files.Config.read_text() if Files.Config.exists() else ""
    saved = json.loads(savedText) if savedText.strip() else {}
    defaults = ConfigOptions.Defaults

    savedSettings = saved.get(ConfigOptions.Settings) or {}
    config = {**defaults, **saved, ConfigOptions.Settings: {**defaults[ConfigOptions.Settings], **savedSettings}}
    if config != saved:
        Files.Config.write_text(json.dumps(config, indent=4) + "\n")
        print("Added missing settings to config.json", flush=True)
    return config

CONFIG = _loadConfig()

_SETTINGS = CONFIG[ConfigOptions.Settings]
_MODULES = CONFIG[ConfigOptions.Modules]

@dataclass
class Settings:
    Resolution: str = _SETTINGS[SettingNames.Resolution]
    Portrait: bool = _SETTINGS[SettingNames.Portrait]
    Modules: ClassVar[list] = _MODULES