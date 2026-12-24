from CoreWidgets import *
from QModuleCore import QModule
import config as cfg
import Modules
from constants import *
import json
import os
import traceback
from exceptions import *
from ModuleUtils import LoggingUtils, ScreenUtils
from ModuleAlts import resolveAlt
from ModuleSettings import loadModuleSettings
from WifiSetupOverlay import WifiSetupOverlay

POPULATED_COORDS: list[tuple[int,int]] = []

GRID_ROWS = 4
GRID_COLUMNS = 2
# Space between modules, as a share of the screen (100 pixels each way on a 1080x1920 screen)
COLUMN_GAP = 100 / 1080
ROW_GAP = 100 / 1920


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
        # Modules placed on the grid, by name
        self.moduleWidgets: dict[str, QModule] = {}
        # Each module's own visibility ("visible" in config.json, or setModuleVisible)
        self.moduleVisible: dict[str, bool] = {}
        # hideModules() hides everything without forgetting moduleVisible
        self.modulesHidden = False
    
        # Where each module sits: (row, column, rowSpan, columnSpan)
        self.moduleSpots: dict[str, tuple[int, int, int, int]] = {}

        # Only a starting size: going fullscreen resizes the window to the real screen
        self.resize(*ScreenUtils.getScreenResolution())

        self.setBackgroundColor('black')

        # Only what the modules export; dir(Modules) would include folders that failed to import
        for moduleName in Modules.__all__:
            if "_" in moduleName:
                continue
            try:
                self.loadModule(moduleName)
            except json.JSONDecodeError as error:
                print(f"Skipped {moduleName}, its config.json has a typo: {error}", flush=True)
            except Exception:
                print(f"Skipped {moduleName}, it couldn't be loaded:\n{traceback.format_exc()}", flush=True)

        self.placeModules()

        # Covers the modules while login_page/wifi_setup.py is getting the mirror online
        self.wifiSetup = WifiSetupOverlay(self)

    def loadModule(self, module_name: str) -> None:
        """Creates one module and puts it on the grid. Raises if its code or config.json is broken."""
        moduleClass = getattr(Modules, module_name)

        # Creates config.json from the module's DEFAULT_SETTINGS if there isn't one
        data = loadModuleSettings(module_name, moduleClass, Dirs.Modules / module_name / "config.json")
        if data.get('alts') or data.get('appliedAlt'):
            # Switches to the selected alt (or back to the module itself) and
            # saves the resulting config; see ModuleAlts.py
            data, altClass = resolveAlt(module_name, data)
            if altClass is not None:
                moduleClass = altClass

        # Read these first, so a bad config fails before the module is on the grid
        row = int(data["position"]["row"])
        column = int(data["position"]["column"])
        isVisible = bool(data["visible"])

        module: QModule = moduleClass()
        # "size" in config.json sets how many grid cells the module covers
        rowSpan, columnSpan = moduleSpan(data, module, row, column)
        module.setParent(self)
        self.moduleSpots[module_name] = (row, column, rowSpan, columnSpan)
        module.setVisible(isVisible)
        self.moduleWidgets[module_name] = module
        self.moduleVisible[module_name] = isVisible

        Files.AppLog.write_text(f"\nImported {module_name} successfully.")
        LoggingUtils.addToLog("Imported successfully", module=module_name)

    def placeModules(self) -> None:
        """Splits the screen into equal spots and fits every module to the ones it covers."""
        columnGap = self.width() * COLUMN_GAP
        rowGap = self.height() * ROW_GAP
        columnWidth = (self.width() - columnGap * (GRID_COLUMNS - 1)) / GRID_COLUMNS
        rowHeight = (self.height() - rowGap * (GRID_ROWS - 1)) / GRID_ROWS

        for moduleName, (row, column, rowSpan, columnSpan) in self.moduleSpots.items():
            module = self.moduleWidgets[moduleName]
            module.setMinimumSize(0, 0)  # or a module could refuse to fit its spot
            module.setGeometry(
                round(column * (columnWidth + columnGap)),
                round(row * (rowHeight + rowGap)),
                round(columnSpan * columnWidth + (columnSpan - 1) * columnGap),
                round(rowSpan * rowHeight + (rowSpan - 1) * rowGap),
            )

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
        self.placeModules()
        self.wifiSetup.setGeometry(self.rect())

    def status(self) -> dict:
        return {
            "wifiSetup": self.wifiSetup.payload,
            "hidden": self.modulesHidden,
            # What each module shows as right now (isVisible() would also depend on the window being shown)
            "modules": {name: wanted and not self.modulesHidden for name, wanted in self.moduleVisible.items()},
        }
