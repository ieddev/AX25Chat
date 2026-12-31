"""
ax25chat_systeem.py - alles wat per computer anders is, op één plek.

AX25Chat draait nu op een Raspberry Pi en later ook op een gewone Linux- of Windows-PC. De rest van
de code vraagt hier hoe je een dienst (her)start, het logboek van Direwolf leest, de geluidsniveaus
zet, even opneemt of een seriële poort opent. Zo hoeft alleen dit bestand te weten op welke computer
het draait.

    SOORT = "pi"   Raspberry Pi: diensten via systemd (sudo systemctl), logboek via journalctl,
                   geluid via amixer/arecord, hotspot en Bijwerken via thuis-wifi.
    SOORT = "pc"   gewone PC: het programma start Direwolf en rigctld zelf als kindproces, houdt zelf
                   een logboek bij (map logboek/), geen hotspot en geen Pi uit/herstart.

De soort komt uit AX25CHAT_SOORT; zonder die variabele is het "pi" op Linux en "pc" op Windows.
Alleen standaard-Python.
"""

import glob
import json
import os
import re
import subprocess
import sys
import threading
import time

def _stil_op_windows():
    """Windows: geen zwart consolevenster bij elk hulpprogramma (rigctl, PowerShell, Direwolf, git). AX25Chat.exe
    heeft zelf geen console, dus anders opent Windows er voor elk programma dat AX25Chat start een."""
    if sys.platform != "win32" or getattr(subprocess.Popen, "_ax25chat_stil", False):
        return
    geen_venster = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

    class StillePopen(subprocess.Popen):
        _ax25chat_stil = True

        def __init__(self, *args, **kwargs):
            kwargs["creationflags"] = kwargs.get("creationflags", 0) | geen_venster
            super().__init__(*args, **kwargs)

    subprocess.Popen = StillePopen


_stil_op_windows()

SOORT = (os.environ.get("AX25CHAT_SOORT") or ("pc" if sys.platform == "win32" else "pi")).lower()
IS_PI = SOORT == "pi"
TOESTEL = "Pi" if IS_PI else "PC"                         # in teksten: "Zit de set aan de Pi/PC?"
CODE = os.path.dirname(os.path.abspath(__file__))        # waar de programma's staan


def _zoek_nieuw():
    """Zoekt Zoek mijn set met de code van RigReady (ax25chat_zoek.py)? Ja, tenzij AX25CHAT_ZOEKCODE=oud."""
    return (os.environ.get("AX25CHAT_ZOEKCODE") or "").strip().lower() != "oud"


ZOEK_NIEUW = _zoek_nieuw()


def zoekcode_tekst():
    """Welke zoekcode Zoek mijn set gebruikt, voor het zoeklog."""
    if not ZOEK_NIEUW:
        return "AX25Chat"
    try:
        with open(os.path.join(CODE, "rigready-kopie.json"), encoding="utf-8") as f:
            kopie = json.load(f)
        return f"RigReady {kopie['versie']} ({kopie['commit']})"
    except (OSError, ValueError, KeyError):
        return "RigReady"


def _datamap():
    """Map voor instellingen en gegevens. Pi: naast de programma's (~/ax25chat). PC: een eigen map per gebruiker."""
    if os.environ.get("AX25CHAT_MAP"):
        return os.environ["AX25CHAT_MAP"]
    if IS_PI:
        return CODE
    if sys.platform == "win32":
        return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "AX25Chat")
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "ax25chat")


MAP = _datamap()
if not IS_PI:
    os.makedirs(MAP, exist_ok=True)
LOGMAP = os.path.join(MAP, "logboek")
LOG_MAX = 2_000_000                     # bytes per logboek; daarna wordt het oude .1

SUDO = os.environ.get("AX25CHAT_SUDO", "sudo")
SYSTEMCTL = os.environ.get("AX25CHAT_SYSTEMCTL", "systemctl")
JOURNALCTL = os.environ.get("AX25CHAT_JOURNALCTL", "journalctl")
AMIXER = os.environ.get("AX25CHAT_AMIXER", "amixer")
ARECORD = os.environ.get("AX25CHAT_ARECORD", "arecord")


