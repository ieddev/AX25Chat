"""
ax25chat_radio.py - de set aan de Pi: instellingen, profielen, direwolf.conf, Zoek mijn set,
luistertest, geluidsniveaus en testuitzending. Plus de html van de tabbladen Radio en Set.

Grotendeels overgenomen uit Noodnet (noodnet_radio.py). Nieuw in AX25Chat:
  - Zoek mijn set vindt ook sets zonder CAT (DigiRig, alleen een USB-geluidskaart) en koppelt
    de geluidskaart aan de juiste poort via het USB-hubje (ax25chat_usb.py)
  - profielen: elke gevonden set bewaren, daarna wisselen met één tik
  - modem 1200 of 300 baud (HF), TXDELAY instelbaar (bijv. ruimer voor een Baofeng)
  - luistertest: komt er geluid van de set binnen, ook zonder dat er packets zijn

Alleen standaard-Python. Instellingen staan in de map van het script (~/ax25chat).
"""

import array
import functools
import html
import json
import math
import os
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.parse

import ax25chat_rig as rig
import ax25chat_setcontrole as setcontrole
import ax25chat_setprofielen as setprofielen
import ax25chat_systeem as systeem
import ax25chat_usb as usb
import ax25chat_wingeluid as wingeluid
from ax25chat_taal import M, T

e = html.escape

_SET_LOCK = threading.RLock()


def een_tegelijk(f):
    """Een set kiezen duurt even (Windows zoekt de poorten opnieuw op, Direwolf start opnieuw). Wat daarna geklikt wordt
    (luistertest, testuitzending) wacht daarop; anders meet of zendt AX25Chat nog met de vorige set."""
    @functools.wraps(f)
    def g(*a, **k):
        with _SET_LOCK:
            return f(*a, **k)
    return g


MAP = rig.MAP
RADIO_FILE = rig.RADIO_FILE
STATION_FILE = rig.STATION_FILE
PROFIEL_FILE = os.path.join(MAP, "profielen.json")
DIREWOLF_CONF = os.path.join(MAP, "direwolf.conf")
HOTSPOT_FILE = os.path.join(MAP, "hotspot.json")
SUDO = systeem.SUDO                # Bijwerken (alleen Pi) gebruikt deze nog rechtstreeks
SYSTEMCTL = systeem.SYSTEMCTL

DW = "ax25chat-direwolf"
RIGD = "ax25chat-rigctld"
DIENSTEN = [(RIGD, M("CAT-besturing van de set (rigctld)")), (DW, M("Direwolf (modem)")), ("ax25chat-web", M("Webserver"))]

STANDAARD = {"set_naam": "", "geluidskaart": "", "ptt_methode": "VOX", "ptt_poort": "",
             "cat_model": 0, "cat_poort": "", "cat_baud": 0, "cat_watt": None, "cat_mode": "PKTFM",
             "cat_handshake": "", "modem": "auto", "txdelay_ms": 300,
             "aansluiting": "", "set_type": "",     # set zonder CAT: welke set hangt aan DigiRig/geluidskaart
             "kaart_bij_poort": False}              # Windows: kaart en poort zaten samen in één set, zie herstel_kaart()
METHODES = [("CAT", M("CAT: AX25Chat bestuurt de set (Icom, Yaesu)")), ("RTS", M("RTS: alleen PTT (DigiRig, SCU-17 poort B)")),
            ("DTR", M("DTR: alleen PTT")), ("AIOC", M("AIOC: alleen PTT (DTR aan, RTS uit)")),
            ("VOX", M("VOX van de set (geen PTT-aansluiting)"))]
PTT_LIJN = {"RTS": "RTS", "DTR": "DTR", "AIOC": "DTR -RTS"}      # hoe Direwolf het noemt. Een AIOC zendt alleen als RTS uit is
ROEPNAAM_RE = re.compile(r"^[A-Z0-9]{3,6}(-([0-9]|1[0-5]))?$")


# ---------------------------------------------------------------------------
# Bestanden
# ---------------------------------------------------------------------------

def lees(pad, standaard=None):
    try:
        with open(pad, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return standaard


def schrijf(pad, data):
    tmp = pad + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, pad)


def instellingen():
    r = dict(STANDAARD)
    r.update(lees(RADIO_FILE, {}) or {})
    return r


def station():
    s = {"roepnaam": "N0CALL", "frequentie": rig.STANDAARD_FREQ, "pad": ""}
    s.update(lees(STATION_FILE, {}) or {})
    s["roepnaam"] = schoon_call(s.get("roepnaam")) or "N0CALL"       # oude instelling 'PD3PAM-0' wordt 'PD3PAM'
    return s


def schoon_call(call):
    """Hoofdletters, zonder spaties en zonder '-0' (SSID 0 is hetzelfde als geen SSID, zie ax25chat_agw)."""
    call = str(call or "").strip().upper().replace(" ", "")
    return call[:-2] if call.endswith("-0") else call


def reservekopie(pad):
    if os.path.exists(pad):
        kopie = pad + ".bak"
        with open(pad, "rb") as a, open(kopie, "wb") as b:
            b.write(a.read())


def _uit(cmd, timeout=5):
    return systeem.uit(cmd, timeout)


def dienst(actie, naam):
    """restart/stop/start van een eigen dienst (op de Pi: sudo systemctl, zie installeer.sh). Geeft (ok, fout)."""
    if naam not in [d for d, _ in DIENSTEN] or actie not in ("restart", "stop", "start"):
        return False, T("onbekende dienst")
    return systeem.dienst(actie, naam)


def dienst_status(naam):
    return systeem.dienst_status(naam)


# ---------------------------------------------------------------------------
# direwolf.conf
# ---------------------------------------------------------------------------

def modem(r, doel=None):
    """1200, 300 of 9600 baud: zoals gekozen bij de set, anders die van de eigen frequentie, anders op basis
    van de frequentie (HF = 300)."""
    if str(r.get("modem")) in ("1200", "300", "9600"):
        return int(r["modem"])
    doel = rig.doelfrequentie() if doel is None else doel
    x = rig.instelling(doel) if doel else None
    if x and x["baud"] != "auto":
        return int(x["baud"])
    return 300 if rig.is_hf(doel) or int(r.get("cat_model") or 0) in rig.ALLEEN_HF else 1200


def modem_regel(baud):
    """MODEM-regel voor direwolf.conf. 300 baud (HF): 9 decoders 30 Hz uit elkaar (±120 Hz), zodat een station
    dat niet precies op 1600/1800 Hz zit toch gelezen wordt. Profiel A moet erbij: met de standaard (A+) negeert
    Direwolf de extra decoders ("+ option can't be combined with multiple frequencies")."""
    if baud == 300:
        return "# HF: 9 decoders 30 Hz uit elkaar, vangt ±120 Hz verkeerd afstemmen op\nMODEM 300 1600:1800 9@30 A"
    return f"MODEM {baud}"


def dw_heeft_hamlib():
    """Kan Direwolf PTT via CAT (PTT RIG, via rigctld)? Op Linux en de Pi wel. De officiële Direwolf voor Windows is
    zonder Hamlib gebouwd; vanaf win-v0.9 bouwt AX25Chat Direwolf zelf mét Hamlib (libhamlib-4.dll ernaast)."""
    if not usb.WINDOWS:
        return True
    if os.environ.get("AX25CHAT_DW_HAMLIB"):
        return os.environ["AX25CHAT_DW_HAMLIB"] == "1"
    map_ = os.path.dirname(DIREWOLF)
    try:
        return bool(map_) and any(x.lower().startswith("libhamlib") and x.lower().endswith(".dll")
                                  for x in os.listdir(map_))
    except OSError:
        return False


def ptt_methode(r):
    """De besturing zoals Direwolf hem krijgt. Een AIOC die met de hand op DTR staat, gaat als AIOC: anders blijft RTS zoals
    Windows of Linux hem zet, en met RTS aan zendt een AIOC niet."""
    m = r.get("ptt_methode")
    return "AIOC" if m == "DTR" and usb.AIOC_NAAM.search(r.get("geluidskaart") or "") else m


def aioc_op_dtr(r):
    """Staat een AIOC nog als gewone DTR in direwolf.conf (ingesteld vóór win-v0.86)?"""
    if r.get("ptt_methode") != "DTR" or ptt_methode(r) != "AIOC":
        return False
    try:
        with open(DIREWOLF_CONF, encoding="utf-8") as f:
            return " DTR -RTS\n" not in f.read()
    except OSError:
        return False


def direwolf_tekst(roepnaam, r):
    kaart = r.get("geluidskaart") or "Device"
    if rig.cat_actief(r) and usb.WINDOWS and r.get("ptt_poort") and r.get("ptt_poort") != r.get("cat_poort"):
        # Windows, aparte PTT-poort gekozen (IC-9700 vóór win-v0.9: USB SEND op USB(B) RTS): dat blijft zo
        ptt = f"# Windows: PTT via RTS op de tweede poort\nPTT {r['ptt_poort']} RTS"
    elif rig.cat_actief(r) and usb.WINDOWS and not dw_heeft_hamlib():
        ptt = "# Windows: deze Direwolf heeft geen Hamlib, PTT via CAT kan niet; zet de set op VOX"
    elif rig.cat_actief(r):
        # Windows: 127.0.0.1, want localhost kan daar eerst ::1 zijn (rigctld luistert alleen op 127.0.0.1)
        ptt = f"# PTT via CAT: rigctld (dienst ax25chat-rigctld)\nPTT RIG 2 {'127.0.0.1' if usb.WINDOWS else 'localhost'}:4532"
    elif r.get("ptt_poort") and r.get("ptt_methode") in PTT_LIJN:
        ptt = f"PTT {r['ptt_poort']} {PTT_LIJN[ptt_methode(r)]}"
    else:
        ptt = "# geen PTT ingesteld (VOX van de set)"
    try:
        txdelay = max(5, min(100, round(int(r.get("txdelay_ms") or 300) / 10)))
    except (TypeError, ValueError):
        txdelay = 30
    return f"""# Gemaakt door AX25Chat ({time.strftime('%Y-%m-%d %H:%M')}), tabblad Radio.
# Met de hand wijzigen heeft geen zin: dit bestand wordt overschreven.
# Set: {r.get('set_naam') or '-'}
{usb.win_adevice(kaart) if usb.WINDOWS else f"ADEVICE plughw:CARD={kaart},DEV=0"}
{"ARATE 48000" + chr(10) if ptt_methode(r) == "AIOC" else ""}ACHANNELS 1
CHANNEL 0
MYCALL {schoon_call(roepnaam) or 'N0CALL'}
{modem_regel(modem(r))}
{ptt}
TXDELAY {txdelay}
TXTAIL 10
DWAIT 0
SLOTTIME 10
PERSIST 63
KISSPORT 8001
AGWPORT 8000
# Verbinden (BBS, node) met AX.25 v2.0 (SABM). Veel nodes (BPQ) antwoorden op v2.2 (SABME) met FRMR,
# en sommige versies van Direwolf vallen dan niet goed terug.
MAXV22 0
"""


def direwolf_met_agw():
    """Is direwolf.conf bij de tijd: AGW-poort (voor BBS'en, connected mode) aan, verbinden met AX.25 v2.0, en
    300 baud met meerdere decoders (een oude kale 'MODEM 300' wordt bij het starten vervangen)?"""
    try:
        with open(DIREWOLF_CONF, encoding="utf-8") as f:
            t = f.read()
        return ("\nAGWPORT 8000" in t and "\nMAXV22 0" in t and not re.search(r"\nMYCALL \S+-0\n", t)
                and "\nMODEM 300\n" not in t)
    except OSError:
        return True                    # nog geen direwolf.conf: die wordt straks met AGW gemaakt


def maak_direwolf(roepnaam, r):
    reservekopie(DIREWOLF_CONF)
    tmp = DIREWOLF_CONF + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(direwolf_tekst(roepnaam, r))
    os.replace(tmp, DIREWOLF_CONF)


def pas_toe(r, roepnaam=None, met_rig=True):
    """Instellingen opslaan, rigctld.env en direwolf.conf maken, diensten herstarten. Geeft [fouten].
    met_rig=False: rigctld laten draaien (alleen Station gewijzigd), zodat de set meteen ingesteld kan worden."""
    schrijf(RADIO_FILE, r)
    rig.schrijf_env(r)
    maak_direwolf(roepnaam or station()["roepnaam"], r)
    mis = []
    for d in ((RIGD, DW) if met_rig else (DW,)):
        ok, fout = dienst("restart", d)
        if not ok:
            mis.append(T("{0} herstarten lukte niet: {1}", d, fout))
    return mis


# ---------------------------------------------------------------------------
# Windows geeft de geluidskaart een andere naam
# ---------------------------------------------------------------------------
#
# Steek je een set in een andere USB-poort, dan kan 'USB Audio CODEC' ineens '2- USB Audio CODEC' heten, of zelfs de naam
# van de andere set krijgen (Gert, 28-12, IC-9700 en SCU-17). Direwolf zoekt op naam en neemt dan zonder te stoppen het
# standaardapparaat van Windows. De COM-poort houdt wel zijn nummer en zit op hetzelfde USB-hubje als de geluidskaart:
# zo vinden we de goede kaart terug. Dat doen we alleen als kaart en poort eerder samen bij één set hoorden
# (kaart_bij_poort): wie bewust een losse geluidskaart naast de USB van de set gebruikt, houdt zijn keuze.

GROEPEN_VERS = 10                 # seconden dat groepen_nu() het vorige antwoord gebruikt (PowerShell kost seconden)
KAART_WACHT = [30] * 20 + [300]   # kaart niet aangesloten: zo vaak opnieuw kijken (daarna steeds de laatste)
_GROEPEN = {"tijd": -1e9, "lijst": []}
_KAART_LOCK = threading.Lock()
_KAART_ZOEKT = {"draad": None}
_ZOEKT = threading.Event()        # Zoek mijn set is bezig: dan is direwolf.conf tijdelijk anders


def groepen_nu():
    if time.monotonic() - _GROEPEN["tijd"] > GROEPEN_VERS:
        lijst = usb.inventaris()
        _GROEPEN.update(tijd=time.monotonic(), lijst=lijst)
    return _GROEPEN["lijst"]


def kaart_bij_set(r, groepen):
    """De geluidskaart die bij de CAT- of PTT-poort van deze set hoort, of '' (geen poort, of niet zeker)."""
    for sleutel in ("cat_poort", "ptt_poort"):
        for g in groepen:
            if r.get(sleutel) and r[sleutel] in [p for p, _ in g["poorten"]] and g["kaart"] and not g.get("gegokt"):
                return g["kaart"]
    return ""


def herstel_kaart():
    """Windows: klopt de naam van de geluidskaart nog? Zo niet: instellingen, Mijn sets en direwolf.conf aanpassen.
    Geeft 'hersteld', 'goed', 'weg' (kaart niet aangesloten) of '' (niet te zeggen). Start Direwolf niet opnieuw."""
    if not usb.WINDOWS or _ZOEKT.is_set() or not instellingen().get("geluidskaart"):
        return ""
    groepen = groepen_nu()
    with _KAART_LOCK:
        r = instellingen()                      # opnieuw lezen: het vragen aan Windows duurde even
        oud, nieuw = r["geluidskaart"], kaart_bij_set(r, groepen)
        samen = bool(nieuw and nieuw == oud)
        if samen and r["kaart_bij_poort"]:
            return "goed"
        if not samen and not (nieuw and r["kaart_bij_poort"]):
            return "goed" if oud in [g["kaart"] for g in groepen] else "weg"
        if _ZOEKT.is_set():
            return ""
        r.update(geluidskaart=nieuw, kaart_bij_poort=True)
        if not samen:
            r["kaart_was"] = oud
        schrijf(RADIO_FILE, r)
        p = profielen()
        x = p.get(r["set_naam"])
        if x and x.get("geluidskaart") == oud and all(x.get(k) == r.get(k) for k in ("cat_poort", "ptt_poort")):
            x.update(geluidskaart=nieuw, kaart_bij_poort=True)
            schrijf(PROFIEL_FILE, p)
        if samen:
            return "goed"
        maak_direwolf(station()["roepnaam"], r)
    rig.log(T("Windows noemt de geluidskaart van {0} nu {1} (eerst {2}); aangepast", r['set_naam'] or T('de set'), nieuw, oud))
    return "hersteld"


def _wacht_op_kaart():
    """De geluidskaart zit er niet in: af en toe kijken, en Direwolf opnieuw starten zodra hij er weer is."""
    try:
        for i in range(10 ** 6):
            time.sleep(KAART_WACHT[min(i, len(KAART_WACHT) - 1)])
            if _ZOEKT.is_set():
                continue
            stand = herstel_kaart()
            if stand == "weg":
                continue
            if stand and dienst_status(DW) in ("active", "failed"):
                dienst("restart", DW)
            return
    finally:
        _KAART_ZOEKT["draad"] = None


def kaart_voor_direwolf():
    """Vlak voor het starten van Direwolf. Mag het starten nooit tegenhouden."""
    try:
        stand = herstel_kaart()
    except Exception as fout:
        systeem._logregel(DW, f"[AX25Chat] geluidskaart nakijken lukte niet: {fout}")
        return
    if stand == "weg" and not _KAART_ZOEKT["draad"]:
        _KAART_ZOEKT["draad"] = threading.Thread(target=_wacht_op_kaart, daemon=True)
        _KAART_ZOEKT["draad"].start()


def html_kaart_was(r):
    """Na een nieuwe naam: Windows ziet een nieuw apparaat, dus volume en Audioverbeteringen staan weer op standaard."""
    if not usb.WINDOWS or not r.get("kaart_was"):
        return ""
    return (T("<div class='melding let'><b>Windows noemt de geluidskaart van deze set nu {0}</b> (eerst "
            "{1}). AX25Chat heeft dat aangepast. Windows zet dan ook Audioverbeteringen weer aan: zet die "
            "uit, kijk het volume na en doe de luistertest.</div>", e(r['geluidskaart']), e(r['kaart_was'])))


# ---------------------------------------------------------------------------
# Profielen
# ---------------------------------------------------------------------------

NIVEAUS = ("niveau_zend", "niveau_ontvang")


def bewaar_niveaus_bij_set(r):
    """Niveaus opgeslagen: ook in Mijn sets bij de set die in gebruik is, zodat wisselen ze terugzet."""
    p = profielen()
    naam = r.get("set_naam")
    if naam in p and any(r.get(k) is not None for k in NIVEAUS):
        for k in NIVEAUS:
            if r.get(k) is not None:
                p[naam][k] = r[k]
        schrijf(PROFIEL_FILE, p)


def profielen():
    p = lees(PROFIEL_FILE, {}) or {}
    return p if isinstance(p, dict) else {}


def bewaar_profiel(naam, r):
    naam = re.sub(r"\s+", " ", str(naam or "")).strip()[:40]
    if not naam:
        return T("Geef het profiel een naam.")
    p = profielen()
    p[naam] = {k: r.get(k) for k in STANDAARD}
    p[naam]["set_naam"] = naam
    for k in NIVEAUS:                                  # zend- en ontvangstniveau horen bij de set
        if r.get(k) is not None:
            p[naam][k] = r[k]
    schrijf(PROFIEL_FILE, p)
    return ""


def verwijder_profiel(naam):
    p = profielen()
    if p.pop(naam, None) is not None:
        schrijf(PROFIEL_FILE, p)


@een_tegelijk
def gebruik_profiel(naam):
    """Zet een bewaard profiel actief. Geeft (fouten, waarschuwingen)."""
    p = profielen().get(naam)
    if not p:
        return [T("Dit profiel bestaat niet (meer).")], []
    r = dict(STANDAARD)
    r.update(p)
    let = []
    if usb.WINDOWS and r["kaart_bij_poort"]:
        nieuw = kaart_bij_set(r, groepen_nu())
        if nieuw and nieuw != r["geluidskaart"]:           # in een andere USB-poort gestoken sinds de vorige keer
            r.update(kaart_was=r["geluidskaart"], geluidskaart=nieuw)
            bewaar_profiel(naam, r)
    kaarten = [k for _, k, _ in usb.geluidskaarten()]
    poorten = usb.seriele_poorten()
    nodig = [r.get(k) for k in ("cat_poort", "ptt_poort") if r.get(k)]
    if r.get("geluidskaart") and r["geluidskaart"] not in kaarten or any(p not in poorten for p in nodig):
        kaarten = [k for _, k, _ in usb.geluidskaarten(vers=True)]   # Windows: niet op een oude uitkomst afgaan
        poorten = usb.seriele_poorten(vers=True)
    if r.get("geluidskaart") and r["geluidskaart"] not in kaarten:
        let.append(T("Geluidskaart {0} is nu niet aangesloten. Zit de set aan de {1} en staat hij aan?",
            r['geluidskaart'], systeem.TOESTEL))
    for sleutel in ("cat_poort", "ptt_poort"):
        if r.get(sleutel) and r["ptt_methode"] != "VOX" and r[sleutel] not in poorten and \
                (sleutel == "ptt_poort" or rig.cat_actief(r)):
            let.append(T("Poort {0} is nu niet aangesloten.", usb.korte_naam(r[sleutel])))
    return pas_toe(r), let


