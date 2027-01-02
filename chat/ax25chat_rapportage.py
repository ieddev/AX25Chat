"""
ax25chat_rapportage.py - gehoorde packetstations melden aan PSKReporter (tabblad Rapportage, alleen op een PC).

PSKReporter (https://pskreporter.info) is een ontvangstkaart: programma's melden welke stations ze hoorden, op
welke frequentie en in welke modus. Een melding "ik ben QRV op 144,925" bestaat niet; wel "PD3PAM hoorde PD4R
op 144,925 MHz in modus PKT". Daardoor sta je zelf op de kaart als luisteraar op die band, en wie jouw
tekstbaken hoort (en ook meldt), zet jou als zender op die frequentie.

Wat AX25Chat meldt:
- alleen frames die echt gehoord zijn, op de chatfrequentie (Station) en/of de tekstbakenfrequentie
- niet op 144,800 of 10,1476 (APRS: daar is aprs.fi voor), niet op CB (27 MHz), niet op de Pi (hotspot)
- met CAT: alleen als de set echt op die frequentie staat. Een HF-set die 144,390 weigert, blijft op HF staan en
  hoort daar ook packet; dat hoort niet als 2 m op de kaart
- via een digipeater: de digipeater, want die heb je gehoord (niet de oorspronkelijke afzender)
- roepnaam zonder SSID (PD4R-12 -> PD4R), modus PKT (ADIF), frequentie in Hz

Regels van PSKReporter (pskreporter.info/pskdev.html), die hier worden aangehouden:
- hoogstens één pakketje per 5 minuten (met wat willekeur, niet op de klok)
- elke roepnaam hoogstens eens per 5 minuten; zonder verandering (zelfde frequentie) eens per 25 minuten
- de beschrijving van de velden (templates) in de eerste 3 pakketjes en daarna eens per uur
- steeds dezelfde UDP-bronpoort en hetzelfde willekeurige sessienummer
- controle: pskreporter.info/cgi-bin/psk-analysis.pl toont wat de server ontving van het adres waarmee je kijkt

Het formaat is IPFIX (RFC 5101/7011) met enterprise-nummer 30351. Alleen standaard-Python.
"""

import random
import re
import socket
import struct
import threading
import time

import ax25chat_aprs as aprs
import ax25chat_locator as locator
import ax25chat_radio as radio
import ax25chat_rig as rig
import ax25chat_systeem as systeem
from ax25chat_taal import T

ECHT = ("report.pskreporter.info", 4739)
MODUS = "PKT"
INTERVAL = 300                       # seconden tussen twee pakketjes (minimaal)
WILLEKEUR = 45                       # tot zoveel seconden extra, zodat niet iedereen tegelijk stuurt
PER_CALL = 300                       # een roepnaam hoogstens eens per 5 minuten
ZELFDE = 1500                        # ongewijzigd (zelfde frequentie): eens per 25 min, zodat elk tekstbaken van 30 min meekomt (Gert 14-12)
TEMPLATES_ELKE = 3600
MAX_PAKKET = 1300                    # bytes: ruim onder een gewone MTU
STANDAARD = {"aan": False, "chat": True, "tekstbaken": True, "locator": "", "antenne": ""}
ANTENNE_MAX = 60
ANTENNE_RE = re.compile(r"[^ -~]")
# Een amateurroepnaam: prefix, een cijfer, en eindigt op een letter (dus geen WIDE2, ID, CQ of BEACON)
ROEPNAAM_RE = re.compile(r"^(?=.*[0-9])(?=.*[A-Z])[A-Z0-9]{1,3}[0-9][A-Z0-9]{0,3}[A-Z]$")
GEEN = {"ID", "CQ", "QST", "ALL", "BEACON", "MAIL", "NOCALL", "N0CALL"}

ENTERPRISE = 30351
RX_TEMPLATE = 0x9992
TX_TEMPLATE = 0x9993
VAR = 0xFFFF                         # veld met variabele lengte


def instellingen():
    t = dict(STANDAARD)
    t.update(radio.station().get("rapportage") or {})
    return t


def kan_hier():
    """Op de Pi niet: die draait als hotspot en heeft onderweg geen internet."""
    return not systeem.IS_PI


