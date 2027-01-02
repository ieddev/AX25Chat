"""
ax25chat_bbs.py - connected mode: verbinden met een bestaande BBS (of een ander station) via Direwolf (AGW).

AX25Chat is geen BBS: het is een terminal naar een BBS. Er is steeds één verbinding tegelijk.

- Sessie: verbinden, verbreken, tekst sturen en ontvangen. De stand (verbroken, verbinden, verbonden,
  verbreken) en elke nieuwe regel gaan live naar de pagina (server-sent event 'bbs').
- Sessielog: elke verbinding wordt als tekstbestand bewaard in bbs-log/ (de laatste MAX_LOGS), om later terug te
  lezen of te downloaden.
- Automatisch opnieuw verbinden: valt een verbinding weg (geen antwoord meer, RETRYOUT), dan probeert AX25Chat het
  tot HERVERBIND_MAX keer opnieuw, met HERVERBIND_WACHT seconden ertussen. Aan/uit in station.json 'bbs_herverbinden'.
- Bericht schrijven: AX25Chat stuurt zelf SP/SB, het onderwerp, de tekst en /EX, en wacht steeds op de vraag van
  de BBS (Title/Subject, Text). Werkt met BPQ, FBB, JNOS en dergelijke.
- Post automatisch opvragen: per BBS in de lijst commando's die na het verbinden vanzelf gaan (bijv. BBS, als je
  via een node binnenkomt) en een vinkje 'post': dan vraagt AX25Chat met LM je eigen berichten op en leest de
  nieuwe (status N) met R.
- Gebeld worden: een ander station kan met jou verbinden als er geen andere verbinding is. AX25Chat stuurt dan een
  welkomsttekst en meldt het (event 'gebeld'). Aan/uit en tekst in station.json 'bbs_gebeld'. Uit, of op CB: de
  roepnaam is dan niet aangemeld bij Direwolf, zodat die een oproep niet beantwoordt.
- Mijn BBS'en: een eigen lijst (roepnaam, frequentie uit de frequentielijst, naam) in station.json.
  Mode en snelheid komen van de frequentie (Mijn frequenties of de voorkeuzelijst), net als bij Station.
"""

import os
import re
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gemeenschappelijk"))

import ax25chat_agw as agw  # noqa: E402
import ax25chat_radio as radio  # noqa: E402
import ax25chat_rig as rig  # noqa: E402
from ax25chat_taal import T

CALL_RE = re.compile(r"^[A-Z0-9]{1,6}(-([0-9]|1[0-5]))?$")
MAX_BBS = 20
MAX_REGELS = 1500                 # zoveel stukken tekst onthoudt de pagina van de sessie
MAX_TEKST = 250                   # één invoerregel
TIJD_VERBREKEN = 40               # zoveel seconden wachten op het antwoord op verbreken
HERVERBIND_MAX = 3                # zoveel keer opnieuw proberen als de verbinding wegvalt
HERVERBIND_WACHT = 30             # zoveel seconden wachten voor elke nieuwe poging
AAN_RE = re.compile(r"^[A-Z0-9]{1,6}(-([0-9]|1[0-5]))?(@[A-Z0-9.#-]{1,40})?$")
MAX_ONDERWERP = 60
MAX_BERICHT = 6000                # tekens tekst in één bericht
REGEL_BREED = 79                  # langere regels worden afgebroken (veel BBS'en knippen anders zelf)
VRAAG_ONDERWERP = re.compile(r"title|subject|onderwerp|titel", re.I)
VRAAG_TEKST = re.compile(r"text|message|tekst|bericht|/ex", re.I)
FOUT_ANTWOORD = re.compile(r"error|invalid|unknown|not allowed|onbekend|fout|\?\s*$", re.I)
KLAAR_ANTWOORD = re.compile(r">\s*$|saved|stored|queued|opgeslagen|msg\s*#?\s*\d+", re.I)
TIJD_VRAAG = 60                   # zoveel seconden wachten op de vraag van de BBS
PROMPT = re.compile(r"(>|\}[^\r\n]*)\s*$")                 # BBS-prompt (de PD4R>) of node-prompt (PD4R-12} ...)
NODE_PROMPT = re.compile(r"\}[^\r\n]*$")
NIEUW_IN_LIJST = re.compile(r"^\s*(\d+)\s.*\b[PBT]N\b", re.M)    # BPQ/FBB: nummer ... PN (persoonlijk, nog niet gelezen)
MAX_NA = 60                       # tekens 'commando's na verbinden'
MAX_AUTO_LEZEN = 5                # zoveel nieuwe berichten hoogstens vanzelf lezen
LOGMAP = os.path.join(radio.MAP, "bbs-log")
NA_VERBREKEN = 10                 # s na een verbinding voordat de roepnaam wordt afgemeld (anderen mogen niet verbinden)
MAX_WELKOM = 200                  # tekens in de welkomsttekst voor wie jou belt
MAX_LOGS = 100                    # zoveel sessielogs bewaren; de oudste gaan weg
LOGNAAM_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{6}_[A-Z0-9-]{1,9}\.txt$")