# ---------------------------------------------------------------------------
# Geluidsniveaus (overgenomen uit Noodnet)
# ---------------------------------------------------------------------------

def mixer(kaart):
    """Regelaars van de geluidskaart: {"zend": (naam, %), "ontvang": (naam, %)} (alleen wat er is)."""
    if not kaart:
        return {}
    tekst = systeem.mixer_tekst(kaart)
    regelaars, huidig = [], None
    for regel in tekst.splitlines():
        m = re.match(r"Simple mixer control '(.+)',(\d+)", regel)
        if m:
            huidig = {"naam": m.group(1), "caps": "", "p": None, "c": None}
            regelaars.append(huidig)
        elif huidig is not None:
            if "Capabilities:" in regel:
                huidig["caps"] = regel
            # Eén regel kan beide hebben (CM108/DigiRig, 'Mic'): "Mono: Playback 23 [74%] ... Capture 4 [25%] ..."
            if ":" in regel and "Capabilities:" not in regel:
                for woord, soort in (("Playback", "p"), ("Capture", "c")):
                    pct = re.search(rf"\b{woord}\b[^\[]*\[(\d+)%\]", regel)
                    if pct and huidig[soort] is None:
                        huidig[soort] = int(pct.group(1))

    def kies(cap, soort, voorkeur):
        kandidaten = [r for r in regelaars if re.search(rf"\b{cap}\b", r["caps"]) and r[soort] is not None]
        kandidaten.sort(key=lambda r: next((i for i, v in enumerate(voorkeur) if v in r["naam"].lower()), 99))
        return (kandidaten[0]["naam"], kandidaten[0][soort]) if kandidaten else None

    uit = {}
    z = kies("pvolume", "p", ["speaker", "pcm", "headphone", "master"])
    o = kies("cvolume", "c", ["mic", "capture", "line"])
    if z:
        uit["zend"] = z
    if o:
        uit["ontvang"] = o
    return uit


def zet_niveaus(r=None):
    """Zet de opgeslagen niveaus op de geluidskaart (ook bij het starten van Direwolf). Geeft [fouten]."""
    r = r or instellingen()
    kaart = r.get("geluidskaart")
    m = mixer(kaart)
    fouten = []
    for sleutel, extra in (("zend", ["unmute"]), ("ontvang", ["cap"])):
        waarde = r.get(f"niveau_{sleutel}")
        if waarde is None or sleutel not in m:
            continue
        try:
            systeem.mixer_zet(kaart, m[sleutel][0], waarde, extra)
        except Exception as fout:
            fouten.append(T("Niveau {0} zetten lukte niet: {1}", sleutel, getattr(fout, 'stderr', '') or fout))
    return fouten


_GEHOORD = {}          # uren -> (tijd, uitkomst): journalctl over 24 uur duurt op een Pi Zero seconden


def gehoorde_stations(uren=24, log=None):
    """Stations die Direwolf de laatste uren hoorde, uit 'CALL audio level = N(...)'.
    Geeft [{call, laatst (epoch), niveau, niveaus, aantal}], nieuwste eerst. Een halve minuut onthouden."""
    if log is None:
        oud = _GEHOORD.get(uren)
        if oud and time.time() - oud[0] < 30:
            return oud[1]
        uit = gehoorde_stations(uren, systeem.logboek(DW, uren=uren, met_tijd=True))
        _GEHOORD[uren] = (time.time(), uit)
        return uit
    st = {}
    for regel in log.splitlines():
        kop, _, bericht = regel.partition(": ")
        m = re.search(r"^(?:\[[^\]]*\]\s*)?([A-Za-z0-9]{1,6}(?:-\d{1,2})?)\s+audio level = (\d+)", bericht.strip())
        if not m:
            continue
        try:
            t = time.mktime(time.strptime(kop.split(" ", 1)[0][:19], "%Y-%m-%dT%H:%M:%S"))
        except ValueError:
            t = 0
        call, niv = m.group(1).upper(), int(m.group(2))
        x = st.setdefault(call, {"call": call, "laatst": 0, "niveau": niv, "niveaus": [], "aantal": 0})
        x["aantal"] += 1
        x["niveaus"] = (x["niveaus"] + [niv])[-5:]
        if t >= x["laatst"]:
            x["laatst"], x["niveau"] = t, niv
    return sorted(st.values(), key=lambda x: -x["laatst"])


def advies_kort(niveau):
    if niveau < 15:
        return T("te zacht")
    if niveau > 100:
        return T("te hard")
    return T("goed") if 30 <= niveau <= 70 else T("bruikbaar")


# ---------------------------------------------------------------------------
# Luistertest (nieuw): komt er geluid van de set binnen?
# ---------------------------------------------------------------------------