def programma(naam):
    """Pad naar direwolf, rigctl of rigctld. Eerst AX25CHAT_<NAAM>, dan naast AX25Chat (de Windows-installer zet ze in
    direwolf\\ en hamlib\\), anders gewoon de naam (dan moet het programma in het PATH staan, zoals na apt install)."""
    env = os.environ.get("AX25CHAT_" + naam.upper())
    if env:
        return env
    bestand = naam + (".exe" if sys.platform == "win32" else "")
    basis = [os.path.dirname(sys.executable)] if getattr(sys, "frozen", False) else []
    basis += [CODE, os.path.dirname(CODE)]
    for b in basis:
        for sub in ("", "direwolf", "hamlib", os.path.join("hamlib", "bin")):
            pad = os.path.join(b, sub, bestand)
            if os.path.isfile(pad):
                return pad
    return naam


STOP_SECONDEN = 2
_HANGEND = []             # hulpprogramma's die niet te stoppen waren


class Hangt(subprocess.TimeoutExpired):
    """Een hulpprogramma antwoordt niet en is ook niet te stoppen. proces: verdwijnt zodra de driver loslaat, meestal
    als het USB-apparaat losgetrokken wordt."""

    def __init__(self, cmd, timeout, proces):
        super().__init__(cmd, timeout)
        self.proces = proces


