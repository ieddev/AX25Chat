"""
rig_usb.py - find the USB devices of transceivers and group them per transceiver.

A transceiver on USB nearly always is a USB sound card plus one or two serial ports behind one small USB hub inside
the transceiver or cable:

  Icom IC-9700      hub with USB Audio CODEC + two CP2102N (port A and B)
  Icom IC-7300      hub with USB Audio CODEC + CP2102 (one port)
  Yaesu FT-991A     hub with USB Audio CODEC + CP2105 (if00 = Enhanced = CAT, if01 = Standard = PTT); SCU-17 the same
  DigiRig Mobile    hub with C-Media CM108 (sound) + CP2102N (PTT via RTS only, no CAT)
  AIOC              no hub: one USB device with sound and one serial port (PTT via DTR on with RTS off, no CAT)
  Icom IC-705       no hub: one USB device (VID 0c26) with two serial ports (A = CI-V, B) and sound

By looking at which sound card and which port hang on the same hub (Linux: /sys, Windows: LocationPaths from
Get-PnpDevice) we know which sound card belongs to which port, and a DigiRig can be recognised: a CP2102 next to a
C-Media sound card. On Windows a COM port gets a made-up name like the ones in /dev/serial/by-id, so that the
recognition works the same on both systems.

Standard Python only; no texts for the user. Paths can be replaced with environment variables (for the tests).
"""

import glob
import json
import os
import re
import subprocess
import sys
import threading
import time

import rig_system as system

ASOUND_CARDS = os.environ.get("RIGREADY_ASOUND_CARDS", "/proc/asound/cards")
SERIAL_BY_ID = os.environ.get("RIGREADY_SERIAL_BY_ID", "/dev/serial/by-id")
SYS = os.environ.get("RIGREADY_SYS", "/sys")
WIN_JSON = os.environ.get("RIGREADY_WIN_USB_JSON", "")     # tests: recorded PowerShell output
WINDOWS = sys.platform == "win32" or bool(WIN_JSON)

USB_DEVICE = re.compile(r"^\d+-\d+(\.\d+)*$")            # 1-1.3 (a device; 1-1.3:1.0 is an interface)
CMEDIA = ("c-media", "cm108", "cm119", "usb audio device", "usb pnp sound")
# USB chips (VID) that are never a transceiver: microcontroller boards. No CAT attempts there; every failed attempt
# takes up to 4 s and the search stops after 90 s.
NOT_A_RADIO = {"303a": "Espressif ESP32", "2e8a": "Raspberry Pi Pico", "2341": "Arduino", "239a": "Adafruit",
               "1915": "Nordic nRF", "2886": "Seeed"}
# The same by name. A Yaesu HRI-200 (WIRES-X) is no transceiver, but does control one: never send it anything.
NOT_A_RADIO_NAME = [(re.compile(r"\bHRI[-_ ]?200", re.I), "Yaesu HRI-200 (WIRES-X)")]
# Sound cards that are not a transceiver: webcam microphones, docks and USB screens (DisplayLink)
WEBCAM = re.compile(r"webcam|camera|\bcam\b|lifecam|brio|\bc(170|270|310|505|920|922|930)\b|displaylink", re.I)
AIOC = "1209:7388"    # All-In-One-Cable for handhelds (github.com/skuep/AIOC). Its owner can change these numbers, but not the name
AIOC_NAME = re.compile(r"all[-_ ]?in[-_ ]?one[-_ ]?cable|\baioc\b", re.I)
ICOM_VID = "0c26"     # Icom with its own USB chip (IC-705, IC-905, ID-52, ID-50): ports are called 'IC-705 Serial Port A'

_NAMES = {}           # Windows: "COM5" -> name like the ones in /dev/serial/by-id
_VIDPID = {}          # Windows: "COM5" -> "10c4:ea70"
_WIN_LABELS = {}      # Windows: "COM5" -> name in the Device Manager
_CARD_LABELS = {}     # Linux: sound card id -> readable name
_WIN_CARDS = {}       # Windows: sound card (text between brackets) -> {"in": full name, "out": full name}


def name(port):
    """Recognisable name of a port (Linux: the by-id name; Windows: a made-up by-id name)."""
    return _NAMES.get(port) or os.path.basename(port)


