from CoreWidgets import *
from QModuleCore import QModule
import _utils as utils
import config as cfg
import Modules
from constants import *
import os
import json
from exceptions import *
from ModuleUtils import LoggingUtils, ScreenUtils
from ModuleAlts import resolveAlt
from WifiSetupOverlay import WifiSetupOverlay

POPULATED_COORDS: list[tuple[int,int]] = []

GRID_ROWS = 4
GRID_COLUMNS = 2


def _positiveInt(value, fallback: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return fallback
    return number if number >= 1 else fallback


def moduleSpan(module_data: dict, module_widget: QModule, start_row: int, start_column: int) -> tuple[int, int]:
    """How many rows and columns a module covers.

    Uses "size" from the module's config.json, then the module's own gridSize,
    then 1x1, and trims it so it never runs off the grid.
    """
    defaultRows, defaultColumns = getattr(module_widget, "gridSize", (1, 1))
    size = module_data.get("size")
    size = size if isinstance(size, dict) else {}

    rows = _positiveInt(size.get("rows"), _positiveInt(defaultRows, 1))
    columns = _positiveInt(size.get("columns"), _positiveInt(defaultColumns, 1))

    rows = max(1, min(rows, GRID_ROWS - start_row))
    columns = max(1, min(columns, GRID_COLUMNS - start_column))
    return rows, columns


class PiSideMirror(CoreWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        # Modules placed on the grid, by name. Modules without a config aren't
        # placed, so they're left out (showing a parentless widget opens a new window).
        self.moduleWidgets: dict[str, QModule] = {}
        # Each module's own visibility ("visible" in config.json, or setModuleVisible)
        self.moduleVisible: dict[str, bool] = {}
        # hideModules() hides everything without forgetting moduleVisible
        self.modulesHidden = False
    
        # screenWidth, screenHeight = ScreenUtils.getScreenResolution()
        
        self.setFixedSize(*ScreenUtils.getScreenResolution())
        
        self.setBackgroundColor('black')
        columnWidth, rowHeight = ScreenUtils.getTotalGridSize()
        
        mainLayout = CoreGridLayout()
        mainLayout.setSpacing(100)
        mainLayout.setColumnMinimumWidth(0, columnWidth)
        mainLayout.setColumnMinimumWidth(1, columnWidth)
        
        mainLayout.setRowMinimumHeight(0, rowHeight)
        mainLayout.setRowMinimumHeight(1, rowHeight)
        mainLayout.setRowMinimumHeight(2, rowHeight)
        mainLayout.setRowMinimumHeight(3, rowHeight)
        
        moduleNames = [module for module in dir(Modules) if not "_" in str(module)]
        for moduleName in moduleNames:
            moduleDataPath = Dirs.Modules / moduleName / "config.json"
            moduleDataPath.touch(exist_ok=True)
            
            data = moduleDataPath.read_text()
            moduleClass = getattr(Modules, moduleName, None)

            if data:
                data: dict = json.loads(data)
                if data.get('alts') or data.get('appliedAlt'):
                    # Switches to the selected alt (or back to the module itself) and
                    # saves the resulting config; see ModuleAlts.py
                    data, altClass = resolveAlt(moduleName, data)
                    if altClass is not None:
                        moduleClass = altClass

            if moduleClass is None:
                Files.AppLog.write_text(f"\nUnable to find Module {moduleName}. Skipping.")
                LoggingUtils.addToLog(f"Unable to find this module. Check __init__.py", module=moduleNames)
                continue
            module: QModule = moduleClass()

            if data:
                row = data["position"]['row']
                column = data["position"]['column']
                # "size" in config.json sets how many grid cells the module covers
                rowSpan, columnSpan = moduleSpan(data, module, row, column)
                mainLayout.addWidget(module, row, column, rowSpan, columnSpan)
                module.setVisible(data["visible"])
                self.moduleWidgets[moduleName] = module
                self.moduleVisible[moduleName] = bool(data["visible"])
                
            else:
                data = {
                    "position": [],
                    "visible": False
                }
                Files.Config.write_text(json.dumps(data))
                
            Files.AppLog.write_text(f"\nImported {moduleName} successfully.")
            LoggingUtils.addToLog("Imported successfully", module=moduleName)
            
        self.setLayout(mainLayout)

        # Covers the modules while login_page/wifi_setup.py is getting the mirror online
        self.wifiSetup = WifiSetupOverlay(self)

    # ----- Commands from CommandServer.py (temporary; config.json is untouched) -----

    def applyVisibility(self) -> None:
        for moduleName, module in self.moduleWidgets.items():
            module.setVisible(self.moduleVisible[moduleName] and not self.modulesHidden)

    def hideModules(self) -> None:
        self.modulesHidden = True
        self.applyVisibility()

    def showModules(self) -> None:
        """Bring back the modules that were showing before hideModules()."""
        self.modulesHidden = False
        self.applyVisibility()

    def toggleModules(self) -> None:
        self.modulesHidden = not self.modulesHidden
        self.applyVisibility()

    def setModuleVisible(self, module_name: str, is_visible: bool) -> None:
        """Show or hide one module. While everything is hidden, it takes effect on showModules()."""
        if module_name not in self.moduleWidgets:
            raise KeyError("no module {!r} on the mirror; modules: {}".format(
                module_name, ", ".join(self.moduleWidgets)))
        if not isinstance(is_visible, bool):
            raise ValueError('"visible" must be true or false')
        self.moduleVisible[module_name] = is_visible
        self.applyVisibility()

    def showWifiSetup(self, request: dict) -> None:
        self.wifiSetup.showSetup(request)

    def hideWifiSetup(self) -> None:
        self.wifiSetup.hideSetup()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.wifiSetup.setGeometry(self.rect())

    def status(self) -> dict:
        return {
            "wifiSetup": self.wifiSetup.payload,
            "hidden": self.modulesHidden,
            # What each module shows as right now (isVisible() would also depend on the window being shown)
            "modules": {name: wanted and not self.modulesHidden for name, wanted in self.moduleVisible.items()},
        }
