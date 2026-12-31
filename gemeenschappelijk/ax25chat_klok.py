"""
AX25Chat - klok van de Pi gelijkzetten met de telefoon.

Een Raspberry Pi heeft geen klokbatterij. Thuis haalt Raspberry Pi OS de tijd van internet (NTP), maar onderweg op de
hotspot is er geen internet: dan start de Pi met de tijd van de laatste keer uitzetten (fake-hwclock) en loopt vanaf
daar door. De tijden in chat, logboek en APRS kloppen dan niet.

Daarom sturen de app en de webpagina de tijd van de telefoon naar /api/tijd. Heeft de Pi geen internettijd en wijkt
zijn klok meer dan GRENS_S seconden af, dan zet een klein root-script (ax25chat-klok.sh, via sudo) de klok gelijk.
Met internettijd (NTP) gebeurt er niets: die is nauwkeuriger. Op een PC doet AX25Chat niets met de klok.
"""
import os
import subprocess
import threading
import time

import ax25chat_systeem as systeem
from ax25chat_taal import T

GRENS_S = 30                        # kleinere afwijking laten we zo (netwerkvertraging, telefoonklok niet exact)
VROEGST = 1767225600                # 1-1-2026: een oudere telefoontijd is zeker fout
LAATST = 4102444800                 # 1-1-2100
SCRIPT = os.environ.get("AX25CHAT_KLOKSCRIPT", "/usr/local/lib/ax25chat/ax25chat-klok.sh")
TIMEDATECTL = os.environ.get("AX25CHAT_TIMEDATECTL", "timedatectl")

_slot = threading.Lock()
_ntp = {"tijd": 0.0, "ja": False}
STAND = {"gezet": 0.0, "verschil": 0.0, "bron": "", "fout": ""}


def ntp_gesynchroniseerd(nu=None):
    """True als de klok via internet (NTP) gelijkgezet is. 60 s onthouden: de webpagina vraagt dit vaak."""
    nu = time.monotonic() if nu is None else nu
    if nu - _ntp["tijd"] > 60 or not _ntp["tijd"]:
        _ntp["ja"] = systeem.uit([TIMEDATECTL, "show", "-p", "NTPSynchronized", "--value"]).strip() == "yes"
        _ntp["tijd"] = nu
    return _ntp["ja"]


def van_telefoon(ms, bron="telefoon"):
    """Tijd van de telefoon (milliseconden sinds 1970, zoals Date.now() en System.currentTimeMillis()).
    Geeft {'gezet': bool, 'reden': ..., 'verschil': seconden (telefoon min Pi)}."""
    if not systeem.IS_PI:
        return {"gezet": False, "reden": "pc"}
    try:
        t = float(ms) / 1000
    except (TypeError, ValueError):
        return {"gezet": False, "reden": "ongeldig", "fout": T("ms ontbreekt of is geen getal")}
    if not VROEGST <= t < LAATST:
        return {"gezet": False, "reden": "ongeldig", "fout": T("de tijd van de telefoon lijkt niet te kloppen")}
    verschil = round(t - time.time(), 1)
    if abs(verschil) < GRENS_S:
        return {"gezet": False, "reden": "klopt", "verschil": verschil}
    if ntp_gesynchroniseerd():
        return {"gezet": False, "reden": "ntp", "verschil": verschil}
    with _slot:
        verschil = round(t - time.time(), 1)          # misschien heeft een ander verzoek hem net gezet
        if abs(verschil) < GRENS_S:
            return {"gezet": False, "reden": "klopt", "verschil": verschil}
        try:
            r = subprocess.run([systeem.SUDO, "-n", SCRIPT, str(int(round(t)))], capture_output=True, text=True,
                               timeout=15)
            uit = (r.stdout or "").strip()
            if r.returncode != 0:
                fout = (r.stderr or uit).strip()[:200] or f"code {r.returncode}"
                STAND["fout"] = fout
                return {"gezet": False, "reden": "fout", "fout": fout, "verschil": verschil}
        except Exception as e:
            STAND["fout"] = str(e)[:200]
            return {"gezet": False, "reden": "fout", "fout": STAND["fout"], "verschil": verschil}
        if uit == "ntp":                              # het script zag net wel internettijd
            _ntp.update(tijd=time.monotonic(), ja=True)
            return {"gezet": False, "reden": "ntp", "verschil": verschil}
        STAND.update(gezet=time.time(), verschil=verschil, bron=bron, fout="")
        print(f"Klok gelijkgezet met de {bron}: {verschil:+.0f} s", flush=True)
        return {"gezet": True, "reden": "gezet", "verschil": verschil}


def beschrijving():
    """Eén regel voor de Status-pagina."""
    nu = time.strftime("%d-%m-%Y %H:%M:%S")
    if not systeem.IS_PI:
        return nu, T("klok van de PC")
    if ntp_gesynchroniseerd():
        return nu, T("gelijk met internettijd")
    if STAND["gezet"]:
        return nu, (T("gelijkgezet met de {0} om {1} "
                    "({2:+.0f} s)",
            STAND['bron'], time.strftime('%H:%M', time.localtime(STAND['gezet'])), STAND['verschil']))
    if STAND["fout"]:
        return nu, T("gelijkzetten mislukt: ") + STAND["fout"]
    return nu, T("geen internettijd; wordt gelijkgezet zodra de app of deze pagina verbinding heeft")