def draai(cmd, timeout=10, invoer=None):
    """subprocess.run met tekst, maar komt altijd terug. subprocess.run zelf wacht eindeloos op een programma dat na
    het stoppen blijft hangen, omdat de driver van een seriële poort het vasthoudt."""
    p = subprocess.Popen(cmd, stdin=None if invoer is None else subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        out, err = p.communicate(invoer, timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        try:
            p.communicate(timeout=STOP_SECONDEN)
        except subprocess.TimeoutExpired:
            _HANGEND.append(p)
            raise Hangt(cmd, timeout, p) from None
        raise
    except BaseException:
        p.kill()
        raise
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def _binnen_tijd(werk, seconden, anders):
    """De uitkomst van werk(), of anders als dat te lang duurt: een poort openen kan in de driver blijven hangen."""
    antwoord = []
    draad = threading.Thread(target=lambda: antwoord.append(werk()), daemon=True)
    draad.start()
    draad.join(seconden)
    return antwoord[0] if antwoord else anders


def uit(cmd, timeout=5):
    """Uitvoer van een opdracht als tekst, of "" als het niet lukt."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Wat kan deze computer (de webpagina laat de rest weg)
# ---------------------------------------------------------------------------

def T(tekst, *waarden):
    """Vertalen (ax25chat_taal). Pas hier laden: ax25chat_taal heeft zelf deze module nodig."""
    import ax25chat_taal
    return ax25chat_taal.T(tekst, *waarden)


def M(tekst):
    """Alleen merken voor de vertaling (zie ax25chat_taal.M)."""
    return tekst


def kan(wat):
    """'hotspot', 'bijwerken_wifi', 'uitzetten' en 'mixer' alleen op de Pi (voorlopig)."""
    if wat in ("hotspot", "bijwerken_wifi", "uitzetten"):
        return IS_PI
    if wat == "mixer":
        return sys.platform != "win32"
    return True


# ---------------------------------------------------------------------------
# Diensten: Direwolf, rigctld, webserver
# ---------------------------------------------------------------------------

def dienst(actie, naam):
    """restart/stop/start van een eigen dienst. Geeft (ok, fout)."""
    if not IS_PI:
        return _pc_dienst(actie, naam)
    try:
        r = subprocess.run([SUDO, "-n", SYSTEMCTL, actie, naam], capture_output=True, text=True, timeout=30)
        return (True, "") if r.returncode == 0 else (False, (r.stderr or r.stdout).strip()[:200])
    except Exception as fout:
        return False, str(fout)


def dienst_status(naam):
    """'active', 'inactive', 'failed' ... of 'onbekend'."""
    if not IS_PI:
        return _pc_status(naam)
    return uit([SYSTEMCTL, "is-active", naam]).strip() or "onbekend"


def dienst_leeftijd(naam):
    """Hoeveel seconden het programma van de dienst al draait, of None (draait niet of onbekend).
    Nodig omdat rigctld pas gaat luisteren als de set geantwoord heeft: vlak na een (her)start weigert hij nog."""
    if not IS_PI:
        d = _DIENSTEN.get(naam)
        p = d and d["proc"]
        return time.time() - d["start"] if p and p.poll() is None and d.get("start") else None
    try:
        us = int(uit([SYSTEMCTL, "show", "-p", "ActiveEnterTimestampMonotonic", "--value", naam]).strip() or 0)
    except ValueError:
        return None
    return time.monotonic() - us / 1e6 if us else None


def pi_uitzetten(actie):
    """actie 'uit' of 'herstart'. Alleen op de Pi."""
    if not IS_PI:
        return False
    subprocess.run([SUDO, "-n", SYSTEMCTL, "poweroff" if actie == "uit" else "reboot"],
                   capture_output=True, timeout=15)
    return True


# ---------------------------------------------------------------------------
# Logboek van een dienst
# ---------------------------------------------------------------------------

def logboek(naam, regels=None, sinds=None, uren=None, met_tijd=False, timeout=10):
    """Logregels van een dienst als tekst. regels = laatste n; sinds = 'JJJJ-MM-DD uu:mm:ss'; uren = laatste n uur.
    met_tijd: elke regel begint met de tijd (ISO), anders alleen de tekst."""
    if not IS_PI:
        return _pc_logboek(naam, regels, sinds, uren, met_tijd)
    cmd = [JOURNALCTL, "-u", naam, "--no-pager", "-o", "short-iso" if met_tijd else "cat"]
    if regels:
        cmd += ["-n", str(int(regels))]
    if sinds:
        cmd += ["--since", sinds]
    elif uren:
        cmd += ["--since", f"-{int(uren)}h"]
    return uit(cmd, timeout=timeout)


# ---------------------------------------------------------------------------
# Geluid: niveaus en even opnemen
# ---------------------------------------------------------------------------

def mixer_tekst(kaart):
    """'amixer scontents' van de geluidskaart (leeg als er geen mixer is)."""
    return uit([AMIXER, "-c", kaart, "scontents"]) if kan("mixer") else ""


def mixer_zet(kaart, regelaar, procent, extra=()):
    """Zet één regelaar op procent. Gooit een fout als het niet lukt."""
    subprocess.run([AMIXER, "-q", "-c", kaart, "sset", regelaar, f"{int(procent)}%", *extra],
                   check=True, capture_output=True, text=True, timeout=5)


def neem_op(kaart, seconden):
    """Neem seconden op (48 kHz, mono, 16 bit). Geeft (ruwe bytes, foutmelding)."""
    try:
        p = subprocess.run([ARECORD, "-q", "-D", f"plughw:CARD={kaart},DEV=0", "-f", "S16_LE", "-r", "48000",
                            "-c", "1", "-t", "raw", "-d", str(int(seconden))],
                           capture_output=True, timeout=seconden + 10)
        return p.stdout, p.stderr.decode(errors="replace").strip()
    except Exception as x:
        return b"", str(x)


# ---------------------------------------------------------------------------
# Seriële poort (GPS-muis), alleen lezen
# ---------------------------------------------------------------------------

def open_serieel(pad, baud=9600):
    """Open een seriële poort om te lezen, niet-blokkerend. Geeft een bestandsnummer (os.read/os.close)."""
    if sys.platform == "win32":
        raise OSError(T("een GPS-muis werkt op Windows nog niet; gebruik een vaste positie of de GPS van de telefoon"))
    import termios                                     # bestaat niet op Windows
    fd = os.open(pad, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
    a = termios.tcgetattr(fd)
    snelheid = getattr(termios, f"B{baud}", termios.B9600)
    a[0] = termios.IGNPAR                              # iflag
    a[1] = 0                                           # oflag
    a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
    a[3] = 0                                           # lflag: geen echo, niet regel voor regel
    a[4] = a[5] = snelheid
    termios.tcsetattr(fd, termios.TCSANOW, a)
    return fd


# ---------------------------------------------------------------------------
# PC: Direwolf en rigctld als kindproces (in plaats van systemd)
# ---------------------------------------------------------------------------
#
# Een dienst wordt aangemeld met een functie die de opdracht geeft (of None: niets te doen, bijv. rigctld
# zonder CAT) en eventueel een functie die vóór het starten draait (niveaus zetten, wachten op rigctld).
# Stopt het programma vanzelf, dan start het na 5 seconden opnieuw, net als Restart=always bij systemd.

_DIENSTEN = {}          # naam -> {"opdracht": f, "voor": f, "proc": Popen, "aan": bool, "lock": Lock}
OPNIEUW_NA = 5


def meld_dienst(naam, opdracht, voor=None):
    """Meld een dienst aan voor de PC. opdracht() -> [programma, argumenten] of None. voor() draait vlak voor het starten."""
    _DIENSTEN[naam] = {"opdracht": opdracht, "voor": voor, "proc": None, "aan": False, "nodig": True,
                       "lock": threading.Lock(), "fout": "", "gen": 0}


def start_diensten(namen=None):
    """Start de aangemelde diensten (in volgorde van aanmelden). Geeft [fouten]."""
    fouten = []
    for naam in (namen or list(_DIENSTEN)):
        ok, fout = _pc_dienst("start", naam)
        if not ok:
            fouten.append(f"{naam}: {fout}")
    return fouten


def stop_diensten():
    for naam in reversed(list(_DIENSTEN)):
        _pc_dienst("stop", naam)


def _logregel(naam, tekst):
    """Eén regel in logboek/<naam>.log, met de tijd ervoor zoals journalctl -o short-iso."""
    try:
        os.makedirs(LOGMAP, exist_ok=True)
        pad = os.path.join(LOGMAP, naam + ".log")
        if os.path.exists(pad) and os.path.getsize(pad) > LOG_MAX:
            os.replace(pad, pad + ".1")
        with open(pad, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S%z')} {naam}: {tekst.rstrip()}\n")
    except OSError:
        pass


def _lees_uitvoer(naam, proc):
    with proc.stdout:
        for regel in iter(proc.stdout.readline, b""):
            _logregel(naam, regel.decode("utf-8", errors="replace"))


def _bewaak(naam, d, gen):
    """Draait zolang de dienst aan staat: start, wacht tot het programma stopt, start opnieuw.
    gen: na een stop of herstart hoort deze draad er niet meer bij en start hij niets meer."""
    def mag():
        return d["aan"] and d["gen"] == gen
    while mag():
        try:
            if d["voor"]:
                d["voor"]()
        except Exception as fout:
            _logregel(naam, f"[AX25Chat] voorbereiden mislukt: {fout}")
        with d["lock"]:
            if not mag():
                return
            cmd = d["opdracht"]()
            if not cmd:
                d["nodig"] = False
                return
            d["nodig"] = True
            try:
                p = subprocess.Popen(cmd, cwd=MAP, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                d["proc"], d["fout"], d["start"] = p, "", time.time()
                _logregel(naam, "[AX25Chat] gestart: " + " ".join(cmd))
            except OSError as fout:
                d["fout"] = f"{cmd[0]} starten lukte niet: {fout}"
                _logregel(naam, "[AX25Chat] " + d["fout"])
                p = None
        if p:
            threading.Thread(target=_lees_uitvoer, args=(naam, p), daemon=True).start()
            code = p.wait()
            if mag():
                d["fout"] = f"gestopt met code {code}"
                _logregel(naam, f"[AX25Chat] {cmd[0]} gestopt (code {code}); opnieuw over {OPNIEUW_NA} s")
        eind = time.time() + OPNIEUW_NA
        while mag() and time.time() < eind:
            time.sleep(0.2)


def _pc_dienst(actie, naam):
    d = _DIENSTEN.get(naam)
    if not d:
        return False, "onbekende dienst"
    if actie not in ("start", "stop", "restart"):
        return False, "onbekende actie"
    with d["lock"]:
        if actie in ("stop", "restart"):
            d["aan"] = False
            d["gen"] += 1
            p, d["proc"] = d["proc"], None
        else:
            p = None
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=5)
    with d["lock"]:
        if actie in ("start", "restart") and not d["aan"]:
            d["aan"], d["fout"], d["nodig"] = True, "", True
            d["gen"] += 1
            threading.Thread(target=_bewaak, args=(naam, d, d["gen"]), daemon=True).start()
    return True, ""


def _pc_status(naam):
    d = _DIENSTEN.get(naam)
    if not d:
        return "active" if naam == "ax25chat-web" else "onbekend"
    if not d["aan"]:
        return "inactive"
    if not d["nodig"]:
        return "niet nodig"
    p = d["proc"]
    if p and p.poll() is None:
        return "active"
    return "failed" if d["fout"] else "activating"


def _pc_logboek(naam, regels=None, sinds=None, uren=None, met_tijd=False):
    pad = os.path.join(LOGMAP, naam + ".log")
    try:
        with open(pad, encoding="utf-8", errors="replace") as f:
            lijst = f.read().splitlines()
    except OSError:
        return ""
    grens = None
    if sinds:
        grens = sinds.replace(" ", "T")[:19]
    elif uren:
        grens = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - float(uren) * 3600))
    if grens:
        lijst = [x for x in lijst if x[:19] >= grens]
    if regels:
        lijst = lijst[-int(regels):]
    if not met_tijd:
        lijst = [x.split(": ", 1)[1] if ": " in x else x for x in lijst]
    return "\n".join(lijst) + ("\n" if lijst else "")


# ---------------------------------------------------------------------------
# Wie houdt een seriële poort bezet? (Ham Radio Deluxe, een andere rigctld, WSJT-X ...)
# ---------------------------------------------------------------------------
#
# Een COM-poort kan maar door één programma tegelijk geopend zijn. Staat Ham Radio Deluxe (of een ander
# CAT-programma) open, dan kan AX25Chat niet bij de set: de set lijkt dan niet te antwoorden. Daarom kijken
# we vóór het zoeken (en als rigctld niet antwoordt) of de poort bezet is, en zo ja door wie.

# Bekende programma's die een CAT- of PTT-poort openhouden: procesnaam (kleine letters, zonder .exe) -> naam.
CAT_PROGRAMMAS = {
    "hamradiodeluxe": "Ham Radio Deluxe (HRD)", "hrdrigcontrol": "Ham Radio Deluxe (HRD)",
    "rigctld": M("rigctld (Hamlib) van een ander programma"), "rigctl": "rigctl (Hamlib)",
    "flrig": "flrig", "omnirig": "OmniRig", "wsjtx": "WSJT-X", "jtdx": "JTDX", "js8call": "JS8Call",
    "fldigi": "fldigi", "n1mmlogger.net": "N1MM Logger+", "l4ong": "Log4OM", "log4omcommunicator": "Log4OM",
    "commander": "DXLab Commander", "rms express": "Winlink Express", "vara": "VARA HF", "varafm": "VARA FM",
    "mixw": "MixW", "mixw4": "MixW", "logger32": "Logger32", "swisslog": "Swisslog", "mshv": "MSHV",
    "ft8call": "FT8Call", "sdrconsole": "SDR Console", "hdsdr": "HDSDR", "direwolf": M("Direwolf van een ander programma"),
    "ucxlog": "UcxLog", "dxlog": "DXLog", "wintelex": "Wintelex", "chirp": "CHIRP", "rt systems": "RT Systems",
}


def eigen_pids():
    """De PID's van AX25Chat zelf en van zijn eigen Direwolf/rigctld (die tellen niet als 'ander programma')."""
    pids = {os.getpid()}
    for d in _DIENSTEN.values():
        p = d.get("proc")
        if p and p.poll() is None:
            pids.add(p.pid)
    return pids | {p.pid for p in _HANGEND if p.poll() is None}      # die kan de gebruiker niet sluiten


def _eigen_gebruikt(pad):
    """Heeft onze eigen rigctld (of Direwolf, voor PTT) deze poort nu open?"""
    for d in _DIENSTEN.values():
        p = d.get("proc")
        if p and p.poll() is None and any(str(a).rstrip("\\").endswith(pad) for a in (p.args or [])):
            return True
    return False


def _win_poort_open(pad):
    """Windows: 'vrij', 'bezet' (toegang geweigerd: een ander programma heeft hem open) of 'weg'."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    h = k32.CreateFileW("\\\\.\\" + pad, 0xC0000000, 0, None, 3, 0, None)    # GENERIC_READ|WRITE, OPEN_EXISTING
    if h in (None, wintypes.HANDLE(-1).value):
        fout = ctypes.get_last_error()
        return "bezet" if fout == 5 else "weg" if fout == 2 else "vrij"   # 5 = ACCESS_DENIED, 2 = niet gevonden
    k32.CloseHandle(h)
    return "vrij"


def _win_programmas():
    """Draaiende programma's: [(pid, naam zonder .exe)] via tasklist."""
    try:
        r = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=15,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return []
    uit = []
    for regel in r.stdout.splitlines():
        delen = [x.strip('"') for x in regel.split('","')]
        if len(delen) >= 2 and delen[1].isdigit():
            uit.append((int(delen[1]), re.sub(r"\.exe$", "", delen[0].strip('"'), flags=re.I)))
    return uit


def eigen_rigctld(pid):
    """Is dit de rigctld van AX25Chat zelf? Op de Pi start systemd hem (dienst ax25chat-rigctld), dus staat hij niet in eigen_pids()."""
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            cmd = f.read().split(b"\0")
    except OSError:
        return False
    return os.path.basename(cmd[0]) == b"rigctld" and b"127.0.0.1" in cmd and b"-T" in cmd


def _linux_gebruikers(pad):
    """Linux: [(pid, naam)] van processen die deze poort open hebben (via /proc/<pid>/fd)."""
    try:
        doel = os.path.realpath(pad)
    except OSError:
        return []
    uit = []
    for map_ in glob.glob("/proc/[0-9]*"):
        try:
            for fd in os.listdir(os.path.join(map_, "fd")):
                if os.path.realpath(os.path.join(map_, "fd", fd)) == doel:
                    with open(os.path.join(map_, "comm"), encoding="utf-8", errors="replace") as f:
                        naam = f.read().strip()
                    pid = int(os.path.basename(map_))
                    if not eigen_rigctld(pid):
                        uit.append((pid, naam))
                    break
        except (OSError, ValueError):
            continue                                       # proces van een ander (geen rechten) of al weg
    return uit


def cat_programmas():
    """Windows: namen van bekende CAT-programma's die nu draaien (zonder AX25Chat zelf en zijn eigen rigctld)."""
    eigen, namen = eigen_pids(), []
    for pid, naam in _win_programmas():
        n = CAT_PROGRAMMAS.get(naam.lower())
        if n and pid not in eigen and n not in namen:
            namen.append(n)
    return namen


def poort_bezet(pad):
    """Is deze seriële poort bezet door een ander programma? Geeft None (vrij of niet te zien) of een lijst met
    namen van programma's die het kunnen zijn (leeg = bezet, maar niet te zien door wie)."""
    if not pad:
        return None
    eigen = eigen_pids()
    if sys.platform == "win32":
        if not re.fullmatch(r"COM\d+", pad, re.I):
            return None
        if _eigen_gebruikt(pad):
            return None                                    # onze eigen rigctld heeft hem open: dat hoort zo
        try:
            if _binnen_tijd(lambda: _win_poort_open(pad), 5, "vrij") != "bezet":      # hangt hij, dan merkt rigctl het
                return None
        except (OSError, AttributeError, ValueError):
            return None
        return cat_programmas()                           # Windows vertelt niet wie: de bekende die nu draaien
    gebruikers = [(pid, naam) for pid, naam in _linux_gebruikers(pad) if pid not in eigen]
    if not gebruikers:
        return None
    namen = []
    for pid, naam in gebruikers:
        n = T("{0} (proces {1})", T(CAT_PROGRAMMAS.get(naam.lower(), naam)), pid)
        if n not in namen:
            namen.append(n)
    return namen


def bezet_tekst(pad, namen):
    """Uitleg voor de gebruiker als poort_bezet() een lijst gaf."""
    if namen:
        wie = namen[0] if len(namen) == 1 else ", ".join(namen[:-1]) + T(" of ") + namen[-1]
        return (T("{0} is bezet door {1}. Een COM-poort kan maar door één programma tegelijk gebruikt worden: "
                "sluit dat programma (kijk ook rechtsonder bij de klok) en probeer het opnieuw.", pad, wie))
    return (T("{0} is bezet door een ander programma (bijvoorbeeld Ham Radio Deluxe, WSJT-X, flrig of een logboek). "
            "Sluit dat programma (kijk ook rechtsonder bij de klok) en probeer het opnieuw.", pad))
