"""
ax25chat_wakker.py - de PC (laptop) wakker houden zolang AX25Chat draait (tabblad Status, blok Wakker houden).

Gaat een laptop in slaapstand, bijvoorbeeld als je de klep dichtdoet, dan stopt alles: Direwolf, de verbinding met
de set, het baken, de chat. Daarom houdt AX25Chat op een PC standaard de slaapstand tegen zolang hij draait. Het
scherm mag wel uit (dat scheelt stroom, belangrijk voor noodstroom); alleen de computer zelf blijft aan.

  Linux    systemd-inhibit (logind), zonder root: blok op 'sleep' (slaapstand en sluimerstand na een tijdje
           niets doen) en 'handle-lid-switch' (dichtklappen). Het blok hoort bij een klein kindproces (cat) dat
           vanzelf stopt als AX25Chat stopt, ook na een crash: dan is het blok meteen weg.
           Lukt 'handle-lid-switch' niet, dan probeert AX25Chat alleen 'sleep'; dichtklappen stel je dan zelf in.
  Windows  SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED) vanuit een eigen draad: geen slaapstand na
           een tijdje niets doen. Wat er bij het dichtklappen gebeurt, bepaalt Windows zelf (Energiebeheer, 'Wat
           gebeurt er als ik de klep sluit'); dat kan een programma niet tegenhouden.

Op de Pi doet dit niets (een Pi gaat niet slapen). De keuze staat in wakker.json (standaard aan).
Tests: AX25CHAT_WAKKER=0 schakelt het uit; AX25CHAT_INHIBIT wijst een ander programma aan dan systemd-inhibit.
Alleen standaard-Python.
"""

import html
import json
import os
import shutil
import subprocess
import sys
import threading
import time

import ax25chat_systeem as systeem
from ax25chat_taal import M, T

e = html.escape
BESTAND = os.path.join(systeem.MAP, "wakker.json")
WIE = "AX25Chat"
WAAROM = "AX25Chat draait (packet radio): geen slaapstand, scherm mag uit"

_lock = threading.Lock()
_stand = {"actief": False, "deklep": False, "fout": "", "proc": None}
_win = {"draad": None, "wil": threading.Event(), "wakker": threading.Event()}


def aan():
    """Staat 'Wakker houden' aan? Standaard wel (alleen op een PC)."""
    try:
        with open(BESTAND, encoding="utf-8") as f:
            return bool(json.load(f).get("aan", True))
    except (OSError, ValueError, AttributeError):
        return True


def zet(waarde):
    tmp = BESTAND + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"aan": bool(waarde)}, f)
        f.write("\n")
    os.replace(tmp, BESTAND)


def nodig():
    return not systeem.IS_PI and os.environ.get("AX25CHAT_WAKKER", "1") != "0"


def stand():
    """{'actief', 'deklep', 'fout'}: houdt AX25Chat de slaapstand nu tegen, en het dichtklappen ook?"""
    with _lock:
        p = _stand["proc"]
        if p is not None and p.poll() is not None:          # het blok is weg (bijv. logind herstart)
            _stand.update(actief=False, deklep=False, proc=None,
                          fout=_stand["fout"] or T("het blok tegen slaapstand is onverwacht gestopt"))
        return {k: _stand[k] for k in ("actief", "deklep", "fout")}


# ---------------------------------------------------------------- Linux

def _inhibit():
    return os.environ.get("AX25CHAT_INHIBIT") or shutil.which("systemd-inhibit")