def frequenties(t=None):
    """{hz: 'chat'/'tekstbaken'} waarop gemeld wordt (APRS en CB nooit)."""
    t = t or instellingen()
    uit = {}
    station = rig.ingestelde_frequentie()
    if t.get("tekstbaken"):
        tb = radio.station().get("tekstbaken") or {}
        hz = int(tb.get("frequentie") or 0) or station
        if hz and tb.get("aan"):
            uit[hz] = "tekstbaken"
    if t.get("chat") and station:
        uit[station] = "chat"
    return {hz: w for hz, w in uit.items()
            if hz not in (rig.aprs_freq(), getattr(rig, "APRS_HF_FREQ", 0)) and not rig.is_cb(hz)}


SPELING = 1000                       # Hz: zover mag de set naast de ingestelde frequentie staan (met de hand bijgestemd)
TOON = 1700                          # Hz: midden tussen de tonen, bij 300 baud (1600/1800) en 1200 baud (1200/2200)


def rf_frequentie(hz):
    """De frequentie die PSKReporter krijgt. Op SSB (USB-D/LSB-D) zit het signaal niet op de dial-frequentie maar
    1700 Hz erboven (USB) of eronder (LSB), net als WSJT-X dial + audiotoon meldt. FM: de frequentie zelf."""
    try:
        mode = str(rig.doelmode(radio.instellingen(), hz) or "").upper()
    except Exception:
        mode = "PKTUSB" if rig.is_hf(hz) else ""
    if "USB" in mode:
        return hz + TOON
    if "LSB" in mode:
        return hz - TOON
    return hz


def set_elders(hz):
    """Waarom een frame niet op hz gehoord kan zijn ('' = in orde): met CAT vragen waar de set echt staat. Zonder CAT
    is dat niet te weten en geldt de gekozen frequentie."""
    if not rig.cat_actief(radio.instellingen()):
        return ""
    echt = rig.lees_frequentie()
    if echt is None:
        return T("niet gemeld: de set is via CAT niet uit te lezen, dus het is niet zeker dat hij op {0} staat", rig.mhz(hz))
    if abs(echt - hz) > SPELING:
        return T("niet gemeld: de set staat op {0}, niet op {1}", rig.mhz(echt), rig.mhz(hz))
    return ""


