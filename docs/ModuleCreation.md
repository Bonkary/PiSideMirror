# Creating a module

A module is a PySide6 widget in its own folder under `PiSideMirror/Modules/`. The mirror
finds it by itself at startup, so there's nothing to register.

## What you need

```
Modules
└── Countdown
    ├── __init__.py
    └── countdown.py
```

- [ ] A folder named exactly like your class, using only letters and numbers (**no underscores**)
- [ ] An `__init__.py` that imports the class and lists it in `__all__`
- [ ] A class that inherits from `QModule` and can be created with no arguments
- [ ] A `DEFAULT_SETTINGS` dict in the same file as the class, outside of it

Don't write a `config.json`. The mirror creates it from `DEFAULT_SETTINGS`.

## Example

`__init__.py`

```python
from .countdown import Countdown

__all__ = ["Countdown"]
```

`countdown.py`

```python
import json
from datetime import date
from pathlib import Path

from CoreWidgets import *
from QModuleCore import QModule
from PySide6.QtCore import QTimer

CONFIG_PATH = Path(__file__).parent / "config.json"
DEFAULT_SETTINGS = {
    # Required
    "name": "Countdown",
    "position": {"row": 0, "column": 0},
    "size": {"rows": 1, "columns": 1},
    "visible": True,
    # Your own
    "event": "New Year",
    "date": "2030-01-01",
}


class Countdown(QModule):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setBackgroundColor("black")
        self.settings = {**DEFAULT_SETTINGS, **json.loads(CONFIG_PATH.read_text())}

        self.label = QLabel(self)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout = CoreVBoxLayout()
        layout.addWidget(self.label)
        self.setLayout(layout)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(60 * 1000)
        self.refresh()

    def refresh(self):
        try:
            daysLeft = (date.fromisoformat(self.settings["date"]) - date.today()).days
            self.label.setText(f"{daysLeft} days until {self.settings['event']}")
        except ValueError:
            self.label.setText("Set the date as YYYY-MM-DD")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.label.setStyleSheet(f"color: white; font-size: {max(1, min(self.width() // 16, self.height() // 6))}px;")
```

Restart the mirror and it appears.

## Settings

| Key | Meaning |
|---|---|
| `name` | Same as the class |
| `position` | Top-left spot: `row` 0-3, `column` 0-1 |
| `size` | Spots covered: `rows` and `columns` |
| `visible` | Whether it's shown |

- **Use only plain values** in `DEFAULT_SETTINGS`. The config website reads it without running your code, so variables and function calls won't work.
- **Your own settings get inputs on the config website automatically**, based on their type.
- **Name secrets so they stay hidden.** The website never shows text settings with `password`, `secret`, `token` or `apiKey` in the name. Leave them as `""` in the defaults.
- **The built-in modules fill the whole grid**, so a new one will overlap another until you move or hide something on the website's Layout page.

## Good to know

- **Don't block.** Everything shares one thread, so slow work freezes the whole mirror. Use `QTimer` for repeating work and `QNetworkAccessManager` for requests (see Weather), or a thread that reports back with a signal (see Calendar).
- **Catch your errors.** If your module fails to import or crashes in `__init__`, the mirror skips it and prints the error (see below for where).
- **Scale with your size.** Set sizes in `resizeEvent` from both `self.width()` and `self.height()`. A 1 × 1 spot is about 490 × 405 pixels on a 1080p screen in portrait, but 871 × 228 in landscape. Your module is always made to fit its spot, so anything too big is cut off.
- **Settings are read at startup** unless you re-read the file yourself, like Compliments does.
- **Extra packages** go in the mirror's environment: `/venv/mirror/bin/pip install <package>`. Add them to `requirements.txt` too.
- **To debug, use `print(..., flush=True)`** and run `journalctl -u PiSideMirror -f`. `LoggingUtils` doesn't write log files at the moment.

## Alternate versions (optional)

A module can offer other versions of itself, which users pick on the config website.
`Calendar` and `CalendarWide` are a working example.

1. Create `Modules/Countdown/alts/CountdownWide/`, set up like a normal module.
2. Inherit from your main class: `from ...countdown import Countdown`.
3. Give it a `DEFAULT_SETTINGS` with **only what differs**, such as `size`.
4. Add these to the main module's `DEFAULT_SETTINGS`:

   ```python
   "alts": ["CountdownWide"],
   "selectedAlt": None,
   ```

An alt uses the main module's spot and reads its settings from the main module's `config.json`.
