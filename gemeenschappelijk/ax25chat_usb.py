"""
ax25chat_usb.py - USB-apparaten van de Pi vinden en per set groeperen (nieuw in AX25Chat).

Een set aan de Pi bestaat bijna altijd uit een USB-geluidskaart en een of twee seriële poorten
achter één klein USB-hubje in de set of kabel:

  Icom IC-9700      hub met USB Audio CODEC + twee CP2102N (poort A en B)
  Icom IC-7300      hub met USB Audio CODEC + CP2102 (één poort)
  Yaesu SCU-17      hub met USB Audio CODEC + CP2105 (if00 = CAT, if01 = PTT)
  DigiRig Mobile    hub met C-Media CM108 (geluid) + CP2102N (alleen PTT via RTS, geen CAT)
  Icom IC-705       géén hubje: één USB-apparaat (VID 0c26) met twee seriële poorten (A = CI-V, B) en geluid

Hangen een geluidskaart en een poort aan hetzelfde USB-apparaat (IC-705), dan horen ze bij elkaar, ook als het
apparaat direct aan de PC hangt (dan is er geen hubje om op te groeperen).

Door te kijken welke geluidskaart en welke poort aan hetzelfde hubje hangen (via /sys), weet de Pi
welke geluidskaart bij welke poort hoort, en kan hij een DigiRig herkennen: een CP2102 naast een
C-Media-geluidskaart, zonder sets-naam. Die hoeft dan niet op alle CAT-modellen te worden geprobeerd.

Op Windows komen dezelfde gegevens uit PowerShell (Get-PnpDevice): de geluidskaarten (AudioEndpoint), de
COM-poorten en per apparaat het USB-pad (LocationPaths), zodat ook daar per hubje gegroepeerd wordt.
Een COM-poort krijgt een naam zoals onder /dev/serial/by-id, zodat de herkenning hetzelfde blijft.

Alleen standaard-Python. Paden zijn via omgevingsvariabelen te vervangen (voor de tests).
"""

import glob
import json
import os
import re
import subprocess
import sys
import threading
import time

import ax25chat_systeem as systeem
from ax25chat_taal import M, T

ASOUND_CARDS = os.environ.get("AX25CHAT_ASOUND_CARDS", "/proc/asound/cards")
SERIAL_BY_ID = os.environ.get("AX25CHAT_SERIAL_BY_ID", "/dev/serial/by-id")
SYS = os.environ.get("AX25CHAT_SYS", "/sys")
WIN_JSON = os.environ.get("AX25CHAT_WIN_USB_JSON", "")     # tests: nagebootste PowerShell-uitvoer
WINDOWS = sys.platform == "win32" or bool(WIN_JSON)

USB_APPARAAT = re.compile(r"^\d+-\d+(\.\d+)*$")          # 1-1.3 (een apparaat; 1-1.3:1.0 is een interface)
CMEDIA = ("c-media", "cm108", "cm119", "usb audio device", "usb pnp sound")
# USB-chips (VID) die nooit een radio zijn: microcontrollerbordjes (LoRa/Meshtastic, Arduino ...). Zoek mijn set
# probeert daar geen CAT op; elke mislukte proef kost tot 4 s en het zoeken stopt na 90 s.
GEEN_RADIO = {"303a": "Espressif (ESP32, bijv. een LoRa- of Meshtastic-bordje)", "2e8a": "Raspberry Pi Pico",
              "2341": "Arduino", "239a": "Adafruit", "1915": "Nordic nRF", "2886": "Seeed (bijv. XIAO)"}
# Hetzelfde op naam. Een Yaesu HRI-200 (WIRES-X) is geen set, maar bedient er wel een: nooit iets naartoe sturen.
GEEN_RADIO_NAAM = [(re.compile(r"\bHRI[-_ ]?200", re.I), "Yaesu HRI-200 (WIRES-X)")]
# Geluidskaarten die geen radio zijn: de microfoon van een webcam, het geluid van een dock of USB-scherm (DisplayLink)
WEBCAM = re.compile(r"webcam|camera|\bcam\b|lifecam|brio|\bc(170|270|310|505|920|922|930)\b|displaylink", re.I)
AIOC = "1209:7388"    # All-In-One-Cable voor portofoons (github.com/skuep/AIOC); dat nummer is te wijzigen, de naam niet
AIOC_NAAM = re.compile(r"all[-_ ]?in[-_ ]?one[-_ ]?cable|\baioc\b", re.I)
ICOM_VID = "0c26"     # Icom met eigen USB-chip (IC-705, IC-905, ID-52, ID-50): poorten heten 'IC-705 Serial Port A'


