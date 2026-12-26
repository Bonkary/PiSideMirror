# PiSideMirror

A modular smart mirror display for the Raspberry Pi, built with PySide6. It shows
modules such as a clock, weather and calendar on a black full-screen grid. You can change
its settings from your phone, control it from other programs, and get it back on WiFi by
scanning a QR code.

This is a personal project, and a good amount of it was "vibe coded".

- [What it can do](#what-it-can-do)
- [Installation](#installation)
- [Updating](#updating)
- [Modules](#modules)
- [Configuration](#configuration)
- [Config website](#config-website)
- [Controlling the mirror from other programs](#controlling-the-mirror-from-other-programs)
- [WiFi setup screen](#wifi-setup-screen)
- [Making a module](#making-a-module)
- [Troubleshooting](#troubleshooting)
- [Known issues](#known-issues)
- [Project layout](#project-layout)

## What it can do

- **Show modules on a grid** 2 columns wide and 4 rows tall, in portrait or landscape. A module can cover several spots.
- **Fit any screen:** the grid and everything on it scale to the display's real resolution.
- **Eight built-in modules:** Clock, Weather, Calendar, News, Stocks, Compliments, Horoscope and SettingsQR.
- **Alternate versions of a module**, such as a double-width Calendar with a full month view.
- **Change settings from a browser**, including dragging modules around the grid.
- **Take commands from other programs** on the Pi, such as hiding or showing modules.
- **Get back online without a keyboard:** when the Pi is offline, the mirror shows QR codes for choosing a WiFi network from a phone.
- **Pick up new modules by itself:** add a folder, restart, and it appears.
- **Start at boot** with the included systemd services. The mouse cursor is hidden.

## Installation

### Phone App

The app is the mirror's [config website](#config-website), where you change its settings. You can add it to
your phone's home screen and open it from an icon. [Set up the Pi](#the-raspberry-pi) first, and
connect your phone to the same network as the mirror.

Open the website by the Pi's name instead of its number address, because the number can change
and the icon would stop working. Run `hostname` on the Pi to see its name. If it's `raspberrypi`, open:

```
http://raspberrypi.local:8080
```

**iPhone or iPad (Safari)**

1. Tap the **Share** button. If you don't see it, tap **⋯** first.
2. Scroll down and tap **Add to Home Screen**.
3. If there's an **Open as Web App** switch, leave it on.
4. Give it a name, such as "Mirror", and tap **Add**.

**Android (Chrome)**

1. Tap the **⋮** menu.
2. Tap **Add to Home screen**. If it asks, choose **Create shortcut**.
3. Give it a name, such as "Mirror", and tap **Add**.

With **Open as Web App** (iOS 26 or later), it opens in its own window without the browser's
address bar. On older iPhones and on Android, the icon opens the website in the browser. Android
only installs web apps from HTTPS sites, and this one uses plain HTTP.

If the `.local` address doesn't open on your phone, use the number address instead, and reserve that
address for the Pi in your router's settings so it doesn't change.

### The Raspberry Pi

You need a 64-bit Raspberry Pi OS with Python 3.12 or newer (Trixie or later), set to start
to the console instead of the desktop. The Lite version already does. Run this as your normal user, without `sudo`:

```
curl -fsSL https://raw.githubusercontent.com/Bonkary/PiSideMirror/main/install.sh | bash
```

This downloads the project to `~/PiSideMirror`, installs what it needs, and sets up the mirror,
the [config website](#config-website) and the [WiFi setup screen](#wifi-setup-screen) to start at boot.
To get new versions later, see [Updating](#updating).

If you already have the project, run `bash install.sh` in its folder instead. To leave parts out:

| Option | What it skips |
|---|---|
| `--no-website` | The config website |
| `--no-wifi` | The WiFi setup screen |

The first start creates every config file with default settings, with the screen in portrait.
For landscape, change **Orientation** under Main settings on the [config website](#config-website) and restart the mirror.
If the picture is upside down, turn on **Flip upside down** in the same place and restart the mirror.

To run the mirror by hand, stop the service with `sudo systemctl stop PiSideMirror`, then start
`~/PiSideMirror/run.sh` from the Pi's own console, not over SSH. Press `Ctrl+Q` to quit.

## Updating

```
bash ~/PiSideMirror/update.sh
```

Or press **Update Mirror** on the [config website](#config-website).

This downloads the latest version from GitHub, installs anything new it needs, and restarts the mirror.
It keeps your settings, and does nothing if you're already up to date. If an update
fails partway, run it again. To see what an update from the website did, run `journalctl -u PiSideMirror-update`.

It replaces the files in `/etc/systemd/system/`, so make changes to the services with
`sudo systemctl edit`, like [the website's password](#config-website).

## Modules

Each module's settings are in `PiSideMirror/Modules/<Name>/config.json`. Every module also
needs the [settings all modules share](#every-module).

| Module | Shows | Data from | Refreshes | Size (rows × columns) |
|---|---|---|---|---|
| Clock | Time with seconds, and the date | The Pi's clock | Constantly | 1 × 1 |
| Weather | Current conditions and a 5-day forecast | Open-Meteo | 15 minutes | 1 × 1 |
| Calendar | This week and upcoming events | iCloud or another CalDAV server | 15 minutes | 1 × 1 |
| News | Rotating headlines | RSS and Atom feeds | 10 minutes | 1 × 1 |
| Stocks | Prices, daily change and a chart of the day | Yahoo Finance | 5 minutes | 1 × 2 |
| Compliments | Rotating messages | Your own list | Every message | 1 × 2 |
| Horoscope | Today's reading for one zodiac sign | freehoroscopeapi.com | 30 minutes | 1 × 1 |
| SettingsQR | A QR code that opens the config website | The Pi's network address | 30 seconds | 1 × 1 |

Only Calendar needs an account. None of them need an API key.

News and Horoscope start hidden because the other modules fill the grid. Their default spot is the
same as SettingsQR's. To show one, open the config website, turn off **Visible** for the module it
should replace, and turn it on for the new one. To use another spot, drag it there on the Layout page.
Restart the mirror afterwards.

If you update a mirror that's already set up, a new module is added hidden when something is already in its spot.

### Clock

| Setting | Default | What it does |
|---|---|---|
| `use24Hour` | `false` | 24-hour time (13:05) instead of 12-hour (1:05 PM) |

### Weather

Shows the temperature, conditions, "feels like", humidity and wind, plus highs and lows for five days.

| Setting | Default | What it does |
|---|---|---|
| `location` | `"New York"` | City name to look up |
| `units` | `"imperial"` | `"imperial"` or `"metric"` |

### Calendar

Shows the current week, with colored dots on days that have events, and a list of what's
coming up. It handles repeating and all-day events, and uses your calendars' own colors when it can.

| Setting | Default | What it does |
|---|---|---|
| `icloud.username` | none | Your Apple Account email |
| `icloud.appPassword` | none | An app-specific password, **not** your normal one |
| `calendars` | `[]` | Names of the calendars to show. Empty shows them all |
| `daysAhead` | `14` | How many days ahead to look |
| `maxEvents` | `6` | The most events to list. Fewer show if they don't fit |
| `server` | iCloud | Address of another CalDAV server. The login still goes under `icloud` |
| `selectedAlt` | `null` | `"CalendarWide"` for the wide version |

To get an app-specific password, sign in at [account.apple.com](https://account.apple.com),
then go to **Sign-In & Security → App-Specific Passwords**.

**CalendarWide** covers a whole row (1 × 2), with the full month on the left and events on
the right. By default it looks 31 days ahead and lists up to 8 events.

### News

Takes turns between outlets so one busy feed can't fill the screen. It starts [hidden](#modules).

| Setting | Default | What it does |
|---|---|---|
| `outlets` | BBC, NPR, The Guardian | Outlets to show (see below) |
| `maxStories` | `12` | How many headlines to rotate through |
| `secondsPerPage` | `15` | How long each page stays up |

Built-in outlets: BBC, NPR, New York Times, The Guardian, Al Jazeera, Fox News, ABC News,
CBS News, NBC News, The Verge, Ars Technica, TechCrunch and Hacker News.

You can add any other RSS or Atom feed:

```json
"outlets": ["BBC", {"name": "Local Paper", "url": "https://example.com/rss"}]
```

### Stocks

| Setting | Default | What it does |
|---|---|---|
| `symbols` | AAPL, MSFT, GOOGL, AMZN, NVDA | Tickers to show |
| `rowsPerPage` | `5` | Rows shown at once. Extra rows take turns every 10 seconds |

Give a ticker a friendlier name like this:

```json
"symbols": ["AAPL", {"symbol": "^GSPC", "name": "S&P 500"}]
```

Yahoo's price feed is unofficial, so it could stop working without notice.

### Compliments

| Setting | Default | What it does |
|---|---|---|
| `compliments` | A short built-in set | A plain list, or lists by time of day |
| `secondsPerCompliment` | `30` | How long each message stays up |
| `shuffle` | `true` | Random order. Every message shows once before any repeat |

```json
"compliments": {
    "anytime": ["You look great today!"],
    "morning": ["Good morning, sunshine!"],
    "afternoon": ["Looking sharp!"],
    "evening": ["You did great today."]
}
```

Morning is 5 AM to noon, afternoon is noon to 5 PM, and evening is 5 PM to 5 AM. This is
the only module that picks up changes to its own settings without a restart.

### Horoscope

It starts [hidden](#modules).

| Setting | Default | What it does |
|---|---|---|
| `sign` | `"Aries"` | The zodiac sign to show |

The service decides when a new day starts, so the reading's date is shown with it.

### SettingsQR

Scan it with a phone on the same network to open the [config website](#config-website).

| Setting | Default | What it does |
|---|---|---|
| `port` | `8080` | The port the website uses. Only change it if you moved the website. It isn't on the website's form, so edit it in `config.json` |

Anyone who can see the code and is on your network can open the website, so consider setting a password for it.

## Configuration

The mirror reads its settings when it starts, so restart it after changing a file.

### Main settings

`PiSideMirror/config.json`:

```json
{
    "settings": {
        "screenResolution": "1920x1080",
        "portrait": true,
        "flipped": false
    },
    "modules": []
}
```

- `screenResolution` is only the window's starting size. The mirror then fills the screen, whatever its resolution. The project is designed around 1080p in portrait, and text is smaller in landscape because the rows are shorter.
- `portrait` rotates the display. It's **Orientation** on the config website.
- `flipped` turns the picture 180°, in portrait or landscape. It's **Flip upside down** on the config website.
- `modules` has to be there, but nothing uses it. The mirror loads every folder in `Modules/`.

### Every module

If a module has no `config.json`, the mirror creates one from the module's default settings
when it starts. It also adds any settings that are new in an updated module.

```json
{
    "name": "Clock",
    "position": {"row": 0, "column": 0},
    "size": {"rows": 1, "columns": 1},
    "visible": true
}
```

- `position` is the module's top-left spot. Rows go from 0 (top) to 3, and columns are 0 (left) or 1.
- `size` is how many spots it covers. Anything past the edge of the grid is trimmed.
- `visible` shows or hides it.
- `alts` and `selectedAlt` are for modules with [alternate versions](#alternate-versions).

If two visible modules cover the same spot, they overlap.

## Config website

A small website for changing settings from any device on your network. It uses only Python's
standard library.

```
python3 ~/PiSideMirror/config_site/server.py
```

Then open `http://<your-pi's-address>:8080`. Running `hostname -I` on the Pi shows its address.
You can also [add it to your phone's home screen](#the-app).

- **Layout page:** drag modules with a mouse or finger. Drop one on another of the same size to swap them, or above or below others in its column to shift them. Overlaps are outlined in red.
- **Settings pages:** a form for the main settings and each module, with switches, number boxes and lists you can reorder.
- **JSON tab:** edit the file directly, for example to add a new setting or fix a broken file.
- **Version dropdown:** switch between a module's alternate versions.
- **Reset to defaults button:** puts a module's settings back to its defaults, including erasing any login. The module keeps its spot on the mirror and stays shown or hidden.
- **Restart Mirror button:** applies your changes.
- **Update Mirror button:** installs the latest version from GitHub, like [`update.sh`](#updating).

It protects your settings in a few ways:

- Settings named like a password, secret, token or API key are never sent to the browser.
- Each save keeps the previous version as `config.json.bak`.
- Screen resolution and a module's name, size and list of versions can't be changed here.

| Option | Default | What it does |
|---|---|---|
| `--port` | `8080` | Port to use |
| `--host` | `0.0.0.0` | `127.0.0.1` allows only the Pi itself |
| `--mirror-dir` | `../PiSideMirror` | Folder with `config.json` and `Modules/` |
| `--password` | none | Require a password. Any user name works. You can also set `CONFIG_SITE_PASSWORD` |

**Without a password, anyone on your network can change the settings.** The site uses plain
HTTP, so don't open it to the internet.

The installer starts it at boot. To set a password, run `sudo systemctl edit PiSideMirror-webserver`,
add these lines, and restart it with `sudo systemctl restart PiSideMirror-webserver`:

```
[Service]
Environment=CONFIG_SITE_PASSWORD=your-password
```

There's more detail in [config_site/README.md](config_site/README.md).

## Controlling the mirror from other programs

The running mirror listens on a local socket, and `tools/mirrorctl.py` sends it commands.
Run it as the same user as the mirror:

```
python3 tools/mirrorctl.py toggleModules
python3 tools/mirrorctl.py setModuleVisible module=Clock visible=false
```

| Command | Fields | What it does |
|---|---|---|
| `status` | | Reports what's showing |
| `hideModules` | | Hides every module |
| `showModules` | | Brings back the modules that were showing |
| `toggleModules` | | Switches between the two |
| `setModuleVisible` | `module`, `visible` | Shows or hides one module |
| `showWifiSetup` | `message`, or `joinCode`, `url`, `network` and `password` | Covers the mirror with the WiFi setup screen |
| `hideWifiSetup` | | Removes that screen |

These changes are temporary. Restarting the mirror goes back to what's in the config files.

### From Python

`mirrorctl.py` uses only the standard library, so you can copy it into another project:

```python
from mirrorctl import sendMirrorCommand

sendMirrorCommand("hideModules")
sendMirrorCommand("setModuleVisible", module="Clock", visible=False)
```

It raises `OSError` if it can't reach the mirror.

### From any other language

Connect to the Unix socket at `$XDG_RUNTIME_DIR/pisidemirror.sock` (normally
`/run/user/1000/pisidemirror.sock`). Send one JSON object per line, and you get one back per line:

```
{"cmd": "setModuleVisible", "module": "Clock", "visible": false}
{"ok": true, "wifiSetup": null, "hidden": false, "modules": {"Clock": false, "Weather": true}}
```

If something goes wrong, `ok` is `false` and `error` says why. The socket can't be reached
from the network, and only the mirror's user (or root) can use it.

## WiFi setup screen

When the Pi has had no WiFi or Ethernet connection for 30 seconds, or right away if it has no saved networks, the mirror shows two QR codes:

1. The first joins your phone to the mirror's own hotspot, `PiSideMirror-Setup`.
2. The second opens a page where you pick a network and type its password. Most phones open it by themselves.

The Pi then joins that network and remembers it, and the mirror's service restarts so its modules
load right away. The Pi itself doesn't reboot. If the password is wrong, the QR codes come
back with the reason. If nobody is using the page, it checks every 5 minutes whether a saved
network is back.

It needs NetworkManager (the default since Raspberry Pi OS Bookworm) and the WiFi country set
in `raspi-config`. Networks that need a user name, such as many work and school ones, aren't supported.

The installer sets this up. To add it later, run `sudo bash login_page/install.sh` in the project folder.

Options and testing steps are in [login_page/README.md](login_page/README.md).

## Making a module

A module is a folder in `PiSideMirror/Modules/` with a class based on `QModule`, which is a
PySide6 `QWidget` with a few extras:

```
Modules
└── Hello
    ├── __init__.py
    ├── hello.py
    └── config.json      (created for you)
```

`hello.py`:

```python
from CoreWidgets import *
from QModuleCore import QModule


DEFAULT_SETTINGS = {
    "name": "Hello",
    "position": {"row": 0, "column": 0},
    "size": {"rows": 1, "columns": 1},
    "visible": True,
}


class Hello(QModule):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setBackgroundColor("black")

        label = QLabel("Hello!", self)
        label.setStyleSheet("color: white;")
        layout = CoreVBoxLayout()
        layout.addWidget(label)
        self.setLayout(layout)
```

`__init__.py`:

```python
from .hello import Hello

__all__ = ["Hello"]
```

`DEFAULT_SETTINGS` holds [the shared settings](#every-module) plus any of your own. The mirror
creates `config.json` from it, and the config website uses it for **Reset to defaults**. Your
settings show up on the website automatically.

- The folder, the class and the name in `__all__` must all match, with no underscores.
- Put `DEFAULT_SETTINGS` in the same file as the class, outside it, and use only plain values. The website reads it without running your code, so variables and function calls won't work.
- Without `DEFAULT_SETTINGS`, the module is added hidden and can't be reset from the website.
- Don't block the main thread with slow work, or the whole mirror freezes. Use `QNetworkAccessManager` like Weather, or a thread like Calendar.

### Alternate versions

A module can include other versions of itself in `Modules/<Name>/alts/<AltName>/`. Each one is
a class that inherits from the main module, with its own `DEFAULT_SETTINGS` holding only the settings that differ.

In the main module's `config.json`, list them in `alts` and choose one with `selectedAlt`
(`null` for the original):

```json
"alts": ["CalendarWide"],
"selectedAlt": "CalendarWide"
```

The mirror swaps the settings at the next start and restores the originals when you switch
back. It keeps track with `config.base.json` and `appliedAlt`, so don't edit those by hand.

There's more in [docs/ModuleCreation.md](docs/ModuleCreation.md).

## Troubleshooting

See what the mirror is printing:

```
journalctl -u PiSideMirror -f
```

| Problem | Try this |
|---|---|
| A module disappeared | The mirror skips a module if its code or `config.json` is broken. Look for "Skipped" in the output above. The config website's JSON tab can fix a typo |
| A new module doesn't show | Check that its names match (see [Making a module](#making-a-module)) and `visible` is `true` |
| Changes don't show | Restart the mirror |
| "iCloud sign-in failed" | Use an app-specific password, not your normal Apple one |
| "Weather unavailable" | Check the connection and the spelling of `location`. It retries every minute |
| `mirrorctl.py` can't reach the mirror | Run it as the same user as the mirror |
| Restart Mirror or Update Mirror button fails | Run `install.sh` again. It sets up the permission the buttons need |

## Known issues

- **Log files don't work.** `LoggingUtils.addToLog` doesn't save anything, and `Logs/mirror.log` only keeps its last message. Use `journalctl` instead.

## Project layout

| Path | What it is |
|---|---|
| `install.sh` | Installs everything |
| `update.sh` | Updates to the latest version on GitHub |
| `run.sh` | Launches the mirror on the Pi |
| `PiSideMirror/` | The mirror app, started by `main.py` |
| `PiSideMirror/Modules/` | The modules |
| `config_site/` | The config website |
| `login_page/` | The WiFi setup service and its phone page |
| `services/` | systemd services and the restart permission rule |
| `tools/mirrorctl.py` | Sends commands to the running mirror |
| `docs/` | Module development guide |

Licensed under the terms in [LICENSE](LICENSE).
