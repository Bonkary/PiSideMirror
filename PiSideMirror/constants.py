from dataclasses import dataclass
from typing import ClassVar
from pathlib import Path

@dataclass
class SettingNames:
    Resolution: str = "screenResolution"
    Portrait: str = "portrait"
    Flipped: str = "flipped"  # turned 180 degrees; run.sh reads it

@dataclass
class ConfigOptions:
    Modules: str = "modules"
    Settings: str = "settings"
    Defaults: ClassVar[dict] = {
        Settings: {
            SettingNames.Resolution: "1920x1080",
            SettingNames.Portrait: True,
            SettingNames.Flipped: False
        },
        Modules: []
    }

@dataclass
class Dirs:
    Base = Path(__file__).parent
    Modules = Base / "Modules"
    Temp = Path("/tmp")
    Logs = Base / "Logs"

@dataclass
class Files:
    Config = Dirs.Base / "config.json"
    AppLog = Dirs.Logs / "mirror.log"
    
Dirs.Logs.mkdir(exist_ok=True)  # not in the repo, so a fresh copy lacks it
Files.Config.touch(exist_ok=True)
Files.AppLog.touch(exist_ok=True)
Dirs.Modules.touch(exist_ok=True)