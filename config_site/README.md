# PiSideMirror Config Site

A small website for changing the mirror's settings from your phone or computer.
It edits `PiSideMirror/config.json` and every module's `config.json`.

It uses only the Python standard library, so there's nothing to install.

## Running it

```
python3 config_site/server.py
```

Then open `http://<your-pi's-address>:8080` on any device on the same network
(`hostname -I` on the Pi shows its address).

| Option | Default | |
|---|---|---|
| `--port` | `8080` | Port to serve on |
| `--host` | `0.0.0.0` | Use `127.0.0.1` to allow only the Pi itself |
| `--mirror-dir` | `../PiSideMirror` | Folder holding `config.json` and `Modules/` |
| `--password` / `CONFIG_SITE_PASSWORD` | none | Require a password to open the site (any user name works) |

## Start at boot

See the comments at the top of `services/pisidemirror-config.service`.

## What it does

- **Layout**: shows where each module sits and how much of the grid it covers
  (its `size`), each in its own color, and flags two shown modules covering the
  same spot. Drag modules here to move, swap or shift them; this is the only place
  modules are moved (their pages don't show `position` or `size`).
- Some settings are shown but can't be changed, even through the JSON editor:
  a module's `name`, `size` and `alts` (set by its developer), and the screen resolution
  in the main config.
- **Form editor**: every setting gets a fitting control (switches, number boxes,
  lists you can add to, reorder and remove from). New settings in a module's
  `config.json` show up automatically.
- **JSON editor**: for anything the form can't do, such as adding a new setting.
- **Reset to defaults**: puts a module back to the `DEFAULT_SETTINGS` in its code, along
  with its alternate versions. It keeps `position` and `visible`. Modules without
  `DEFAULT_SETTINGS` don't get the button.
- Each save keeps the previous file as `config.json.bak` next to it.
- Settings whose names contain `password`, `secret`, `token` or `apikey` are never
  sent to the browser. Leave them blank to keep the saved value.

Most modules read their config when the mirror starts, so restart the mirror after
saving. Compliments picks up changes on its own.

## Restart Mirror button

The button at the top runs `systemctl restart PiSideMirror` (set in `RESTART_COMMAND`
in `server.py`). The user running the site needs permission to do that; install the
polkit rule that allows it, and nothing else:

```
sudo cp services/50-pisidemirror-restart.rules /etc/polkit-1/rules.d/
sudo systemctl restart polkit
```

Without a password, anyone on your Wi-Fi can change the settings. Set
`CONFIG_SITE_PASSWORD` if that matters to you. The site uses plain HTTP, so don't
expose it to the internet.

## Code layout

`server.py` is the whole back end. The page is `static/index.html` and `static/style.css`,
with its JavaScript split by job in `static/js/` (plain ES modules, no build step). `static/icons/` has the
browser and home screen icon: `icon.svg`, and PNG copies with square corners for phones. The icons load without the password.

| File | What it's for |
|---|---|
| `main.js` | Starts the page and hooks everything up |
| `settings.js` | Which settings are locked, secret, or have fixed choices |
| `state.js` | What the page is showing right now |
| `dom.js` | Building elements and the pop-up messages |
| `utils.js` | Small text and JSON helpers |
| `api.js` | Talking to `server.py` |
| `unsaved.js` | Tracking unsaved edits |
| `navigation.js` | Moving between pages and the sidebar |
| `grid.js` | The mirror grid: spans, sizes and drawing it |
| `colors.js` | A color for each module on the Layout page |
| `layout.js` | The Layout page |
| `arrange.js` | Rules for dropping a module: move, swap, shift or overlap |
| `drag.js` | Dragging modules and saving the drop |
| `editor.js` | A config's page: loading, tabs, Save and Discard |
| `fields.js` | The Form tab's inputs |
| `lockedFields.js` | Read-only (locked) settings |
| `altPicker.js` | The Version dropdown for modules with alternate versions |
| `jsonEditor.js` | The JSON tab |
| `restart.js` | The Restart Mirror button |
| `update.js` | The Update Mirror button, and following an update until it's done |