def geluidskaarten(vers=False):
    """[(nummer, id, beschrijving)] uit /proc/asound/cards (Windows: de USB-geluidskaarten; vers=True vraagt opnieuw
    in plaats van de uitkomst van de laatste 30 s te gebruiken)."""
    if systeem.ZOEK_NIEUW:
        import ax25chat_zoek
        return ax25chat_zoek.geluidskaarten(vers)
    if WINDOWS:
        return [(nr, kid, tekst) for nr, kid, tekst, _ in _windows(vers)[0]]
    uit = []
    try:
        with open(ASOUND_CARDS, encoding="utf-8") as f:
            regels = f.read().splitlines()
    except OSError:
        return uit
    for i, regel in enumerate(regels):
        m = re.match(r"^\s*(\d+)\s+\[(\S+)\s*\]:\s*(.*)$", regel)
        if m:
            meer = regels[i + 1].strip() if i + 1 < len(regels) else ""
            uit.append((int(m.group(1)), m.group(2), (m.group(3).strip() + " " + meer).strip()))
    return uit


def seriele_poorten(vers=False):
    """[pad] uit /dev/serial/by-id (blijft gelijk na herstart, anders dan ttyUSB0). Windows: COM-poorten via USB."""
    if systeem.ZOEK_NIEUW:
        import ax25chat_zoek
        return ax25chat_zoek.seriele_poorten(vers)
    if WINDOWS:
        return [p for p, _ in _windows(vers)[1]]
    return sorted(glob.glob(os.path.join(SERIAL_BY_ID, "*")))


def poortletter(naam):
    """'A' of 'B' voor sets/kabels met twee USB-poorten.
    Icom IC-9700: twee CP2102N-chips, naam eindigt op _A-if00 / _B-if00.
    Yaesu SCU-17: een CP2105 met if00 (A) en if01 (B)."""
    m = re.search(r"_([AB])-if0\d", naam)
    if m:
        return m.group(1)
    if "icom_inc" in naam.lower():                      # IC-705: if00 = poort A (CI-V), if02 = poort B
        m = re.search(r"-if0([02])", naam)
        return {"0": "A", "2": "B"}[m.group(1)] if m else ""
    if "-if00" in naam and "cp2105" in naam.lower():
        return "A"
    if "-if01" in naam:
        return "B"
    return ""


_NAMEN = {}          # Windows: "COM5" -> naam zoals onder /dev/serial/by-id
_WIN_LABELS = {}     # Windows: "COM5" -> naam in Apparaatbeheer
_VIDPID = {}         # Windows: "COM5" -> "10c4:ea70"


def naam(pad):
    """De herkenbare naam van een poort (Linux: de by-id-naam; Windows: een nagemaakte by-id-naam)."""
    return _NAMEN.get(pad) or os.path.basename(pad)


def korte_naam(pad):
    n = naam(pad)
    kort = re.sub(r"^usb-", "", n)
    kort = re.sub(r"_[0-9A-Fa-f]{6,}", "", kort)
    kort = re.sub(r"(-if0\d)?-port0$", "", kort)
    letter = poortletter(n)
    kort = kort + (T(" [poort {0}]", letter) if letter else "")
    return f"{pad} · {kort}" if pad in _NAMEN else kort


def _usb_apparaat(sysfs_pad):
    """Het USB-apparaat ('1-1.3') waar dit sysfs-pad onder valt, of ''."""
    try:
        echt = os.path.realpath(sysfs_pad)
    except OSError:
        return ""
    for deel in reversed(echt.split(os.sep)):
        if USB_APPARAAT.match(deel):
            return deel
    return ""