def short_port(port):
    """How the user knows the port: 'COM5', or on Linux 'ttyUSB0' instead of the long by-id name."""
    return os.path.basename(os.path.realpath(port)) if port.startswith("/") else port


def card_label(card):
    """Readable name of a sound card. On Linux the id can be as vague as 'Device'."""
    return _CARD_LABELS.get(card) or card


def port_letter(n):
    """'A' or 'B' for transceivers/cables with two USB ports.
    Icom IC-9700: two CP2102N chips, name ends with _A-if00 / _B-if00. CP2105: if00 (A) and if01 (B)."""
    m = re.search(r"_([AB])-if0\d", n)
    if m:
        return m.group(1)
    if "icom_inc" in n.lower():                         # IC-705: if00 = port A (CI-V), if02 = port B
        m = re.search(r"-if0([02])", n)
        return {"0": "A", "2": "B"}[m.group(1)] if m else ""
    if "-if00" in n and "cp2105" in n.lower():
        return "A"
    return "B" if "-if01" in n else ""


# ---------------------------------------------------------------------------
# Linux: /proc/asound, /dev/serial/by-id and /sys
# ---------------------------------------------------------------------------

def _linux_all_cards():
    """[(number, id, description, usb device)] of all sound cards from /proc/asound/cards; usb device '' = not on USB."""
    out = []
    try:
        with open(ASOUND_CARDS, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return out
    for i, line in enumerate(lines):
        m = re.match(r"^\s*(\d+)\s+\[(\S+)\s*\]:\s*(.*)$", line)
        if m:
            more = lines[i + 1].strip() if i + 1 < len(lines) else ""
            dev = _usb_device(os.path.join(SYS, "class", "sound", f"card{m.group(1)}", "device"))
            out.append((int(m.group(1)), m.group(2), (m.group(3).strip() + " " + more).strip(), dev))
            if dev:
                _CARD_LABELS[m.group(2)] = m.group(3).split(" - ", 1)[-1].strip()
    return out


def _linux_cards():
    """[(id, description, usb device)] of the USB sound cards (not the built-in one)."""
    return [(cid, text, dev) for _, cid, text, dev in _linux_all_cards() if dev]


def _linux_ports():
    return sorted(glob.glob(os.path.join(SERIAL_BY_ID, "*")))


def builtin_groups():
    """Linux: the sound cards inside the computer that can record and play, as groups like those of inventory(). A transceiver
    with a separate cable for control may hang on the jacks of the computer. An HDMI output cannot record."""
    groups, folder = [], os.path.dirname(ASOUND_CARDS)
    for m in re.finditer(r"^\s*(\d+)\s+\[(\S+)\s*\]:\s*(.*)$", "" if WINDOWS else _read(*os.path.split(ASOUND_CARDS)), re.M):
        number, cid, text = m.groups()
        if (_usb_device(os.path.join(SYS, "class", "sound", f"card{number}", "device")) or cid in ("Loopback", "Dummy")
                or not all(glob.glob(os.path.join(folder, f"card{number}", f"pcm*{way}")) for way in "cp")):
            continue
        _CARD_LABELS[cid] = text.split(" - ", 1)[-1].strip()
        groups.append({"hub": "", "card": cid, "card_text": text, "guessed": False, "ports": [], "kind": "builtin", "name": ""})
    return groups


def _usb_device(sysfs_path):
    """The USB device ('1-1.3') this sysfs path belongs to, or ''."""
    for part in reversed(os.path.realpath(sysfs_path).split(os.sep)):
        if USB_DEVICE.match(part):
            return part
    return ""


def _linux_hub(device):
    """'1-1.3.2' -> '1-1.3' (the hub it hangs on). A device directly on the computer: no hub."""
    return device.rsplit(".", 1)[0] if "." in device else ""


def _usb_port(port):
    return _usb_device(os.path.join(SYS, "class", "tty", os.path.basename(os.path.realpath(port)), "device"))


def _read(folder, file):
    try:
        with open(os.path.join(folder, file), encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def usb_details(device):
    """'1-1.3' -> '10c4:ea70 Silicon Labs CP2105 Dual USB to UART Bridge Controller' (from /sys), or ''."""
    if not device:
        return ""
    d = os.path.join(SYS, "bus", "usb", "devices", device)
    vid, pid = _read(d, "idVendor"), _read(d, "idProduct")
    return " ".join(x for x in (f"{vid}:{pid}" if vid else "", _read(d, "manufacturer"), _read(d, "product")) if x)


def usb_id(port):
    """'10c4:ea70 Silicon Labs CP2105 ... usb-Silicon_Labs_CP2105_..._00A1B2C3-if00-port0': VID:PID, the USB details
    and the name of the port (with an Icom the model is in there). '' if unknown."""
    if WINDOWS:
        vp = _VIDPID.get(port, "")
        return f"{vp} {name(port)}" if vp else ""
    details = usb_details(_usb_port(port))
    if details:
        return f"{details} {name(port)}"
    n = name(port).lower()                               # /sys gave nothing: derive VID:PID from the chip name
    for chip, vp in (("cp2105", "10c4:ea70"), ("cp2108", "10c4:ea71"), ("cp210", "10c4:ea60"),
                     ("ft232r", "0403:6001"), ("ft231x", "0403:6015"), ("pl2303", "067b:2303")):
        if chip in n:
            return f"{vp} {name(port)}"
    return ""


# ---------------------------------------------------------------------------
# What is it, and what belongs together
# ---------------------------------------------------------------------------

def chip(port):
    """'10c4:ea70 Silicon Labs CP2105 Dual USB to UART Bridge Controller': usb_id() for sharing, so without the serial number.
    Only words that say what it is may stay: ordinary words and the names of chips and transceivers."""
    vid_pid, _, text = usb_id(port).partition(" ")
    words = re.split(r"[\s_#&\\]+", re.sub(r"-if\d\d.*$|-port\d+$|\busb-", " ", text))
    fine = r"[A-Za-z]{1,6}|[A-Z][a-z./-]+|(CP|CH|FT|PL|IC-?|ID-?)\d{2,4}[A-Z]{0,2}|Inc\."
    return " ".join([vid_pid, *dict.fromkeys(x for x in words if re.fullmatch(fine, x))])[:180].strip()


def not_a_radio(port):
    """Description if the port belongs to something that is never a transceiver, otherwise ''."""
    text = re.sub("_", " ", f"{usb_id(port)} {name(port)} {_WIN_LABELS.get(port, '')}")
    return NOT_A_RADIO.get(usb_id(port)[:4].lower()) or next((what for x, what in NOT_A_RADIO_NAME if x.search(text)), "")


def port_kind(port, card_text=""):
    """'icom', 'yaesu', 'ptt' (CP2105 port B), 'digirig', 'aioc', 'other' (not a transceiver) or 'serial'."""
    n = name(port).lower()
    if not_a_radio(port):
        return "other"
    if re.search(r"ic-?\d{3,4}|id-?\d{3,4}", n) or "icom_inc" in n or usb_id(port)[:4].lower() == ICOM_VID:
        return "icom"
    if "cp2105" in n:
        return "ptt" if "if01" in n else "yaesu"
    if ("cp2102" in n or "silicon_labs" in n) and any(c in card_text.lower() for c in CMEDIA):
        return "digirig"
    if usb_id(port)[:9].lower() == AIOC or AIOC_NAME.search(f"{name(port)} {card_text}".replace("_", " ")):
        return "aioc"
    return "serial"


def rig_name(port):
    """'Icom IC-9700' from the port name, or ''."""
    m = re.search(r"(I[CD])-?(\d{3,4}[A-Z]?)", name(port), re.I)
    return f"Icom {m.group(1).upper()}-{m.group(2).upper()}" if m else ""


def inventory():
    """All USB transceivers, grouped per hub: [{hub, card, card_text, ports: [(port, kind)], kind, name, guessed}].

    kind of the group: 'icom', 'yaesu', 'digirig', 'aioc', 'sound' (only a sound card), 'serial' (only a port) or 'other'
    (not a transceiver). name: the transceiver if USB tells it, otherwise ''. guessed: the sound card was chosen
    because it is the only one; Windows did not tell what hangs on the same hub."""
    if WINDOWS:
        cards, ports = _windows()
        hub = _win_hub
    else:
        cards = _linux_cards()
        ports = [(p, _usb_port(p)) for p in _linux_ports()]
        hub = _linux_hub
    groups, used = [], set()
    for cid, text, dev in cards:
        if WEBCAM.search(f"{cid} {text}"):
            continue
        h = hub(dev)
        own = [p for p, pd in ports if dev and pd == dev and p not in used]
        if own:                                           # IC-705: sound and ports in one USB device
            h = dev
        else:
            own = [p for p, pd in ports if h and hub(pd) == h and p not in used]
        used.update(own)
        groups.append({"hub": h, "card": cid, "card_text": text, "guessed": False,
                       "ports": [(p, port_kind(p, text)) for p in own]})
    for p, pd in ports:
        if p in used:
            continue
        h = hub(pd)
        same = next((g for g in groups if (h and g["hub"] == h or pd and g.get("_dev") == pd) and not g["card"]), None)
        if same:                                          # more ports on one hub without a sound card
            same["ports"].append((p, port_kind(p)))
        else:
            groups.append({"hub": h, "card": "", "card_text": "", "guessed": False, "ports": [(p, port_kind(p))],
                           "_dev": pd})
    _match_unknown(groups)
    for g in groups:
        g.pop("_dev", None)
        kinds = [k for _, k in g["ports"]]
        g["kind"] = next((k for k in ("icom", "yaesu", "digirig", "aioc") if k in kinds),
                         "sound" if not kinds else "other" if set(kinds) == {"other"} else "serial")
        g["name"] = next((rig_name(p) for p, _ in g["ports"] if rig_name(p)), "")
        if g["kind"] == "other":
            g["name"] = not_a_radio(g["ports"][0][0])
    return groups


# For a program where the user can also choose by hand, and for its log. inventory() always asks Windows again; these use its last
# answer for a while, because PowerShell takes seconds and one page asks several times.

def all_ports(fresh=False):
    """Every serial port on USB, also those that cannot be a transceiver: COM names, or the paths in /dev/serial/by-id."""
    return [p for p, _ in _windows(fresh)[1]] if WINDOWS else _linux_ports()


def all_cards(fresh=False):
    """[(number, id, description)] of the sound cards. Linux: also those inside the computer. Windows: only those on USB, and the
    number is only the place in this list."""
    if WINDOWS:
        return [(i, cid, text) for i, (cid, text, _) in enumerate(_windows(fresh)[0])]
    return [(number, cid, text) for number, cid, text, _ in _linux_all_cards()]


def raw():
    """What the computer itself tells about sound cards and ports, as literally as possible, for the log of a program: that is what
    helps if a transceiver is not found. With names and serial numbers of all devices, so only send it if the user agrees.
    {devices: [{class, name, id, usb, path}]} on Windows; on Linux {cards: [{number, id, text, usb, details}],
    ports: [{port, target, usb, details}], other_ports: [ports that are missing in /dev/serial/by-id]}."""
    if WINDOWS:
        return {"devices": _win_devices(False)}
    ports = _linux_ports()
    known = {os.path.realpath(p) for p in ports}
    return {"cards": [{"number": number, "id": cid, "text": text, "usb": dev, "details": usb_details(dev)}
                      for number, cid, text, dev in _linux_all_cards()],
            "ports": [{"port": p, "target": os.path.realpath(p), "usb": _usb_port(p), "details": usb_details(_usb_port(p))} for p in ports],
            "other_ports": [p for p in sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*")) if p not in known]}


def _match_unknown(groups):
    """Windows did not tell on which hub a USB port hangs (see _made_up_path). If there is exactly one USB sound card
    without ports and exactly one group of ports without a sound card, they almost certainly are the same
    transceiver (FT-991A: CP2105 + USB Audio CODEC). They are joined, marked as 'guessed'."""
    no_card = [g for g in groups if not g["card"] and g["ports"]]
    only_card = [g for g in groups if g["card"] and not g["ports"]]
    if len(no_card) == 1 and len(only_card) == 1 and no_card[0]["hub"].startswith(UNKNOWN + "#"):
        p, c = no_card[0], only_card[0]
        p.update(card=c["card"], card_text=c["card_text"], guessed=True)
        p["ports"] = [(port, port_kind(port, c["card_text"])) for port, _ in p["ports"]]
        groups.remove(c)


def cat_ports(group):
    """Ports to try CAT on (never the DigiRig, the AIOC or the PTT port of a CP2105)."""
    return [(p, k) for p, k in group["ports"] if k not in ("digirig", "aioc", "ptt", "other")]


def sound_names(card):
    """{'in': name, 'out': name} of the sound card as Windows (and WSJT-X) shows it, e.g. 'Microphone (USB Audio
    CODEC)'. On Linux the names differ per program; there both are the ALSA card id."""
    if not card:
        return {"in": "", "out": ""}
    c = _WIN_CARDS.get(card, {})
    return {"in": c.get("in") or card, "out": c.get("out") or card}


def _card_number(card):
    """Linux: 'CODEC' -> '2', its number in /proc/asound/cards, or ''."""
    m = re.search(rf"^\s*(\d+)\s+\[{re.escape(card)}\s*\]:", _read(*os.path.split(ASOUND_CARDS)), re.M) if card else None
    return m.group(1) if m else ""


def _pactl(card, kind):
    """Linux: what PulseAudio or PipeWire tells about this card, [text per card, source or sink]. None = impossible to tell."""
    number = _card_number(card)
    try:
        r = system.run(["pactl", "list", kind], timeout=3, env=dict(os.environ, LC_ALL="C"))
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode or not number:
        return None
    return [block for block in re.split(r"^(?=(?:Card|Source|Sink) #)", r.stdout, flags=re.M)
            if re.search(rf'^\s*(?:api\.)?alsa\.(?:pcm\.)?card = "{number}"', block, re.M)]


def desktop_card(card):
    """Linux: (name, off) of this card in the sound settings: its name there, and whether its profile is off."""
    for block in _pactl(card, "cards") or []:
        name = re.search(r'^\s*device\.description = "(.+)"', block, re.M)
        return name.group(1) if name else card_label(card), bool(re.search(r"^\s*Active Profile: off\s*$", block, re.M))
    return card_label(card), False


def desktop_sound(card):
    """Linux: {'in': name, 'out': name} of this card in PulseAudio or PipeWire. Wine shows exactly these names. '' = the desktop
    does not offer it now: another program holds it, or its profile is off. None = impossible to tell."""
    names = {}
    for direction, kind in (("in", "sources"), ("out", "sinks")):
        blocks = _pactl(card, kind)
        if blocks is None:
            return None
        names[direction] = ""
        for block in blocks:
            name = re.search(r"^\s*Description: (.+)$", block, re.M)
            monitor = re.search(r"^\s*Monitor of Sink: (?!n/a)", block, re.M)      # what the computer itself plays
            if name and not monitor:
                names[direction] = names[direction] or name.group(1).strip()
    return names


def sound_users(card):
    """Linux: names of the programs that hold this sound card themselves, so that PulseAudio or PipeWire cannot offer it."""
    number = _card_number(card)
    names = [name for path in sorted(glob.glob(f"/dev/snd/pcmC{number}D*")) for name in system.port_busy(path) or []] if number else []
    return [name for name in dict.fromkeys(names) if name not in ("pipewire", "pulseaudio", "wireplumber")]


# ---------------------------------------------------------------------------
# Windows
# ---------------------------------------------------------------------------

# Per device (sound card input/output and COM port): name, InstanceId, the USB device above it and its USB path, for
# example PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)#USB(2). All at once, as JSON.
# Fast: the parents are asked per level in one call (not per device), because every Get-PnpDeviceProperty takes a
# good part of a second on Windows. What the bulk call does not answer is asked again one by one: with an FT-991A
# (Windows 11) no parent came back for the CP210x ports and the microphone, so they seemed 'not USB'.
PS_SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$usbpat = '^USB\\VID_[0-9A-F]{4}&PID_[0-9A-F]{4}\\'
$dev = @(Get-PnpDevice -PresentOnly -Class AudioEndpoint, Ports)
$parent = @{}
$todo = @($dev | ForEach-Object { [string]$_.InstanceId } | Where-Object { $_ -notmatch $usbpat })
for ($i = 0; $i -lt 8 -and $todo.Count -gt 0; $i++) {
  $ans = @(Get-PnpDeviceProperty -InstanceId $todo -KeyName DEVPKEY_Device_Parent)
  $got = @{}
  foreach ($p in $ans) { $got[[string]$p.InstanceId] = 1 }
  foreach ($t in $todo) {      # not answered in the bulk call: ask again one by one
    if (-not $got.ContainsKey($t)) { $ans += @(Get-PnpDeviceProperty -InstanceId $t -KeyName DEVPKEY_Device_Parent) }
  }
  $next = @()
  foreach ($p in $ans) {
    $o = [string]$p.Data
    $parent[[string]$p.InstanceId] = $o
    if ($o -and $o -notmatch $usbpat -and -not $parent.ContainsKey($o)) { $next += $o }
  }
  $todo = @($next | Select-Object -Unique)
}
$usb = @{}
foreach ($d in $dev) {
  $id = [string]$d.InstanceId
  for ($i = 0; $i -lt 9 -and $id -and $id -notmatch $usbpat; $i++) { $id = $parent[$id] }
  if ($id -match $usbpat) { $usb[[string]$d.InstanceId] = $id } else { $usb[[string]$d.InstanceId] = '' }
}
$path = @{}
$ids = @($usb.Values | Where-Object { $_ } | Select-Object -Unique)
if ($ids.Count -gt 0) {
  foreach ($p in @(Get-PnpDeviceProperty -InstanceId $ids -KeyName DEVPKEY_Device_LocationPaths)) {
    $path[[string]$p.InstanceId] = [string]($p.Data | Select-Object -First 1)
  }
  foreach ($i in $ids) {
    if (-not $path.ContainsKey($i)) {
      foreach ($p in @(Get-PnpDeviceProperty -InstanceId $i -KeyName DEVPKEY_Device_LocationPaths)) {
        $path[[string]$p.InstanceId] = [string]($p.Data | Select-Object -First 1)
      }
    }
  }
}
$out = @()
foreach ($d in $dev) {
  $u = $usb[[string]$d.InstanceId]
  $out += [pscustomobject]@{ class = [string]$d.Class; name = [string]$d.FriendlyName; id = [string]$d.InstanceId;
                             usb = [string]$u; path = $(if ($u) { [string]$path[$u] } else { '' }) }
}
ConvertTo-Json -InputObject @($out) -Compress
"""


UNKNOWN = "unknown"    # start of a made-up path when Windows did not give the real one (see _windows)
_WIN_LOCK = threading.Lock()
WIN_KEEP = 30          # seconds that all_ports(), all_cards() and raw() use the last answer of PowerShell
_WIN_LAST = {}


def _win_devices(fresh=True):
    """The devices according to PowerShell. If that failed: its last answer, or []."""
    if not fresh and _WIN_LAST and time.monotonic() - _WIN_LAST["time"] < WIN_KEEP:
        return _WIN_LAST["devices"]
    devices = _ask_windows()
    if devices is None:
        return _WIN_LAST.get("devices", [])
    _WIN_LAST.update(time=time.monotonic(), devices=devices)
    return devices


def _ask_windows():
    """The answer of PowerShell, or None if that failed."""
    if WIN_JSON:
        with open(WIN_JSON, encoding="utf-8") as f:
            return json.load(f)
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", PS_SCRIPT],
                           capture_output=True, timeout=90, creationflags=system.NO_WINDOW)
        data = json.loads(r.stdout.decode("utf-8-sig", errors="replace") or "[]")
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        print(f"USB devices: PowerShell failed: {error}", flush=True)
        return None
    return data if isinstance(data, list) else [data]


def _win_hub(path):
    """The hub above a USB path, or '' if the device is directly on the computer (like _linux_hub)."""
    if "#" not in (path or ""):
        return ""
    parent = path.rsplit("#", 1)[0]
    if path.startswith(UNKNOWN + "#"):
        return parent
    return parent if parent.rsplit("#", 1)[-1].startswith("USB(") else ""


def _between_brackets(text):
    m = re.search(r"\((.+)\)\s*$", text or "")
    return m.group(1).strip() if m else (text or "").strip()


def _by_id_name(x, usb):
    """A name like the ones in /dev/serial/by-id, so that port_kind, port_letter and rig_name work the same.
    USB\\VID_10C4&PID_EA60\\IC-9700 12345678 A  ->  usb-Silicon_Labs_CP2102_IC-9700_12345678_A-if00-port0"""
    own = x.get("id", "")
    m = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", own + usb, re.I)
    vidpid = (m.group(1) + ":" + m.group(2)).upper() if m else ""
    chip = {"10C4:EA60": "Silicon_Labs_CP2102", "10C4:EA70": "Silicon_Labs_CP2105", "10C4:EA71": "Silicon_Labs_CP2108",
            "0403:6001": "FTDI_FT232R", "0403:6015": "FTDI_FT231X", "067B:2303": "Prolific_PL2303"}.get(vidpid)
    model = re.search(r"\b(I[CDR]-?\d{2,4}[A-Z]*)\b", x.get("name", ""), re.I)
    if vidpid[:4] == ICOM_VID.upper() and model:
        # IC-705: 'IC-705 Serial Port A (CI-V) (COM5)' -> like on Linux: usb-Icom_Inc._IC-705_12008004-if00 / -if02
        chip = "Icom_Inc._" + model.group(1).upper()
        if not re.search(r"&MI_\d\d", own, re.I) and re.search(r"port\s*b\b", x.get("name", ""), re.I):
            own += "&MI_02"
    if not chip:
        chip = re.sub(r"\W+", "_", re.sub(r"\s*\(COM\d+\)\s*$", "", x.get("name", ""))).strip("_") or "Serial"
    serial = (usb or own).split("\\")[-1]
    serial = "" if "&" in serial else re.sub(r"\s+", "_", serial.strip())      # with & = made up by Windows
    mi = re.search(r"&MI_(\d\d)", own, re.I)
    return f"usb-{chip}{'_' + serial if serial else ''}-if{mi.group(1) if mi else '00'}-port0"


def _windows(fresh=True):
    """(cards [(id, text, usb path)], ports [(COMx, usb path)]) for inventory()."""
    with _WIN_LOCK:
        cards, ports = {}, []
        devices = _win_devices(fresh)
        _NAMES.clear()
        _VIDPID.clear()
        _WIN_LABELS.clear()
        _WIN_CARDS.clear()
        loose = []                                          # sound without a known USB parent
        for x in devices:
            if x.get("class") == "Ports":
                m = re.search(r"\((COM\d+)\)", x.get("name", ""))
                usb, path = x.get("usb", ""), x.get("path", "")
                if not usb and re.match(r"^(USB|FTDIBUS)\\.*VID_[0-9A-F]{4}", x.get("id", ""), re.I):
                    # Windows did not give the USB parent, but the port is USB. Do not skip it: try CAT on it.
                    usb, path = x["id"], _made_up_path(x["id"])
                if m and usb:
                    _NAMES[m.group(1)] = _by_id_name(x, usb)
                    _WIN_LABELS[m.group(1)] = x.get("name", "")
                    vp = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", x.get("id", "") + usb, re.I)
                    if vp:
                        _VIDPID[m.group(1)] = f"{vp.group(1)}:{vp.group(2)}".lower()
                    ports.append((m.group(1), path))
            elif x.get("class") == "AudioEndpoint":
                if not x.get("usb"):
                    loose.append(x)
                    continue                                # not USB (built-in sound card)
                cid = _between_brackets(x.get("name"))
                cards.setdefault(x["usb"], (cid, cid, x.get("path", "")))
                _WIN_CARDS.setdefault(cid, {})[_direction(x)] = x.get("name", "")
        for x in loose:                                     # e.g. the microphone of a USB card of which only the
            cid = _between_brackets(x.get("name"))          # speaker got a parent: same name = same card
            if cid in _WIN_CARDS:
                _WIN_CARDS[cid].setdefault(_direction(x), x.get("name", ""))
        return list(cards.values()), sorted(ports, key=lambda p: int(p[0][3:]))


def _direction(x):
    return "in" if "{0.0.1." in x.get("id", "") else "out"


def _made_up_path(instance_id):
    """A path for a USB port of which Windows did not give the real one. The interfaces of one chip share the start
    of their last part (8&38DE0271&0&0000 and 8&38DE0271&0&0001), so they end up in one group."""
    last = instance_id.split("\\")[-1]
    shared = last.rsplit("&", 1)[0] if re.search(r"&MI_\d\d", instance_id, re.I) and "&" in last else last
    return f"{UNKNOWN}#USB({shared})#USB({last})"