def zelfde(a, b):
    """PD4R en PD4R-0 zijn hetzelfde station."""
    def n(x):
        x = (x or "").upper()
        return x[:-2] if x.endswith("-0") else x
    return n(a) == n(b)


def tekst_van(data):
    """Bytes van de BBS -> tekst. UTF-8 als dat kan, anders Latin-1 (oudere BBS'en)."""
    data = data.rstrip(b"\0")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


# ---------------------------------------------------------------------------
# Sessielogs
# ---------------------------------------------------------------------------

def logs():
    """[{'naam', 'call', 'tijd', 'grootte'}], nieuwste eerst."""
    try:
        namen = [n for n in os.listdir(LOGMAP) if LOGNAAM_RE.match(n)]
    except OSError:
        return []
    uit = []
    for n in sorted(namen, reverse=True):
        try:
            grootte = os.path.getsize(os.path.join(LOGMAP, n))
        except OSError:
            continue
        d, t, call = n[:-4].split("_", 2)
        uit.append({"naam": n, "call": call, "grootte": grootte,
                    "tijd": f"{int(d[8:10])}-{int(d[5:7])}-{d[:4]} {t[:2]}:{t[2:4]}"})
    return uit


def log_pad(naam):
    """Pad van een sessielog, of None als de naam niet klopt of het bestand er niet is."""
    naam = str(naam or "")
    if not LOGNAAM_RE.match(naam):
        return None
    pad = os.path.join(LOGMAP, naam)
    return pad if os.path.isfile(pad) else None


def log_weg(naam):
    pad = log_pad(naam)
    if pad:
        try:
            os.remove(pad)
        except OSError:
            pass
    return bool(pad)


def _ruim_logs_op():
    for x in logs()[MAX_LOGS:]:
        log_weg(x["naam"])


# ---------------------------------------------------------------------------
# Mijn BBS'en
# ---------------------------------------------------------------------------

MAX_VIA = 2


def via_lijst(tekst):
    """'PD0ABC, pd1xyz-2' -> (['PD0ABC', 'PD1XYZ-2'], fout of ''). Hoogstens MAX_VIA digipeaters (elke hop maakt het
    trager en minder betrouwbaar)."""
    via = [agw.schoon_call(v) for v in re.split(r"[ ,]+", str(tekst or "").strip().upper()) if v]
    if len(via) > MAX_VIA or not all(CALL_RE.match(v) for v in via):
        return [], T("Via: leeg, of hoogstens {0} roepnamen van digipeaters met een komma ertussen, bijv. PD0ABC.", MAX_VIA)
    return via, ""


def splits_doel(tekst):
    """'PD4R-12 via PD0ABC' (of 'PD4R-12 v PD0ABC,PD1XYZ') -> ('PD4R-12', ['PD0ABC'], fout of '')."""
    delen = re.split(r"\s+(?:VIA|V)\s+", str(tekst or "").strip().upper(), maxsplit=1)
    via, fout = via_lijst(delen[1]) if len(delen) > 1 else ([], "")
    return agw.schoon_call(delen[0]), via, fout


def lijst():
    """[{'call', 'hz', 'naam', 'via', 'tekst'}]; hz 0 = frequentie niet wisselen; via: digipeaters, bijv. ['PD0ABC']."""
    s = radio.station()
    uit = []
    for x in s.get("bbs") or []:
        try:
            call, hz = str(x["call"]).upper(), int(x.get("hz") or 0)
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
        if CALL_RE.match(call):
            uit.append({"call": call, "hz": hz, "naam": str(x.get("naam") or "")[:30],
                        "via": via_lijst(",".join(x.get("via") or []) if isinstance(x.get("via"), list) else x.get("via"))[0],
                        "na": str(x.get("na") or "")[:MAX_NA], "post": bool(x.get("post"))})
    for x in uit:
        x["id"] = f'{x["call"]}@{x["hz"]}'           # dezelfde roepnaam kan op meer frequenties staan (node op 2 m en 70 cm)
        e = rig.instelling(x["hz"]) if x["hz"] else None
        x["tekst"] = (rig.eigen_tekst(dict(e, naam="")) if e else rig.mhz(x["hz"])) if x["hz"] else T("huidige frequentie")
    return uit