def hub_van(apparaat):
    """'1-1.3.2' -> '1-1.3' (het hubje waar het aan hangt). Een apparaat direct aan de Pi: geen hub."""
    return apparaat.rsplit(".", 1)[0] if "." in apparaat else ""


def usb_kaart(nummer):
    return _usb_apparaat(os.path.join(SYS, "class", "sound", f"card{nummer}", "device"))


def usb_poort(pad):
    try:
        tty = os.path.basename(os.path.realpath(pad))
    except OSError:
        return ""
    return _usb_apparaat(os.path.join(SYS, "class", "tty", tty, "device"))


def geen_radio(pad):
    """Beschrijving als de poort bij iets hoort dat nooit een radio is (GEEN_RADIO, GEEN_RADIO_NAAM), anders ''."""
    kenmerk = usb_kenmerk(pad)
    tekst = f"{kenmerk} {naam(pad)} {_WIN_LABELS.get(pad, '')}".replace("_", " ")
    return GEEN_RADIO.get(kenmerk[:4].lower()) or next((wat for x, wat in GEEN_RADIO_NAAM if x.search(tekst)), "")


def soort_poort(pad, kaartbeschrijving=""):
    """Wat voor poort is dit? 'icom', 'yaesu', 'ptt' (SCU-17 poort B), 'digirig', 'aioc', 'overig' (geen radio) of 'serieel'."""
    n = naam(pad).lower()
    if geen_radio(pad):
        return "overig"
    if re.search(r"ic-?\d{3,4}|id-?\d{3,4}", n) or "icom_inc" in n or usb_kenmerk(pad)[:4].lower() == ICOM_VID:
        return "icom"
    if "cp2105" in n:
        return "ptt" if "if01" in n else "yaesu"
    if ("cp2102" in n or "silicon_labs" in n) and any(c in kaartbeschrijving.lower() for c in CMEDIA):
        return "digirig"
    if usb_kenmerk(pad)[:9].lower() == AIOC or AIOC_NAAM.search(f"{naam(pad)} {kaartbeschrijving}".replace("_", " ")):
        return "aioc"
    return "serieel"


def setnaam(pad):
    """'Icom IC-9700' uit de poortnaam, of ''."""
    m = re.search(r"(I[CD])-?(\d{3,4}[A-Z]?)", naam(pad), re.I)
    return f"Icom {m.group(1).upper()}-{m.group(2).upper()}" if m else ""


# Naam van een groep als USB niet vertelt welke set het is
GROEPNAAM = {"yaesu": M("Yaesu met SCU-17 (of FT-991)"), "digirig": M("DigiRig (set zonder CAT)"), "aioc": M("AIOC (portofoon zonder CAT)"),
             "geluid": M("USB-geluidskaart (PTT via VOX)"), "icom": M("Icom"), "serieel": M("USB-serieel apparaat"),
             "overig": M("Ander USB-apparaat (geen radio)")}


def inventaris():
    """Alle USB-sets, gegroepeerd per hubje. Geeft [{hub, kaart, kaart_tekst, poorten: [(pad, soort)], soort, naam}].

    soort van de groep: 'icom', 'yaesu', 'digirig', 'aioc', 'geluid' (alleen geluidskaart: VOX) of 'serieel' (alleen poort).
    """
    if systeem.ZOEK_NIEUW:
        import ax25chat_zoek
        return ax25chat_zoek.inventaris()
    if WINDOWS:
        kaarten, poorten, hub = _windows(vers=True)
    else:
        kaarten = [(nr, kid, tekst, usb_kaart(nr)) for nr, kid, tekst in geluidskaarten()]
        kaarten = [k for k in kaarten if k[3]]                # alleen USB (niet de HDMI-/koptelefoonuitgang)
        poorten = [(p, usb_poort(p)) for p in seriele_poorten()]
        hub = hub_van
    kaarten = [k for k in kaarten if not WEBCAM.search(f"{k[1]} {k[2]}")]      # webcam-microfoon is geen set
    groepen, gebruikt = [], set()
    for nr, kid, tekst, app in kaarten:
        h = hub(app)
        eigen = [p for p, pa in poorten if app and pa == app and p not in gebruikt]
        if eigen:                                         # IC-705: geluid en poorten in één USB-apparaat
            h = app
        else:
            eigen = [p for p, pa in poorten if h and hub(pa) == h and p not in gebruikt]
        gebruikt.update(eigen)
        groepen.append({"hub": h, "kaart": kid, "kaart_tekst": tekst,
                        "poorten": [(p, soort_poort(p, tekst)) for p in eigen]})
    for p, pa in poorten:
        if p not in gebruikt:
            h = hub(pa)
            zelfde = next((g for g in groepen if (h and g["hub"] == h or pa and g.get("_app") == pa) and not g["kaart"]),
                          None)
            if zelfde:                                    # meer poorten aan één hubje zonder geluidskaart
                zelfde["poorten"].append((p, soort_poort(p)))
            else:
                groepen.append({"hub": h, "kaart": "", "kaart_tekst": "", "poorten": [(p, soort_poort(p))], "_app": pa})
    _koppel_onbekend(groepen)
    for g in groepen:
        g.pop("_app", None)
        soorten = [s for _, s in g["poorten"]]
        g["soort"] = next((s for s in ("icom", "yaesu", "digirig", "aioc") if s in soorten),
                          "geluid" if not soorten else "overig" if set(soorten) == {"overig"} else "serieel")
        g["naam"] = next((setnaam(p) for p, _ in g["poorten"] if setnaam(p)), "") or T(GROEPNAAM[g["soort"]])
    return groepen


