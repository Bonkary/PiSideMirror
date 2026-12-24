"""Thin wrappers around nmcli (NetworkManager's command-line tool).

Everything here runs nmcli as a subprocess with an argument list (never a
shell), so network names and passwords typed on the setup page can't run
commands.
"""

import subprocess
import time

wifiTypes = ("wifi", "802-11-wireless")


class NetworkError(Exception):
    pass


def runNmcli(args: list[str], timeout_seconds: float = 60) -> str:
    """Run nmcli and return its output. Raises NetworkError with nmcli's message if it fails."""
    try:
        result = subprocess.run(["nmcli", *args], capture_output=True, text=True, timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        raise NetworkError("nmcli took too long")
    except FileNotFoundError:
        raise NetworkError("nmcli isn't installed (is NetworkManager running this Pi's network?)")
    if result.returncode != 0:
        raise NetworkError((result.stderr or result.stdout).strip() or "nmcli exited with code {}".format(result.returncode))
    return result.stdout


def splitTerse(line: str) -> list[str]:
    """Split one line of `nmcli -t` output. Colons inside values come escaped as \\: and backslashes as \\\\."""
    fields = [""]
    isEscaped = False
    for character in line:
        if isEscaped:
            fields[-1] += character
            isEscaped = False
        elif character == "\\":
            isEscaped = True
        elif character == ":":
            fields.append("")
        else:
            fields[-1] += character
    return fields


def terseRows(args: list[str], timeout_seconds: float = 60) -> list[list[str]]:
    return [splitTerse(line) for line in runNmcli(["-t", *args], timeout_seconds).splitlines() if line]


def wifiInterface() -> str | None:
    """Name of the first WiFi device (usually wlan0), or None if there isn't one."""
    for device, deviceType in terseRows(["-f", "DEVICE,TYPE", "device"]):
        if deviceType == "wifi":
            return device
    return None


def isOnline(hotspot_name: str) -> bool:
    """True if a WiFi or Ethernet device is connected to a network (the setup hotspot doesn't count)."""
    for deviceType, state, connection in terseRows(["-f", "TYPE,STATE,CONNECTION", "device"]):
        if deviceType in ("wifi", "ethernet") and state.startswith("connected") and connection != hotspot_name:
            return True
    return False


def scanNetworks(interface: str) -> list[dict]:
    """Nearby networks, strongest first: [{"ssid": "Home", "signal": 72, "security": "WPA2"}, ...]."""
    fields = ["-f", "SSID,SIGNAL,SECURITY", "device", "wifi", "list", "ifname", interface]
    try:
        rows = terseRows([*fields, "--rescan", "yes"])
    except NetworkError as error:
        # e.g. "Scanning not allowed immediately following previous scan": use the last results
        print("Rescan failed ({}); using the last scan".format(error), flush=True)
        rows = terseRows([*fields, "--rescan", "no"])

    strongest = {}
    for ssid, signal, security in rows:
        if not ssid:
            continue  # hidden networks don't broadcast a name
        signalPercent = int(signal) if signal.isdigit() else 0
        if ssid not in strongest or signalPercent > strongest[ssid]["signal"]:
            strongest[ssid] = {"ssid": ssid, "signal": signalPercent, "security": "" if security == "--" else security}
    return sorted(strongest.values(), key=lambda found: found["signal"], reverse=True)


def connectionUuids() -> set[str]:
    return {uuid for uuid, in terseRows(["-f", "UUID", "connection", "show"])}


def savedWifiNetworks(hotspot_name: str) -> list[str]:
    """Names of the WiFi profiles NetworkManager remembers, apart from the setup hotspot."""
    return [name for name, connectionType in terseRows(["-f", "NAME,TYPE", "connection", "show"])
            if connectionType in wifiTypes and name != hotspot_name]


def stopHotspot(hotspot_name: str) -> None:
    """Take the hotspot down and delete its profile, so it never starts by itself. Does nothing if it isn't there."""
    try:
        runNmcli(["connection", "delete", hotspot_name])
    except NetworkError:
        pass


def startHotspot(interface: str, hotspot_name: str, password: str) -> str:
    """Start a WPA2 hotspot named hotspot_name and return the Pi's address on it (normally 10.42.0.1)."""
    stopHotspot(hotspot_name)
    runNmcli([
        "connection", "add", "type", "wifi", "ifname", interface,
        "con-name", hotspot_name, "autoconnect", "no", "ssid", hotspot_name,
        "802-11-wireless.mode", "ap", "802-11-wireless.band", "bg",
        # "shared" gives phones an address (DHCP) and answers their DNS through dnsmasq
        "ipv4.method", "shared", "ipv6.method", "disabled",
        "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password,
        # Plain WPA2-CCMP without PMF: the Pi's WiFi chip has trouble with some phones otherwise
        "wifi-sec.proto", "rsn", "wifi-sec.pairwise", "ccmp", "wifi-sec.group", "ccmp",
        "wifi-sec.pmf", "disable",
    ])
    runNmcli(["--wait", "30", "connection", "up", hotspot_name], timeout_seconds=45)

    for _ in range(10):
        address = runNmcli(["-g", "IP4.ADDRESS", "device", "show", interface]).strip().split("|")[0]
        if address:
            return address.split("/")[0].strip()
        time.sleep(0.5)
    raise NetworkError("the hotspot started but got no IP address")


def friendlyError(nmcli_message: str) -> str:
    lowered = nmcli_message.lower()
    if "secrets were required" in lowered or "802-11-wireless-security.psk" in lowered:
        return "the password looks wrong"
    if "no network with ssid" in lowered:
        return "the network couldn't be found. Is it in range?"
    if "timeout" in lowered or "took too long" in lowered:
        return "the network didn't answer in time"
    return nmcli_message.removeprefix("Error: ")


def connectWifi(interface: str, ssid: str, password: str, is_hidden: bool) -> str | None:
    """Join a WiFi network and save it so the Pi rejoins it after reboots. Returns None, or what went wrong."""
    uuidsBefore = connectionUuids()
    try:
        # The hotspot was just taken down, so look for networks again before joining one
        runNmcli(["device", "wifi", "list", "ifname", interface, "--rescan", "yes"])
    except NetworkError:
        pass
    args = ["--wait", "45", "device", "wifi", "connect", ssid, "ifname", interface]
    if password:
        args += ["password", password]
    if is_hidden:
        args += ["hidden", "yes"]
    try:
        runNmcli(args, timeout_seconds=60)
        return None
    except NetworkError as error:
        # Don't leave a profile with the wrong password behind: NetworkManager would keep retrying it
        for uuid in connectionUuids() - uuidsBefore:
            try:
                runNmcli(["connection", "delete", uuid])
            except NetworkError:
                pass
        return friendlyError(str(error))


def tryAutoconnect(interface: str, wait_seconds: int = 30) -> bool:
    """Ask NetworkManager to join any saved network in range. True if it did."""
    try:
        runNmcli(["--wait", str(wait_seconds), "device", "connect", interface], timeout_seconds=wait_seconds + 15)
        return True
    except NetworkError as error:
        print("No saved network joined: {}".format(error), flush=True)
        return False
