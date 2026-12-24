## Building a Module for PySideMirror
If you know PySide6, then it should be pretty easy. All you need to do is create a QModule (basically just a QWidget with some extra functions).

If you don't know PySide6, get to learnin'.

When developing, you should do it from inside the Modules folder. This way you can take advantage of some of the tools that I have provided. Plus it keeps everything simple for the user if you let me handle certain things lol

--------------------

### How it works
It just imports every Class inside the `Modules` folder, and recursively adds them based on their `ModuleName.json` file positioning. There can be overlap between the widgets, but thats just based on how you configure it. Maybe you want that. Who knows.

You can look further into it inside the `PySideMirror` class.

--------------------

### Adding a Module
Make a directory in `Modules` with the name of your Module and move the files in there.  
**YOU MUST USE THE TEMPLATE**: You can get a template `config.json` in the /docs folder. .
```
PySideMirror
└── Modules
    └── ModuleName
        ├── __init__.py         # This is the most important bit.
        ├── module.py           # You can name this whatever, really.
        └── config.json         # Your module's settings. Created from DEFAULT_SETTINGS if it's missing.
```
----------------------
### Log Files
If a Module isn't working correctly, you can look inside the `~/.MirrorLogs` directory to
see what went wrong with them. Each Module will have its own seperate log file.

To use Logging for your module, use the `LoggingUtils` inside the `ModUtils.py` file.  
It will create a seperate log for just your Module without you needing to specify the file yourself. Your log will be in `~/.MirrorLogs/ModuleName/ModuleName.log`

-----------------------

### Creating a Module
##### module.py
```
from QModuleCore import QModule
from ModUtils import LoggingUtils

DEFAULT_SETTINGS = {
    "name": "Calendar",
    "position": {"row": 0, "column": 0},
    "size": {"rows": 1, "columns": 2},
    "visible": True,
    "daysAhead": 14,            # Your own settings go here too
}

class Calendar(QModule):
    def __init__(self, parent=None):
        super().__init__(parent)

        # The size to use when config.json has no "size" (rows, columns).
        # Optional; defaults to (1, 1).
        self.gridSize = (1, 2)  # Uses 1 Row and 2 Columns

        # Other module code below
    
    def addEvent(eventName: str, date: tuple[int,int,int]) -> bool:
        # addEvent Logic Here
        LoggingUtils.addToLog("Added event {eventName} to Calendar!")
```

##### DEFAULT_SETTINGS
Put this in the same file as your class, but outside of it. PiSideMirror uses it to:
- create `config.json` if your module doesn't have one
- add settings that a newer version of your module has but the user's `config.json` doesn't
- reset your module from the config site

Only use plain values (text, numbers, `True`/`False`/`None`, lists and dicts). The config site reads it without running your code, so variables and function calls won't work. Never put real logins in it.

Without it, your module gets a basic `config.json`, starts hidden, and can't be reset.

##### __init\__.py
```
from module import ModuleName      # Only import your Module!

__all__ = ["ModuleName"]           # Only allow "ModuleName" to be imported by the Mirror.
```

##### config.json
You can add what you need for your module in here. It is also used by PiSideMirror's, so you need to keep:
```
{
    "name": "ModuleName",
    "position": {
        "row": 0,
        "column": 0
    },
    "size": {
        "rows": 1,
        "columns": 1
    },
    "visible": true,
    "alts": [],
    "selectedAlt": null
}
```

- `name` is your module's name. **Only you, the developer, set it**; users can't change it
  from the config site.
- `position` is the top-left grid spot the module starts in (row 0 is the top, column 0 is the left).
- `size` is how many grid spots it covers: `rows` tall and `columns` wide. The grid is
  2 columns wide and 4 rows tall, and a size that runs past the edge is trimmed to fit.
  If `size` is missing, the module's `gridSize` is used.
  **Size is for you, the module's developer, to set.** Pick the size your module is
  designed for; users can't change it from the config site.

Other than that, you can add whatever other configuration options you'd like.

-----------------------
### Creating Alt Modules
You can create Alt Modules as well. An `Alt Module` is just a different form of your module. You can see the modules `Calendar` and `CalendarWide` as an example. 

All you need to do is have your `Alt Module` inherit your main `Module`. This way you keep all the same functionality, just use overrides or something for the differences. 

Give your `Alt Module` its own `DEFAULT_SETTINGS` with only the differences. The config file must also only have the differences. You can see `CalendarWide` and how it only has a few variables compared to the main `Module`. The App will replace the matching contents of the main `Modules` json file with the contents of the chosen `Alt Module` json file. The App handles a backup of the original file so the user can switch back. Maybe this doesn't make sense, but it is what it is.
```
Modules
└── Calendar
    ├── calendar.py
    ├── config.json             # lists the alts and which one is picked
    └── alts
        └── CalendarWide
            ├── __init__.py     # __all__ = ["CalendarWide"], same as a normal module
            ├── calendar_wide.py
            └── config.json     # only the settings that differ, e.g. "size"
```

In the main module's `config.json`:
- `"alts": ["CalendarWide"]` lists the alt folders. Users can't edit this from the config site.
- `"selectedAlt": null` is the one to show (`null` for the main module). The config site shows this as a "Version" dropdown.

The app keeps `position` and `visible` from the main module, so an alt fills the same spot on the grid. While an alt is in use, the module's own settings are kept in `config.base.json` and `appliedAlt` records which alt is applied; don't edit either by hand. The code for all of this is in `ModuleAlts.py`.