def meet_geluid(data):
    """Ruwe 16-bit mono samples -> (piek in %, gemiddeld in dBFS)."""
    a = array.array("h")
    a.frombytes(data[:len(data) // 2 * 2])
    if sys.byteorder == "big":
        a.byteswap()
    if not a:
        return 0.0, -120.0
    piek = max(abs(x) for x in a) / 32768 * 100
    rms = math.sqrt(sum(x * x for x in a) / len(a)) / 32768
    return round(piek, 1), round(20 * math.log10(rms), 1) if rms > 0 else -120.0


# Grenzen voor de luistertest (piek in %). Direwolf rekent 'audio level' als top-tot-top met sample/16384 * 50:
# volle schaal is niveau 200, dus piek 50% is ongeveer niveau 100. Direwolf raadt aan (User Guide 7.3): squelch open,
# ruis tussen niveau 30 en 150. Piek 20-80% komt daar ongeveer op uit (niveau 40-160).
PIEK_ZACHT = 20
PIEK_HARD = 80


def set_zonder_cat(r):
    """Baofeng, GM-340 en dergelijke: geen CAT, het geluid komt van de volumeknop of de luidsprekeruitgang."""
    return not (r or {}).get("cat_model")


def win_kaart(r):
    """De geluidskaart zoals hij in Windows heet. Met twee sets lijken de namen op elkaar: altijd de echte noemen."""
    kaart = (r or {}).get("geluidskaart")
    return T("de geluidskaart van de set, nu {0}", kaart) if kaart else T("de geluidskaart van de set")


def tip_niveau(r, omhoog):
    """Waar je het ontvangstniveau regelt, per soort set en per systeem."""
    r = r or {}
    richting = T("hoger") if omhoog else T("lager")
    pc = (T("het opnameniveau in Windows (Instellingen, Systeem, Geluid, Invoer: {0}; zet daar "
          "ook Audioverbeteringen uit)", win_kaart(r))) \
        if usb.WINDOWS else T("de schuif Ontvangstniveau hieronder (in alsamixer: Capture; daarna Alleen opslaan)")
    # set_naam is de naam van het profiel (bijv. 'DigiRig' of 'UV-5R onderweg'); set_type is wat er bij 'Welke set
    # hangt eraan?' gekozen is (bijv. 'Yaesu FTM-200D')
    naam = f"{r.get('set_naam') or ''} {r.get('set_type') or ''}".lower()
    if set_zonder_cat(r):
        if re.search(r"\bftm-?\d", naam):
            if not omhoog:
                return (T("Yaesu FTM via de DATA-aansluiting: het niveau is vast en de volumeknop doet niets. Zet {0} "
                        "lager.", pc))
            return (T("Yaesu FTM via de DATA-aansluiting: het niveau is vast en de volumeknop doet niets. Meet met een "
                    "echt signaal (bijv. op 144,800) of met de squelch open: het geluid kan achter de squelch zitten. "
                    "Zet {0} hoger. Staat menu DATA BAND (regel DATA) op de band waar je op luistert? (standaard "
                    "B-BAND FIX). Blijft het te zacht: pin 4 (RX 9600) geeft meer niveau dan pin 5 (RX 1200), en "
                    "Direwolf haalt er ook 1200 baud uit.", pc))
        if "motorola" in naam or re.search(r"\b(gm|dm|cm)-?\d", naam):
            if not omhoog:
                return (T("Motorola via de achteraansluiting: het niveau is vast, zet {0} lager. Via de "
                        "luidsprekeruitgang: draai de volumeknop iets terug.", pc))
            return (T("Motorola (GM-340 e.d.): druk tijdens de luistertest op de Monitor-knop (squelch open), anders "
                    "komt er (bijna) niets door. Via de achteraansluiting is het niveau vast en doet de volumeknop "
                    "niets: zet {0} hoger. Blijft het ook op 100% te zacht, kijk dan in de programmering (CPS) "
                    "welk geluid op de achteraansluiting staat en of dat op de pin zit die naar de DigiRig gaat. "
                    "Via de luidsprekeruitgang: draai de volumeknop iets open.", pc))
        if "baofeng" in naam or re.search(r"\buv-?\d", naam):
            knop = (T("Draai de volumeknop van de set iets open; die is bij een Baofeng heel steil, dus in kleine stapjes.")
                    if omhoog else T("Draai de volumeknop van de set iets terug; die is bij een Baofeng heel steil."))
        else:
            knop = (T("Draai de volumeknop van de set iets open, in kleine stapjes.") if omhoog
                    else T("Draai de volumeknop van de set iets terug."))
            return (T("Via de luidspreker- of oortelefoonuitgang: {0}{1} Via een data-aansluiting "
                    "achter (vast niveau) doet de volumeknop niets: zet dan {2} {3}",
                knop[0].lower(), knop[1:], pc, richting)
                    + (T(", en meet met een echt signaal of met de squelch open.") if omhoog else "."))
        return T("{0} Of zet {1} {2}.", knop, pc, richting)
    if "icom" in naam or re.search(r"\bic-?\d", naam):
        set_tip = T("op de set het niveau van de USB-uitgang (Icom: AF Output Level / USB AF Output Level in het Connectors-menu)")
    elif int(r.get("cat_model") or 0) in rig.MET_PKT:      # FT-817/818/857/897: geen menu voor het ontvangstniveau
        if not omhoog:                                     # Gert, 28-12: FT-818 + SCU-17, Audioverbeteringen aan 69, uit 169
            uit = T("Zet eerst in Windows Audioverbeteringen uit bij {0}. ", win_kaart(r)) if usb.WINDOWS else ""
            return (T("{0}Draai dan bij een SCU-17 de knop RX een stukje terug en doe de luistertest opnieuw, tot het goed is. "
                    "Zonder SCU-17: zet {1} lager. De volumeknop van de set doet hier niets.", uit, pc))
        return (T("De FT-817, 818, 857 en 897 geven via de DATA-aansluiting een vast niveau: de volumeknop doet niets, en er is "
                "geen menu voor. Zet {0} {1}, of draai bij een SCU-17 de knop RX {1}.", pc, richting))
    elif "yaesu" in naam or re.search(r"\bft", naam):
        set_tip = (T("op de set het niveau van de data-uitgang. Yaesu in FM (packet op 2 m/70 cm): FM OUT LEVEL, en "
                   "FM PKT PORT SELECT moet op USB staan. Op HF (DATA-USB): DATA OUT LEVEL, die mag gerust tot 100. "
                   "Andere Yaesu's: RX DATA LEVEL"))
    else:
        set_tip = T("op de set het niveau van de data- of USB-uitgang (in het menu)")
    if usb.WINDOWS:
        return (T("Begin op de set en zet daar {0} {1}. Daarna eventueel "
                "{2} {1}. Die Windows-schuif loopt "
                "niet gelijkmatig: de laatste stappen naar 100 geven een veel grotere sprong dan de eerste.",
            set_tip.removeprefix(T('op de set ')), richting, pc))
    return T("Zet {0} {1}, of {2}.", pc, richting, set_tip)


def advies_luister(piek, dbfs, r=None):
    """Drie standen: te zacht, goed, overstuurd (plus: niets en aan de harde kant)."""
    if piek < 0.5:
        return "fout", (T("Er komt (bijna) geen geluid binnen. Staat de ruisonderdrukking (squelch) even open, het volume "
                        "van de set omhoog, en klopt de geluidskaart? ") + tip_niveau(r, True))
    if piek >= 99:
        return "let", T("Het geluid is overstuurd (de piek raakt het maximum). ") + tip_niveau(r, False)
    if piek < PIEK_ZACHT:
        return "let", (T("Er komt geluid binnen, maar te zacht: Direwolf kan zo weinig decoderen. Goed is een piek van "
                       "ongeveer 30 tot 70%. ") + tip_niveau(r, True))
    if piek > PIEK_HARD:
        return "let", (T("Er komt geluid binnen, maar aan de harde kant. Goed is een piek van ongeveer 30 tot 70%. ")
                       + tip_niveau(r, False))
    return "ok", (T("Het ontvangstniveau is goed (piek tussen 20 en 80%, ideaal rond 50%). Zet de ruisonderdrukking "
                  "(squelch) daarna weer terug."))


def niveaus_uit_log(tekst):
    """Alle 'receive audio level CH0 34' van Direwolf (-a), oudste eerst."""
    return [int(x) for x in re.findall(r"receive audio levels? CH0 (\d+)", tekst or "")]


def niveau_uit_log(tekst):
    """Laatste 'receive audio level CH0 34' van Direwolf (-a), of None."""
    m = niveaus_uit_log(tekst)
    return m[-1] if m else None


# Grenzen voor het niveau dat Direwolf zelf meet (volle schaal = 200). Direwolf User Guide 7.3 noemt 30 tot 150, maar
# de demodulator van Direwolf heeft AGC: hij deelt het signaal door zijn eigen top-tot-top (demod_afsk.c, agc()), dus
# het absolute niveau doet er weinig toe zolang het niet in de ruis van de geluidskaart verdwijnt. PA7HS (FT-991A,
# 21-12) gebruikt Windows-opname 60 voor al zijn andere software; dat gaf 26 en dus 'te zacht'. Niemand moet voor
# AX25Chat andere standen kiezen dan voor de rest: vanaf 10 heet het goed.
NIVEAU_ZACHT = 10
NIVEAU_HARD = 150
NIVEAU_VOL = 190
# Op HF (USB-D) is er geen squelch: de luistertest meet dan bandruis, en die is veel zachter dan een station, dat door
# de AGC van de set naar een vast niveau wordt getild. PA7HS (FT-991A, 14,102, Windows 60, DATA OUT LEVEL 50, 21-12):
# 5 tot 9. Op 2 m met dezelfde Windows-stand 31-33. Daarom op HF lagere grenzen.
HF_NIVEAU_NIETS = 2
HF_NIVEAU_ZACHT = 4


def _op_hf():
    try:
        return rig.is_hf(rig.doelfrequentie() or 0)
    except Exception:
        return False


def advies_niveau(niveau, r=None, metingen=None, seconden=20):
    """Advies bij het ontvangstniveau dat Direwolf zelf meet (ruis met de squelch open: 30-150 is goed)."""
    if niveau is None:
        return "fout", (T("Direwolf gaf binnen {0} seconden geen geluidsniveau door. Probeer het nog een keer; lukt "
                        "het weer niet, kijk dan bij Status → Log van Direwolf of Direwolf draait en de geluidskaart kan "
                        "openen.", seconden))
    wat = f"Ontvangstniveau {niveau}"
    if metingen and len(metingen) > 1:
        wat += T(" (het midden van {0} metingen: {1})", len(metingen), ', '.join(str(x) for x in metingen))
    if _op_hf():
        if niveau < HF_NIVEAU_NIETS:
            return "fout", (T("{0}: er komt (bijna) geen geluid binnen. Klopt de geluidskaart en staat de set aan? ", wat)
                            + tip_niveau(r, True))
        if niveau < HF_NIVEAU_ZACHT:
            return "let", T("{0}: zelfs voor HF erg zacht. ", wat) + tip_niveau(r, True)
        if niveau >= NIVEAU_VOL:
            return "let", T("{0}: overstuurd (het maximum is ongeveer 200). ", wat) + tip_niveau(r, False)
        return "ok", (T("{0}: goed voor HF. Op HF is er geen squelch: de luistertest meet de bandruis, en die is veel "
                      "zachter dan een station, dat de set met zijn AGC naar een vast niveau tilt. Een laag getal is "
                      "hier dus normaal; laat je standen zoals ze voor je andere software goed zijn. Bij Gehoorde "
                      "stations zie je welke pakketten echt binnenkomen.", wat))
    if niveau < 5:
        windows = (T("Kijk eerst in Windows bij Instellingen, Systeem, Geluid, Invoer, {0}: staat het volume "
                   "hoog genoeg en staan Audioverbeteringen uit? Kijk ook of bureaublad-apps de microfoon mogen "
                   "gebruiken (Privacy en beveiliging, Microfoon). ", win_kaart(r))) if usb.WINDOWS else ""
        return "fout", (T("{0}: er komt (bijna) geen geluid binnen. {1}Klopt de geluidskaart, staat de "
                        "set aan en is de ruisonderdrukking (squelch) even open? ", wat, windows) + tip_niveau(r, True))
    if niveau < NIVEAU_ZACHT:
        return "let", (T("{0}: te zacht. Met de squelch open is {1} tot {2} goed. ", wat, NIVEAU_ZACHT, NIVEAU_HARD)
                       + tip_niveau(r, True))
    if niveau >= NIVEAU_VOL:
        return "let", T("{0}: overstuurd (het maximum is ongeveer 200). ", wat) + tip_niveau(r, False)
    if niveau > NIVEAU_HARD:
        return "let", T("{0}: aan de harde kant; {1} tot {2} is goed. ", wat, NIVEAU_ZACHT, NIVEAU_HARD) + tip_niveau(r, False)
    return "ok", (T("{0}: goed (met de squelch open is {1} tot {2} goed; Direwolf regelt zelf bij, "
                  "dus werkt een stand voor je andere software, laat hem dan zo). Zet de ruisonderdrukking (squelch) "
                  "daarna weer terug. Bij Gehoorde stations zie je straks welke pakketten echt binnenkomen.",
        wat, NIVEAU_ZACHT, NIVEAU_HARD))


def midden(getallen):
    """Mediaan (bij een even aantal: de lagere van de twee middelste), zodat één storingspiek niet telt."""
    g = sorted(getallen)
    return g[(len(g) - 1) // 2]


class Uitslag(str):
    """Tekst van de luistertest (de lange uitleg), met daarbij een kop van één regel, wat goed is en de stappen (html)."""
    kop = bereik = ""
    stappen = ()


def _stap_set(r, omhoog):
    """Wat je op de set zelf doet, in één regel; '' als er op de set niets te regelen is. De uitleg staat in tip_niveau."""
    naam = f"{r.get('set_naam') or ''} {r.get('set_type') or ''}".lower()
    richting = T("hoger") if omhoog else T("lager")
    if set_zonder_cat(r):
        if re.search(r"\bftm-?\d", naam):
            return T("Meet met de squelch open of met een echt signaal.") if omhoog else ""
        if omhoog and ("motorola" in naam or re.search(r"\b(gm|dm|cm)-?\d", naam)):
            return T("Druk tijdens de luistertest op de Monitor-knop van de set.")
        return (T("Draai de volumeknop van de set iets {0} "
                "<small>(bij een data-aansluiting achterop doet die niets)</small>.",
            T('open') if omhoog else T('terug')))
    if int(r.get("cat_model") or 0) in rig.MET_PKT:
        return T("Draai bij een SCU-17 de knop RX iets {0}.", richting)
    if "icom" in naam or re.search(r"\bic-?\d", naam):
        return T("Zet op de set <b>AF Output Level</b> van de USB-uitgang {0}.", richting)
    if "yaesu" in naam or re.search(r"\bft", naam):
        return T("Zet op de set <b>{0} OUT LEVEL</b> {1}.", 'DATA' if _op_hf() else 'FM', richting)
    return T("Zet op de set het niveau van de USB-uitgang {0}.", richting)


def vat_samen(soort, tekst, r, waarde, laag, hoog, vol, win=None):
    """De lange uitslag met een kop en stappen erbij. waarde: niveau van Direwolf (Windows) of piek in % (Linux, Pi).
    Geeft (soort, Uitslag). Staan Audioverbeteringen in Windows aan, dan zegt het niveau niets (Gert, 30-12, DigiRig: aan 0,
    uit overstuurd): dan alleen vragen om die uit te zetten. Is het niveau goed, dan houdt dat niemand tegen."""
    r, u = r or {}, Uitslag(tekst)
    if waarde is None:
        return soort, u                                      # er is niets gemeten: de tekst zegt wat er mis is
    eenheid = "" if win is not None else "%"
    u.bereik = T("goed is {0} tot {1}{2}", laag, hoog, eenheid) if hoog else T("goed is {0} of meer", laag)
    if soort == "ok":
        u.kop = T("Goed: ") + f"{waarde:g}{eenheid}"
        u.stappen = () if _op_hf() else (T("Zet de squelch weer terug."),)
        return soort, u
    omhoog = waarde < laag
    u.kop = f"{T('Bijna geen geluid') if soort == 'fout' else T('Te zacht') if omhoog else T('Overstuurd') if waarde >= vol else T('Te hard')}: {waarde:g}{eenheid}"
    opnieuw = T("Doe de luistertest opnieuw.")
    kaart = e(r.get("geluidskaart") or T("de geluidskaart van de set"))
    stappen = []
    if win is not None:
        if win["microfoon"] is False:
            stappen.append(T("Sta in Windows toe dat <b>bureaublad-apps de microfoon</b> gebruiken."))
        if win["invoer"] in ("aan", "standaard"):
            u.kop = T("Zet eerst Audioverbeteringen uit (niveau {0:g})", waarde)
            u.bereik = T("zolang die aanstaan, zegt het niveau niets")
            hoe = T("staan nu <b>aan</b>") if win["invoer"] == "aan" else T("staan op de standaard van Windows, en dat is meestal aan")
            stappen += [T("Klik hieronder op <b>Geluid in Windows openen</b>."),
                        T("Zet <b>Audioverbeteringen</b> op Uit. Die {0}.<br><small>Zie je alleen het scherm Geluid? Klik dan eerst bij Invoer op "
                        "{1}.</small>", hoe, kaart), opnieuw]
            u.stappen = tuple(stappen)
            return soort, u
        if win["invoer"] is None:
            stappen.append(T("Kijk in Windows bij Geluid, Invoer, {0}: <b>Audioverbeteringen</b> moeten uit staan.", kaart))
    if soort == "fout":
        stappen.append(T("Staat de set aan") + ("?" if _op_hf() else T(" en de squelch open?")))
    stappen.append(_stap_set(r, omhoog))
    richting = T("hoger") if omhoog else T("lager")
    if win is not None:
        nu = T(" Dat staat nu op <b>{0}</b>.", win['volume']) if win["volume"] is not None else ""
        if not (omhoog and win["volume"] == 100):
            stappen.append(T("Zet het invoervolume in Windows {0}.{1}", richting, nu))
    elif "ontvang" in mixer(r.get("geluidskaart")):
        stappen.append(T("Zet de schuif Ontvangstniveau hieronder {0}.", richting))
    if win is not None and win["invoer"] == "geen":          # niets gevonden: geen waarschuwing, wel een tip achteraan
        stappen.append(T("Zie je in Windows bij deze microfoon <i>Audioverbeteringen</i> staan? Zet ze dan uit."))
    u.stappen = tuple(x for x in stappen if x) + (opnieuw,)
    return soort, u


DW_OPSTART = 15       # zo lang mag Direwolf na het kiezen van een set nog aan het starten zijn


def kaart_niet_gevonden(log):
    """Windows: vindt Direwolf de naam van de geluidskaart niet, dan neemt hij zonder te stoppen het standaardapparaat
    van Windows. Geeft de naam die hij niet vond (sinds de laatste start), of ''."""
    m = re.search(r'"([^"\n]+)" doesn\'t match any of the input devices', (log or "").rsplit("[AX25Chat] gestart", 1)[-1])
    return m.group(1) if m else ""


def kaart_in_gebruik(log):
    """Windows: het geluidsapparaat waar Direwolf sinds de laatste start naar luistert (de regel met * in zijn lijst), of ''."""
    m = re.search(r"Available audio input devices[^\n]*\n(?:(?!Available audio output).*\n)*?.*\*\s+\d+: (.+)",
                  (log or "").rsplit("[AX25Chat] gestart", 1)[-1])
    return re.sub(r"\s+\(channel.*", "", m.group(1)).strip() if m else ""


def luistertest_direwolf(seconden=20, r=None, aantal=3):
    """Windows (geen arecord): Direwolf draait met -a 5 en meldt elke 5 s het niveau. Wacht op `aantal` meldingen
    en neem het midden: één meting van ruis springt flink (QSB, storingspieken op HF)."""
    eind = time.time() + DW_OPSTART
    while dienst_status(DW) == "activating" and time.time() < eind:      # net een andere set gekozen
        time.sleep(0.5)
    if dienst_status(DW) != "active":
        return "fout", T("Direwolf draait niet. Kies de geluidskaart en sla op."), None, None
    begin = time.strftime("%Y-%m-%d %H:%M:%S")
    eind = time.time() + seconden
    metingen = []
    while time.time() < eind and len(metingen) < aantal:
        time.sleep(1)
        metingen = niveaus_uit_log(systeem.logboek(DW, sinds=begin))[:aantal]
    log = systeem.logboek(DW, regels=2000)
    weg = kaart_niet_gevonden(log)
    if weg:
        return "fout", (T("Direwolf kan de geluidskaart {0} niet vinden en luistert nu naar het standaardapparaat van "
                        "Windows. Zit de USB-kabel erin en staat de set aan? Doe daarna Zoek mijn set opnieuw.",
            weg)), None, None
    niveau = midden(metingen) if metingen else None
    soort, tekst = advies_niveau(niveau, r, metingen, seconden)
    kaart = kaart_in_gebruik(log)
    if soort == "fout" and kaart:             # dan is meteen te zien of het aan de keuze van de kaart ligt
        tekst += T(" Direwolf luistert naar: {0}.", kaart)
    laag, hoog = (HF_NIVEAU_ZACHT, None) if _op_hf() else (NIVEAU_ZACHT, NIVEAU_HARD)
    soort, tekst = vat_samen(soort, tekst, r, niveau, laag, hoog, NIVEAU_VOL, wingeluid.lees((r or {}).get("geluidskaart")))
    return soort, tekst, None, None


@een_tegelijk
def luistertest(r=None, seconden=5):
    """Direwolf even stoppen (die houdt de geluidskaart bezet), opnemen, meten, Direwolf weer starten.
    Geeft (soort, tekst, piek, dbfs)."""
    r = r or instellingen()
    kaart = r.get("geluidskaart")
    if not kaart:
        return "fout", T("Kies eerst de geluidskaart van de set."), None, None
    if usb.WINDOWS:
        stand = herstel_kaart()
        if stand == "hersteld" or stand == "goed" and kaart_niet_gevonden(systeem.logboek(DW, regels=2000)):
            dienst("restart", DW)
            r = instellingen()
        uitslag = luistertest_direwolf(r=r)
        if uitslag[0] == "ok" and r.get("kaart_was"):      # ook met Audioverbeteringen aan kan het niveau goed zijn
            tekst = Uitslag(T("{0} Let op: Windows noemt deze geluidskaart nu {1} (eerst "
                            "{2}). Kijk of Audioverbeteringen daar weer uit staan.",
                uitslag[1], r['geluidskaart'], r.pop('kaart_was')))
            tekst.__dict__.update(getattr(uitslag[1], "__dict__", {}))
            uitslag = ("ok", tekst) + tuple(uitslag[2:])
            schrijf(RADIO_FILE, r)
        return uitslag
    dienst("stop", DW)
    try:
        data, fout = systeem.neem_op(kaart, seconden)
    finally:
        dienst("start", DW)
    if not data:
        return "fout", T("Opnemen lukte niet ({0}). Klopt de geluidskaart?", fout[:200] or T('geen geluid')), None, None
    piek, dbfs = meet_geluid(data)
    soort, tekst = vat_samen(*advies_luister(piek, dbfs, r), r, piek, PIEK_ZACHT, PIEK_HARD, 99)
    return soort, tekst, piek, dbfs


# ---------------------------------------------------------------------------
# Testuitzending (overgenomen uit Noodnet)
# ---------------------------------------------------------------------------

def testuitzending(roepnaam, lang=False, wacht=None):
    """Laat Direwolf een kort testbericht uitzenden (test PTT en geluid in één keer). Geeft (gelukt, [regels])."""
    import socket
    import ax25chat_ax25 as ax25
    if not roepnaam or roepnaam.upper().startswith("N0CALL"):
        return False, [T("Stel eerst je eigen roepnaam in (onderdeel Station).")]
    if rig.zend_verbod():
        return False, [rig.zend_verbod()]
    if dienst_status(DW) != "active":
        return False, [T("Direwolf draait niet. Kies de geluidskaart en sla op.")]
    tekst = T("AX25Chat test {0}", roepnaam.upper())
    frames = [tekst] if not lang else [f"{tekst} ({i}/4) " + "-" * 150 for i in range(1, 5)]
    begin = time.time()
    try:
        with socket.create_connection(ax25.DIREWOLF, timeout=5) as s:
            for t in frames:
                s.sendall(ax25.kiss_encode(ax25.ax25_ui(roepnaam, "TEST", t)))
            time.sleep(0.5)
    except (OSError, ValueError) as fout:
        return False, [T("Geen verbinding met Direwolf (poort 8001): {0}", fout)]
    time.sleep(wacht if wacht is not None else (7 if lang else 3))
    log = systeem.logboek(DW, sinds=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(begin - 1)))
    regels = [x.strip() for x in log.splitlines() if ">TEST" in x or "PTT" in x or "rror" in x]
    return True, regels[-8:]


# ---------------------------------------------------------------------------
# PTT-test: de set even laten zenden, zonder of met toon
# ---------------------------------------------------------------------------
#
# Direwolf kan dit zelf (-x p: alleen PTT, -x a: PTT met de twee packettonen). Zo gaat de test langs precies dezelfde PTT en
# geluidskaart als een echt bericht. De gewone Direwolf houdt de poort bezet en stopt dus even. Drie dingen zorgen dat de set
# weer stopt: Direwolf wordt na de tijd gestopt (de poort gaat dicht), bij CAT gaat er PTT uit naar rigctld, en de gewone
# Direwolf zet bij het starten PTT uit. Valt AX25Chat zelf uit, dan stopt Direwolf na 60 seconden vanzelf.

PTT_SECONDEN = {"ptt": 2, "toon": 5}
PTT_CONF = os.path.join(MAP, "direwolf-ptt.conf")
PTT_BEGIN = 2          # zo lang wachten we hooguit op de melding van Direwolf dat hij zendt


def _ptt_start(cmd):
    return subprocess.Popen(cmd, cwd=MAP, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _ptt_stop(p):
    """Direwolf stoppen. Buiten Windows met Ctrl-C: dan zet hij PTT zelf nog uit."""
    if p.poll() is None and not usb.WINDOWS:
        p.send_signal(signal.SIGINT)
        try:
            p.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
    if p.poll() is None:
        p.kill()
    p.wait(timeout=5)


@een_tegelijk
def ptt_test(roepnaam, soort, akkoord):
    """Laat de set PTT_SECONDEN[soort] zenden: 'ptt' zonder geluid, 'toon' met de packettonen. Geeft (gelukt, tekst)."""
    r = instellingen()
    if soort not in PTT_SECONDEN:
        return False, T("Onbekende test.")
    if not akkoord:
        return False, T("Niet gezonden: zet eerst het vinkje.")
    if not roepnaam or roepnaam.upper().startswith("N0CALL"):
        return False, T("Stel eerst je eigen roepnaam in (tabblad Radio, onderdeel Station).")
    if rig.zend_verbod():
        return False, rig.zend_verbod()
    if not r.get("geluidskaart"):
        return False, T("Kies eerst de geluidskaart van de set en sla op.")
    if r.get("ptt_methode") == "VOX" and soort == "ptt":
        return False, T("Met VOX zendt de set alleen als er geluid is. Gebruik PTT met toon.")
    if r.get("ptt_methode") in PTT_LIJN and not r.get("ptt_poort"):
        return False, T("Kies eerst de PTT-poort en sla op.")
    if rig.cat_actief(r) and dienst_status(RIGD) != "active":
        return False, T("De CAT-besturing (rigctld) draait niet. Staat de set aan?")
    # De tonen bestaan niet bij 9600 baud; daar test 1200 dezelfde PTT en geluidskaart
    conf = direwolf_tekst(roepnaam, dict(r, modem="300" if modem(r) == 300 else "1200"))
    regels, zendt, p = [], threading.Event(), None
    _uit_ok, fout = dienst("stop", DW)
    if not _uit_ok:
        return False, T("Direwolf stoppen lukte niet: {0}", fout)
    try:
        with open(PTT_CONF, "w", encoding="utf-8") as f:
            f.write(conf)
        p = _ptt_start([DIREWOLF, "-c", PTT_CONF, "-t", "0", "-x", "p" if soort == "ptt" else "a"])

        def lees_mee():
            for regel in iter(p.stdout.readline, b""):
                regels.append(regel.decode("utf-8", errors="replace").strip())
                if "Press control-C" in regels[-1]:
                    zendt.set()
        lezer = threading.Thread(target=lees_mee, daemon=True)
        lezer.start()
        eind = time.time() + PTT_BEGIN
        while not zendt.is_set() and p.poll() is None and time.time() < eind:
            time.sleep(0.05)
        eind = time.time() + PTT_SECONDEN[soort]
        while p.poll() is None and time.time() < eind:
            time.sleep(0.05)
        vroeg = p.poll() is not None
    except OSError as f:
        return False, T("Direwolf starten lukte niet: {0}", f)
    finally:
        if p:
            _ptt_stop(p)
        if rig.cat_actief(r):
            rig.opdracht("T 0")
        dienst("start", DW)
        try:
            os.remove(PTT_CONF)
        except OSError:
            pass
    lezer.join(timeout=2)
    print(f"PTT-test ({soort}): {'gestopt voor de tijd' if vroeg else 'klaar'}", flush=True)
    if vroeg:
        reden = " · ".join([x for x in regels if x and re.search(r"error|can't|could not|invalid|cannot", x, re.I)][:3] or
                           [x for x in regels if x][-2:])
        return False, T("Direwolf stopte voor de tijd, dus de test is niet goed gegaan: {0}", reden or T('geen uitleg'))
    eind = time.time() + DW_OPSTART
    while dienst_status(DW) == "activating" and time.time() < eind:
        time.sleep(0.2)
    let = "" if dienst_status(DW) == "active" else T(" Let op: Direwolf is niet opnieuw gestart, kijk op het tabblad Status.")
    wat = T("2 seconden PTT zonder toon") if soort == "ptt" else T("5 seconden PTT met toon")
    return True, (T("AX25Chat gaf {0} en heeft de PTT weer uitgezet. Ging de set zenden, en is hij gestopt? "
                  "Zendt hij nog, zet hem dan uit.{1}", wat, let))


def html_ptt(verborgen, r, uitslag=None):
    """Blok onder Handmatig instellen: PTT en PTT met toon. Na een gelukte test blijft het vinkje staan voor de volgende."""
    meld = f'<div class="melding {"ok" if uitslag[0] else "fout"}">{e(uitslag[1])}</div>' if uitslag else ""
    vox = r.get("ptt_methode") == "VOX"
    return T("""<section id="ptt" style="margin-top:10px"><h3 style="margin-top:0">PTT testen</h3>{0}
<p class="uitleg">Zo zie je of het aan de PTT of aan het geluid ligt. Dit gaat met de opgeslagen instellingen, dus sla wijzigingen
hierboven eerst op. De set stopt vanzelf. AX25Chat zendt hierbij geen roepnaam; dat doet wel de testuitzending in stap 4.</p>
<form method="post" action="/ptttest" data-bezig="De set zendt zo even">{1}
<label style="font-weight:400"><input type="checkbox" name="akkoord" value="1" required{2}> De set staat op een vrije amateurfrequentie
(niet op 144,800, daar zit APRS), op laag vermogen en met een antenne of dummyload</label>
<div class="balk"><button type="submit" name="soort" value="ptt" class="licht"{3}>PTT (2 s)</button>
<button type="submit" name="soort" value="toon" class="licht">PTT met toon (5 s)</button></div>
{4}</form></section>""",
        meld, verborgen, " checked" if uitslag and uitslag[0] else "", " disabled" if vox else "",
        T("<p class='uitleg'>Met VOX zendt de set alleen als er geluid is, dus hier werkt alleen PTT met toon.</p>") if vox else "")


# ---------------------------------------------------------------------------
# Zoek mijn set
# ---------------------------------------------------------------------------

def voorstellen(groepen, gevonden, meld=()):
    """Per USB-groep een voorstel voor de instellingen. gevonden: [(pad, model, baud, hz[, handshake])] van rig.zoek.
    meld: de meldingen van rig.zoek (daar staat in of een poort bezet was door een ander programma)."""
    uit = []
    for g in groepen:
        cat = next((x for x in gevonden if x[0] in [p for p, _ in g["poorten"]]), None)
        basis = {"geluidskaart": g["kaart"], "ptt_poort": "", "cat_model": 0, "cat_poort": "", "cat_baud": 0,
                 "cat_handshake": ""}
        bezet = [m for m in meld if any(m.startswith(p + " ") for p, _ in g["poorten"])]
        if cat:
            pad, model, baud, hz = cat[:4]
            handshake = cat[4] if len(cat) > 4 else ""
            hf = rig.is_hf(hz) or model in rig.ALLEEN_HF
            v = dict(basis, set_naam=rig.MODEL_NAAM.get(model, g["naam"]), ptt_methode="CAT", cat_model=model,
                     cat_poort=pad, cat_baud=baud, cat_mode="PKTUSB" if hf else "PKTFM", modem="300" if hf else "1200",
                     cat_handshake=handshake,
                     _uitleg=T("CAT gevonden op {0} baud, de set staat op {1}.", baud, rig.mhz(hz))
                     + (T(" Dat lukte alleen zonder handshake (RTS aan); zo wordt hij ook gebruikt.") if handshake else ""))
            _pas_setprofiel_toe(v, g, pad, model, baud, handshake)
            if systeem.ZOEK_NIEUW and model in rig.MET_PKT:
                v["_familie"] = True                      # FT-817, 818, 857 en 897 antwoorden gelijk: vragen welke het is
            if model in rig.ALLEEN_HF:
                v["_uitleg"] += (T(" De {0} heeft geen 2 m: gebruik hem op HF (300 baud), "
                                 "en voor APRS het baken op HF (30 m).", rig.MODEL_NAAM[model]))
            if usb.WINDOWS and not dw_heeft_hamlib():     # oude Direwolf voor Windows: geen PTT via CAT
                ander = next((p for p, _ in g["poorten"] if p != pad), "")
                v["ptt_poort"] = ander
                v["_uitleg"] += (T(" Op Windows gaat zenden via RTS op {0}: zet in het menu van de set USB SEND op "
                                 "de tweede USB-poort (RTS).", ander) if ander else
                                 T(" Op Windows kan zenden via CAT nog niet: zet de set op VOX (DATA VOX)."))
        elif g["soort"] == "digirig":
            v = dict(basis, set_naam="DigiRig", ptt_methode="RTS", ptt_poort=usb.ptt_poort(g), modem="1200",
                     aansluiting="digirig",
                     _uitleg=T("DigiRig: PTT via RTS, geen CAT. Stel de frequentie (het kanaal) op de set zelf in."))
        elif g["soort"] == "aioc":
            v = dict(basis, set_naam="AIOC", ptt_methode="AIOC", ptt_poort=usb.ptt_poort(g), modem="1200", aansluiting="anders",
                     _uitleg=T("AIOC (All-In-One-Cable): geluid en PTT voor een portofoon, geen CAT. Stel de frequentie (het "
                             "kanaal) op de set zelf in. Begin met weinig vermogen."))
        elif g["soort"] in ("icom", "yaesu"):
            v = dict(basis, set_naam=g["naam"], ptt_methode="RTS", ptt_poort=usb.ptt_poort(g), modem="auto",
                     _tips=_tips_groep(g),
                     _uitleg=(" ".join(bezet) + T(" Voorstel tot dan: alleen PTT via RTS, zonder CAT (de set springt "
                              "dan niet vanzelf naar een andere frequentie). Zoek daarna opnieuw.")) if bezet else
                     T("De set is herkend, maar antwoordt niet op CAT. Staat hij aan? Voorstel: PTT via RTS. "
                     "Zoek later nog eens om CAT te gebruiken.") + (
                         T(" Yaesu: kijk ook naar de CAT-snelheid (FT-991A menu 031, FTDX3000 menu 038) en bij de "
                         "FTDX3000 menu 037 CAT SELECT = USB.") if g["soort"] == "yaesu" else ""))
        elif g["soort"] == "geluid":
            v = dict(basis, set_naam=g["naam"], ptt_methode="VOX", modem="1200", aansluiting="geluidskaart",
                     _uitleg=T("Alleen een USB-geluidskaart, geen PTT-aansluiting: zet VOX aan op de set."))
        else:
            continue
        if not v["geluidskaart"]:
            v["_uitleg"] += T(" Let op: geen geluidskaart bij deze poort gevonden; kies die hieronder bij Handmatig.")
        elif g.get("gegokt"):
            v["_uitleg"] += (T(" De geluidskaart ({0}) is erbij gekozen omdat het de enige USB-geluidskaart is; "
                             "Windows vertelde niet aan welk USB-hubje de poorten hangen. Klopt het niet, kies hem bij Handmatig.",
                g['kaart']))
        uit.append(v)
    # Beste eerst: met CAT gevonden, dan DigiRig, dan een herkende set zonder CAT, dan een losse geluidskaart (VOX)
    rang = {"CAT": 0, "RTS": 2, "DTR": 2, "AIOC": 1, "VOX": 3}
    uit.sort(key=lambda v: 1 if v.get("set_naam") == "DigiRig" else rang.get(v.get("ptt_methode"), 3))
    return uit


def _pas_setprofiel_toe(v, g, pad, model, baud, handshake):
    """Het voorstel aanvullen met een setprofiel (werkende instellingen van andere gebruikers, zie
    ax25chat_setprofielen): mode, modem, eventueel PTT via RTS op een vaste poort, en de tips van de set."""
    try:
        p, s = setprofielen.beste(usb.usb_kenmerk(pad), model, baud, handshake, rig.hamlib_versie())
    except Exception:
        return
    if s and s.get("tips"):
        v["_tips"] = s["tips"]
    if not p:
        return
    if p.get("cat_mode"):
        v["cat_mode"] = p["cat_mode"]
    if p.get("modem") in ("300", "1200", "9600", "auto"):
        v["modem"] = p["modem"]
    if p.get("ptt_methode") in ("RTS", "DTR") and v.get("ptt_methode") == "CAT":
        letter = p.get("ptt_letter") or ""
        poort = next((x for x, _ in g["poorten"] if letter and usb.poortletter(usb.naam(x)) == letter), "")
        if poort:
            v.update(ptt_methode=p["ptt_methode"], ptt_poort=poort)
    status = {"goedgekeurd": T("goedgekeurd"), "bevestigd": T("bevestigd")}.get(p.get("status"), p.get("status"))
    v["_uitleg"] += " " + (T("Instellingen uit een setprofiel ({0}, {1}× bevestigd).", status, p["werkt"]) if p.get("werkt") else
                           T("Instellingen uit een setprofiel ({0}).", status))
    v["_setprofiel"] = p.get("id")


def _tips_groep(g):
    """Tips van de set als precies één set uit de setprofielen bij een poort van deze groep past."""
    for x, _ in g.get("poorten", []):
        try:
            t = setprofielen.tips_voor(usb.usb_kenmerk(x))
        except Exception:
            t = ""
        if t:
            return t
    return ""


def controleer_voorstellen(vs):
    """Set controleren bij elk voorstel met CAT: menu-instellingen uitlezen (alleen lezen, zie ax25chat_setcontrole).
    Met de mode, PTT en het modem van het voorstel, want daarmee gaat AX25Chat de set gebruiken."""
    for v in vs:
        if not v.get("cat_model") or not v.get("cat_poort") or not setcontrole.kan(v["cat_model"]):
            continue
        try:
            v["_controle"] = setcontrole.controleer(v, via_rigctld=False, mode=v.get("cat_mode"))
        except Exception as fout:                 # mag Zoek mijn set nooit laten mislukken
            print(f"Set controleren lukte niet: {fout}", flush=True)


def controleer_set(r=None):
    """Knop Set controleren: via rigctld als die de set bestuurt, anders (PTT via RTS, CAT bekend) met een losse rigctl.
    De uitslag wordt bewaard (setcontrole.json) voor de strook op de chatpagina en het tabblad Set."""
    r = r or instellingen()
    uit = setcontrole.controleer(r, via_rigctld=bool(rig.cat_actief(r)))
    bewaar_controle(r, uit)
    return uit


# Laatste uitslag van Set controleren. Geldt alleen zolang de set op dezelfde manier is ingesteld: na een andere
# set, poort, PTT, modem of mode (andere frequentie) kijkt AX25Chat opnieuw.
CONTROLE_FILE = os.path.join(MAP, "setcontrole.json")


def controle_sleutel(r):
    try:
        mode = rig.doelmode(r) or r.get("cat_mode") or ""
    except Exception:
        mode = r.get("cat_mode") or ""
    return "|".join(str(x or "") for x in (r.get("cat_model"), r.get("cat_poort"), r.get("ptt_methode"),
                                           r.get("modem"), mode.upper()))


def bewaar_controle(r, uit):
    if not uit or not uit.get("kan") or not any(x.get("waarde") for x in uit.get("uitslagen", [])):
        return                                   # niets uitgelezen (set uit, poort bezet): oude uitslag laten staan
    try:
        schrijf(CONTROLE_FILE, {"sleutel": controle_sleutel(r), "tijd": time.time(), "uit": uit})
    except OSError:
        pass


def laatste_controle(r=None):
    """De bewaarde uitslag, als die bij de huidige instellingen hoort; anders None."""
    d = lees(CONTROLE_FILE) or {}
    r = r or instellingen()
    if d.get("sleutel") != controle_sleutel(r) or not isinstance(d.get("uit"), dict):
        return None
    uit = dict(d["uit"])
    uit["_tijd"] = d.get("tijd")
    return uit


def afwijkingen(uit):
    return [x for x in (uit or {}).get("uitslagen", []) if x.get("status") == "let"]


def html_setstrook(r=None):
    """Oranje strook op de chatpagina als bij de laatste controle menu-instellingen anders stonden dan aangeraden.
    'Verbergen' onthoudt in deze browser welke afwijkingen al gezien zijn; komt er iets anders bij, dan weer tonen."""
    let = afwijkingen(laatste_controle(r))
    if not let:
        return ""
    kenmerk = ";".join(f"{x.get('opdracht')}={x.get('ruw')}" for x in let)
    tekst = (T("1 menu-instelling van je set staat niet goed") if len(let) == 1 else
             T("{0} menu-instellingen van je set staan niet goed", len(let)))
    namen = ", ".join(x.get("naam", "") for x in let[:3]) + (" …" if len(let) > 3 else "")
    return (T("<div class='melding let' data-kenmerk='{0}'>{1} ({2}) · "
            "<a href='/set#set'><b>Bekijk</b></a> "
            "<button type='button' class='licht' style='margin-left:6px' onclick=\"localStorage.setItem('ax-setstrook-weg', "
            "this.parentNode.getAttribute('data-kenmerk')); this.parentNode.remove()\">Verbergen</button></div>",
        e(kenmerk), tekst, e(namen)))


# Wanneer AX25Chat vanzelf opnieuw kijkt: meteen na het starten en na andere instellingen; daarna zolang iemand de
# webpagina open heeft elke minuut als er iets afwijkt (zodat de strook verdwijnt zodra het menu goed staat) en elk
# kwartier als alles goed stond (zodat een andere preset op de set ook opvalt).
CONTROLE_OPNIEUW_LET = 60
CONTROLE_OPNIEUW_GOED = 15 * 60
_AUTO = {"sleutel": None, "tijd": 0.0}


def automatisch_controleren(r=None, iemand_kijkt=True, nu=None):
    """Het menu uitlezen via rigctld als het weer tijd is (zie hierboven). Alleen als rigctld de set bestuurt
    (anders houdt Direwolf de poort vast voor PTT). Geeft de uitslag, of None als er niet gekeken is."""
    r = r or instellingen()
    if not rig.cat_actief(r) or not setcontrole.kan(r.get("cat_model")):
        return None
    nu = time.time() if nu is None else nu
    sleutel = controle_sleutel(r)
    if sleutel == _AUTO["sleutel"]:
        if not iemand_kijkt:
            return None
        wacht = CONTROLE_OPNIEUW_LET if afwijkingen(laatste_controle(r)) else CONTROLE_OPNIEUW_GOED
        if nu - _AUTO["tijd"] < wacht:
            return None
    _AUTO.update(sleutel=sleutel, tijd=nu)
    uit = controleer_set(r)
    print("Set automatisch gecontroleerd: " + setcontrole.samenvatting(uit), flush=True)
    return uit


def html_controle(uit):
    """De uitslag van Set controleren: een melding en per menu-instelling de waarde, met uitleg waar iets anders staat."""
    if not uit:
        return ""
    if not uit.get("kan"):
        return f"<div class='melding let'>{e(uit.get('fout') or '')}</div>"
    let = any(x["status"] == "let" for x in uit["uitslagen"])
    goed = any(x["status"] == "goed" for x in uit["uitslagen"])
    soort = "let" if let or not goed else "ok"
    teken = {"goed": "✓", "let": "⚠", "info": "·", "onbekend": "?"}
    rijen = ""
    for x in uit["uitslagen"]:
        uitleg = ""
        if x["status"] in ("let", "onbekend", "info") and x["uitleg"]:
            uitleg = f"<br><small>{e(T(x['uitleg']))}</small>"
        aangeraden = T(" <small>(aangeraden: {0})</small>", e(x["goed"])) if x["goed"] and x["status"] == "let" else ""
        rijen += (f"<tr><td>{teken.get(x['status'], '')}</td><td><b>{e(x['naam'])}</b>{uitleg}</td>"
                  f"<td class='mono'>{e(x['waarde'] or T('geen antwoord'))}{aangeraden}</td></tr>")
    fout = f"<p class='uitleg'>{e(uit['fout'])}</p>" if uit.get("fout") else ""
    return (T("<div class='melding {0}'><b>Menu van de set:</b> {1} "
            "<small>AX25Chat leest alleen; verander het zelf in het menu van de set.</small></div>{2}"
            "<table class='controle'>{3}</table>", soort, e(setcontrole.samenvatting(uit)), fout, rijen))


ZOEKLOG = os.path.join(systeem.LOGMAP, "zoeklog.txt")
MAKER_EMAIL = "ieddev@gmail.com"          # staat ook in Over (ax25chat_over.py)


def zoek_mijn_set(roepnaam, versie=""):
    """Inventaris + CAT proberen. Geeft (voorstellen, [meldingen]). Schrijft ook het zoeklog (ZOEKLOG)."""
    begin = time.time()
    _ZOEKT.set()
    proeven, gevonden, meld, groepen, vs = [], [], [], [], []
    try:
        rig.zoekstand(T("Kijken wat er via USB aan hangt"))
        groepen = usb.inventaris()
        if not groepen:
            meld = [T("Geen USB-geluidskaart of USB-serieel apparaat gevonden. Is de set (of DigiRig) aangesloten en aan?")]
            return [], meld
        poorten = [x for g in groepen for x in usb.cat_poorten(g)]
        if setprofielen.aan():                       # ook zonder CAT: daar komen de sets voor een DigiRig uit de lijst
            rig.zoekstand(T("Werkende instellingen van anderen ophalen"))
            setprofielen.bijwerken(timeout=4)          # geen internet: binnen een paar seconden door met de bewaarde lijst
        if poorten:
            r = instellingen()
            rig.zoekstand(T("Direwolf even stoppen"))
            # poorten vrijmaken: rigctld laten wachten en Direwolf zonder PTT starten
            if os.path.exists(rig.ENV_FILE):
                os.replace(rig.ENV_FILE, rig.ENV_FILE + ".zoek")
            maak_direwolf(roepnaam, dict(r, ptt_methode="VOX", ptt_poort=""))
            dienst("restart", RIGD)
            dienst("restart", DW)
            time.sleep(2)
            try:
                # Losse seriële poort (geen geluidskaart, geen herkende set): als laatste, en niet als er al een set is
                los = [p for g in groepen if not g["kaart"] for p, s in usb.cat_poorten(g) if s == "serieel"]
                gevonden, meld = rig.zoek(poorten, proeven=proeven, los=los,
                                          samen=[[p for p, _ in g["poorten"]] for g in groepen])
                vs = voorstellen(groepen, gevonden, meld)
                rig.zoekstand(T("Menu-instellingen van de set nakijken"), [rig.MODEL_NAAM.get(x[1], str(x[1])) for x in gevonden])
                controleer_voorstellen(vs)          # nu de poort nog vrij is (rigctld wacht)
            finally:
                if os.path.exists(rig.ENV_FILE + ".zoek"):
                    os.replace(rig.ENV_FILE + ".zoek", rig.ENV_FILE)
                maak_direwolf(roepnaam, r)
                _ZOEKT.clear()                      # vanaf hier mag herstel_kaart() weer
                dienst("restart", RIGD)
                dienst("restart", DW)
        if not poorten:
            vs = voorstellen(groepen, gevonden, meld)
        return vs, meld
    finally:
        _ZOEKT.clear()
        rig.zoekstand(T("Bijna klaar"), rig.ZOEKSTAND["gevonden"])
        try:
            schrijf_zoeklog(zoeklog_tekst(groepen, proeven, gevonden, meld, vs, versie, time.time() - begin))
        except Exception as fout:                 # het zoeklog mag Zoek mijn set nooit laten mislukken
            print(f"Zoeklog schrijven lukte niet: {fout}", flush=True)


def _versie_van(cmd):
    try:
        regels = systeem.uit(cmd, timeout=5).strip().splitlines()
    except Exception:
        regels = []
    return regels[0].strip() if regels else "niet gevonden"


def zoeklog_tekst(groepen, proeven, gevonden, meld, vs, versie="", seconden=0.0):
    """Het zoeklog als platte tekst: systeem, USB-apparaten, elke CAT-poging en de uitkomst."""
    import platform
    import ax25chat_over as over
    r = instellingen()
    regels = ["AX25Chat - zoeklog van Zoek mijn set",
              f"Datum:        {time.strftime('%Y-%m-%d %H:%M:%S')} (duurde {seconden:.0f} s)",
              f"AX25Chat:     versie {versie or 'onbekend'} op {over.soort_tekst()}",
              f"Systeem:      {platform.platform()} · Python {platform.python_version()}",
              f"Hamlib:       {_versie_van([rig.RIGCTL, '--version'])} ({rig.RIGCTL})",
              f"Zoekcode:     {systeem.zoekcode_tekst()}",
              f"Direwolf:     {DIREWOLF}" + ("" if dw_heeft_hamlib() else " (zonder Hamlib: geen PTT via CAT)"),
              f"Setprofielen: {setprofielen.omschrijving()}"
              + (f" · {setprofielen.LAATSTE['tekst']}" if setprofielen.LAATSTE.get("tekst") else ""),
              f"Nu ingesteld: {r.get('set_naam') or '-'} · PTT {r.get('ptt_methode') or '-'}"
              + (f" · CAT model {r.get('cat_model')} op {r.get('cat_poort')} {r.get('cat_baud')} baud"
                 if r.get("ptt_methode") == "CAT" else ""),
              "", "== USB-apparaten =="]
    try:
        regels += usb.zoeklog_regels()
    except Exception as fout:
        regels.append(f"Opvragen lukte niet: {fout}")
    if not usb.WINDOWS and _versie_van(["lsusb", "--version"]) != "niet gevonden":
        regels += ["", "lsusb:"] + ["  " + x for x in systeem.uit(["lsusb"], timeout=5).strip().splitlines()]
    regels += ["", "== Gegroepeerd per USB-hubje =="]
    if not groepen:
        regels.append("Geen enkele set, DigiRig of USB-geluidskaart gevonden.")
    for g in groepen:
        regels.append(f"{g['naam']} (soort {g['soort']}): geluidskaart {g['kaart'] or '-'}"
                      f"{' (' + g['kaart_tekst'] + ')' if g['kaart_tekst'] else ''}, hub {g['hub'] or '-'}"
                      + (" (hub onbekend: geluidskaart erbij gegokt)" if g.get("gegokt") else ""))
        for p, soort in g["poorten"]:
            kand = rig.kandidaten(usb.naam(p), soort)
            regels.append(f"  {soort:8} {usb.korte_naam(p)}")
            regels.append(f"           CAT proberen: " + (", ".join(rig.zoeknaam(m) or str(m) for m in kand) or "nee")
                          + (f" (geen radio: {usb.geen_radio(p)})" if soort == "overig" else ""))
            if kand:
                try:
                    sp = setprofielen.rondes(usb.usb_kenmerk(p), rig.hamlib_versie())
                except Exception:
                    sp = []
                regels.append(f"           USB-kenmerk: {usb.usb_kenmerk(p) or '-'}")
                regels.append("           setprofielen eerst: " + (", ".join(
                    f"{rig.MODEL_NAAM.get(m, str(m))} {b}" + (" zonder handshake" if h else "") for m, b, h in sp) or "geen"))
    regels += ["", "== CAT-pogingen (rigctl ... f) =="]
    if not proeven:
        regels.append("Geen: er was geen poort om CAT op te proberen.")
    for x in proeven:
        model = f"{x['model']} {rig.zoeknaam(x['model'])}".strip() if x["model"] else "-"
        regels.append(f"{os.path.basename(x['pad'])} · {model} · {x['baud'] or '-'} baud · {x['seconden']} s · {x['uitleg']}")
    regels += ["", "== Uitkomst =="]
    for pad, model, baud, hz, *hs in gevonden:
        regels.append(f"CAT gevonden: {rig.MODEL_NAAM.get(model, model)} op {pad}, {baud} baud, {rig.mhz(hz)}"
                      + (" (zonder handshake, RTS aan)" if hs else ""))
    if not gevonden:
        regels.append("Geen set antwoordde op CAT.")
    for v in vs:
        regels.append(f"Voorstel: {v['set_naam']} · PTT {v['ptt_methode']} · {v.get('_uitleg', '')}")
        if v.get("_familie"):
            regels.append("  Op de pagina gevraagd: welke set is het? (FT-817, 818, 857 en 897 antwoorden gelijk)")
        if v.get("_tips"):
            regels.append("  Tips: " + " / ".join(x.strip() for x in v["_tips"].splitlines() if x.strip()))
        if v.get("_controle"):
            regels += ["  " + x for x in setcontrole.tekst_regels(v["_controle"])]
    regels += [m for m in meld]
    return "\n".join(regels) + "\n"


def schrijf_zoeklog(tekst):
    os.makedirs(os.path.dirname(ZOEKLOG), exist_ok=True)
    tmp = ZOEKLOG + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(tekst)
    os.replace(tmp, ZOEKLOG)


def lees_zoeklog():
    try:
        with open(ZOEKLOG, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def zoeklog_uitkomst(tekst):
    """(onderwerp, eerste zin) voor de mail, uit de uitkomst in het zoeklog: gevonden of niet, of de poort bezet was."""
    gevonden = re.findall(r"^CAT gevonden: (.+?) op (\S+?),", tekst, re.M)
    bezet = re.search(r"^(\S+) (?:is bezet door|is in use by|ist belegt durch)", tekst, re.M)
    if gevonden:
        wat = ", ".join(f"{naam} op {poort}" for naam, poort in gevonden)
        return (T("AX25Chat: zoeklog, set gevonden ({0})", gevonden[0][0]),
                T("Zoek mijn set heeft mijn set gevonden via CAT: {0}.", wat))
    if bezet:
        return (T("AX25Chat: Zoek mijn set, CAT-poort bezet"),
                T("Zoek mijn set vond geen set via CAT: {0} was bezet door een ander programma.", bezet.group(1)))
    if "Voorstel: " in tekst:
        return (T("AX25Chat: zoeklog, set gevonden zonder CAT"),
                T("Zoek mijn set vond mijn set, maar niet via CAT (de set antwoordde niet)."))
    return T("AX25Chat: Zoek mijn set vindt mijn set niet"), T("Zoek mijn set vindt mijn set niet.")


def zoeklog_mailto(tekst):
    """mailto-link naar de maker. Een mailto mag niet te lang zijn (Windows/mailprogramma's kappen af rond 2000 tekens):
    is het log langer, dan staat er alleen een verzoek om het (gekopieerde of opgeslagen) log erbij te doen."""
    from urllib.parse import quote
    onderwerp, uitkomst = zoeklog_uitkomst(tekst)
    inleiding = (T("Hallo Gert,\n\n{0}\nMijn set (merk, type): \nAangesloten via: \n"
                 "Wat gaat er (nog) mis: \n\n", uitkomst))
    if len(quote(tekst)) < 1500:
        body = inleiding + T("Het zoeklog:\n\n") + tekst
    else:
        body = inleiding + (T("Het zoeklog is te lang voor deze mail: plak het hieronder (knop Kopiëren in AX25Chat) "
                            "of voeg het bestand zoeklog.txt toe (knop Opslaan).\n\n"))
    return f"mailto:{MAKER_EMAIL}?subject={quote(onderwerp)}&body={quote(body)}"


def html_zoeklog(open_=False, verborgen=""):
    """Het laatste zoeklog met een formuliertje om het (net als Status → Probleem melden) via ied.nl naar de maker
    te sturen. Alleen die ene knop (Gert: anders lijkt zelf mailen een tweede stap); lukt versturen niet, dan komt
    de gebruiker op Status → Probleem melden met Opslaan als bestand en Zelf mailen. Leeg als er nog niet gezocht is."""
    import ax25chat_probleem as probleem          # hier pas: probleem gebruikt zelf ook dit bestand
    tekst = lees_zoeklog()
    if not tekst:
        return ""
    _, uitkomst = zoeklog_uitkomst(tekst)
    voorzet = T("{0}\nMijn set (merk, type): \nAangesloten via: \nWat gaat er (nog) mis: ", uitkomst)
    return T("""<details class="zoeklog"{0}><summary>Zoeklog van de laatste keer zoeken</summary>
<p class="uitleg">Wordt je set niet (goed) gevonden? Stuur dit log naar de maker van AX25Chat ({1}): vul
hieronder je set in en tik op <b>Versturen naar de maker</b>. Het zoeklog en de logboeken gaan vanzelf mee, net als bij
Status → Probleem melden. Je hebt geen mailprogramma nodig. Er staan geen wachtwoorden in.</p>
<textarea id="zoeklog" class="mono" readonly rows="14" style="width:100%;white-space:pre;font-size:12px">{2}</textarea>
<form method="post" action="/probleem" id="zoeklog-stuur" style="margin-top:10px">{3}
<input type="hidden" name="terug" value="set"><input type="hidden" name="logboek" value="1">
<label for="zoeklog-tekst">Je set en wat er misgaat</label>
<textarea id="zoeklog-tekst" class="veld" name="omschrijving" rows="5" maxlength="{4}"
 style="font-family:inherit">{5}</textarea>
<label for="zoeklog-contact">Je e-mailadres (mag leeg, dan kan de maker je niet antwoorden)</label>
<input id="zoeklog-contact" name="contact" type="email" maxlength="{6}" value="{7}" autocomplete="email">
<div class="balk"><button type="submit">Versturen naar de maker</button></div></form>
</details>""",
        ' open' if open_ else '', e(MAKER_EMAIL), e(tekst), verborgen, probleem.MAX_OMSCHRIJVING,
        e(voorzet), probleem.MAX_CONTACT, e(probleem.contact()))


VOORSTEL_VELDEN = ("set_naam", "geluidskaart", "ptt_methode", "ptt_poort", "cat_model", "cat_poort", "cat_baud",
                   "cat_mode", "cat_handshake", "modem", "aansluiting")


def html_voorstellen(vs, meld, verborgen):
    if not vs:
        return (T("<div class='melding fout'>Geen set gevonden. Staat de set aan en zit de USB-kabel erin? Bij een Icom: "
                "<i>CI-V USB Port</i> op 'Unlink from [REMOTE]' en het CI-V-adres op standaard. Lukt het niet? Stuur het "
                "<a href='#zoek'>zoeklog</a> (onder Zoek mijn set) naar de maker.</div>") +
                "".join(f"<div class='melding let'>{e(m)}</div>" for m in meld))
    rijen = ""
    for v in vs:
        vraag = html_welke_familie(v)
        velden = "".join(f"<input type='hidden' name='{k}' value='{e(str(v.get(k) or ''))}'>" for k in VOORSTEL_VELDEN
                         if not (vraag and k == "cat_model"))
        details = [T("geluidskaart {0}", v['geluidskaart'] or '?')]
        if v["ptt_methode"] == "CAT":
            details.append(f"CAT {usb.korte_naam(v['cat_poort'])}")
        elif v["ptt_methode"] in PTT_LIJN:
            details.append(T("PTT {0} op {1}", PTT_LIJN[v['ptt_methode']], usb.korte_naam(v['ptt_poort'])))
        else:
            details.append(T("PTT via VOX"))
        details.append(T("modem automatisch") if v["modem"] == "auto" else T("modem {0} baud", v["modem"]))
        leeg = T(" placeholder='leeg = de naam van je set'")
        tips = "".join(f"<li>{e(T(x.strip()))}</li>" for x in (v.get("_tips") or "").splitlines() if x.strip())
        if tips:
            tips = T("<p class='uitleg' style='margin-bottom:0'><b>Instellingen op de set</b></p><ul class='uitleg'>{0}</ul>",
                tips)
        rijen += (T("<div class='voorstel'><h3>{0}</h3><p class='uitleg'>{1}</p>"
                  "{2}{3}"
                  "<p class='mono'>{4}</p>"
                  "<form method='post' action='/set_kies' data-bezig='AX25Chat stelt de set in' style='margin:0'>{5}{6}"
                  "{7}{8}"
                  "<label>Naam voor dit profiel <small>bijv. 'UV-5R onderweg'</small></label>"
                  "<input type='text' name='profiel' value='{9}' maxlength='40'"
                  "{10}>"
                  "<div class='balk'><button type='submit'>2 Gebruiken en bewaren</button></div></form></div>",
            e(T(rig.FAMILIE_817) if vraag else v['set_naam']), e(v['_uitleg']),
            html_controle(v.get('_controle')), tips, e(' · '.join(details)), verborgen, velden,
            html_welke_set(v.get('aansluiting')), vraag, e('' if vraag else v['set_naam']),
            leeg if vraag else ''))
    return (T("<div class='melding ok'>Gevonden. Kies de set die je wilt gebruiken; hij wordt ook bewaard als profiel.</div>")
            + "".join(f"<div class='melding let'>{e(m)}</div>" for m in meld) + rijen)


def html_welke_familie(v):
    """'Welke set is het?' bij een FT-817, 818, 857 of 897: die geven via CAT hetzelfde antwoord."""
    if not v.get("_familie"):
        return ""
    opties = [(m, f"{merk} {naam}") for m, merk, naam, _ in rig.MODELLEN if m in rig.MET_PKT]
    return (T("<label>Welke set is het? <small>De FT-817, 818, 857 en 897 geven via CAT hetzelfde antwoord, dus AX25Chat "
            "kan ze niet uit elkaar houden.</small></label><select name='cat_model' required>"
            "{0}</select>", _opties(opties, '', T('- kies je set -'))))


def html_welke_set(aansluiting, set_type="", bekend=True):
    """'Welke set hangt eraan?' bij een set zonder CAT: keuzelijst uit de setprofielen plus vrij invullen. Met
    bekend=True ook de sets waarvan iemand al werkende instellingen met deze aansluiting deelde, met hun tips."""
    if aansluiting not in setprofielen.AANSLUITINGEN:
        return ""
    try:
        sets = setprofielen.sets_keuze() if setprofielen.aan() else list(setprofielen.SETS_ERBIJ)
        prof = setprofielen.zonder_cat(aansluiting) if setprofielen.aan() else []
    except Exception:
        sets, prof = list(setprofielen.SETS_ERBIJ), []
    met = sorted({setprofielen.setnaam(s) for _, s in prof}, key=str.lower)
    gekozen = (set_type or "").lower()
    optie = lambda n: f"<option value='{e(n)}'{' selected' if n.lower() == gekozen else ''}>{e(n)}</option>"
    opties = T("<option value=''>weet ik niet / staat er niet bij</option>")
    if met:
        opties += (f"<optgroup label='{T('Met werkende instellingen')}'>" + "".join(optie(n) for n in met) +
                   f"</optgroup><optgroup label='{T('Andere sets')}'>" + "".join(optie(n) for n in sets if n not in met) +
                   "</optgroup>")
    else:
        opties += "".join(optie(n) for n in sets)
    getypt = "" if any(n.lower() == gekozen for n in sets) else (set_type or "")
    uitleg = ""
    if bekend and prof:
        rijen = ""
        for p, s in prof:
            tips = "".join(f"<li>{e(T(x.strip()))}</li>" for x in (s.get("tips") or "").splitlines() if x.strip())
            rijen += (T("<li><b>{0}</b>: PTT {1}, TXDELAY "
                      "{2} ms, modem {3}"
                      "{4}</li>",
                e(setprofielen.setnaam(s)), e(p.get('ptt_methode', '')), int(p.get('txdelay_ms') or 300),
                e(p.get('modem') or T('automatisch')), f'<ul>{tips}</ul>' if tips else ''))
        uitleg = (T("<details><summary>Sets met een {0} die bij anderen werken "
                  "({1})</summary><ul class='uitleg'>{2}</ul></details>",
            e(T(setprofielen.AANSLUITINGEN[aansluiting])), len(prof), rijen))
    return (T("<label>Welke set hangt eraan? <small>AX25Chat ziet alleen de {0}, "
            "niet de set. Kies je set, dan neemt AX25Chat werkende instellingen van anderen over (als die er zijn).</small></label>"
            "<select name='set_kies'>{1}</select>"
            "<label>Of typ de naam <small>als hij er niet bij staat, bijv. 'Baofeng UV-82'</small></label>"
            "<input type='text' name='set_type' value='{2}' maxlength='60'>{3}",
        e(T(setprofielen.AANSLUITINGEN[aansluiting])), opties, e(getypt), uitleg))


def lees_welke_set(f, r):
    """De gekozen of getypte set in r['set_type'] zetten. Geeft het setprofiel voor die set (of None)."""
    naam = (f.get("set_type") or "").strip() or (f.get("set_kies") or "").strip()
    r["set_type"] = re.sub(r"\s+", " ", naam).strip()[:60]
    if r["set_type"] and r.get("aansluiting") and setprofielen.aan():
        try:
            return setprofielen.profiel_zonder_cat(r["set_type"], r["aansluiting"])
        except Exception:
            return None
    return None


def aansluiting(r):
    """Hoe een set zonder CAT aangesloten is: 'digirig', 'geluidskaart' (VOX) of 'anders' (PTT-kabel op RTS/DTR).
    '' bij CAT, of bij RTS op een Icom/Yaesu (die hebben CAT; dat profiel hoort bij Zoek mijn set)."""
    if r.get("ptt_methode") == "VOX":
        return "geluidskaart" if r.get("geluidskaart") else ""
    if r.get("ptt_methode") not in PTT_LIJN or not r.get("ptt_poort"):
        return ""
    if r["ptt_methode"] == "AIOC":
        return "anders"
    if r.get("aansluiting") in ("digirig", "anders"):
        return r["aansluiting"]
    try:
        beschrijving = next((t for _, k, t in usb.geluidskaarten() if k == r.get("geluidskaart")), "")
        soort = usb.soort_poort(r["ptt_poort"], beschrijving)
    except Exception:
        return ""
    return {"digirig": "digirig", "serieel": "anders"}.get(soort, "")


@een_tegelijk
def kies_voorstel(f):
    """Knop 'Gebruiken en bewaren' na Zoek mijn set. Geeft (fouten, waarschuwingen)."""
    r = dict(STANDAARD)
    r.update(instellingen())
    r.pop("kaart_was", None)
    r["kaart_bij_poort"] = False                 # herstel_kaart() kijkt bij het starten van Direwolf of het zo is
    for k in VOORSTEL_VELDEN:
        r[k] = (f.get(k) or "").strip()
    try:
        r["cat_model"], r["cat_baud"] = int(r["cat_model"] or 0), int(r["cat_baud"] or 0)
    except ValueError:
        return [T("Ongeldige keuze; zoek opnieuw.")], []
    if r["ptt_methode"] not in dict(METHODES):
        return [T("Ongeldige keuze; zoek opnieuw.")], []
    if r["cat_poort"] and not r["cat_model"]:
        return [T("Kies eerst welke set het is; zoek opnieuw.")], []
    if r["ptt_methode"] == "CAT" and r["cat_model"] in rig.MET_PKT and r["set_naam"] in rig.MODEL_NAAM.values():
        r["set_naam"] = rig.MODEL_NAAM[r["cat_model"]]
    if r["modem"] not in ("auto", "1200", "300", "9600"):
        r["modem"] = "auto"
    poorten = usb.seriele_poorten(vers=True)
    if r["ptt_methode"] == "CAT" and r["cat_poort"] not in poorten or \
            r["ptt_methode"] in PTT_LIJN and r["ptt_poort"] not in poorten:
        return [T("Deze poort is niet (meer) gevonden; zoek opnieuw.")], []
    if r["geluidskaart"] and r["geluidskaart"] not in [k for _, k, _ in usb.geluidskaarten()]:
        return [T("Deze geluidskaart is niet (meer) gevonden; zoek opnieuw.")], []
    if r["cat_handshake"] not in ("", "geen"):
        r["cat_handshake"] = ""
    if r["ptt_methode"] != "CAT":
        r.update(cat_model=0, cat_poort="", cat_baud=0, cat_handshake="")
    if r["aansluiting"] not in setprofielen.AANSLUITINGEN or r["ptt_methode"] == "CAT":
        r["aansluiting"] = ""
    p = lees_welke_set(f, r) if r["aansluiting"] else None
    if not r["aansluiting"]:
        r["set_type"] = ""
    if p:                                   # werkende instellingen van een ander met dezelfde set en aansluiting
        if p.get("modem") in ("auto", "300", "1200", "9600"):
            r["modem"] = p["modem"]
        try:
            r["txdelay_ms"] = max(50, min(1000, int(p.get("txdelay_ms") or r["txdelay_ms"])))
        except (TypeError, ValueError):
            pass
    fout = bewaar_profiel(f.get("profiel") or r["set_naam"], r)
    if fout:
        return [fout], []
    r["set_naam"] = re.sub(r"\s+", " ", str(f.get("profiel") or r["set_naam"])).strip()[:40]
    return pas_toe(r), []


# ---------------------------------------------------------------------------
# Handmatig opslaan en Station
# ---------------------------------------------------------------------------

@een_tegelijk
def verwerk_handmatig(f):
    """Formulier 'Handmatig instellen'. Geeft (fouten, r)."""
    r = instellingen()
    fouten = []
    r.pop("kaart_was", None)
    r["kaart_bij_poort"] = False                 # een eigen keuze niet terugdraaien, zie herstel_kaart()
    r["geluidskaart"] = (f.get("geluidskaart") or "").strip()
    r["ptt_methode"] = f.get("ptt_methode") if f.get("ptt_methode") in dict(METHODES) else "VOX"
    r["ptt_poort"] = (f.get("ptt_poort") or "").strip() if r["ptt_methode"] in PTT_LIJN else ""
    r["modem"] = f.get("modem") if f.get("modem") in ("auto", "1200", "300", "9600") else "auto"
    try:
        r["txdelay_ms"] = max(50, min(1000, int(f.get("txdelay_ms") or 300)))
    except ValueError:
        fouten.append(T("TXDELAY: vul een getal in milliseconden in (bijv. 300)."))
    if not r["geluidskaart"]:
        fouten.append(T("Kies de geluidskaart van de set."))
    if r["ptt_methode"] in PTT_LIJN and not r["ptt_poort"]:
        fouten.append(T("Kies de PTT-poort, of kies VOX."))
    if r["ptt_methode"] == "CAT":
        try:
            r["cat_model"] = int(f.get("cat_model") or 0)
            r["cat_baud"] = int(f.get("cat_baud") or 0)
            v = (f.get("cat_watt") or "").strip().replace(",", ".").lower().replace("w", "").strip()
            r["cat_watt"] = float(v) if v else None
        except ValueError:
            fouten.append(T("CAT: kies een set, en vul het vermogen in als getal (watt)."))
        r["cat_poort"] = (f.get("cat_poort") or "").strip()
        r["cat_handshake"] = "geen" if f.get("cat_handshake") == "geen" else ""
        if not r.get("cat_model") or not r["cat_poort"]:
            fouten.append(T("CAT: kies je set en de CAT-poort (of gebruik Zoek mijn set)."))
        if r.get("cat_watt") is not None and not 0.1 <= r["cat_watt"] <= 200:
            fouten.append(T("CAT: vul het zendvermogen in watt in (bijv. 25), of laat het leeg."))
        if not r.get("cat_baud"):
            r["cat_baud"] = next((b[0] for m, _, _, b in rig.MODELLEN if m == r.get("cat_model")), 19200)
        hf = int(r.get("cat_model") or 0) in rig.ALLEEN_HF or rig.is_hf(rig.doelfrequentie())
        r["cat_mode"] = "PKTUSB" if hf else "PKTFM"
    return fouten, r


def verwerk_station(f):
    """Roepnaam en frequentie. Geeft (fouten, station)."""
    s = station()
    fouten = []
    rn = schoon_call(f.get("roepnaam"))
    if not ROEPNAAM_RE.match(rn) or rn.startswith("N0CALL"):
        fouten.append(T("Roepnaam: gebruik je eigen roepnaam, eventueel met SSID (bijv. PD3PAM-7)."))
    try:
        hz = int(f.get("frequentie") or 0)
    except ValueError:
        hz = -1
    if hz and hz not in rig.frequentie_keuzes():
        fouten.append(T("Kies een frequentie uit de lijst."))
    # Uitgeschakelde keuzelijst (eigen frequentie met een mode) wordt niet meegestuurd: vorige keuze bewaren
    mode = (f.get("mode") if "mode" in f else s.get("mode") or "").strip().upper()
    if mode not in dict(rig.MODES):
        fouten.append(T("Kies een mode uit de lijst."))
    pad = [x for x in re.split(r"[ ,]+", (f.get("pad") or "").strip().upper()) if x]
    if len(pad) > 2 or not all(ROEPNAAM_RE.match(x) for x in pad):
        fouten.append(T("Digipeaterpad: leeg laten, of bijv. WIDE1-1 (hoogstens twee, gescheiden door een komma)."))
    if fouten:
        return fouten, s
    s.update(roepnaam=rn, frequentie=hz, mode=mode, pad=",".join(pad))
    schrijf(STATION_FILE, s)
    return [], s


# ---------------------------------------------------------------------------
# HTML van het tabblad Radio
# ---------------------------------------------------------------------------

def vertaald(lijst):
    return [(k, T(t)) for k, t in lijst]


def _opties(lijst, gekozen, leeg=None):
    uit = f'<option value="">{e(leeg)}</option>' if leeg else ""
    for waarde, tekst in lijst:
        uit += f'<option value="{e(str(waarde))}" {"selected" if str(waarde) == str(gekozen) else ""}>{e(tekst)}</option>'
    if gekozen and str(gekozen) not in [str(w) for w, _ in lijst]:
        uit += T('<option value="{0}" selected>{0} (niet gevonden!)</option>', e(str(gekozen)))
    return uit


MAX_EIGEN = 20


def verwerk_eigen(f):
    """Mijn frequenties: toevoegen of weghalen. Geeft (fouten, melding)."""
    if f.get("actie") in ("voorkeuze", "voorkeuze_standaard"):
        return verwerk_voorkeuze(f)
    s = station()
    lijst = rig.eigen_frequenties()
    if f.get("actie") == "weg":
        try:
            hz = int(f.get("hz") or 0)
        except ValueError:
            hz = 0
        s["eigen"] = [x for x in lijst if x["hz"] != hz]
        schrijf(STATION_FILE, s)
        return [], T("Frequentie weggehaald.")
    hz = rig.lees_mhz(f.get("mhz"))
    if not hz:
        return [T("Frequentie: vul MHz in, bijv. 144,775 of 7,0449.")], None
    if not rig.mag_in_lijst(hz):
        return [T("{0} ligt niet in een amateurband (160 m t/m 70 cm) of de CB-band (27 MHz).", rig.mhz(hz))], None
    mode = (f.get("mode") or "").upper()
    baud = f.get("baud") or "auto"
    if mode not in dict(rig.MODES) or baud not in dict(rig.SNELHEDEN):
        return [T("Kies een mode en snelheid uit de lijst.")], None
    naam = re.sub(r"[^\w \-./]", "", (f.get("naam") or "").strip())[:30]
    lijst = [x for x in lijst if x["hz"] != hz]
    if len(lijst) >= MAX_EIGEN:
        return [T("Hoogstens {0} eigen frequenties; haal er eerst een weg.", MAX_EIGEN)], None
    lijst.append({"hz": hz, "mode": mode, "baud": baud, "naam": naam})
    s["eigen"] = sorted(lijst, key=lambda x: x["hz"])
    schrijf(STATION_FILE, s)
    if rig.is_cb(hz):
        return [], T("{0} toegevoegd. Dit is CB: daar luistert AX25Chat alleen, zenden gaat niet.", rig.mhz(hz))
    return [], T("{0} toegevoegd. Kies hem bij Station en sla op.", rig.mhz(hz))


def verwerk_voorkeuze(f):
    """Voorkeuzelijst (voorkeuze.json) opslaan vanuit de webpagina, of terug naar de standaard."""
    if f.get("actie") == "voorkeuze_standaard":
        rig.schrijf_voorkeuze(rig.STANDAARD_VOORKEUZE)
        return [], T("De standaard-voorkeuzelijst staat er weer.")
    try:
        data = json.loads(f.get("tekst") or "")
    except ValueError as fout:
        return [T("Niet opgeslagen: geen geldige JSON ({0}). Let op komma's, aanhalingstekens en haakjes.", fout)], None
    groepen, fouten = rig.lees_voorkeuze(data)
    if not groepen:
        return [T("Niet opgeslagen: er staat geen enkele goede frequentie in.")] + fouten, None
    rig.schrijf_voorkeuze(data)
    if fouten:
        return [T("Opgeslagen, maar deze regels worden overgeslagen: ") + " ".join(fouten)], None
    return [], T("Voorkeuzelijst opgeslagen ({0} frequenties).", sum(len(x) for _, x in groepen))


def html_voorkeuze(verborgen):
    groepen = rig.voorkeuze_groepen()
    try:
        with open(rig.VOORKEUZE_FILE, encoding="utf-8") as f:
            tekst = f.read()
    except OSError:
        tekst = json.dumps(rig.STANDAARD_VOORKEUZE, ensure_ascii=False, indent=2)
    uitleg = rig.STANDAARD_VOORKEUZE["uitleg"]
    tekst = tekst.replace(json.dumps(uitleg, ensure_ascii=False), json.dumps(T(uitleg), ensure_ascii=False), 1)
    fout = f'<p class="melding fout">{e(rig.VOORKEUZE_FOUT)}</p>' if rig.VOORKEUZE_FOUT else ""
    regels = "".join(f"<li>{e(g)}: {e(', '.join(rig.eigen_tekst(dict(x, naam='')).replace(' MHz', '') for x in lijst))}</li>"
                     for g, lijst in groepen)
    return T("""<details><summary>Voorkeuzelijst (bekende packetfrequenties)</summary>{0}
<p class="uitleg">Deze frequenties staan altijd in de lijst bij Station, met hun mode en snelheid. Ze komen uit het bestand
<code>{1}</code>; dat mag je hier of met een teksteditor aanpassen. Op HF is de dial een richtwaarde:
stem de eerste keer af tot de tonen rond 1600/1800 Hz staan, en zet de goede waarde bij Mijn frequenties.</p>
<ul class="uitleg">{2}</ul>
<form method="post" action="/frequentie">{3}
<textarea name="tekst" wrap="off" rows="{4}" spellcheck="false" style="width:100%;font-family:monospace;font-size:13px">{5}</textarea>
<div class="balk"><button type="submit" name="actie" value="voorkeuze">Opslaan</button>
<button class="licht" type="submit" name="actie" value="voorkeuze_standaard"
 onclick="return confirm('Je eigen wijzigingen in de voorkeuzelijst gaan verloren. Doorgaan?')">Terug naar standaard</button></div>
</form></details>""",
        fout, e(rig.VOORKEUZE_FILE), regels, verborgen, min(30, tekst.count(chr(10)) + 2), e(tekst))


def html_eigen(verborgen):
    lijst = rig.eigen_frequenties()
    rijen = "".join(
        T("<tr><td style='white-space:nowrap'>{0}</td>"
        "<td style='white-space:nowrap'>{1}</td>"
        "<td>{2}</td><td>{3}</td>"
        "<td style='text-align:right'><form method='post' action='/frequentie' style='margin:0'>{4}"
        "<input type='hidden' name='actie' value='weg'><input type='hidden' name='hz' value='{5}'>"
        "<button class='licht' type='submit'>Verwijderen</button></form></td></tr>",
            e(rig.mhz(x['hz']).replace(' MHz', '')),
            e(rig.MODE_NAAM.get(x['mode']) or 'auto (' + rig.MODE_NAAM['PKTUSB' if rig.is_hf(x['hz']) else 'PKTFM'] + ')'),
            e(x['baud']), e(x['naam']), verborgen, x['hz']) for x in lijst)
    tabel = (T("<table><tr><th>MHz</th><th>Mode</th><th>Baud</th><th>Naam</th><th></th></tr>{0}</table>", rijen)
             if lijst else "")
    return T("""<section id="frequenties"><h2>Mijn frequenties</h2><p class="uitleg">Frequenties van stations, bakens en BBS'en bij jou
in de buurt, elk met de mode en snelheid die daar gebruikt worden. Ze komen in de lijst bij Station.</p>{0}
<details{1}><summary>Frequentie toevoegen</summary>
<form method="post" action="/frequentie">{2}<input type="hidden" name="actie" value="toe">
<div class="rij"><div><label>Frequentie <small>MHz, bijv. 144,775</small></label>
<input type="text" name="mhz" inputmode="decimal" placeholder="144,775" required></div>
<div><label>Naam <small>optioneel</small></label><input type="text" name="naam" maxlength="30" placeholder="bijv. PD4R BBS"></div></div>
<div class="rij"><div><label>Mode</label><select name="mode">{3}</select></div>
<div><label>Snelheid</label><select name="baud">{4}</select></div></div>
<div class="balk"><button type="submit">Toevoegen</button></div></form></details>{5}</section>""",
        tabel, '' if lijst else ' open', verborgen, _opties(vertaald(rig.MODES), ''),
        _opties(vertaald(rig.SNELHEDEN), 'auto'), html_voorkeuze(verborgen))


def roepnamen_op_de_lucht(s=None):
    """(roepnaam voor BBS, node en tekstbaken, roepnaam voor chat en APRS). Chat en APRS gebruiken de roepnaam zonder
    SSID plus de APRS-SSID van het baken, als die is ingesteld (net als ax25chat_chat.Chat.aprs_call)."""
    s = s or station()
    call = schoon_call(s.get("roepnaam")) or "N0CALL"
    ssid = str((s.get("baken") or {}).get("ssid") or "")
    aprs = f"{call.split('-')[0]}-{ssid}" if ssid.isdigit() and 0 < int(ssid) <= 15 else call
    return call, aprs


def html_roepnamen(s=None):
    """Welke roepnaam(en) AX25Chat uitzendt, met een waarschuwing als de roepnaam een eigen SSID heeft en de
    APRS-SSID van het baken een andere. Gezien bij PD3PAM (19-12): roepnaam PD3PAM-7, baken-SSID 1; de chat ging uit
    als PD3PAM-1, net als zijn tweede station. Elk station zag de berichten van het andere als 'eigen pakket'."""
    call, aprs = roepnamen_op_de_lucht(s)
    if call.startswith("N0CALL"):
        return ""
    if call == aprs:
        return T("<p class='uitleg' style='margin:4px 0 0'>Op de lucht ben je overal <b>{0}</b>.</p>", e(call))
    tekst = (T("Op de lucht: BBS, node en tekstbaken als <b>{0}</b>; chat, APRS-berichten en baken als "
             "<b>{1}</b>.", e(call), e(aprs)))
    if "-" in call:
        return (T("<div class='melding let'><b>Let op:</b> je chat en APRS gaan uit als <b>{0}</b>, BBS, node "
                "en tekstbaken als <b>{1}</b>. Wil je overal {1} zijn? Zet dan bij het APRS-baken de "
                "APRS-SSID op <i>zelfde als roepnaam</i>.<br>Twee stations (bijv. twee PC's) hebben elk een eigen "
                "SSID nodig, anders zien ze elkaars berichten niet.</div>", e(aprs), e(call)))
    return f"<p class='uitleg' style='margin:4px 0 0'>{tekst}</p>"


def html_station(verborgen, s=None):
    s = s or station()
    rn = "" if str(s.get("roepnaam", "")).startswith("N0CALL") else s.get("roepnaam", "")
    return T("""<section id="station"><h2>Station</h2><p class="uitleg">Je roepnaam (met SSID, bijv. PD3PAM-7) en de frequentie.
Met CAT zet AX25Chat de set zelf op deze frequentie; zonder CAT zet je de set (het kanaal) zelf goed.</p>
<form method="post" action="/station">{0}
<div class="rij"><div><label>Roepnaam</label><input type="text" name="roepnaam" value="{1}" placeholder="PD3PAM-7"
autocapitalize="characters" required></div>
<div><label>Frequentie <small>uit de voorkeuzelijst of Mijn frequenties</small></label>{2}</div></div>
{3}
<label>Mode <small>alleen met CAT; heeft de frequentie een eigen mode, dan geldt die</small></label>
<select name="mode" id="st_mode">{4}</select>
<p class="uitleg" id="st_mode_uitleg" style="margin:4px 0 0"></p>
<script>
(function () {{                     // eigen frequentie met een mode: die mode geldt, de keuzelijst doet dan niet mee
  var f = document.querySelector('select[name=frequentie]'), m = document.getElementById('st_mode'),
      u = document.getElementById('st_mode_uitleg');
  function kijk() {{
    var o = f.options[f.selectedIndex], v = o && o.getAttribute('data-mode');
    m.disabled = !!v;
    u.textContent = v ? 'Deze frequentie heeft een eigen mode: ' + v + '.' : '';
  }}
  f.addEventListener('change', kijk); kijk();
}})();
</script>
<label>Digipeaterpad <small>leeg = alleen rechtstreeks; bijv. WIDE1-1 om via een digipeater verder te komen</small></label>
<input type="text" name="pad" value="{5}" placeholder="leeg" autocapitalize="characters">
<div class="balk"><button type="submit">Opslaan</button></div></form></section>""",
        verborgen, e(rn), rig.html_frequentie_keuze(s.get('frequentie')), html_roepnamen(s),
        _opties(vertaald(rig.MODES), s.get('mode') or ''), e(s.get('pad') or ''))


def html_knop_controle(verborgen, r, controle=None):
    """Knop 'Set controleren' (menu-instellingen uitlezen) bij sets waarvoor controles bekend zijn, met de uitslag."""
    if not r.get("cat_model") or not r.get("cat_poort") or not setcontrole.kan(r.get("cat_model")):
        return ""
    oud = ""
    if controle is None:                      # geen nieuwe uitslag: de laatste bewaarde laten zien (strook op Chat)
        controle = laatste_controle(r)
        if controle and controle.get("_tijd"):
            oud = (T("<p class='uitleg'>Laatst uitgelezen: {0}. "
                   "Veranderd in het menu? Klik opnieuw op Set controleren.</p>",
                time.strftime('%d-%m %H:%M', time.localtime(controle['_tijd']))))
    return (T("<form method='post' action='/set_controle' class='balk'>{0}"
            "<button type='submit' class='licht'>Set controleren</button>"
            "<small class='uitleg'>leest de packet-instellingen uit het menu van de set (verandert niets)</small></form>",
        verborgen)
            + html_controle(controle) + oud)


def html_set(verborgen, r, live=False, controle=None):
    """Live gegevens van de set (CAT) of een duidelijke opdracht zonder CAT.
    De CAT-uitlezing kost op een Pi Zero tijd: zonder live=True komt er een plekhouder die de pagina zelf vult."""
    doel = rig.doelfrequentie()
    naam = r.get("set_naam") or T("Set")
    if not rig.cat_actief(r):
        wat = (T("Zet je set zelf op een frequentie waar packetstations actief zijn, in FM (datamode als je set dat "
               "heeft; op HF USB-D)."))
        if doel:
            wat += (T("<br><small>Kies dezelfde frequentie bij Radio → Station (nu <b>{0}</b>): zonder CAT "
                    "weet AX25Chat anders niet waar de set staat, en die frequentie staat bij Onlangs gehoord en in de "
                    "rapportage.</small>", rig.mhz(doel)))
        return (T("<section id='set'><h2>{0}</h2><div class='melding let' style='font-size:18px'>{1}</div>"
                "<p class='uitleg'>Deze set heeft geen CAT-besturing via AX25Chat; PTT: "
                "{2}. Modem {3} baud.</p>"
                "{4}</section>",
            e(naam), wat, e(T(dict(METHODES).get(r.get('ptt_methode'), '-'))), modem(r),
            html_knop_controle(verborgen, r, controle)))
    live = html_set_live(r) if live else LADEN.format(deel="set", tekst=T("De set wordt uitgelezen…"), hoog=190)
    log = "".join(f"<tr><td class='mono'>{e(t)}</td><td>{e(x)}</td></tr>" for t, x in rig.logregels())
    return T("""<section id="set"><h2>{0} (CAT)</h2><p class="uitleg">{1}
· ingesteld: <b>{2}</b> · modem {3} baud. Draait iemand aan de set, dan zet AX25Chat hem terug.</p>{4}
<form method="post" action="/set_nu" class="balk">{5}<button type="submit">Set nu instellen</button></form>
{6}
{7}</section>""",
        e(naam), e(rig.MODEL_NAAM.get(int(r.get('cat_model') or 0), '')), rig.mhz(doel), modem(r), live,
        verborgen, html_knop_controle(verborgen, r, controle),
        (T('<details style="margin-top:10px"><summary>Laatste acties</summary><table>') + log + '</table></details>') if log else '')


_RIGD_STAND = {"active": M("draait"), "activating": M("start op"), "inactive": M("staat uit"), "failed": M("gestopt met een fout"),
               "niet nodig": M("start niet (geen CAT ingesteld)")}


RIGCTLD_OPSTART = 20      # zo lang na het starten mag rigctld de set nog aan het openen zijn


def set_status():
    """rig.status(), maar wacht even als rigctld net (opnieuw) gestart is. rigctld gaat pas luisteren als de set
    geantwoord heeft (IC-9700: een paar seconden); vlak na Zoek mijn set of Toepassen gaf dat 'Connection refused'."""
    st = rig.status()
    while "fout" in st:
        leeftijd = systeem.dienst_leeftijd(RIGD)
        if leeftijd is None or leeftijd > RIGCTLD_OPSTART:
            break
        time.sleep(1)
        st = rig.status()
    return st


def rigctld_uitleg(rlog=None):
    """Bij 'geen verbinding met rigctld': hoe staat de dienst ervoor en wat schreef rigctld als laatste.
    Zo is meteen te zien of rigctld steeds opnieuw start (set antwoordt niet) of niet eens start."""
    stand = dienst_status(RIGD)
    if rlog is None:
        rlog = systeem.logboek(RIGD, regels=15) or ""
    regels = [x for x in rlog.splitlines() if x.strip()][-8:]
    tekst = f"rigctld {T(_RIGD_STAND.get(stand, stand))}."
    if stand == "active":
        tekst += T(" Net (opnieuw) gestart? Dan opent hij eerst de set; probeer het over een paar seconden nog eens.")
    elif stand in ("failed", "activating"):
        tekst += (T(" Hij start om de paar seconden opnieuw. Meestal antwoordt de set niet op die poort of snelheid; "
                  "kijk naar de regels hieronder."))
    elif stand == "inactive":
        tekst += T(" Start hem op Status → Diensten (Herstart).")
    pre = ("<pre style='white-space:pre-wrap;font-size:12px;margin:6px 0 0'>" + e("\n".join(regels)) + "</pre>"
           if regels else T(" (Nog niets in het logboek van rigctld.)"))
    return (T("<details style='margin-top:6px'><summary>rigctld: {0}</summary>"
            "<p style='margin:6px 0 0'>{1}</p>{2}</details>",
        e(T(_RIGD_STAND.get(stand, stand))), e(tekst), pre))


def html_set_live(r=None):
    """Frequentie, mode, S-meter enz. via CAT (een stuk of zes vragen aan rigctld)."""
    r = r or instellingen()
    doel = rig.doelfrequentie()
    st = set_status()
    if "fout" in st:
        rlog = systeem.logboek(RIGD, regels=15) or ""
        bezet = rig.bezet_uitleg(r, rlog)
        live = (T("<div class='melding fout'>Geen verbinding met de set via CAT: {0}</div>", e(bezet)) if bezet else
                T("<div class='melding fout'>Geen verbinding met de set via CAT: {0}. Staat de set aan en klopt de CAT-poort?</div>",
                    e(st['fout'])))
        live += rigctld_uitleg(rlog)
    else:
        freq_goed = not doel or abs(st["frequentie"] - doel) <= 100
        mode_goed = rig.mode_goed(r, st.get("mode"))
        live = (T("<table><tr><td>Frequentie</td><td><b>{0}</b> "
                "{1}</td></tr>"
                "<tr><td>Mode</td><td>{2} "
                "{3}</td></tr>"
                "<tr><td>S-meter</td><td>{4}</td></tr>"
                "<tr><td>Vermogen</td><td>{5}</td></tr>"
                "<tr><td>Zenden</td><td>{6}</td></tr></table>",
            rig.mhz(st['frequentie']),
            '✓' if freq_goed else T('<span style=color:var(--rood)>≠ ingesteld ') + rig.mhz(doel) + '</span>',
            e(st.get('mode') or '?'),
            '✓' if mode_goed else T('<span style=color:var(--rood)>verwacht: ') + rig.MODE_NAAM.get(rig.doelmode(r), '?') + '</span>',
            rig.s_meter(st.get('s')), rig.watt_tekst(st), T('ja') if st.get('ptt') else T('nee')))
    return live


def knop_windows(welk="geluid", tekst=""):
    """Knop die een scherm van Windows Instellingen opent op de PC waar AX25Chat draait (PAGINA_JS doet het verzoek).
    invoer en uitvoer: meteen het scherm van de geluidskaart van de set, daar staan Audioverbeteringen en het volume."""
    return f"<button type='button' class='licht' data-windows='{welk}'>{tekst or T('Geluid in Windows openen')}</button>"


def html_geluidsverbetering(kaart="", win=None, noem_kaart=False):
    """Alleen op Windows: Audioverbeteringen (audio enhancements) op de geluidskaart van de set filtert het packetgeluid
    weg. Dan slaat de meter in Windows wel uit, maar hoort Direwolf (bijna) niets. Gevonden door PA7HS en PD3F (FT-991A).
    kaart: de ingestelde geluidskaart. Met twee sets heten ze bijna gelijk (USB Audio CODEC en 4- USB Audio CODEC).
    win: wat wingeluid.lees las. Staan ze bij de invoer uit of zijn ze er niet, dan is één regel genoeg."""
    if not usb.WINDOWS:
        return ""
    if win and win["invoer"] in ("uit", "geen"):
        uitvoer_aan = win["uitvoer"] in ("aan", "standaard")
        delen = [T("geen Audioverbeteringen bij deze microfoon ✓") if win["invoer"] == "geen" else
                 T("Audioverbeteringen bij Invoer uit ✓") if uitvoer_aan else T("Audioverbeteringen uit ✓")]
        if uitvoer_aan:
            delen.append(T("bij <b>Uitvoer</b> staan Audioverbeteringen nog niet uit: zet die ook uit"))
        if win["volume"] is not None:
            delen.append(T("invoervolume {0}", win['volume']))
        if win["microfoon"] is not None:
            delen.append(T("microfoon toegestaan ✓") if win["microfoon"] else T("<b>microfoon niet toegestaan</b> voor bureaublad-apps"))
        if noem_kaart:
            delen.append(f"<i>{e(kaart)}</i>")
        knop = f"<p>{knop_windows('uitvoer', T('Uitvoer in Windows openen'))}</p>" if uitvoer_aan else ""
        return T("<p class='uitleg' id='geluidsverbetering'>Windows: {0}</p>{1}", ' · '.join(delen), knop)
    stand = {"aan": T(" Die staan nu aan."), "standaard": T(" Die staan nu op de standaard van Windows, en dat is meestal aan.")}
    return (T("<div class='melding let' id='geluidsverbetering'><b>Windows: zet Audioverbeteringen uit.</b>"
            "{0}<details><summary>Hoe en waarom</summary>"
            "Ga naar Instellingen, Systeem, Geluid. Klik bij <i>Invoer</i> op de geluidskaart van de set "
            "({1}) en zet <b>Audioverbeteringen</b> "
            "(Audio enhancements, bijvoorbeeld Voice Clarity) op Uit. Doe dat ook bij <i>Uitvoer</i>. Staan ze aan, dan filtert Windows "
            "het packetgeluid weg en hoort AX25Chat niets. Steek je de set in een andere USB-poort, dan zet Windows "
            "Audioverbeteringen weer aan.</details><div style='margin-top:8px'>{2}</div></div>",
        stand.get((win or {}).get('invoer'), ''),
        f'nu <i>{e(kaart)}</i>' if kaart else T('in de naam staat vaak <i>USB Audio CODEC</i>'),
        knop_windows('invoer' if kaart else 'geluid')))


def html_verbetering(kaarten):
    """De echte stand van deze geluidskaarten (gevonden sets of de ingestelde set): waarschuwen zolang ze ergens aan staan,
    anders één regel per kaart. Zonder kaart, of als Windows niets zegt: de algemene waarschuwing."""
    if not usb.WINDOWS:
        return ""
    standen = [(k, wingeluid.lees(k)) for k in dict.fromkeys(k for k in kaarten if k)]
    if not standen:
        return html_geluidsverbetering()
    aan = [x for x in standen if x[1]["invoer"] in ("aan", "standaard")] or [x for x in standen if x[1]["invoer"] is None]
    if aan:
        return html_geluidsverbetering(*aan[0])
    return "".join(html_geluidsverbetering(k, w, len(standen) > 1) for k, w in standen)


def html_verbetering_live(kaarten):
    """Hetzelfde, in een blok dat PAGINA_JS bijwerkt zodra je terugkomt uit Windows Instellingen (GET /deel/verbetering)."""
    if not usb.WINDOWS:
        return ""
    vraag = urllib.parse.urlencode([("kaart", k) for k in dict.fromkeys(k for k in kaarten if k)])
    return f"<div data-verbetering='{e(vraag)}'>{html_verbetering(kaarten)}</div>"


# Tijdens het zoeken blijft de oude pagina staan tot het antwoord er is: laat zien dat er iets gebeurt, en wat
ZOEK_SCRIPT = """<script>(function () {
  var vorm = document.querySelector('#zoek form[action="/set_zoek"]'); if (!vorm) return;
  var blok = vorm.querySelector('.zoekt'), knop = vorm.querySelector('button'), klok;
  vorm.addEventListener('submit', function () {
    var begin = Date.now();
    knop.disabled = true; blok.hidden = false;
    function kijk() {
      blok.querySelector('.tijd').textContent = Math.round((Date.now() - begin) / 1000) + ' s';
      fetch('/zoekstand.json').then(function (r) { return r.json(); }).then(function (s) {
        blok.querySelector('.nu').textContent = s.tekst;
        blok.querySelector('.al').textContent = s.gevonden.length ? ' · Al gevonden: ' + s.gevonden.join(', ') : '';
      }).catch(function () {});
    }
    kijk(); klok = setInterval(kijk, 1000);
  });
  window.addEventListener('pageshow', function () { clearInterval(klok); knop.disabled = false; blok.hidden = true; });
})();</script>"""


# Ook bij een set kiezen en de luistertest blijft de oude pagina even staan. Toon een rondje bij de knop en zet de andere
# knoppen uit, zodat niemand al aan de volgende stap begint. setTimeout: een knop die al uit staat, stuurt niets mee.
BEZIG_SCRIPT = """<script>(function () {
  var klok, blok, uit = [];
  function klaar() {
    clearInterval(klok); if (blok) blok.remove(); blok = null;
    uit.forEach(function (k) { k.disabled = false; }); uit = [];
  }
  document.addEventListener('submit', function (ev) {
    var tekst = ev.target.getAttribute('data-bezig'); if (!tekst || ev.defaultPrevented) return;
    setTimeout(function () {
      klaar();
      var begin = Date.now(), tijd = document.createElement('span'), rond = document.createElement('span');
      blok = document.createElement('div'); blok.className = 'zoekt'; blok.setAttribute('role', 'status');
      rond.className = 'rondje'; tijd.className = 'tijd';
      var b = document.createElement('b'); b.textContent = tekst;
      blok.append(rond, b, tijd); ev.target.append(blok);
      klok = setInterval(function () { tijd.textContent = Math.round((Date.now() - begin) / 1000) + ' s'; }, 1000);
      uit = Array.from(document.querySelectorAll('main button, section button')).filter(function (k) { return !k.disabled; });
      uit.forEach(function (k) { k.disabled = true; });
    }, 0);
  });
  window.addEventListener('pageshow', klaar);
})();</script>"""


def html_zoek(verborgen, zoeklog_open=False, voorstellen="", kaarten=()):
    """Zoek mijn set; na het zoeken staan de voorstellen in dit blok, onder de knop."""
    return T("""<section id="zoek"><h2>1 Zoek mijn set</h2><form method="post" action="/set_zoek" style="margin:0">{0}
<p class="uitleg">AX25Chat kijkt welke sets er via USB aan hangen: Icom en Yaesu (CAT), DigiRig en losse USB-geluidskaarten.
Bij CAT-sets probeert hij de bekende modellen en snelheden. Zet de set aan. Dit duurt tot anderhalve minuut,
en met meer sets aan de computer langer dan met één. Direwolf is zolang even uit.</p>
<div class="melding let">Zorg voor een goede antenne of dummyload: sommige sets gaan kort zenden als AX25Chat een poort
opent (als PTT via RTS/DTR in het menu van de set aan staat). Welke menu-instellingen jouw set nodig heeft, zie je na het
zoeken bij het voorstel.</div>{1}
<button type="submit">Zoek mijn set</button>
<div class="zoekt" role="status" hidden><span class="rondje"></span><div><b>AX25Chat zoekt je set</b> <span class="tijd"></span>
<br><span class="nu"></span><span class="al"></span></div></div></form>{2}{3}
{4}</section>{5}""",
        verborgen, html_verbetering_live(kaarten), ZOEK_SCRIPT,
        f'<div class="voorstellen" style="margin-top:14px">{voorstellen}</div>' if voorstellen else '',
        html_zoeklog(zoeklog_open, verborgen), html_setprofielen(verborgen))


def html_setprofielen(verborgen):
    """Blok onder Zoek mijn set: setprofielen aan/uit en de lijst nu bijwerken."""
    aan = setprofielen.aan()
    laatste = setprofielen.LAATSTE.get("tekst") or ""
    return T("""<details id="setprofielen"><summary>Setprofielen (gedeelde instellingen per set)</summary>
<form method="post" action="/setprofielen">{0}<section style="margin-top:10px">
<p class="uitleg">Werkende instellingen van andere gebruikers, per set (van ied.nl). Zoek mijn set probeert die als eerste en
laat de menu-instellingen voor jouw set zien. Zonder internet gebruikt hij de bewaarde lijst. Bij het ophalen gaan alleen de
versie van AX25Chat en een willekeurig nummer mee, zodat de maker kan tellen hoeveel stations de lijst gebruiken; niets
over jou of je set.</p>
<p class="mono">Lijst: {1}</p>{2}
<label><input type="checkbox" name="aan" value="1"{3}> Setprofielen gebruiken</label>
<label><input type="checkbox" name="delen" value="1"{4}> Vragen of ik werkende instellingen wil delen
<small>staat standaard aan. AX25Chat vraagt op Set (<i>Werkt je set?</i>) en op Chat of je wilt delen en laat zien wat er
meegaat. Pas na jouw klik gaat het naar ied.nl, met je roepnaam alleen als je die zelf invult; vanzelf gaat er nooit iets. Uit: AX25Chat vraagt het niet meer.</small></label>
<div class="balk"><button type="submit" name="actie" value="opslaan" class="licht">Opslaan</button>
<button type="submit" name="actie" value="bijwerken" class="licht"{5}>Lijst nu bijwerken</button></div>
</section></form></details>""",
        verborgen, e(setprofielen.omschrijving()),
        f"<p class='uitleg'>{e(laatste)}</p>" if laatste else "", " checked" if aan else "",
        " checked" if setprofielen.delen() else "", "" if aan else " disabled")


def verwerk_setprofielen(f):
    """Formulier Setprofielen. Geeft (gelukt, melding)."""
    if f.get("actie") == "bijwerken":
        return setprofielen.bijwerken(timeout=10)
    setprofielen.zet_aan(f.get("aan") == "1", f.get("delen") == "1")
    return True, (T("Setprofielen staan ") + (T("aan.") if setprofielen.aan() else T("uit. Zoek mijn set gebruikt alleen wat AX25Chat zelf kent."))
                  + (T(" AX25Chat vraagt of je werkende instellingen wilt delen (alleen na jouw klik).") if setprofielen.delen()
                     else T(" AX25Chat vraagt niet meer om te delen.")))


DELEN_PLEK = "<!--setprofielen-delen-->"


def melding_nu(r=None):
    """De melding voor de setprofielen met de huidige instellingen. Geeft (melding of None, reden)."""
    r = r or instellingen()
    letter = ""
    if usb.WINDOWS and r.get("ptt_poort") and r.get("ptt_poort") != r.get("cat_poort"):
        letter = usb.poortletter(usb.naam(r["ptt_poort"])) or "B"      # IC-9700 op Windows: PTT via RTS op poort B
    aansl = aansluiting(r)
    try:
        kenmerk = usb.usb_kenmerk(r.get("cat_poort") or (r.get("ptt_poort") if aansl == "digirig" else "") or "")
    except Exception:
        kenmerk = ""
    return setprofielen.melding(r, kenmerk, letter, rig.hamlib_versie(), aansl)


WERKTE_NIET = [
    M("Ging de set <b>niet op zenden</b>? <a href='#ptt'>Test de PTT</a> en kijk bij <a href='#handmatig'>Handmatig instellen</a> naar de besturing (PTT). "
    "Met CAT: staat rigctld aan (bovenaan bij de set) en bij een Icom USB SEND op OFF? Zonder CAT: VOX aan op de set?"),
    M("Ging hij wel op zenden, maar klinkt het vervormd of hoor je bijna niets? Zet het <b>zendniveau</b> lager of hoger "
    "en probeer opnieuw. Met <b>Lang (6 s)</b> kun je het vermogen en de SWR aflezen."),
    M("Hoor je zelf niets van anderen? Doe de <a href='#luister'>luistertest</a>."),
]


def html_werkte(verborgen, r):
    """Stap 5 na een testuitzending: 'Werkte het?', met tips als het niet werkte en (met toestemming) delen."""
    tips = "".join(f"<li>{T(x)}</li>" for x in WERKTE_NIET)
    return (T('<div id="werkte" class="werkte"><h3>5 Werkte het?</h3><p class="uitleg">Ging de set op <b>zenden</b> '
            '(zendlampje) en hoorde je op een tweede ontvanger schoon packet-geluid? Dan is de set klaar.</p>'
            '{0}<details><summary>Werkte het niet?</summary><ul class="uitleg">{1}</ul></details></div>',
        html_delen(verborgen, r), tips))


ROEPNAAM_PATROON = r"\s*(?=.*[A-Za-z])(?=.*[0-9])[A-Za-z0-9]{3,10}(-[0-9]{1,2}|/[A-Za-z]{1,3})?\s*"      # grof; setprofielen.roepnaam beslist


def html_delen(verborgen, r, plek="test"):
    """Binnen 'Werkte het?': de instellingen delen (alleen als delen aan staat). De roepnaam mag erbij, voor de
    deelnemerslijst; het veld is altijd leeg, ook al kent AX25Chat de roepnaam van het station."""
    m, reden = melding_nu(r)
    if not m:
        return ""
    if not setprofielen.delen():
        return (T("<p class='uitleg'>Werkte het? Dan kun je andere gebruikers met dezelfde set helpen door deze instellingen "
                "te delen. Je hebt dat vragen uitgezet (Zoek mijn set → <a href='#setprofielen'>Setprofielen</a>); "
                "zet het vinkje weer aan als je wilt delen.</p>"))
    wacht = setprofielen.wacht(m)
    if wacht:
        call = setprofielen.wacht_roepnaam(m)
        call = T(", met je roepnaam <b>{0}</b> voor de deelnemerslijst", e(call)) if call else ""
        return T("""<form method="post" action="/setprofiel_delen" style="margin:10px 0 0">{0}
<input type="hidden" name="plek" value="{1}">
<p class="uitleg">Je antwoord <b>{2}</b> is bewaard{3}. AX25Chat verstuurt het vanzelf zodra er internet is.</p>
<button type="submit" name="uitkomst" value="vergeet" class="licht">Toch niet versturen</button></form>""",
            verborgen, e(plek), e(T(wacht)), call)
    eerder = setprofielen.gedeeld(m)
    al = (T("<p class='uitleg'>Al gedeeld op {0} "
          "als '{1}'. Nog eens delen vervangt die melding.</p>",
        time.strftime('%d-%m-%Y', time.localtime(eerder.get('tijd') or 0)), e(T(eerder.get('uitkomst', ''))))) if eerder else ""
    toon = json.dumps(m, ensure_ascii=False, indent=1)
    welke = html_welke_set(m["profiel"].get("aansluiting"), r.get("set_type"), bekend=False)
    if welke:
        welke = f"<div style='margin-bottom:8px'>{welke}</div>"
        toon += T("\n(set_naam: de set die je hierboven kiest of intypt)")
    toon += T("\n(roepnaam: alleen als je die hieronder invult)")
    return T("""<form method="post" action="/setprofiel_delen" style="margin:10px 0 0">{0}{1}
<input type="hidden" name="plek" value="{2}">
<p class="uitleg">Deel je antwoord met de setprofielen op ied.nl, zodat Zoek mijn set deze set bij anderen meteen goed
instelt. Je naam, computernaam en serienummers gaan niet mee, je <b>roepnaam alleen als je die hieronder invult</b>. Er gaat
alleen mee wat je onder <i>Wat er verstuurd wordt</i> ziet, en pas als je op een knop tikt.</p>{3}
<details><summary>Wat er verstuurd wordt</summary><pre class="mono">{4}</pre></details>
<label>Op de deelnemerslijst? Vul je roepnaam in (mag leeg)
<input type="text" name="call" maxlength="14" autocomplete="off" autocapitalize="characters" spellcheck="false" style="max-width:16em;text-transform:uppercase"
pattern="{5}" title="Een roepnaam, bijvoorbeeld PD0ABC, of leeg"></label>
<p class="uitleg"><small>Je roepnaam komt dan met je set op ied.nl te staan, voor iedereen te lezen, nadat hij is nagekeken. Eraf kan altijd,
via het contactformulier daar.</small></p>
<div class="balk"><button type="submit" name="uitkomst" value="werkt">Ja, het werkt: delen</button>
<button type="submit" name="uitkomst" value="mislukt" class="licht" formnovalidate>Nee, het werkt niet: delen</button></div></form>""",
        verborgen, welke, e(plek), al, e(toon), ROEPNAAM_PATROON)


DEELVRAAG_NA = 10 * 60          # de strook op Chat pas als de set al zo lang (seconden) zo ingesteld is
GEDEELD_TONEN = 60              # na het delen blijft het blok op Set nog even staan (met 'Al gedeeld op …')


def _deelbaar(r):
    """De melding als AX25Chat nu om delen mag vragen (delen aan, set deelbaar), anders None. Geeft (m, eerder)."""
    if not setprofielen.delen():
        return None, None
    try:
        m, _ = melding_nu(r)
    except Exception:
        return None, None
    return (m, setprofielen.gedeeld(m)) if m else (None, None)


def html_deelvraag(verborgen, r):
    """Blok bovenaan Set: 'Werkt je set? Deel het'. Ook zonder testuitzending (de meeste gebruikers zoeken de
    set, zien dat chatten werkt en doen nooit een testuitzending). Weg als het gedeeld is (na een poosje)."""
    m, eerder = _deelbaar(r)
    if m and setprofielen.wacht(m):
        return (T("<section id='deelvraag' class='werkte'><h2>Delen wacht op internet</h2>"
                "{0}</section>", html_delen(verborgen, r, plek='deelvraag')))
    if not m or eerder and time.time() - (eerder.get("tijd") or 0) > GEDEELD_TONEN:
        return ""
    return (T("<section id='deelvraag' class='werkte'><h2>Werkt je set? Help anderen: deel het</h2>"
            "<p class='uitleg'>Lukt chatten, of ging de testuitzending goed? Deel dan deze instellingen. Wie dezelfde "
            "set heeft, krijgt ze bij Zoek mijn set meteen goed. Werkt het niet, dan helpt <i>Nee</i> ook.</p>"
            "{0}"
            "<p class='uitleg' style='margin-bottom:0'><small>Liever niet? Zet onder <a href='#setprofielen'>Setprofielen"
            "</a> het vinkje <i>Vragen of ik werkende instellingen wil delen</i> uit; dan vraagt AX25Chat het niet meer."
            "</small></p></section>", html_delen(verborgen, r, plek='deelvraag')))


def html_later_verstuurd(verborgen):
    """Zonder internet gedeeld en later vanzelf verstuurd: laat zien hoe dat afliep, tot de gebruiker op Gezien tikt."""
    uit = ""
    for x in setprofielen.later_verstuurd():
        naam = x.get("set_naam") or rig.MODEL_NAAM.get(x.get("cat_model"), T("je set"))
        wat = T("Je bewaarde antwoord <b>{0}</b> over de <b>{1}</b>", e(T(x.get('uitkomst', ''))), e(naam))
        wanneer = time.strftime("%d-%m %H:%M", time.localtime(x.get("tijd") or 0))
        uit += (T("<div class='melding ok'>{0} is op {1} naar ied.nl verstuurd. {2}</div>",
            wat, wanneer, e(setprofielen.van_server(x.get('tekst', '')))) if x.get("gelukt")
                else T("<div class='melding fout'>{0} is op {1} niet aangenomen door ied.nl. {2}</div>",
                    wat, wanneer, e(setprofielen.van_server(x.get('tekst', '')))))
    return uit and (T("<section id='verstuurd'>{0}<form method='post' action='/setprofiel_delen' style='margin:0'>{1}"
                    "<input type='hidden' name='plek' value='deelvraag'>"
                    "<button type='submit' name='uitkomst' value='gezien' class='licht'>Gezien</button></form></section>",
        uit, verborgen))


def html_deelstrook():
    """Strook op de chatpagina (los opgehaald via /deel/deelstrook): de set is al een poosje in gebruik en nog niet
    gedeeld. Alleen een link naar Set; 'Later' verbergt hem een week in deze browser."""
    r = instellingen()
    try:
        oud = time.time() - os.path.getmtime(RADIO_FILE) >= DEELVRAAG_NA
    except OSError:
        oud = False
    m, eerder = _deelbaar(r) if oud else (None, None)
    if not m or eerder or setprofielen.wacht(m):
        return ""
    return (T("<div class='melding let'>Werkt je set goed? Help anderen met dezelfde set: "
            "<a href='/set#deelvraag'><b>deel je instellingen</b></a> (je kiest zelf wat er meegaat). "
            "<button type='button' class='licht' style='margin-left:6px' onclick=\"localStorage.setItem('ax-deel-later', "
            "Date.now() + 7 * 864e5); this.parentNode.remove()\">Later</button></div>"))


def verwerk_delen(f):
    """Knop Ja/Nee na de testuitzending. Geeft (gelukt, tekst)."""
    if f.get("uitkomst") == "gezien":
        setprofielen.verstuurd_gezien()
        return True, T("Melding weggehaald.")
    r = instellingen()
    if f.get("uitkomst") == "vergeet":
        m, _ = melding_nu(r)
        if m:
            setprofielen.vergeet_wachtend(m)
        return True, T("Je antwoord wordt niet verstuurd.")
    if aansluiting(r):                      # set zonder CAT: welke set het is, onthouden voor de volgende keer
        lees_welke_set(f, r)
        if not r["set_type"]:
            return False, T("Kies eerst welke set er aan de DigiRig of geluidskaart hangt (of typ de naam).")
        schrijf(RADIO_FILE, r)
    m, reden = melding_nu(r)
    if not m:
        return False, reden
    getypt = (f.get("call") or "").strip()
    call = setprofielen.roepnaam(getypt)
    if getypt and not call and f.get("uitkomst") == "werkt":
        return False, T("'{0}' lijkt geen roepnaam. Vul hem opnieuw in of laat het veld leeg. Er is nog niets gedeeld.",
            getypt[:14])
    return setprofielen.stuur(m, f.get("uitkomst", ""), call=call)


def html_profielen(verborgen, r):
    p = profielen()
    rijen = ""
    for naam, x in sorted(p.items()):
        actief = naam == r.get("set_naam")
        ptt = "CAT" if x.get("ptt_methode") == "CAT" else x.get("ptt_methode", "")
        rijen += (T("<tr><td><b>{0}</b>{1}"
                  "<br><small class='mono'>{2} · {3}</small></td>"
                  "<td style='text-align:right;white-space:nowrap'><form method='post' action='/profiel' data-bezig='AX25Chat stelt de set in' style='margin:0;display:inline'>"
                  "{4}<input type='hidden' name='naam' value='{0}'>"
                  "<button type='submit' name='actie' value='gebruik'{5}>Gebruiken</button> "
                  "<button type='submit' name='actie' value='weg' class='licht' "
                  "onclick=\"return confirm('Profiel verwijderen?')\">Verwijderen</button></form></td></tr>",
            e(naam), T(' <small>(in gebruik)</small>') if actief else '',
            e(str(x.get('geluidskaart') or '-')), e(ptt), verborgen, ' class=licht' if actief else ''))
    lijst = (f"<table>{rijen}</table>" if rijen else
             T("<p class='uitleg'>Nog geen profielen. Gebruik <b>Zoek mijn set</b>: elke gekozen set wordt een profiel.</p>"))
    return T("""<section id="sets"><h2>2 Gebruiken</h2><p class="uitleg"><b>Mijn sets</b>: elke set die je met <b>Gebruiken en bewaren</b> koos. Wissel van set met één tik. Sluit de set eerst aan.</p>{0}
<form method="post" action="/profiel" class="balk" style="align-items:end">{1}<input type="hidden" name="actie" value="bewaar">
<div style="flex:1;min-width:200px"><label style="margin-top:0">Huidige instellingen bewaren als</label>
<input type="text" name="naam" value="{2}" maxlength="40" placeholder="bijv. IC-9700 shack"></div>
<button type="submit" class="licht">Bewaren</button></form></section>""",
        lijst, verborgen, e(r.get('set_naam') or ''))


def html_handmatig(verborgen, r, ptt=None):
    kaarten = [(k, f"{k} - {t}") for _, k, t in usb.geluidskaarten()]
    poorten = [(p, usb.korte_naam(p)) for p in usb.seriele_poorten()]
    verm = "" if r.get("cat_watt") in (None, "") else f"{float(r['cat_watt']):g}"
    return T("""<details id="handmatig"{0}><summary>Handmatig instellen</summary><form method="post" action="/radio">{1}
<section style="margin-top:10px"><p class="uitleg">Meestal niet nodig: Zoek mijn set vult dit in. Na opslaan worden Direwolf
en rigctld opnieuw gestart.</p>
<label>Geluidskaart van de set</label><select name="geluidskaart">{2}</select>
<label>Besturing</label><select name="ptt_methode" id="ptt_methode" onchange="toonCat()">{3}</select>
<div id="cat_deel">
<label>Set</label><select name="cat_model">{4}</select>
<div class="rij"><div><label>CAT-poort</label><select name="cat_poort">{5}</select></div>
<div><label>Snelheid</label><select name="cat_baud">{6}</select></div></div>
<label>Handshake <small>alleen veranderen als de set (bijv. Yaesu FT-991A) niet antwoordt</small></label>
<select name="cat_handshake">{7}</select>
<label>Zendvermogen <small>in watt; leeg = niet aanpassen. Blijf binnen je vergunning.</small></label>
<input type="text" name="cat_watt" value="{8}" inputmode="decimal" placeholder="leeg = zoals de set staat"></div>
<div id="rts_deel"><label>PTT-poort</label><select name="ptt_poort">{9}</select>
<p class="uitleg" style="margin-top:8px">DigiRig: de CP2102N-poort met RTS. FT-818 met SCU-17: poort B met RTS. AIOC: kies ook bij Besturing AIOC.</p></div>
<div class="rij"><div><label>Modem</label><select name="modem">{10}</select></div>
<div><label>TXDELAY <small>ms; Baofeng: 300-400</small></label><input type="number" name="txdelay_ms" min="50" max="1000" step="10" value="{11}"></div></div>
<div class="balk"><button type="submit">Opslaan en herstarten</button></div></section></form>{12}</details>
<script>function toonCat(){{var m=document.getElementById('ptt_methode').value;
document.getElementById('cat_deel').style.display=m==='CAT'?'':'none';
document.getElementById('rts_deel').style.display=(m==='RTS'||m==='DTR'||m==='AIOC')?'':'none';}}toonCat();</script>""",
        " open" if ptt else "", verborgen, _opties(kaarten, r.get('geluidskaart'), T('- kies -')),
        _opties(vertaald(METHODES), r.get('ptt_methode')),
        _opties([(m, f"{merk} {naam}") for m, merk, naam, _ in rig.MODELLEN], r.get('cat_model') or '', T('- kies je set -')),
        _opties(poorten, r.get('cat_poort') or '', T('- kies -')),
        _opties([(b, f"{b} baud") for b in rig.CAT_SNELHEDEN], r.get('cat_baud') or '', T('standaard van het model')),
        _opties([("", T("Standaard van het model")), ("geen", T("Geen handshake, RTS aan"))], r.get('cat_handshake') or ''),
        e(verm), _opties(poorten, r.get('ptt_poort') or '', T('- kies -')),
        _opties([("auto", T("Automatisch (zoals bij de frequentie; HF 300, anders 1200)")), ("1200", T("1200 baud (VHF/UHF)")), ("300", T("300 baud (HF)")), ("9600", T("9600 baud (alleen sets met een 9k6-aansluiting)"))], r.get('modem') or 'auto'),
        e(str(r.get('txdelay_ms') or 300)), html_ptt(verborgen, r, ptt))


def niveau_balk(m, r, sleutel, titel, uitleg):
    """Schuif voor het zend- of ontvangstniveau (of uitleg als de geluidskaart er geen regelaar voor heeft)."""
    if sleutel not in m and usb.WINDOWS:
        return (T("<label>{0}</label><p class='uitleg'>Op Windows stel je dit in bij Instellingen, Systeem, Geluid: "
                "kies de geluidskaart van de set ({1}) en zet het volume. "
                "{2}</p>",
            titel, T('Uitvoer') if sleutel == 'zend' else T('Invoer'),
            T('Begin rond 50% en kijk naar de zwaai.') if sleutel == 'zend' else T('De luistertest zegt of het goed staat.')))
    if sleutel not in m:
        return T("<label>{0}</label><p class='uitleg'>Deze geluidskaart heeft geen regelaar hiervoor; stel het in op de set.</p>",
            titel)
    naam, huidig = m[sleutel]
    waarde = r.get(f"niveau_{sleutel}", huidig)
    return (f'<label>{titel} <small>{e(uitleg)} ({T("regelaar {0}", e(naam))})</small></label>'
            f'<div style="display:flex;gap:12px;align-items:center"><input type="range" name="niveau_{sleutel}" min="0" max="100" '
            f'value="{int(waarde)}" style="flex:1" oninput="this.nextElementSibling.textContent=this.value+\'%\'">'
            f'<b style="min-width:3em">{int(waarde)}%</b></div>')


def html_luister(verborgen, uitslag=None, r=None):
    meting = ""
    if uitslag:
        soort, tekst, piek, dbfs = uitslag
        cijfers = T(" (piek {0:g}%, gemiddeld {1:g} dBFS)", piek, dbfs) if piek is not None else ""
        met = ", ".join(x for x in ((r or {}).get("set_naam"), T("geluidskaart {0}", r['geluidskaart'])
                                    if (r or {}).get("geluidskaart") else "") if x)
        gemeten = T("<b>Gemeten met {0}.</b> ", e(met)) if met else ""
        kop, stappen = getattr(tekst, "kop", ""), getattr(tekst, "stappen", ())
        lang = f"{gemeten}{e(tekst)}{e(cijfers)}"
        if kop:
            doen = (f"<ol>{''.join(f'<li>{x}</li>' for x in stappen)}</ol>" if len(stappen) > 1 else
                    "".join(f"<div>{x}</div>" for x in stappen))
            knop = ""
            if usb.WINDOWS and soort != "ok":
                mic = any("microfoon" in x for x in stappen)
                knop = (f"<div class='balk'>{knop_windows('invoer')}"
                        f"{knop_windows('microfoon', T('Microfoonprivacy openen')) if mic else ''}</div>")
            lang = (T("<b class='kop'>{0}</b> ({1}){2}{3}"
                    "<details><summary>Meer uitleg</summary>{4}</details>",
                e(kop), e(tekst.bereik), doen, knop, lang))
        meting = f"<div class='melding {soort} uitslag'>{lang}</div>"
    r = r or {}
    # Vraagt de uitslag er al om, dan niet nog een blok over Audioverbeteringen
    verbetering = "" if "Audioverbeteringen</b>" in meting else html_verbetering_live([r.get("geluidskaart")])
    m = mixer(r.get("geluidskaart"))
    # De schuif staat ook hier: de luistertest slaat hem eerst op en meet dan met die stand
    schuif = (niveau_balk(m, r, "ontvang", T("Ontvangstniveau"), T("wordt opgeslagen bij de luistertest")) +
              "<div style='height:8px'></div>") if "ontvang" in m else ""
    return T("""<section id="luister"><h2>3 Luistertest</h2><p class="uitleg">Komt er geluid van de set binnen? Open de
squelch (ruisonderdrukking) van de set, zodat je ruis hoort, en tik op de knop.</p>{0}{1}{2}
<form method="post" action="/luistertest" data-bezig="AX25Chat luistert">{3}{4}<button type="submit" class="licht">Luistertest</button></form></section>""",
        meting, html_kaart_was(r), verbetering, verborgen, schuif)


def html_test(verborgen, r, uitslag=""):
    m = mixer(r.get("geluidskaart"))
    ptt = T("Geen PTT-aansluiting gekozen: de set moet op VOX staan.") if r.get("ptt_methode") == "VOX" else ""

    def balk(sleutel, titel, uitleg):
        return niveau_balk(m, r, sleutel, titel, uitleg)

    if DELEN_PLEK in uitslag:
        uitslag = uitslag.replace(DELEN_PLEK, html_werkte(verborgen, r))
    return T("""<section id="test"><h2>4 Geluidsniveau en testuitzending</h2>{0}
<form method="post" action="/radiotest">{1}
{2}
{3}
<p class="uitleg" style="margin-top:8px">De testknoppen slaan eerst de niveaus op. Daarna zendt AX25Chat een kort testbericht
met jouw roepnaam. Gaat de set op <b>zenden</b> (zendlampje)? Luister op een tweede ontvanger: schoon packet-geluid,
niet vervormd. <b>Lang</b> houdt de zender ongeveer 6 seconden aan (vermogen en SWR aflezen).</p>
{4}
<div class="balk"><button type="submit" name="duur" value="kort">Opslaan + testuitzending</button>
<button type="submit" name="duur" value="lang" class="licht">Lang (6 s)</button>
<button type="submit" name="duur" value="opslaan" class="licht">Alleen opslaan</button></div></form>
<p class="uitleg" id="naar-ptt" style="margin-top:10px">Zendt je set niet, of hoor je geen geluid? <a href="#ptt"><b>Test dan de PTT</b></a>, met en zonder toon.</p>
<h3 style="margin-top:16px">Gehoorde stations (laatste 24 uur)</h3>
{5}</section>""",
        uitslag, verborgen, balk("zend", T("Zendniveau"), T("AX25Chat naar de set: bepaalt de zwaai")),
        balk("ontvang", T("Ontvangstniveau"), T("set naar AX25Chat")),
        f'<div class="melding let">{e(ptt)}</div>' if ptt else '',
        LADEN.format(deel="gehoord", tekst=T("Het log van Direwolf wordt doorzocht…"), hoog=60))


def html_gehoord():
    """Tabel met de gehoorde stations en hun audioniveau (uit het log van Direwolf; dat kost op een Pi Zero even)."""
    rijen = ""
    for x in gehoorde_stations():
        wanneer = time.strftime("%d-%m %H:%M", time.localtime(x["laatst"])) if x["laatst"] else "?"
        rijen += (f"<tr><td class='mono'><b>{e(x['call'])}</b></td><td class='mono'>{wanneer}</td>"
                  f"<td><b>{x['niveau']}</b></td><td>{e(advies_kort(x['niveau']))}</td><td>{x['aantal']}</td></tr>")
    return (T("<table><tr><th>Station</th><th>Laatst</th><th>Niveau</th><th>Advies</th><th>Aantal</th></tr>") + rijen +
            T("</table><p class='uitleg'>Niveau zoals Direwolf het meet; ideaal rond 50 (30-70).</p>")) if rijen else \
        T("<p class='uitleg'>De laatste 24 uur nog niemand gehoord.</p>")


@een_tegelijk
def bewaar_niveaus(f):
    """Niveaus uit een formulier opslaan (radio.json en Mijn sets) en op de geluidskaart zetten. Geeft (r, [fouten])."""
    r = instellingen()
    for sleutel in ("zend", "ontvang"):
        if f.get(f"niveau_{sleutel}") not in (None, ""):
            try:
                r[f"niveau_{sleutel}"] = max(0, min(100, int(f[f"niveau_{sleutel}"])))
            except ValueError:
                pass
    schrijf(RADIO_FILE, r)
    bewaar_niveaus_bij_set(r)
    return r, zet_niveaus(r)


@een_tegelijk
def verwerk_test(roepnaam, f):
    """Formulier 'Geluidsniveau en testuitzending'. Geeft html met de uitslag."""
    r, fouten = bewaar_niveaus(f)
    uit = "".join(f'<div class="melding fout">{e(x)}</div>' for x in fouten)
    if f.get("duur") in ("kort", "lang"):
        gelukt, regels = testuitzending(roepnaam, lang=f.get("duur") == "lang")
        if not gelukt:
            uit += "".join(f'<div class="melding fout">{e(x)}</div>' for x in regels)
        else:
            uit += T('<div class="melding ok">Testbericht naar Direwolf gestuurd.</div>')
            if regels:
                uit += '<pre class="mono">' + e("\n".join(regels)) + "</pre>"
            uit += DELEN_PLEK          # html_test zet hier stap 5 'Werkte het?' (met setprofielen delen)
    elif not fouten:
        uit += T('<div class="melding ok">Niveaus opgeslagen en ingesteld.</div>')
    return uit


NA_EIGEN = []          # extra secties na Mijn frequenties (het APRS-baken), gezet door de webserver


# Plekhouder voor een traag deel: de pagina verschijnt meteen en haalt dit deel daarna op via /deel/<naam>
LADEN = "<div class='laden' data-deel='{deel}' style='min-height:{hoog}px'><p class='uitleg'>{tekst}</p></div>"


def html_radio(verborgen, bovenaan=""):
    """Tabblad Radio: station, frequenties, bakens en kaart. De set zelf staat op het tabblad Set (html_setpagina)."""
    return bovenaan + html_station(verborgen) + html_eigen(verborgen) + "".join(f(verborgen) for f in NA_EIGEN)


STAPPEN = [("zoek", M("Zoek mijn set")), ("gebruik", M("Gebruiken")), ("luister", M("Luistertest")), ("test", M("Testuitzending")),
           ("werkte", M("Werkte het?"))]


def html_stappen(stap=""):
    """De stappen bovenaan het tabblad Set; de stap waar je bent licht op."""
    doel = {"zoek": "#zoek", "gebruik": "#zoek", "luister": "#luister", "test": "#test", "werkte": "#test"}
    nr = [k for k, _ in STAPPEN].index(stap) if stap in doel else -1
    uit = ""
    for i, (k, naam) in enumerate(vertaald(STAPPEN)):
        kl = "nu" if i == nr else ("klaar" if i < nr else "")
        uit += (f'<a href="{doel[k]}" class="stap {kl}"><b>{i + 1}</b> {e(naam)}'
                f'{T(" <small>(als je wilt)</small>") if k == "luister" else ""}</a>')
    return (T('<section id="stappen" class="stappen"><h2>Set instellen in 5 stappen</h2><div class="stapbalk">{0}</div>'
            '<p class="uitleg">Zoek de set, kies het voorstel (<b>Gebruiken en bewaren</b>) en doe een testuitzending. '
            'Daarna vraagt AX25Chat of het werkte. Ontvang je niets, doe dan ook de luistertest.</p></section>',
        uit))


def html_setpagina(verborgen, bovenaan="", luister=None, test="", zoeklog_open=False, stap="", voorstellen="",
                   controle=None, ptt=None, kaarten=()):
    """Tabblad Set: de huidige set, Zoek mijn set (met setprofielen), mijn sets, luistertest, testuitzending, handmatig."""
    r = instellingen()
    deelvraag = "" if DELEN_PLEK in (test or "") else html_deelvraag(verborgen, r)      # na de test: stap 5 zelf
    return (html_stappen(stap) + bovenaan + html_set(verborgen, r, controle=controle) + html_later_verstuurd(verborgen) + deelvraag + html_zoek(verborgen, zoeklog_open, voorstellen, kaarten or [r.get("geluidskaart")]) +
            html_profielen(verborgen, r) + html_luister(verborgen, luister, r) + html_test(verborgen, r, test) +
            html_handmatig(verborgen, r, ptt) + BEZIG_SCRIPT)


def stand(r=None):
    """Frequentie, mode en snelheid voor de balk bovenaan (webpagina en app). Dit is wat AX25Chat heeft ingesteld
    (met CAT zet de bewaker de set daar ook op); het korte uitstapje van het baken naar 144,800 telt niet mee.
    Geeft {'hz', 'mhz', 'mode', 'baud', 'kort'}; kort = '144,925 · FM-D · 1200 Bd' (past op een smal scherm)."""
    r = r or instellingen()
    hz = rig.ingestelde_frequentie() or 0
    d = lees(STATION_FILE, {}) or {}
    mode = rig.MODE_NAAM.get(rig.doelmode(r, hz)) if hz or d.get("mode") in rig.MODE_NAAM else ""
    baud = modem(r, hz)
    luisteren = rig.is_cb(hz)
    kort = " · ".join(x for x in (rig.mhz(hz).replace(" MHz", "") if hz else T("freq. op de set"), mode, f"{baud} Bd",
                                  T("luisteren") if luisteren else "") if x)
    return {"hz": hz, "mhz": rig.mhz(hz) if hz else "", "mode": mode or "", "baud": baud, "kort": kort,
            "cat": bool(rig.cat_actief(r)), "luisteren": luisteren}


def html_stand(st=None):
    """De balk-tekst als HTML; op een smal scherm vallen 'MHz' en 'baud' weg (CSS: .breed)."""
    st = st or stand()
    delen = ([f"<b>{e(st['mhz'].replace(' MHz', ''))}</b><span class=breed> MHz</span>"] if st["hz"]
             else [T("freq. op de set")]) + ([e(st["mode"])] if st["mode"] else []) + \
        [T("{0}<span class=breed> baud</span><span class=smal> Bd</span>", st['baud'])] + \
        ([T("<b title='CB 27 MHz: alleen luisteren, AX25Chat zendt hier niet'>luisteren</b>")] if st.get("luisteren") else [])
    return " · ".join(delen)


def html_set_kort(r=None):
    """Eén regel voor het tabblad Status."""
    r = r or instellingen()
    doel = rig.doelfrequentie()
    naam = e(r.get("set_naam") or T("Set"))
    if not rig.cat_actief(r):
        return T("<tr><td>{0}</td><td>{1} (geen CAT)</td></tr>",
            naam, T('Zet de set op <b>') + rig.mhz(doel) + '</b>' if doel else T('frequentie zelf ingesteld'))
    st = set_status()
    if "fout" in st:
        return T("<tr><td>{0} (CAT)</td><td style='color:var(--rood)'>geen verbinding - tabblad Set</td></tr>", naam)
    goed = not doel or abs(st["frequentie"] - doel) <= 100
    return (f"<tr><td>{naam} (CAT)</td><td><b>{rig.mhz(st['frequentie'])}</b> {e(st.get('mode') or '')} "
            f"{'✓' if goed else T('<span style=color:var(--rood)>wordt teruggezet naar ') + rig.mhz(doel) + '</span>'}</td></tr>")


def hotspot_status():
    h = lees(HOTSPOT_FILE, {}) or {}
    aan = dienst_status("ax25chat-ap") == "active"
    st = _uit(["iw", "dev", "wlan0", "station", "dump"])
    return {"aan": aan, "ssid": h.get("ssid", ""), "wachtwoord": h.get("wachtwoord", ""), "clients": st.count("Station ")}


# ---------------------------------------------------------------------------
# PC: Direwolf en rigctld start het programma zelf (op de Pi doet systemd dat)
# ---------------------------------------------------------------------------

DIREWOLF = systeem.programma("direwolf")
RIGCTLD = systeem.programma("rigctld")


def _pc_rigctld():
    """Zoals start_rigctld.sh: alleen als CAT is gekozen (rigctld.env)."""
    env = {}
    try:
        with open(rig.ENV_FILE, encoding="utf-8") as f:
            for regel in f:
                k, _, v = regel.strip().partition("=")
                env[k] = v
    except OSError:
        return None
    if not env.get("MODEL") or not env.get("POORT"):
        return None
    return [RIGCTLD, "-m", env["MODEL"], "-r", rig.hamlib_poort(env["POORT"]), "-s", env.get("BAUD") or "19200",
            "-T", "127.0.0.1", "-t", str(rig.POORT)] + (["-C", env["CONF"]] if env.get("CONF") else [])


def _pc_direwolf():
    # -a 5: elke 5 s het ontvangstniveau in het logboek (luistertest op Windows: midden van 3 metingen, zonder
    # Direwolf te stoppen)
    return [DIREWOLF, "-c", DIREWOLF_CONF, "-t", "0", "-q", "d", "-a", "5"] if os.path.exists(DIREWOLF_CONF) else None


def kopieer_direwolf_data(bron=None, doel=None):
    """Windows: tocalls.yaml en symbols-new.txt (en symbolsX.txt) uit direwolf/data naar de map waarin Direwolf draait.
    Direwolf zoekt ze in zijn werkmap; zonder die bestanden kan hij het type set en de nieuwe APRS-symbolen van
    andere stations niet benoemen ('Could not open tocalls.yaml / symbols-new.txt' in het log)."""
    import shutil
    bron = bron or os.path.join(os.path.dirname(DIREWOLF or ""), "data")
    doel = doel or systeem.MAP
    if not os.path.isdir(bron):
        return
    for naam in ("tocalls.yaml", "symbols-new.txt", "symbolsX.txt"):
        van, naar = os.path.join(bron, naam), os.path.join(doel, naam)
        try:
            if os.path.isfile(van) and (not os.path.isfile(naar) or os.path.getmtime(van) > os.path.getmtime(naar)):
                shutil.copy2(van, naar)
        except OSError:
            pass


def _pc_voor_direwolf():
    """Zoals ExecStartPre in ax25chat-direwolf.service: niveaus zetten, bij CAT de set instellen."""
    kopieer_direwolf_data()
    kaart_voor_direwolf()
    for x in zet_niveaus():
        systeem._logregel(DW, "[AX25Chat] " + x)
    systeem._logregel(DW, "[AX25Chat] " + rig.wacht_en_zet())


if not systeem.IS_PI:
    systeem.meld_dienst(RIGD, _pc_rigctld)
    systeem.meld_dienst(DW, _pc_direwolf, voor=_pc_voor_direwolf)


if __name__ == "__main__":
    if "--niveau" in sys.argv:          # door ax25chat-direwolf.service bij het starten
        for x in zet_niveaus():
            print(x, file=sys.stderr)
