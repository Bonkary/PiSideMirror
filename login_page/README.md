# WiFi setup

When the mirror has no network connection, this service puts a setup screen on
the mirror so anyone standing in front of it can get it back online from a phone.

1. The mirror shows two QR codes.
2. The first joins the phone to the mirror's own WiFi hotspot, `PiSideMirror-Setup`.
   Its password is new every time and only shown on the mirror.
3. The second opens the setup page (`http://10.42.0.1/`). Most phones open it on
   their own as soon as they join, like a hotel WiFi sign-in page.
4. Pick a network and type its password. The Pi drops the hotspot and joins that
   network with `nmcli`. NetworkManager saves it, so the Pi rejoins it by itself
   after reboots.
5. Once it's online, the mirror restarts so its modules load their data right away.

If the password is wrong, the hotspot comes back and the mirror says what went
wrong. Saved networks still win: setup only starts after 30 seconds offline
(or right away if there are no saved networks),
and while nobody is using the page, the Pi checks every 5 minutes whether a saved
network is back (say, after the router restarts).

"Online" means a WiFi or Ethernet connection, so a plugged-in Ethernet cable
also ends setup.

## Install

On the Pi, from this folder:

```
sudo ./install.sh
/venv/mirror/bin/pip install segno      # the mirror draws the QR codes with it
sudo systemctl restart PiSideMirror      # so the mirror has the setup screen
```

`install.sh` installs and starts `PiSideMirror-wifi-setup.service`. It also copies
`captive-portal.conf` into NetworkManager's dnsmasq folder, which is what makes
phones open the page by themselves.

### What it needs

- **NetworkManager**: the default on Raspberry Pi OS Bookworm and later.
- **WiFi country set**: `sudo raspi-config` → Localisation Options → WLAN Country.
  Without it the WiFi radio stays off, and the hotspot can't start.
- **Python 3 only**: the service uses the standard library and runs as root.

## Try it

Pretend the Pi is offline without unplugging anything. Disconnect WiFi from the
Pi's own screen or keyboard, not over SSH through WiFi:

```
sudo nmcli device disconnect wlan0
```

After 30 seconds the QR codes appear (right away if the Pi has no saved networks). Watch what it does with:

```
journalctl -u PiSideMirror-wifi-setup -f
```

Options (add them to `ExecStart` in the service file):

| Option | Default | What it does |
| --- | --- | --- |
| `--grace` | 30 | seconds offline before setup starts, if there are saved networks |
| `--retry-saved` | 300 | seconds with nobody on the page before checking saved networks again |
| `--port` | 80 | port for the setup page |

## Files

- `wifi_setup.py`: the service. It watches the connection, runs the hotspot and
  tells the mirror what to show.
- `network.py`: the `nmcli` commands.
- `portal.py` and `templates/`: the setup page.
- The mirror side is `PiSideMirror/WifiSetupOverlay.py`, driven by the
  `showWifiSetup` and `hideWifiSetup` commands in `PiSideMirror/CommandServer.py`.

## Limits

- The Pi's WiFi chip can't scan well while it runs the hotspot, so the network list
  is from just before the hotspot started. A network that isn't listed can still be
  typed in under "Other (hidden network)".
- Enterprise (802.1X) networks, which need a username or certificates, aren't supported.