def _linux_blok(wat):
    """Start systemd-inhibit met dit blok. Geeft (proces, '') of (None, foutmelding)."""
    prog = _inhibit()
    if not prog:
        return None, T("systemd-inhibit niet gevonden (geen systemd?)")
    cmd = [prog, f"--what={wat}", f"--who={WIE}", f"--why={WAAROM}", "--mode=block", "cat"]
    try:
        # cat leest van onze pijp: stopt AX25Chat (ook bij een crash), dan gaat de pijp dicht, stopt cat en is
        # het blok weg. Zo blijft er nooit een blok hangen.
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except OSError as fout:
        return None, T("systemd-inhibit starten lukte niet: {0}", fout)
    try:
        p.wait(timeout=1.5)                                 # meteen gestopt = geweigerd
    except subprocess.TimeoutExpired:
        return p, ""
    with p.stderr:
        fout = (p.stderr.read() or b"").decode("utf-8", errors="replace").strip().splitlines()
    p.stdin.close()
    return None, (fout[-1] if fout else T("systemd-inhibit stopte meteen (code {0})", p.returncode))


def _linux_start():
    p, fout = _linux_blok("sleep:handle-lid-switch")
    if p:
        return p, True, ""
    p2, fout2 = _linux_blok("sleep")
    if p2:
        return p2, False, fout
    return None, False, fout2 or fout


def _stop_proces(p):
    try:
        if p.stdin:
            p.stdin.close()                                 # cat stopt, het blok is weg
        p.wait(timeout=3)
        if p.stderr:
            p.stderr.close()
    except (OSError, subprocess.SubprocessError):
        try:
            p.kill()
        except OSError:
            pass


# ---------------------------------------------------------------- Windows

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


def _win_draad():
    """De toestand van SetThreadExecutionState hoort bij een draad; deze draad leeft zo lang als AX25Chat.
    Geen ES_DISPLAY_REQUIRED: het scherm mag gewoon uit."""
    import ctypes
    kernel = ctypes.windll.kernel32
    kernel.SetThreadExecutionState.restype = ctypes.c_uint
    nu = None
    while True:
        wil = _win["wil"].is_set()
        if wil != nu:
            vlag = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if wil else 0)
            ok = kernel.SetThreadExecutionState(ctypes.c_uint(vlag)) != 0
            with _lock:
                _stand.update(actief=wil and ok, deklep=False,
                              fout="" if ok else "SetThreadExecutionState weigerde")
            nu = wil
            _win["wakker"].set()
        _win["wil"].wait(5) if not wil else time.sleep(1)


def _win_zet(wil):
    if wil:
        _win["wil"].set()
    else:
        _win["wil"].clear()
    _win["wakker"].clear()
    if _win["draad"] is None:
        _win["draad"] = threading.Thread(target=_win_draad, name="wakker", daemon=True)
        _win["draad"].start()
    _win["wakker"].wait(3)


# ---------------------------------------------------------------- aan/uit

def start(log=None):
    """Bij het starten van AX25Chat (PC) en na 'Aanzetten': blok tegen slaapstand neerzetten als het aan staat."""
    if not nodig() or not aan():
        return stop()
    if sys.platform == "win32":
        _win_zet(True)
    else:
        with _lock:
            p = _stand["proc"]
            if p is not None and p.poll() is None:
                return stand()
        p, deklep, fout = _linux_start()
        with _lock:
            _stand.update(proc=p, actief=bool(p), deklep=deklep, fout=fout)
    s = stand()
    if log:
        if s["actief"]:
            log("Wakker houden: geen slaapstand" + (" en dichtklappen tegengehouden" if s["deklep"] else "") +
                " zolang AX25Chat draait (scherm mag uit)" + (f"; dichtklappen niet: {s['fout']}" if s["fout"] else ""))
        else:
            log(f"Wakker houden lukte niet: {s['fout']}")
    return s


def stop():
    """Blok weghalen (Uitzetten, of AX25Chat stopt)."""
    if sys.platform == "win32":
        if _win["draad"] is not None:
            _win_zet(False)
    else:
        with _lock:
            p, _stand["proc"] = _stand["proc"], None
        if p is not None:
            _stop_proces(p)
    with _lock:
        _stand.update(actief=False, deklep=False, fout="")
    return stand()


# ---------------------------------------------------------------- tabblad Status