def van_positie(lat, lon):
    """(lat, lon) -> locator van 6 tekens, bijv. (52.25, 6.16) -> 'JO32BG'."""
    lon, lat = float(lon) + 180, float(lat) + 90
    if not (0 <= lon < 360 and 0 <= lat < 180):
        return ""
    a = chr(65 + int(lon // 20)) + chr(65 + int(lat // 10))
    b = str(int(lon % 20 // 2)) + str(int(lat % 10))
    c = chr(65 + int(lon % 2 * 12)) + chr(65 + int(lat % 1 * 24))
    return a + b + c


def basis(call):
    """'pd4r-12' -> 'PD4R'; '' als het geen gewone amateurroepnaam is."""
    c = str(call or "").strip().upper().rstrip("*").split("-")[0]
    return c if c not in GEEN and ROEPNAAM_RE.match(c) else ""


# ---------------------------------------------------------------------------
# IPFIX
# ---------------------------------------------------------------------------

def _veld(nummer, lengte):
    return struct.pack(">HHI", 0x8000 | nummer, lengte, ENTERPRISE)


def _set(set_id, inhoud):
    inhoud += b"\0" * (-(len(inhoud) + 4) % 4)
    return struct.pack(">HH", set_id, len(inhoud) + 4) + inhoud


def templates():
    """De twee beschrijvingen: ontvanger (options template, set 3) en zender (template, set 2)."""
    rx = struct.pack(">HHH", RX_TEMPLATE, 4, 0) + _veld(2, VAR) + _veld(4, VAR) + _veld(8, VAR) + _veld(9, VAR)
    tx = (struct.pack(">HH", TX_TEMPLATE, 6) + _veld(1, VAR) + _veld(5, 4) + _veld(10, VAR) + _veld(11, 1)
          + _veld(3, VAR) + struct.pack(">HH", 150, 4))          # 150 = flowStartSeconds (standaard IPFIX)
    return _set(3, rx) + _set(2, tx)


def _tekst(s):
    b = str(s or "").encode("ascii", "replace")[:254]
    return bytes([len(b)]) + b


def ontvanger(call, loc, software, antenne=""):
    return _set(RX_TEMPLATE, _tekst(call) + _tekst(loc) + _tekst(software) + _tekst(antenne))


def zender_record(m):
    """m = {call, hz, tijd, locator}"""
    return (_tekst(m["call"]) + struct.pack(">I", int(m["hz"])) + _tekst(MODUS) + b"\x01"
            + _tekst(m.get("locator") or "") + struct.pack(">I", int(m["tijd"])))


def pakket(volgnummer, sessie, rx, records, met_templates, nu=None):
    """Een heel IPFIX-bericht. records = lijst met bytes van zender_record()."""
    inhoud = (templates() if met_templates else b"") + rx
    if records:
        inhoud += _set(TX_TEMPLATE, b"".join(records))
    kop = struct.pack(">HHIII", 10, len(inhoud) + 16, int(nu or time.time()), volgnummer, sessie)
    return kop + inhoud


def lees_pakket(data):
    """Terug naar leesbaar (voor de tests en het log): {'sets': [(set_id, lengte)], 'zenders': [...], 'ontvanger': [...]}"""
    versie, lengte, tijd, volg, sessie = struct.unpack(">HHIII", data[:16])
    uit = {"versie": versie, "lengte": lengte, "tijd": tijd, "volg": volg, "sessie": sessie, "sets": [],
           "zenders": [], "ontvanger": None}
    p = 16
    while p < len(data):
        sid, sl = struct.unpack(">HH", data[p:p + 4])
        uit["sets"].append((sid, sl))
        inhoud, q = data[p + 4:p + sl], 0

        def tekst():
            nonlocal q
            n = inhoud[q]
            s = inhoud[q + 1:q + 1 + n].decode("ascii")
            q += 1 + n
            return s
        if sid == RX_TEMPLATE:
            uit["ontvanger"] = [tekst() for _ in range(4)]
        elif sid == TX_TEMPLATE:
            while q < len(inhoud) and inhoud[q] != 0:
                call = tekst()
                hz = struct.unpack(">I", inhoud[q:q + 4])[0]
                q += 4
                modus = tekst()
                bron = inhoud[q]
                q += 1
                loc = tekst()
                t = struct.unpack(">I", inhoud[q:q + 4])[0]
                q += 4
                uit["zenders"].append({"call": call, "hz": hz, "modus": modus, "bron": bron, "locator": loc, "tijd": t})
        p += sl
    return uit


# ---------------------------------------------------------------------------
# De melder
# ---------------------------------------------------------------------------

class Rapportage:
    """Verzamelt gehoorde stations (via Chat.bij_gehoord) en stuurt ze eens per 5 minuten naar PSKReporter."""

    def __init__(self, chat, mijn_positie=lambda: None, software="AX25Chat", log=print, klok=time.time,
                 start=True, stuur=None):
        self.chat = chat
        self.mijn_positie = mijn_positie         # f() -> {'lat', 'lon'} of None (GPS of vaste positie van het baken)
        self.software = software                 # str of f() -> 'AX25Chat 0.58'
        self.log, self.klok = log, klok
        self.lock = threading.Lock()
        self.wacht = {}                          # call -> {call, hz, tijd, locator}: nog te melden
        self.gemeld = {}                         # call -> (hz, tijd): laatst gemeld
        self.laatst = 0.0                        # laatste pakketje
        self.volgende = 0.0
        self.pakketten = 0                       # in deze sessie verstuurd (voor de templates)
        self.records = 0                         # IPFIX-volgnummer: aantal verstuurde records
        self.templates_om = 0.0
        self.sessie = random.getrandbits(32)
        self.aantal = 0                          # stations gemeld sinds de start
        self.laatst_gemeld = []                  # [(tijd, call, hz)] voor het tabblad
        self.laatst_gehoord = None               # (tijd, roepnaam, wat ermee gebeurde) voor het tabblad
        self.stand = ""
        self.socks = {}                          # per adresfamilie (IPv6/IPv4) één socket: steeds dezelfde bronpoort
        self.via = ""                            # 'IPv6' of 'IPv4': waarlangs het laatste pakketje ging
        self._stuur = stuur or self._udp
        if hasattr(chat, "bij_gehoord"):
            chat.bij_gehoord.append(self.gehoord)
        if start and kan_hier():
            threading.Thread(target=self._run, daemon=True, name="rapportage").start()

    # -- welke frequenties --

    def frequenties(self, t=None):
        return frequenties(t)

    def mijn_locator(self, t=None):
        t = t or instellingen()
        loc = locator.schoon(t.get("locator"))
        if loc:
            return loc
        try:
            pos = self.mijn_positie()
        except Exception:
            pos = None
        return van_positie(pos["lat"], pos["lon"]) if pos else ""

    def locator_van(self, call):
        """Locator van een gehoord station, als AX25Chat die kent (APRS-positie of locator in zijn baken)."""
        opslag = getattr(self.chat, "opslag", None)
        if not opslag:
            return ""
        try:
            for r in opslag.stations():
                if basis(r.get("call")) == call and r.get("lat") is not None:
                    return van_positie(r["lat"], r["lon"])
            for r in opslag.locators():
                if basis(r.get("call")) == call:
                    return locator.schoon(r.get("locator"))[:6]
        except Exception:
            pass
        return ""

    # -- horen --

    def gehoord(self, van, pad, tekst="", aan=""):
        """Door Chat aangeroepen voor elk gehoord frame (niet mijn eigen). Wat er met het laatst gehoorde frame
        gebeurde, staat in self.laatst_gehoord (voor het tabblad), zodat je ziet waarom iets niet gemeld wordt."""
        try:
            reden = self._gehoord(van, pad, tekst, aan)
        except Exception as fout:                # nooit stil: in het log en op het tabblad
            reden = T("Fout in Rapportage: {0}", fout)
            self.log(f"[-] Rapportage, gehoord {van}: {fout}")
        if reden is not None:
            self.laatst_gehoord = (self.klok(), str(van).upper(), reden)

    def _gehoord(self, van, pad, tekst="", aan=""):
        """Geeft wat er met het frame gebeurde (tekst), of None als melden uit staat."""
        if not kan_hier():
            return None
        t = instellingen()
        if not t.get("aan"):
            return None
        if aprs.is_aprs(aan, tekst):             # APRS hoort op 144,800 (ook bij dual receive zonder CAT): nooit melden
            return T("niet gemeld: APRS-pakket (APRS wordt niet gemeld)")
        hz = rig.doelfrequentie()                # waar de set nu echt staat (ook tijdens een uitstapje)
        if not hz:
            return T("niet gemeld: de frequentie is niet bekend (Station staat op Zelf instellen)")
        if hz not in self.frequenties(t):
            return T("niet gemeld: gehoord op {0}, daar wordt niet gemeld", rig.mhz(hz))
        wie = aprs.digipeater(list(pad or ()))
        call = basis(wie or van) if wie != T("een digipeater") else ""
        if not call:
            return T("niet gemeld: geen gewone roepnaam") + (f" ({wie})" if wie else "")
        if self.chat.is_mij(call):
            return T("niet gemeld: mijn eigen roepnaam")
        nu = self.klok()
        with self.lock:
            vorig = self.gemeld.get(call)
            if vorig and (nu - vorig[1] < PER_CALL or (vorig[0] == rf_frequentie(hz) and nu - vorig[1] < ZELFDE)):
                return (T("{0} is om {1} al gemeld; "
                        "zelfde frequentie: pas na 25 minuten weer",
                    call, time.strftime('%H:%M', time.localtime(vorig[1]))))
            klaar = call in self.wacht
        if not klaar:
            elders = set_elders(hz)              # pas hier (en buiten de lock): CAT kost tijd
            if elders:
                return elders
            loc = self.locator_van(call)
            with self.lock:
                self.wacht.setdefault(call, {"call": call, "hz": rf_frequentie(hz), "tijd": nu, "locator": loc})
        return T("{0} staat klaar om gemeld te worden (binnen 5 minuten)", call)

    # -- versturen --

    def _udp(self, data, waar, opzoeken=socket.getaddrinfo):
        """Net als WSJT-X: het adres van de server opzoeken en het eerste nemen dat werkt. Met IPv6 thuis is
        dat meestal IPv6 (en dan zie je je pakketjes op psk-analysis, want je browser kijkt ook via IPv6);
        lukt IPv6 niet, dan IPv4."""
        fout = None
        for familie, soort, proto, _, adres in opzoeken(waar[0], waar[1], 0, socket.SOCK_DGRAM):
            if familie not in (socket.AF_INET, socket.AF_INET6):
                continue
            try:
                sock = self.socks.get(familie)
                if not sock:
                    sock = socket.socket(familie, soort, proto)
                    sock.bind(("::" if familie == socket.AF_INET6 else "", 0))
                    self.socks[familie] = sock
                sock.sendto(data, adres)
                self.via = "IPv6" if familie == socket.AF_INET6 else "IPv4"
                return
            except OSError as e:                 # bijv. geen IPv6-route: dan het volgende adres
                fout = e
        raise fout or OSError(T("{0} niet gevonden", waar[0]))

    def stap(self):
        """Eén keer kijken of er iets weg moet. Geeft het aantal gemelde stations (0 = niets gestuurd)."""
        t, nu = instellingen(), self.klok()
        if not kan_hier():
            self.stand = T("Melden aan PSKReporter kan niet op de Pi (die heeft onderweg geen internet).")
            return 0
        if not t.get("aan"):
            self.stand = T("Melden staat uit.")
            return 0
        loc = self.mijn_locator(t)
        if not loc:
            self.stand = T("Vul je locator in (of geef het APRS-baken een positie); zonder locator meldt AX25Chat niets.")
            return 0
        if not self.frequenties(t):
            self.stand = (T("Er is geen frequentie om te melden: Station staat op 'Zelf instellen' of op APRS/CB, "
                          "en het tekstbaken staat uit."))
            return 0
        if self.laatst > nu:                     # klok teruggezet
            self.laatst = self.volgende = 0
        if nu < self.volgende:
            if not self.wacht:
                self.stand = self._wacht_tekst()
            return 0
        with self.lock:
            klaar = sorted(self.wacht.values(), key=lambda m: m["tijd"])
            self.wacht = {}
        if not klaar:
            self.stand = self._wacht_tekst()
            return 0
        software = self.software() if callable(self.software) else self.software
        rx = ontvanger(self.chat.mijn_call().split("-")[0], loc, software,
                       ANTENNE_RE.sub("", str(t.get("antenne") or ""))[:ANTENNE_MAX])
        waar = ECHT
        gestuurd = 0
        while klaar:
            met_t = self.pakketten < 3 or nu - self.templates_om >= TEMPLATES_ELKE
            vast = len(pakket(0, 0, rx, [], met_t))
            records, lengte = [], vast + 4
            while klaar and lengte + len(zender_record(klaar[0])) + 3 <= MAX_PAKKET:
                r = zender_record(klaar[0])
                records.append((klaar.pop(0), r))
                lengte += len(r)
            if not records:                      # (kan niet: één record is altijd klein genoeg)
                break
            data = pakket(self.records, self.sessie, rx, [r for _, r in records], met_t, nu)
            try:
                self._stuur(data, waar)
            except Exception as fout:             # (ook andere fouten dan OSError: anders zou de melding stil verdwijnen)
                self.stand = T("Versturen naar PSKReporter lukte niet ({0}). Is er internet?", fout)
                with self.lock:                  # volgende keer opnieuw
                    for m, _ in records:
                        self.wacht.setdefault(m["call"], m)
                self.volgende = nu + INTERVAL + random.uniform(0, WILLEKEUR)
                return gestuurd
            self.pakketten += 1
            self.records += len(records) + 1
            if met_t:
                self.templates_om = nu
            for m, _ in records:
                self.gemeld[m["call"]] = (m["hz"], nu)
                self.laatst_gemeld.insert(0, (nu, m["call"], m["hz"]))
            gestuurd += len(records)
        del self.laatst_gemeld[20:]
        self.aantal += gestuurd
        self.laatst = nu
        self.volgende = nu + INTERVAL + random.uniform(0, WILLEKEUR)
        oud = nu - 2 * ZELFDE
        self.gemeld = {c: v for c, v in self.gemeld.items() if v[1] > oud}
        doel = "PSKReporter"
        if self.via:
            doel += T(" via {0}", self.via)
        self.stand = T("Melden staat aan; om {0} {1} station(s) gemeld aan {2}.",
            time.strftime('%H:%M', time.localtime(nu)), gestuurd, doel)
        self.log("PSKReporter: "
                 + ", ".join(f"{c} {rig.mhz(hz)}" for _, c, hz in self.laatst_gemeld[:gestuurd]))
        return gestuurd

    def _wacht_tekst(self):
        """Niets te melden: zeg wanneer de laatste melding was (niet doen alsof er nog nooit iets gemeld is)."""
        if self.laatst and self.laatst_gemeld:
            return (T("Melden staat aan; laatste melding om {0}", time.strftime('%H:%M', time.localtime(self.laatst)))
                    + (T(" via {0}", self.via) if self.via else "") + T(". Wacht op het volgende gehoorde station."))
        return T("Melden staat aan; nog niemand gehoord om te melden.")

    def _run(self):
        time.sleep(30)
        while True:
            try:
                self.stap()
            except Exception as e:
                self.stand = T("Fout in Rapportage: {0}", e)
                self.log(f"[-] Rapportage: {e}")
            time.sleep(10)


# ---------------------------------------------------------------------------
# Tabblad Rapportage
# ---------------------------------------------------------------------------

def verwerk(f):
    """Formulier van het tabblad Rapportage. Geeft (fouten, melding)."""
    t = instellingen()
    fouten = []
    t["aan"] = f.get("aan") == "1"
    t["chat"] = f.get("chat") == "1"
    t["tekstbaken"] = f.get("tekstbaken") == "1"
    t.pop("proef", None)                        # oude proefstand (testpoort) bestaat niet meer
    ruw = (f.get("locator") or "").strip()
    loc = locator.schoon(ruw)
    if ruw and (not loc or len(loc) < 6):
        fouten.append(T("Locator: 6 tekens, bijv. JO32BG (leeg = uit de positie van het APRS-baken)."))
    t["locator"] = loc[:6] if loc else ""
    antenne = " ".join((f.get("antenne") or "").split())
    if ANTENNE_RE.search(antenne):
        fouten.append(T("Antenne: alleen gewone letters, cijfers en leestekens."))
    t["antenne"] = ANTENNE_RE.sub("", antenne)[:ANTENNE_MAX]
    if t["aan"] and not (t["chat"] or t["tekstbaken"]):
        fouten.append(T("Kies minstens één frequentie om te melden (chat of tekstbaken)."))
    if fouten:
        return fouten, None
    s = radio.station()
    s["rapportage"] = t
    radio.schrijf(radio.STATION_FILE, s)
    if not t["aan"]:
        return [], T("Opgeslagen. Melden aan PSKReporter staat uit.")
    return [], T("Opgeslagen. AX25Chat meldt gehoorde stations aan PSKReporter.")


def html(verborgen, rp=None):
    e = radio.e
    t = instellingen()
    if not kan_hier():
        return (T("<section id='rapportage'><h2>Rapportage</h2><p class='uitleg'>Melden aan PSKReporter kan alleen "
                "op een PC (Linux of Windows): de Pi draait als hotspot en heeft onderweg geen internet.</p></section>"))
    mij = (rp.chat.mijn_call() if rp else str(radio.station().get("roepnaam") or "")).split("-")[0]
    stand = (rp.stand if rp else "") or (T("Melden staat aan.") if t["aan"] else T("Melden staat uit."))
    freqs = frequenties(t)
    tb = radio.station().get("tekstbaken") or {}
    station = rig.ingestelde_frequentie()
    tb_hz = int(tb.get("frequentie") or 0) or station
    chat_txt = rig.mhz(station) if station else T("Zelf instellen (dan meldt AX25Chat niets)")
    if station in (rig.aprs_freq(), getattr(rig, "APRS_HF_FREQ", 0)) or rig.is_cb(station):
        chat_txt += T(" - APRS/CB, wordt niet gemeld")
    if not tb.get("aan"):
        tb_txt = T("het tekstbaken staat uit (Radio → Tekstbaken)")
    elif tb_hz == station:
        tb_txt = T("{0}, gelijk aan de chatfrequentie", rig.mhz(tb_hz)) if tb_hz else T("waar Station staat")
    else:
        tb_txt = rig.mhz(tb_hz)
    eigen = rp.mijn_locator(t) if rp else locator.schoon(t.get("locator"))
    lijst = ""
    if rp and rp.laatst_gehoord:
        tijd, wie, wat = rp.laatst_gehoord
        lijst += (T("<p class='uitleg'>Laatst gehoord: <b>{0}</b> om {1}"
                  " – {2}.</p>", e(wie), time.strftime('%H:%M', time.localtime(tijd)), e(wat)))
    if rp and rp.laatst_gemeld:
        rijen = "".join(f"<tr><td>{time.strftime('%H:%M', time.localtime(tijd))}</td><td>{e(c)}</td>"
                        f"<td>{e(rig.mhz(hz))}</td></tr>" for tijd, c, hz in rp.laatst_gemeld[:10])
        lijst += (T("<h3>Laatst gemeld</h3><table><tr><th>Tijd</th><th>Station</th><th>Frequentie</th></tr>{0}</table>"
                 "<p class='uitleg'>Sinds de start {1} gemeld.</p>", rijen, rp.aantal))
    lijst += (T("<p class='uitleg'>AX25Chat stuurt hoogstens eens per 5 minuten een melding; hetzelfde station op "
              "dezelfde frequentie hoogstens eens per 25 minuten.</p>"))
    kaart = (f"https://pskreporter.info/pskmap.html?preset&callsign={e(mij)}&mode={MODUS}&timerange=86400"
             if mij else "https://pskreporter.info/pskmap.html")
    vink = lambda k: " checked" if t.get(k) else ""            # noqa: E731
    return T("""<section id="rapportage"><h2>Melden aan PSKReporter</h2><p class="uitleg">PSKReporter is een kaart
van wie wie hoort. AX25Chat meldt de packetstations die het hoort op je chat- en tekstbakenfrequentie (modus PKT).
Zo sta je zelf op de kaart als luisteraar op die band, en wie jouw tekstbaken hoort en ook meldt, zet jou op de kaart
op die frequentie. APRS ({0}) en CB worden nooit gemeld.</p>
<p class="melding {1}" style="margin:0 0 8px">{2}</p>
<form method="post" action="/rapportage">{3}
<label><input type="checkbox" name="aan" value="1"{4} style="width:auto"> Gehoorde stations melden aan PSKReporter</label>
<h3>Welke frequenties</h3>
<label><input type="checkbox" name="chat" value="1"{5} style="width:auto"> Chatfrequentie
<small>nu: {6}</small></label>
<label><input type="checkbox" name="tekstbaken" value="1"{7} style="width:auto"> Tekstbakenfrequentie
<small>nu: {8}{9}</small></label>
<p class="uitleg">Gemeld wordt nu op: {10}.</p>
<div class="rij"><div><label>Mijn locator <small>leeg = uit de positie van het APRS-baken{11}</small></label>
<input type="text" name="locator" maxlength="6" value="{12}" placeholder="{13}"></div>
<div><label>Antenne <small>mag leeg, bijv. X-50 op 10 m</small></label>
<input type="text" name="antenne" maxlength="{14}" value="{15}"></div></div>
<div class="balk"><button type="submit">Opslaan</button></div></form>{16}
<p class="uitleg" style="margin-top:12px">Op de kaart: <a href="{17}" target="_blank" rel="noopener" data-extern>PSKReporter, {18}, modus PKT</a>.</p></section>""",
        rig.mhz(rig.aprs_freq()), 'ok' if t['aan'] and stand.startswith(T('Melden staat aan')) else 'let', e(stand), verborgen,
        vink('aan'), vink('chat'), e(chat_txt), vink('tekstbaken'), e(tb_txt),
        T('; daar luistert de set alleen even rond het tekstbaken') if tb.get('aan') and tb_hz != station else '',
        e(', '.join(rig.mhz(h) for h in sorted(freqs)) or T('geen')),
        (': ' + e(eigen)) if eigen and not t['locator'] else '', e(t['locator']), e(eigen or 'JO32BG'),
        ANTENNE_MAX, e(t['antenne']), lijst, kaart, e(mij or T('mijn roepnaam')))