def regels_van(tekst):
    """Tekst van het berichtvenster -> regels van hoogstens REGEL_BREED tekens, afgebroken bij een spatie.
    Een regel die alleen /EX is zou het bericht te vroeg afsluiten: die krijgt een spatie ervoor."""
    uit = []
    for r in str(tekst or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        r = r.rstrip()
        while len(r) > REGEL_BREED:
            knip = r.rfind(" ", 0, REGEL_BREED + 1)
            knip = knip if knip > 20 else REGEL_BREED
            uit.append(r[:knip].rstrip())
            r = r[knip:].lstrip()
        uit.append(r)
    while uit and not uit[-1]:
        uit.pop()
    return [(" " + r) if r.strip().upper() in ("/EX", "/ABORT") or r == "\x1a" else r for r in uit]


def herverbinden_aan():
    """Automatisch opnieuw verbinden staat standaard aan."""
    return radio.station().get("bbs_herverbinden", True) is not False


def zet_herverbinden(aan):
    s = radio.station()
    s["bbs_herverbinden"] = bool(aan)
    radio.schrijf(radio.STATION_FILE, s)


def gebeld():
    """Instelling 'anderen mogen met mij verbinden': {'aan', 'welkom'}. Standaard aan, met de standaardtekst."""
    g = radio.station().get("bbs_gebeld")
    g = g if isinstance(g, dict) else {}
    return {"aan": g.get("aan", True) is not False, "welkom": str(g.get("welkom") or "")}


def zet_gebeld(aan, welkom):
    """Geeft een foutmelding of ''. Alleen gewone tekens (ASCII): elke packetterminal kan ze lezen."""
    welkom = " ".join(str(welkom or "").split())
    if re.search(r"[^ -~]", welkom):
        return T("Welkomsttekst: alleen gewone letters, cijfers en leestekens (geen é, ë of emoji); "
                 "niet elke packetterminal kan die lezen.")
    if len(welkom) > MAX_WELKOM:
        return T("De welkomsttekst mag hoogstens {0} tekens hebben.", MAX_WELKOM)
    s = radio.station()
    s["bbs_gebeld"] = {"aan": bool(aan), "welkom": welkom}
    radio.schrijf(radio.STATION_FILE, s)
    return ""


def standaard_welkom(call):
    return f"{call} - chat via AX25Chat"


def _bewaar(x):
    return {k: x[k] for k in ("call", "hz", "naam", "via", "na", "post")}


def na_commandos(na):
    """'BBS; L' -> ['BBS', 'L']."""
    return [c.strip() for c in str(na or "").split(";") if c.strip()][:5]


def zoek(call, hz):
    """De BBS uit de lijst met deze roepnaam en frequentie, of None."""
    call = agw.schoon_call(call)
    return next((x for x in lijst() if x["call"] == call and x["hz"] == hz), None)


def voeg_toe(call, hz, naam, na="", post=False, via=""):
    """Geeft (fouten, melding). via: digipeaters als tekst ('PD0ABC,PD1XYZ') of lijst."""
    call = agw.schoon_call(call)
    if not CALL_RE.match(call):
        return [T("Roepnaam van de BBS: bijv. PD4R-1.")], None
    via, fout = via_lijst(",".join(via) if isinstance(via, (list, tuple)) else via)
    if fout:
        return [fout], None
    if call in via:
        return [T("Via: niet de roepnaam van de BBS zelf.")], None
    try:
        hz = int(hz or 0)
    except (TypeError, ValueError):
        hz = -1
    if hz and hz not in rig.frequentie_keuzes():
        return [T("Kies een frequentie uit de lijst.")], None
    naam = re.sub(r"[^\w \-./]", "", str(naam or "").strip())[:30]
    na = "; ".join(na_commandos(re.sub(r"[^\w ;\-/@.?]", "", str(na or "")).upper()))[:MAX_NA]
    oud = [x for x in lijst() if (x["call"], x["hz"]) != (call, hz)]      # zelfde roepnaam én frequentie: vervangen
    if len(oud) >= MAX_BBS:
        return [T("Hoogstens {0} BBS'en; haal er eerst een weg.", MAX_BBS)], None
    s = radio.station()
    s["bbs"] = [_bewaar(x) for x in oud] + [{"call": call, "hz": hz, "naam": naam, "via": via, "na": na,
                                               "post": bool(post)}]
    radio.schrijf(radio.STATION_FILE, s)
    return [], T("{0} toegevoegd.", call)


def haal_weg(call, hz=None):
    """Haalt deze BBS weg; zonder hz alle regels met deze roepnaam."""
    call = str(call).upper()
    s = radio.station()
    s["bbs"] = [_bewaar(x) for x in lijst()
                if not (x["call"] == call and (hz is None or x["hz"] == hz))]
    radio.schrijf(radio.STATION_FILE, s)


def wissel_frequentie(hz):
    """De set naar deze frequentie zetten, zoals Station doet. Geeft (fouten, direwolf_herstart)."""
    s, r = radio.station(), radio.instellingen()
    if not hz or s.get("frequentie") == hz:
        return [], False
    if hz not in rig.frequentie_keuzes():
        return [T("{0} staat niet meer in de frequentielijst.", rig.mhz(hz))], False
    oud = radio.modem(r)
    s["frequentie"] = hz
    radio.schrijf(radio.STATION_FILE, s)
    fouten, herstart = [], False
    if r.get("geluidskaart") and radio.modem(r) != oud:       # andere snelheid: Direwolf moet opnieuw starten
        fouten += radio.pas_toe(r, s["roepnaam"], met_rig=False)
        herstart = True
    if rig.cat_actief(r):
        fouten += rig.zet_set(r)
    return fouten, herstart


# ---------------------------------------------------------------------------
# De sessie
# ---------------------------------------------------------------------------

class Sessie:
    def __init__(self, lees_station, meld, wissel=wissel_frequentie, adres=agw.DIREWOLF_AGW, log=print, link=None,
                 bezet=lambda: False):
        self.bezet = bezet              # True terwijl het APRS-baken de set even op 144,800 heeft
        self.lees_station = lees_station
        self.meld = meld
        self.wissel = wissel
        self.log = log
        self.lock = threading.RLock()
        self.stand = "verbroken"
        self.tegen = ""
        self.regels = []
        self.n = 0
        self.generatie = 0              # hoe vaak de AGW-verbinding met Direwolf (opnieuw) is opgebouwd
        self.aangemeld = ""
        self.sinds = 0
        self.wisselen = False           # set wordt naar een andere frequentie gezet (Direwolf kan herstarten)
        self.terug_hz = None            # frequentie van voor de verbinding: na verbreken gaat de set daarheen terug
        self.logbestand = None          # open sessielog zolang er een verbinding is (of wordt opgebouwd)
        self.lognaam = ""
        self.via = ()                   # digipeaters van de verbinding (voor opnieuw verbinden)
        self.pogingen = 0               # opnieuw-verbinden-pogingen sinds de verbinding wegviel
        self.opnieuw_om = 0             # tijdstip van de volgende poging (0 = geen poging gepland)
        self.ontvangen = ""             # laatste stuk tekst van de BBS (voor het berichtvenster)
        self.ontvangen_n = 0            # hoeveel tekens er in totaal ontvangen zijn
        self.nieuw = threading.Condition(self.lock)
        self.schrijft = ""              # aan wie er nu een bericht wordt verstuurd
        self.na = []                    # commando's die na het verbinden vanzelf gaan
        self.post = False               # na het verbinden post opvragen
        self.bezig = ""                 # wat AX25Chat nu zelf doet (commando's na verbinden, post ophalen)
        self.inkomend = False           # de ander heeft verbinding met jou gemaakt
        self.link = link or agw.AgwLink(self._pakket, self._bij_verbinding, adres, log)
        threading.Thread(target=self._klok, daemon=True).start()

    # -- intern --

    def mijn(self):
        return agw.schoon_call(self.lees_station().get("roepnaam"))

    def _regel(self, soort, tekst):
        with self.lock:
            self.n += 1
            r = {"n": self.n, "soort": soort, "tekst": tekst, "tijd": time.time()}
            self.regels.append(r)
            del self.regels[:-MAX_REGELS]
            self._schrijf_log(r)
        self.meld("bbs", dict(self.stand_info(), regel=r))

    # -- sessielog --

    def _open_log(self):
        """Nieuw sessielog: bbs-log/2026-12-01_105300_PD4R-12.txt. Mislukt het, dan gaat de verbinding gewoon door."""
        nu = time.localtime()
        naam = time.strftime("%Y-%m-%d_%H%M%S", nu) + "_" + re.sub(r"[^A-Z0-9-]", "", self.tegen.upper())[:9] + ".txt"
        try:
            os.makedirs(LOGMAP, exist_ok=True)
            self.logbestand = open(os.path.join(LOGMAP, naam), "a", encoding="utf-8")
            self.lognaam = naam
            self.logbestand.write(T("AX25Chat: sessie van {0} met {1}, "
                                  "{2}\n\n",
                self.mijn(), self.tegen, time.strftime('%d-%m-%Y %H:%M:%S', nu)))
            self.logbestand.flush()
        except OSError as e:
            self.logbestand, self.lognaam = None, ""
            self.log(f"Sessielog niet te openen: {e}")
        _ruim_logs_op()

    def _schrijf_log(self, r):
        """Eén regel van de sessie in het log, zoals in de terminal: wat jij stuurt met '> ', meldingen met de tijd."""
        if not self.logbestand:
            return
        tekst = str(r["tekst"]).replace("\r\n", "\n").replace("\r", "\n")
        if r["soort"] == "uit":
            tekst = "> " + tekst + "\n"
        elif r["soort"] == "info":
            tekst = f"[{time.strftime('%H:%M:%S', time.localtime(r['tijd']))}] {tekst}\n"
        try:
            self.logbestand.write(tekst)
            self.logbestand.flush()
        except (OSError, ValueError):
            self.logbestand = None

    def _sluit_log(self):
        if self.logbestand:
            try:
                self.logbestand.close()
            except OSError:
                pass
        self.logbestand, self.lognaam = None, ""

    def _zet(self, stand, info=None, tegen=None):
        with self.lock:
            self.stand = stand
            self.sinds = time.time()
            if tegen is not None:
                self.tegen = tegen
            opgehangen = stand == "verbroken" and self.inkomend
            if stand == "verbroken":
                self.pogingen, self.opnieuw_om, self.inkomend = 0, 0, False
            nieuw_log = stand != "verbroken" and not self.logbestand
            if nieuw_log:
                self._open_log()
        if opgehangen:
            self.meld("gebeld", {"call": ""})
        if nieuw_log:
            self.meld("bbslogs", {"logs": logs(), "nu": self.lognaam})
        if info:
            self._regel("info", info)
        else:
            self.meld("bbs", dict(self.stand_info(), regel=None))
        with self.lock:
            gesloten = stand == "verbroken" and self.logbestand
            if gesloten:
                self._sluit_log()
        if gesloten:
            self.meld("bbslogs", {"logs": logs(), "nu": self.lognaam})
        with self.lock:
            terug = self.terug_hz if stand == "verbroken" and not self.wisselen else None
            if terug is not None:
                self.terug_hz = None
        if terug is not None:                      # bijv. terug naar 144,800, zodat het APRS-baken verder kan
            threading.Thread(target=self._terug, args=(terug,), daemon=True).start()

    def _terug(self, hz):
        if not hz or hz == self.lees_station().get("frequentie"):
            return
        self._regel("info", T("Set terug naar {0}.", rig.mhz(hz)) if hz else T("Set terug naar de frequentie van ervoor."))
        try:
            fouten, _ = self.wissel(hz)
        except Exception as e:
            fouten = [str(e)]
        if fouten:
            self._regel("info", T("Let op: ") + "; ".join(fouten))

    def mag_gebeld(self):
        """Mag een ander nu met mij verbinden? Niet op CB: daar zendt AX25Chat niet, ook geen antwoord op een oproep."""
        return gebeld()["aan"] and not rig.zend_verbod()

    def _aanmelden(self):
        """Roepnaam aan- of afmelden bij Direwolf. Aangemeld beantwoordt Direwolf een oproep van een ander meteen zelf,
        dus alleen als dat mag, of als er al een eigen verbinding is (of wordt opgebouwd)."""
        with self.lock:
            mijn = self.mijn()
            if not CALL_RE.match(mijn) or mijn.startswith("N0CALL") or (self.stand == "verbroken" and not self.mag_gebeld()):
                mijn = ""
            if mijn == self.aangemeld:
                return
            if not mijn:                           # niet meer bereikbaar; even wachten tot verbreken echt gezonden is
                if time.time() - self.sinds > NA_VERBREKEN:
                    self.aangemeld = ""
                    self.link.opnieuw()
                return
            if self.aangemeld and self.link.afmelden(self.aangemeld):
                self.aangemeld = ""
            if mijn and self.link.aanmelden(mijn):
                self.aangemeld = mijn

    def _bij_verbinding(self, ok):
        with self.lock:
            if ok:
                self.generatie += 1
                self.aangemeld = ""
        if ok:
            self._aanmelden()
        elif self.stand != "verbroken" and not self.wisselen:
            self._zet("verbroken", T("Direwolf is gestopt of herstart: de verbinding is weg."))

    def _pakket(self, soort, van, aan, data):
        with self.lock:
            stand, tegen = self.stand, self.tegen
        if soort == "C":
            if stand == "verbinden" and zelfde(van, tegen) or stand == "verbroken" and self.mag_gebeld():
                with self.lock:
                    self.inkomend = stand == "verbroken"
                    self.pogingen, self.opnieuw_om = 0, 0
                    automaat = stand == "verbinden" and (self.na or self.post) and not self.bezig
                    if stand == "verbroken":
                        self.na, self.post, self.via = [], False, ()
                    if automaat:
                        self.bezig = T("post ophalen") if self.post else T("commando's na verbinden")
                        n = self.ontvangen_n
                self._zet("verbonden", T("Verbonden met {0}.", van) if stand == "verbinden"
                          else T("{0} heeft verbinding met je gemaakt.", van), tegen=van)
                if stand == "verbroken":
                    self.meld("gebeld", {"call": van})
                    self.stuur(gebeld()["welkom"] or standaard_welkom(self.mijn()))
                if automaat:
                    threading.Thread(target=self._na_verbinden, args=(n,), daemon=True).start()
            elif stand == "verbroken" or not zelfde(van, tegen):
                self.link.verbreek(aan, van)          # al een andere verbinding: deze niet aannemen
        elif soort == "D" and zelfde(van, tegen) and stand in ("verbonden", "verbreken"):
            t = tekst_van(data)
            with self.lock:
                self.ontvangen = (self.ontvangen + t)[-4000:]
                self.ontvangen_n += len(t)
                self.nieuw.notify_all()
            self._regel("in", t)
        elif soort == "d" and zelfde(van, tegen) and stand != "verbroken":
            t = tekst_van(data)
            weg = "RETRYOUT" in t.upper()
            with self.lock:
                opnieuw = (weg and not self.inkomend and herverbinden_aan() and self.pogingen < HERVERBIND_MAX and not self.opnieuw_om
                           and (stand == "verbonden" or stand == "verbinden" and self.pogingen > 0))
                if opnieuw:
                    self.pogingen += 1
                    self.opnieuw_om = time.time() + HERVERBIND_WACHT
                    n = self.pogingen
            if opnieuw:
                begin = (T("Verbinding met {0} verloren: geen antwoord meer.", van) if stand == "verbonden"
                         else T("Weer geen antwoord van {0}.", van))
                self._zet("verbinden", T("{0} Over {1} s opnieuw verbinden (poging {2} van "
                                       "{3}). Afbreken stopt dit.",
                    begin, HERVERBIND_WACHT, n, HERVERBIND_MAX))
                return
            if weg and stand == "verbinden" and self.pogingen:
                info = T("Ook na {0} keer opnieuw proberen geen antwoord van {1}. Gestopt.", self.pogingen, van)
            elif weg:
                info = (T("Geen antwoord van {0}. Klopt de frequentie, en hoort de BBS je?", van) if stand == "verbinden"
                        else T("Verbinding met {0} verloren: geen antwoord meer.", van))
            elif stand == "verbinden":
                info = T("{0} neemt de verbinding nu niet aan (bezet?).", van)
            else:
                info = T("Verbinding met {0} verbroken.", van)
            self._zet("verbroken", info)

    def _klok(self):
        while True:
            time.sleep(2)
            self._tik()

    def _tik(self):
        if self.link.verbonden.is_set():
            self._aanmelden()                      # roepnaam, frequentie (CB) of het vinkje kan gewijzigd zijn
        with self.lock:
            nu = time.time()
            te_lang = self.stand == "verbreken" and nu - self.sinds > TIJD_VERBREKEN
            opnieuw = self.stand == "verbinden" and self.opnieuw_om and nu >= self.opnieuw_om
            if opnieuw:
                self.opnieuw_om = 0
            tegen, via = self.tegen, self.via
        if te_lang:
            self._zet("verbroken", T("Geen antwoord op verbreken; de verbinding is gesloten."))
        if opnieuw:
            if self.bezet():                       # APRS-baken zendt net: even later
                with self.lock:
                    self.opnieuw_om = time.time() + 5
                return
            self._start(tegen, via)

    # -- voor de webpagina --

    def stand_info(self):
        with self.lock:
            return {"stand": self.stand, "tegen": self.tegen, "mij": self.mijn(), "opnieuw_om": self.opnieuw_om,
                    "schrijft": self.schrijft, "bezig": self.bezig}

    def overzicht(self):
        with self.lock:
            return dict(self.stand_info(), regels=list(self.regels), lijst=lijst(), logs=logs(), lognaam=self.lognaam,
                        herverbinden=herverbinden_aan(), gebeld=self.gebeld_info())

    def gebeld_info(self):
        mijn = self.mijn()
        return dict(gebeld(), mij=mijn, standaard=standaard_welkom(mijn), cb=bool(rig.zend_verbod()))

    def zet_gebeld(self, aan, welkom):
        fout = zet_gebeld(aan, welkom)
        if not fout and self.link.verbonden.is_set():
            self._aanmelden()
        return fout

    def verbind(self, call, hz=0, via=(), na=(), post=False):
        """Geeft een foutmelding, of '' als het verbinden begonnen is."""
        call = agw.schoon_call(call)
        if not CALL_RE.match(call):
            return T("Vul een roepnaam in, bijv. PD4R-1.")
        mijn = self.mijn()
        if not CALL_RE.match(mijn) or mijn.startswith("N0CALL"):
            return T("Stel eerst je roepnaam in (Radio, Station).")
        if zelfde(call, mijn):
            return T("Dat is je eigen roepnaam.")
        via = [agw.schoon_call(v) for v in via or () if v]
        if len(via) > MAX_VIA or not all(CALL_RE.match(v) for v in via):
            return T("Via: hoogstens {0} roepnamen van digipeaters, bijv. PD0ABC.", MAX_VIA)
        if call in via or any(zelfde(v, mijn) for v in via):
            return T("Via: niet de BBS zelf en niet je eigen roepnaam.")
        if rig.zend_verbod(hz or None):                 # CB 27 MHz: alleen luisteren
            return rig.zend_verbod(hz or None)
        if self.bezet():
            return T("Even wachten: het APRS-baken zendt (een paar seconden). Probeer het zo opnieuw.")
        with self.lock:
            if self.stand != "verbroken":
                return T("Er is al een verbinding met {0}. Verbreek die eerst.", self.tegen)
            self.stand, self.tegen, self.sinds, self.via = "verbinden", call, time.time(), tuple(via or ())
            self.na, self.post = list(na or ()), bool(post)
        if hz and hz != self.lees_station().get("frequentie"):
            self._zet("verbinden", T("Set naar {0}...", rig.mhz(hz)), tegen=call)
            threading.Thread(target=self._wissel_en_verbind, args=(call, hz, via), daemon=True).start()
        else:
            self._start(call, via)
        return ""

    def _wissel_en_verbind(self, call, hz, via):
        gen = self.generatie
        self.wisselen = True
        if self.terug_hz is None:
            self.terug_hz = self.lees_station().get("frequentie")
        try:
            fouten, herstart = self.wissel(hz)
        except Exception as e:
            fouten, herstart = [str(e)], False
        if fouten:
            self._regel("info", T("Let op: ") + "; ".join(fouten))
        if herstart:                                   # wachten tot Direwolf weer luistert
            eind = time.time() + 30
            while time.time() < eind and not (self.generatie > gen and self.link.verbonden.is_set()):
                time.sleep(0.3)
        self.wisselen = False
        with self.lock:
            stand, tegen = self.stand, self.tegen
        if stand == "verbroken":                       # intussen afgebroken: set terug naar de vorige frequentie
            self._zet("verbroken")
            return
        if stand != "verbinden" or tegen != call:
            return
        self._start(call, via)

    def _start(self, call, via):
        if not self.link.verbonden.wait(2):
            self._zet("verbroken", T("Direwolf is niet bereikbaar (AGW-poort 8000). Kijk bij Status of Direwolf draait."))
            return
        self._aanmelden()
        if not self.link.verbind(self.mijn(), call, via):
            self._zet("verbroken", T("Verbinden lukte niet: Direwolf reageert niet."))
            return
        self._zet("verbinden", T("Verbinden met {0}", call) + (T(" via {0}", ', '.join(via)) if via else "") + "...", tegen=call)

    def stuur(self, tekst):
        tekst = str(tekst or "").replace("\r", " ").replace("\n", " ")[:MAX_TEKST]
        with self.lock:
            if self.stand != "verbonden":
                return T("Er is geen verbinding.")
            tegen = self.tegen
        if not self.link.tekst(self.mijn(), tegen, tekst + "\r"):
            return T("Zenden lukte niet: Direwolf reageert niet.")
        self._regel("uit", tekst)
        return ""

    def verbreek(self):
        with self.lock:
            stand, tegen = self.stand, self.tegen
        if stand == "verbroken":
            return ""
        if stand == "verbinden" or stand == "verbreken":
            self.link.verbreek(self.mijn(), tegen)
            self._zet("verbroken", T("Afgebroken."))
            return ""
        self.link.verbreek(self.mijn(), tegen)
        self._zet("verbreken", T("Verbinding met {0} verbreken...", tegen))
        return ""

    # -- na het verbinden: commando's en post ophalen --

    def _na_verbinden(self, n):
        try:
            self._wacht_op(PROMPT, n, 30)                  # welkomsttekst en prompt afwachten (anders toch verder)
            for c in self.na:
                if self.stand != "verbonden":
                    return
                n = self.ontvangen_n
                self._regel("info", f"Vanzelf: {c}")
                if self.stuur(c):
                    return
                if self._wacht_op(PROMPT, n, 45) != "ok":
                    self._regel("info", T("Geen prompt na {0}. Verder met de hand.", c))
                    return
            if self.post:
                self._post_ophalen()
        except Exception as e:                            # mag de sessie nooit laten hangen
            self._regel("info", T("Vanzelf ophalen gestopt: {0}", e))
        finally:
            with self.lock:
                self.bezig = ""
            self.meld("bbs", dict(self.stand_info(), regel=None))

    def _post_ophalen(self):
        with self.lock:
            staart = self.ontvangen[-300:]
        if NODE_PROMPT.search(staart.rstrip()):
            self._regel("info", T("Dit is de node, niet de BBS: zet bij deze BBS 'BBS' bij Commando's na verbinden."))
            return
        n = self.ontvangen_n
        self._regel("info", T("Post opvragen: LM (lijst van berichten aan jou)."))
        if self.stuur("LM") or self._wacht_op(PROMPT, n, 60) != "ok":
            self._regel("info", T("Geen antwoord op LM. Verder met de hand."))
            return
        with self.lock:
            lijst_tekst = self.ontvangen[-min(len(self.ontvangen), self.ontvangen_n - n):]
        nummers = list(dict.fromkeys(int(m) for m in NIEUW_IN_LIJST.findall(lijst_tekst.replace("\r", "\n"))))
        if not nummers:
            self._regel("info", T("Geen nieuwe post."))
            return
        lezen = sorted(nummers)[:MAX_AUTO_LEZEN]
        self._regel("info", T("{0} nieuw(e) bericht(en): {1}. Lezen: {2}.", len(nummers),
                              ', '.join(map(str, nummers)), ', '.join(map(str, lezen))))
        for nr in lezen:
            if self.stand != "verbonden":
                return
            n = self.ontvangen_n
            if self.stuur(f"R {nr}") or self._wacht_op(PROMPT, n, 120) != "ok":
                self._regel("info", T("Bericht {0} kwam niet helemaal door. Verder met de hand.", nr))
                return
        rest = len(nummers) - len(lezen)
        self._regel("info", T("Klaar met post ophalen.") + (T(" Nog {0} nieuw(e): lees ze met R.", rest) if rest else ""))

    # -- bericht schrijven --

    def schrijf_bericht(self, soort, aan, onderwerp, tekst):
        """Geeft een foutmelding, of '' als het versturen begonnen is (in de achtergrond)."""
        soort = "SB" if str(soort).upper() == "SB" else "SP"
        aan = str(aan or "").strip().upper().replace(" ", "")
        onderwerp = " ".join(str(onderwerp or "").split())
        regels = regels_van(tekst)
        if not AAN_RE.match(aan):
            return T("Aan: een roepnaam, eventueel met @ en de BBS of het gebied, bijv. PD3PAM of PD3PAM@PD4R.")
        if not onderwerp:
            return T("Vul een onderwerp in.")
        if len(onderwerp) > MAX_ONDERWERP:
            return T("Het onderwerp mag hoogstens {0} tekens hebben.", MAX_ONDERWERP)
        if not regels:
            return T("Het bericht is leeg.")
        if len(str(tekst)) > MAX_BERICHT:
            return T("Het bericht is te lang (hoogstens {0} tekens).", MAX_BERICHT)
        with self.lock:
            if self.stand != "verbonden":
                return T("Er is geen verbinding.")
            if self.schrijft:
                return T("Er wordt al een bericht aan {0} verstuurd.", self.schrijft)
            if self.bezig:
                return T("Even wachten: AX25Chat is bezig met {0}.", self.bezig)
            self.schrijft = aan
        threading.Thread(target=self._schrijf, args=(soort, aan, onderwerp, regels), daemon=True).start()
        return ""

    def _wacht_op(self, patroon, vanaf, tijd, fout=None):
        """Wacht tot de BBS na positie vanaf iets stuurt dat op patroon past. Geeft 'ok', 'fout', 'weg' of 'tijd'."""
        eind = time.time() + tijd
        with self.lock:
            while True:
                nieuw = self.ontvangen[-min(len(self.ontvangen), self.ontvangen_n - vanaf):] if self.ontvangen_n > vanaf else ""
                if self.stand != "verbonden":
                    return "weg"
                if nieuw and patroon.search(nieuw):
                    return "ok"
                if nieuw and fout and fout.search(nieuw.strip()) and not patroon.search(nieuw):
                    return "fout"
                rest = eind - time.time()
                if rest <= 0:
                    return "tijd"
                self.nieuw.wait(min(rest, 1))

    def _schrijf(self, soort, aan, onderwerp, regels):
        def klaar(ok, info):
            self._regel("info", info)                   # eerst de uitkomst, dan pas 'klaar' (wie op schrijft wacht,
            self.meld("bbsbericht", {"ok": ok, "aan": aan})     # ziet de regel en het event al)
            with self.lock:
                self.schrijft = ""
        try:
            self._regel("info", T("Bericht aan {0} versturen: {1} regel(s)...", aan, len(regels)))
            n = self.ontvangen_n
            fout = self.stuur(f"{soort} {aan}")
            uit = "fout" if fout else self._wacht_op(VRAAG_ONDERWERP, n, TIJD_VRAAG, FOUT_ANTWOORD)
            if uit != "ok":
                return klaar(False, {"fout": T("De BBS nam {0} {1} niet aan (zie hierboven). Het bericht is niet verstuurd.", soort, aan),
                                     "weg": T("Verbinding weg: het bericht is niet verstuurd."),
                                     "tijd": T("De BBS vroeg niet om een onderwerp. Het bericht is niet verstuurd.")}[uit])
            n = self.ontvangen_n
            self.stuur(onderwerp)
            uit = self._wacht_op(VRAAG_TEKST, n, TIJD_VRAAG)
            if uit != "ok":
                return klaar(False, T("Verbinding weg: het bericht is niet verstuurd.") if uit == "weg" else
                             T("De BBS vroeg niet om de tekst. Het bericht is waarschijnlijk niet verstuurd; kijk hierboven."))
            for r in regels:
                if self.stuur(r):
                    return klaar(False, T("Verbinding weg tijdens het versturen: het bericht is niet (helemaal) aangekomen."))
            n = self.ontvangen_n
            self.stuur("/EX")
            uit = self._wacht_op(KLAAR_ANTWOORD, n, TIJD_VRAAG + sum(len(r) for r in regels) // 40)
            if uit == "ok":
                return klaar(True, T("Bericht aan {0} verstuurd.", aan))
            return klaar(False, T("Verbinding weg na /EX: kijk later met L of het bericht is aangekomen.") if uit == "weg" else
                         T("Geen bevestiging van de BBS na /EX. Kijk met L of het bericht er staat."))
        except Exception as e:                     # het berichtvenster mag de sessie nooit laten hangen
            klaar(False, T("Versturen mislukt: {0}", e))

    def wis(self):
        with self.lock:
            self.regels = []
        self.meld("bbs", dict(self.stand_info(), regel=None, gewist=True))