HANDMATIG_LINUX = M("Zelf instellen: bij <i>Instellingen, Energie</i> (of <i>Energiebeheer</i>) "
                   "<i>Bij dichtklappen</i> op <b>Niets doen</b>, of in <span class='mono'>/etc/systemd/logind.conf</span> "
                   "<span class='mono'>HandleLidSwitch=ignore</span> (en <span class='mono'>HandleLidSwitchExternalPower=ignore</span>) "
                   "en daarna herstarten. Zie de procedure.")
HANDMATIG_WIN = M("Dichtklappen regelt Windows zelf: <i>Configuratiescherm, Energiebeheer, Het gedrag van de "
                 "aan/uit-knoppen bepalen</i>, <i>Wanneer ik de klep sluit</i> op <b>Niets doen</b> (op batterij en "
                 "netstroom). Zie de procedure.")


def html_sectie(verborgen):
    """Blok 'Wakker houden' op het tabblad Status (alleen op een PC)."""
    s = stand()
    wil = aan()
    win = sys.platform == "win32"
    if not wil:
        regel = (T("<p><span class='punt p-uit'></span><b>Uit.</b> De PC mag in slaapstand als hij een tijdje niets "
                 "doet of als je de klep dichtdoet; dan stopt AX25Chat ook.</p>"))
    elif s["actief"] and win:
        regel = (T("<p><span class='punt p-ok'></span><b>Aan.</b> Geen slaapstand zolang AX25Chat draait. Het scherm "
                 "gaat gewoon uit.</p><p class='uitleg'>{0}</p>", T(HANDMATIG_WIN)))
    elif s["actief"] and s["deklep"]:
        regel = (T("<p><span class='punt p-ok'></span><b>Aan.</b> Geen slaapstand en dichtklappen mag, zolang "
                 "AX25Chat draait. Het scherm gaat gewoon uit.</p>"))
    elif s["actief"]:
        regel = (T("<p><span class='punt p-let'></span><b>Aan, maar alleen tegen slaapstand.</b> Het dichtklappen "
                 "kon AX25Chat niet tegenhouden ({0}).</p><p class='uitleg'>{1}</p>",
            e(s['fout']), T(HANDMATIG_LINUX)))
    else:
        regel = (T("<p><span class='punt p-let'></span><b>Lukt niet:</b> {0}.</p>"
                 "<p class='uitleg'>{1}</p>",
            e(s['fout'] or T('onbekend')), T(HANDMATIG_WIN if win else HANDMATIG_LINUX)))
    knop = (T('<button type="submit" name="actie" value="uit" class="licht">Uitzetten</button>') if wil else
            T('<button type="submit" name="actie" value="aan">Wakker houden</button>'))
    return T("""<section id="wakker"><h2>Wakker houden</h2>
<p class="uitleg">Een laptop die in slaapstand gaat (na een tijdje niets doen, of als je de klep dichtdoet), stopt
ook AX25Chat: geen chat, geen baken, de set raakt los. Met dit aan houdt AX25Chat de slaapstand tegen zolang hij
draait. Het scherm gaat wel gewoon uit, dat scheelt stroom. Sluit je AX25Chat, dan mag de PC weer slapen.</p>
{0}<form method="post" action="/wakker">{1}<div class="balk">{2}</div></form></section>""",
        regel, verborgen, knop)


def actie(f, log=None):
    """POST /wakker: aan of uit. Geeft de melding voor de pagina."""
    a = f.get("actie", "")
    if a == "aan":
        zet(True)
        s = start(log)
        if not s["actief"]:
            return T("fout:Wakker houden lukte niet: ") + s["fout"] + T(". Stel het zelf in, zie de uitleg hieronder.")
        return T("ok:Aan. De PC gaat niet in slaapstand zolang AX25Chat draait; het scherm mag uit.")
    if a == "uit":
        zet(False)
        stop()
        return T("ok:Uit. De PC mag weer in slaapstand; AX25Chat stopt dan ook.")
    return T("fout:Onbekende opdracht.")