def _koppel_onbekend(groepen):
    """Windows gaf van een USB-poort niet aan welk hubje hij hangt (zie _nagemaakt_pad). Is er dan precies één
    USB-geluidskaart zonder poorten, en precies één groep poorten zonder geluidskaart, dan horen die vrijwel zeker
    bij dezelfde set (FT-991A: CP2105 + USB Audio CODEC). Ze worden samengevoegd, met 'gegokt' erbij."""
    zonder_kaart = [g for g in groepen if not g["kaart"] and g["poorten"]]
    alleen_kaart = [g for g in groepen if g["kaart"] and not g["poorten"]]
    if len(zonder_kaart) == 1 and len(alleen_kaart) == 1 and zonder_kaart[0]["hub"].startswith(ONBEKEND + "#"):
        p, k = zonder_kaart[0], alleen_kaart[0]
        p.update(kaart=k["kaart"], kaart_tekst=k["kaart_tekst"], gegokt=True)
        p["poorten"] = [(pad, soort_poort(pad, k["kaart_tekst"])) for pad, _ in p["poorten"]]
        groepen.remove(k)


# ---------------------------------------------------------------------------
# Windows
# ---------------------------------------------------------------------------

# Per apparaat (geluidskaart-ingang/-uitgang en COM-poort): naam, InstanceId, het USB-apparaat erboven en zijn
# USB-pad, bijv. PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)#USB(2). Alles in één keer, als JSON.
# Snel: de ouders worden per niveau in één keer opgevraagd (niet per apparaat), want elke Get-PnpDeviceProperty
# kost op Windows een flinke fractie van een seconde. Met veel apparaten duurde het per apparaat soms minuten.
# Wat de bulkvraag niet beantwoordt, wordt daarna wel los gevraagd: bij een FT-991A (Windows 11) kwam er voor de
# CP210x-poorten (USB\VID_10C4&PID_EA70&MI_00) en de microfoon geen ouder terug, waardoor ze 'niet via USB' leken.
PS_SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
$usbpat = '^USB\\VID_[0-9A-F]{4}&PID_[0-9A-F]{4}\\'
$dev = @(Get-PnpDevice -PresentOnly -Class AudioEndpoint, Ports)
$ouder = @{}
$todo = @($dev | ForEach-Object { [string]$_.InstanceId } | Where-Object { $_ -notmatch $usbpat })
for ($i = 0; $i -lt 8 -and $todo.Count -gt 0; $i++) {
  $antw = @(Get-PnpDeviceProperty -InstanceId $todo -KeyName DEVPKEY_Device_Parent)
  $gehad = @{}
  foreach ($p in $antw) { $gehad[[string]$p.InstanceId] = 1 }
  foreach ($t in $todo) {      # niet beantwoord in de bulkvraag: los opnieuw (FT-991A: CP210x met MI_00/MI_01)
    if (-not $gehad.ContainsKey($t)) { $antw += @(Get-PnpDeviceProperty -InstanceId $t -KeyName DEVPKEY_Device_Parent) }
  }
  $volgende = @()
  foreach ($p in $antw) {
    $o = [string]$p.Data
    $ouder[[string]$p.InstanceId] = $o
    if ($o -and $o -notmatch $usbpat -and -not $ouder.ContainsKey($o)) { $volgende += $o }
  }
  $todo = @($volgende | Select-Object -Unique)
}
$usb = @{}
foreach ($d in $dev) {
  $id = [string]$d.InstanceId
  for ($i = 0; $i -lt 9 -and $id -and $id -notmatch $usbpat; $i++) { $id = $ouder[$id] }
  if ($id -match $usbpat) { $usb[[string]$d.InstanceId] = $id } else { $usb[[string]$d.InstanceId] = '' }
}
$pad = @{}
$ids = @($usb.Values | Where-Object { $_ } | Select-Object -Unique)
if ($ids.Count -gt 0) {
  foreach ($p in @(Get-PnpDeviceProperty -InstanceId $ids -KeyName DEVPKEY_Device_LocationPaths)) {
    $pad[[string]$p.InstanceId] = [string]($p.Data | Select-Object -First 1)
  }
  foreach ($i in $ids) {
    if (-not $pad.ContainsKey($i)) {
      foreach ($p in @(Get-PnpDeviceProperty -InstanceId $i -KeyName DEVPKEY_Device_LocationPaths)) {
        $pad[[string]$p.InstanceId] = [string]($p.Data | Select-Object -First 1)
      }
    }
  }
}
$uit = @()
foreach ($d in $dev) {
  $u = $usb[[string]$d.InstanceId]
  $uit += [pscustomobject]@{ klasse = [string]$d.Class; naam = [string]$d.FriendlyName; id = [string]$d.InstanceId;
                             usb = [string]$u; pad = $(if ($u) { [string]$pad[$u] } else { '' }) }
}
ConvertTo-Json -InputObject @($uit) -Compress
"""

_WIN_BEWAAR = 30        # seconden dat de uitkomst geldig blijft (een pagina vraagt hem meerdere keren op)
_WIN_LAATST = [0.0, None]
_WIN_SLOT = threading.Lock()
_WIN_KAARTEN = {}     # geluidskaart (tekst tussen haakjes) -> {"in": volledige naam, "uit": volledige naam}


def _windows_ruw(vers=False):
    """De apparaten volgens PowerShell. Bewaard voor _WIN_BEWAAR seconden; vers=True vraagt opnieuw (Zoek mijn set).
    Vragen er twee tegelijk, dan wacht de tweede op de eerste in plaats van zelf PowerShell te starten."""
    if systeem.ZOEK_NIEUW:
        import ax25chat_zoek
        return ax25chat_zoek.windows_ruw(vers)
    with _WIN_SLOT:
        if not vers and _WIN_LAATST[1] is not None and time.time() - _WIN_LAATST[0] < _WIN_BEWAAR:
            return _WIN_LAATST[1]
        data = _windows_ps()
        if data is None:
            return _WIN_LAATST[1] or []                     # mislukt: de vorige uitkomst, en niets bewaren
        _WIN_LAATST[:] = [time.time(), data]
        return data


def win_vooraf():
    """Bij het starten op de achtergrond alvast opvragen, zodat de eerste keer Radio openen niet hoeft te wachten."""
    if WINDOWS:
        threading.Thread(target=_windows_ruw, daemon=True).start()


def _windows_ps():
    if WIN_JSON:
        with open(WIN_JSON, encoding="utf-8") as f:
            return json.load(f)
    """None als PowerShell faalde (dan wordt er niets bewaard en vraagt de volgende keer opnieuw)."""
    begin = time.time()
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", PS_SCRIPT],
                           capture_output=True, text=True, timeout=90,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        data = json.loads(r.stdout or "[]")
    except (OSError, subprocess.SubprocessError, ValueError) as fout:
        print(f"USB-apparaten opvragen lukte niet ({time.time() - begin:.0f} s): {fout}", flush=True)
        return None
    data = data if isinstance(data, list) else [data]
    print(f"USB-apparaten opgevraagd: {len(data)} in {time.time() - begin:.1f} s", flush=True)
    return data


ONBEKEND = "onbekend"     # begin van een nagemaakt pad als Windows het echte niet gaf (zie _windows)


def win_hub(pad):
    """Het hubje boven een USB-pad, of '' als het apparaat direct aan de PC hangt (net als hub_van op Linux)."""
    if "#" not in (pad or ""):
        return ""
    if pad.startswith(ONBEKEND + "#"):
        return pad.rsplit("#", 1)[0]
    ouder = pad.rsplit("#", 1)[0]
    return ouder if ouder.rsplit("#", 1)[-1].startswith("USB(") else ""


def _tussen_haakjes(naam_):
    m = re.search(r"\((.+)\)\s*$", naam_ or "")
    return m.group(1).strip() if m else (naam_ or "").strip()


def _byid_naam(x, usb_id):
    """Een naam zoals onder /dev/serial/by-id, zodat soort_poort, poortletter en setnaam hetzelfde werken.
    USB\\VID_10C4&PID_EA60\\IC-9700 12345678 A  ->  usb-Silicon_Labs_CP2102_IC-9700_12345678_A-if00-port0"""
    eigen = x.get("id", "")
    m = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", eigen + usb_id, re.I)
    vidpid = (m.group(1) + ":" + m.group(2)).upper() if m else ""
    chip = {"10C4:EA60": "Silicon_Labs_CP2102", "10C4:EA70": "Silicon_Labs_CP2105", "10C4:EA71": "Silicon_Labs_CP2108",
            "0403:6001": "FTDI_FT232R", "0403:6015": "FTDI_FT231X", "067B:2303": "Prolific_PL2303"}.get(vidpid)
    model = re.search(r"\b(I[CDR]-?\d{2,4}[A-Z]*)\b", x.get("naam", ""), re.I)
    if vidpid[:4] == ICOM_VID.upper() and model:
        # IC-705: 'IC-705 Serial Port A (CI-V) (COM5)', USB\VID_0C26&PID_0036&MI_00 -> zoals op Linux:
        # usb-Icom_Inc._IC-705_12008004-if00 (poort A), -if02 (poort B)
        chip = "Icom_Inc._" + model.group(1).upper()
        if not re.search(r"&MI_\d\d", eigen, re.I) and re.search(r"port\s*b\b", x.get("naam", ""), re.I):
            eigen += "&MI_02"
    if not chip:
        chip = re.sub(r"\W+", "_", re.sub(r"\s*\(COM\d+\)\s*$", "", x.get("naam", ""))).strip("_") or "Serieel"
    serie = (usb_id or eigen).split("\\")[-1]
    serie = "" if "&" in serie else re.sub(r"\s+", "_", serie.strip())   # met & = door Windows verzonnen
    mi = re.search(r"&MI_(\d\d)", eigen, re.I)
    return f"usb-{chip}{'_' + serie if serie else ''}-if{mi.group(1) if mi else '00'}-port0"


def _windows(vers=False):
    """(kaarten [(nr, id, tekst, usb-pad)], poorten [(COMx, usb-pad)], hub-functie) voor inventaris()."""
    kaarten, poorten = {}, []
    ruw = _windows_ruw(vers)
    _NAMEN.clear()
    _VIDPID.clear()
    _WIN_LABELS.clear()
    _WIN_KAARTEN.clear()
    los = []                                                # geluid zonder bekende USB-ouder
    for x in ruw:
        if x.get("klasse") == "Ports":
            m = re.search(r"\((COM\d+)\)", x.get("naam", ""))
            usb_id, pad = x.get("usb", ""), x.get("pad", "")
            if not usb_id and _win_usb_id(x.get("id", "")):
                # Windows gaf de USB-ouder niet, maar de poort is wél USB (FT-991A: USB\VID_10C4&PID_EA70&MI_00\8&..&0000).
                # Niet overslaan: CAT erop proberen. De twee poorten van één chip horen bij elkaar (zelfde voorvoegsel).
                usb_id, pad = x["id"], _nagemaakt_pad(x["id"])
            if m and usb_id:
                _NAMEN[m.group(1)] = _byid_naam(x, usb_id)
                _WIN_LABELS[m.group(1)] = x.get("naam", "")
                vp = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", x.get("id", "") + usb_id, re.I)
                if vp:
                    _VIDPID[m.group(1)] = f"{vp.group(1)}:{vp.group(2)}".lower()
                poorten.append((m.group(1), pad))
        elif x.get("klasse") == "AudioEndpoint":
            if not x.get("usb"):
                los.append(x)
                continue                                    # niet via USB (ingebouwde geluidskaart)
            kid = _tussen_haakjes(x.get("naam"))
            kaarten.setdefault(x["usb"], {"id": kid, "pad": x.get("pad", "")})
            _WIN_KAARTEN.setdefault(kid, {})[_richting(x)] = x.get("naam", "")
    for x in los:                                           # bijv. de microfoon van een USB-kaart waarvan alleen
        kid = _tussen_haakjes(x.get("naam"))                # de luidspreker een ouder kreeg: zelfde naam = zelfde kaart
        if kid in _WIN_KAARTEN:
            _WIN_KAARTEN[kid].setdefault(_richting(x), x.get("naam", ""))
    lijst = [(i, k["id"], k["id"], k["pad"]) for i, k in enumerate(kaarten.values())]
    return lijst, sorted(poorten, key=lambda p: int(p[0][3:])), win_hub


def _richting(x):
    return "in" if re.search(r"\{0\.0\.1\.", x.get("id", "")) else "uit"


def _win_usb_id(instance_id):
    """Is dit (aan de InstanceId te zien) een USB-apparaat? USB\\VID_..., FTDIBUS\\VID_... ja; ACPI\\PNP0501 (COM1) nee."""
    return bool(re.match(r"^(USB|FTDIBUS)\\.*VID_[0-9A-F]{4}", instance_id or "", re.I))


def _nagemaakt_pad(instance_id):
    """Een pad voor een USB-poort waarvan Windows het echte pad niet gaf. De interfaces van één chip delen het begin
    van hun laatste deel (8&38DE0271&0&0000 en 8&38DE0271&0&0001), zodat ze in één groep komen."""
    laatste = instance_id.split("\\")[-1]
    samen = laatste.rsplit("&", 1)[0] if re.search(r"&MI_\d\d", instance_id, re.I) and "&" in laatste else laatste
    return f"{ONBEKEND}#USB({samen})#USB({laatste})"


def win_adevice(kaart):
    """ADEVICE-regel voor Direwolf op Windows. Direwolf zoekt een stukje tekst in de naam van het geluidsapparaat
    (max. 31 tekens), apart voor ingang en uitgang. Zonder gegevens: de tekst tussen haakjes."""
    if not _WIN_KAARTEN and kaart:
        try:
            geluidskaarten()
        except Exception:
            pass
    k = _WIN_KAARTEN.get(kaart, {})
    ingang = (k.get("in") or kaart or "0")[:31].rstrip()
    uitgang = (k.get("uit") or kaart or "0")[:31].rstrip()
    return f'ADEVICE "{ingang}" "{uitgang}"'


# ---------------------------------------------------------------------------
# Zoeklog: wat er via USB te zien is, zo letterlijk mogelijk (om te mailen als een set niet gevonden wordt)
# ---------------------------------------------------------------------------

def _sys_lees(map_, bestand):
    try:
        with open(os.path.join(map_, bestand), encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def usb_gegevens(apparaat):
    """'1-1.3' -> '10c4:ea70 Silicon Labs CP2105 Dual USB to UART Bridge Controller' (uit /sys), of ''."""
    if not apparaat:
        return ""
    d = os.path.join(SYS, "bus", "usb", "devices", apparaat)
    vid, pid = _sys_lees(d, "idVendor"), _sys_lees(d, "idProduct")
    tekst = " ".join(x for x in (_sys_lees(d, "manufacturer"), _sys_lees(d, "product")) if x)
    return " ".join(x for x in ((f"{vid}:{pid}" if vid else ""), tekst) if x)


def zoeklog_regels():
    """Regels voor het zoeklog: alle USB-geluidskaarten en seriële poorten met VID:PID, namen en USB-plek."""
    uit = []
    if WINDOWS:
        ruw = _windows_ruw()
        uit.append(f"Apparaten volgens Windows (Get-PnpDevice, klasse AudioEndpoint en Ports): {len(ruw)}")
        for x in ruw:
            uit.append(f"  {x.get('klasse', '?'):13} {x.get('naam', '')}")
            uit.append(f"                id:  {x.get('id', '')}")
            uit.append(f"                usb: {x.get('usb', '') or '- (niet via USB)'}  pad: {x.get('pad', '') or '-'}")
        for com, n in sorted(_NAMEN.items()):
            uit.append(f"  {com} herkend als {n} ({soort_poort(com)})")
        return uit
    kaarten = geluidskaarten()
    uit.append(f"Geluidskaarten ({ASOUND_CARDS}): {len(kaarten)}")
    for nr, kid, tekst in kaarten:
        app = usb_kaart(nr)
        uit.append(f"  {nr} [{kid}] {tekst}")
        uit.append(f"      USB: {app or '- (niet via USB)'} {usb_gegevens(app)}".rstrip())
    poorten = seriele_poorten()
    uit.append(f"Seriële poorten ({SERIAL_BY_ID}): {len(poorten)}")
    for p in poorten:
        app = usb_poort(p)
        try:
            echt = os.path.realpath(p)
        except OSError:
            echt = "?"
        uit.append(f"  {naam(p)} -> {echt} ({soort_poort(p)})")
        uit.append(f"      USB: {app or '-'} {usb_gegevens(app)}".rstrip())
    losse = sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*")) if not os.environ.get("AX25CHAT_SERIAL_BY_ID") else []
    bekend = {os.path.realpath(p) for p in poorten}
    for t in losse:
        if t not in bekend:
            uit.append(f"  {t} (staat niet onder {SERIAL_BY_ID})")
    return uit


def usb_kenmerk(pad):
    """'10c4:ea70 Silicon Labs CP2105 ... usb-Silicon_Labs_CP2105_..._00A1B2C3-if00-port0' voor de setprofielen:
    VID:PID, de USB-gegevens en de naam van de poort (bij een Icom staat daar het model in). '' als onbekend."""
    try:
        if WINDOWS:
            vp = _VIDPID.get(pad, "")
            return f"{vp} {naam(pad)}" if vp else ""
        app = usb_poort(pad)
        gegevens = usb_gegevens(app)
        if gegevens:
            return f"{gegevens} {naam(pad)}"
        m = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", pad, re.I)
        if m:
            return f"{m.group(1)}:{m.group(2)} {naam(pad)}".lower()
        # /sys gaf niets: VID:PID afleiden uit de chipnaam in de by-id-naam
        n = naam(pad).lower()
        for chip, vp in (("cp2105", "10c4:ea70"), ("cp2108", "10c4:ea71"), ("cp210", "10c4:ea60"),
                         ("ft232r", "0403:6001"), ("ft231x", "0403:6015"), ("pl2303", "067b:2303")):
            if chip in n:
                return f"{vp} {naam(pad)}"
        return ""
    except Exception:
        return ""


def ptt_poort(groep):
    """De poort voor PTT via RTS: DigiRig = zijn CP2102; SCU-17 = poort B; Icom = poort A (USB SEND)."""
    poorten = groep["poorten"]
    for soort in ("digirig", "aioc", "ptt"):
        for p, s in poorten:
            if s == soort:
                return p
    for p, s in poorten:
        if s == "icom" and poortletter(naam(p)) in ("A", ""):
            return p
    return poorten[0][0] if poorten else ""


def cat_poorten(groep):
    """Poorten om CAT op te proberen (nooit de DigiRig, de AIOC of de PTT-poort van een SCU-17)."""
    return [(p, s) for p, s in groep["poorten"] if s not in ("digirig", "aioc", "ptt", "overig")]


if __name__ == "__main__":
    for g in inventaris():
        print(f"{g['naam']}: geluidskaart {g['kaart'] or '-'} ({g['kaart_tekst']}), hub {g['hub'] or '-'}")
        for p, s in g["poorten"]:
            print(f"   {s:8} {p}")
