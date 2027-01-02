"""
ax25chat_baken.py - APRS-positiebaken op 144,800 MHz (2 m, 1200 baud) of op HF 10,1476 MHz (30 m, USB-D, 300 baud).

- Positie uit een GPS-ontvanger via USB (NMEA, bijv. een u-blox-stickje), de GPS van de telefoon (via de Android-app,
  die de positie naar /api/positie stuurt), of een vaste positie die je zelf invult.
  (De GPS van de telefoon kan niet via de browser: die geeft de locatie alleen aan https-pagina's, en de Pi is http.)
- Alleen als je positie verandert: tijdens het rijden met een vast interval (10-30 min), of met "vaker tijdens het
  rijden" (SmartBeaconing): hoe harder je rijdt, hoe vaker, en ook na een bocht. Stilstaand niets, of als je dat
  aanzet eens per uur, zodat je op de kaart zichtbaar blijft.
- Tijdens een BBS-, node- of chatverbinding (tabblad BBS) pauzeert het baken; na het verbreken gaat het verder.
- Staat de set (Station) op een andere frequentie, dan zet de Pi hem even op 144,800 FM-D, zendt het baken en zet
  hem daarna terug (frequentie en mode). Dat kan alleen met CAT, met een set die op 2 m kan, en als op de eigen
  frequentie ook 1200 baud gebruikt wordt (anders zou Direwolf twee keer opnieuw moeten starten).
  Zolang de set weg is, wachten berichten in de chat even. De set gaat pas terug als Direwolf meldt dat hij het
  baken echt gezonden heeft (hij wacht eerst op een vrij kanaal), plus de zendtijd. Met een pad luistert AX25Chat
  daarna nog even of een digipeater het baken herhaalt; dat staat bij 'Laatste baken'.
- De APRS-frequentie op 2 m is 144,800 (Europa), of wat je zelf invult (rig.aprs_freq), bijv. 144,390 in Amerika.
- Op HF (keuze 'Waar zenden'): 10,1476 MHz USB-D, 300 baud, elke 30 of 60 minuten (geen SmartBeaconing; op HF is
  het kanaal smal en traag), en standaard zonder pad. Hetzelfde uitstapje met CAT, maar dan alleen vanaf een
  frequentie met 300 baud en met een set die HF kan (de IC-9700 niet).

Alleen standaard-Python.
"""

import math
import os
import re
import select
import threading
import time

import ax25chat_agw as agw
import ax25chat_aprs as aprs
import ax25chat_ax25 as ax25
import ax25chat_radio as radio
import ax25chat_rig as rig
import ax25chat_systeem as systeem
import ax25chat_usb as usb
from ax25chat_taal import M, T

INTERVALLEN = [10, 15, 20, 30]                  # minuten
INTERVALLEN_HF = [30, 60]                       # minuten, op HF
BANDEN = [("2m", M("2 m: {aprs} (FM-D, 1200 baud)")), ("hf", M("HF 30 m: 10,1476 MHz (USB-D, 300 baud)"))]
SYMBOLEN = [(">", M("Auto")), ("v", M("Bus/camper")), ("j", M("Jeep")), ("k", M("Vrachtwagen")), ("<", M("Motor")), ("b", M("Fiets")),
            ("[", M("Lopend")), ("-", M("Huis")), (";", M("Portabel (tent)")), ("s", M("Boot"))]
STANDAARD = {"aan": False, "bron": "gps", "gps_poort": "", "lat": None, "lon": None, "interval": 20, "slim": True,
             "symbool": ">", "commentaar": "AX25Chat", "pad": "WIDE1-1,WIDE2-1", "stilstaand": False, "ssid": "",
             "band": "2m", "interval_hf": 30, "pad_hf": ""}
# APRS-SSID: '' = dezelfde roepnaam als voor BBS en chat. Anders een eigen SSID voor baken en APRS-berichten.
SSIDS = [("", M("zelfde als roepnaam")), ("1", M("-1 vast station")), ("2", "-2"), ("3", "-3"), ("4", "-4"),
         ("5", M("-5 smartphone")), ("6", "-6"), ("7", M("-7 portofoon")), ("8", M("-8 boot/camper")), ("9", M("-9 auto")),
         ("10", "-10"), ("11", "-11"), ("12", M("-12 tracker")), ("13", M("-13 weerstation")), ("14", M("-14 vrachtwagen")),
         ("15", "-15")]

# SmartBeaconing (waarden zoals in de meeste trackers)
TRAAG_KMH, SNEL_KMH = 5, 90                      # onder 5 km/h: stilstaan; vanaf 90 km/h: het snelst
SNEL_SEC = 180                                   # bij 90 km/h en harder: elke 3 minuten
BOCHT_MIN_GRADEN, BOCHT_HELLING, BOCHT_MIN_SEC = 28, 255, 30
MIN_SEC = 60                                     # nooit vaker dan eens per minuut
OVERSCHAKEL_SEC = 1.5                            # na het wisselen van frequentie even laten stabiliseren
ZEND_SEC = 6                                     # zonder melding van Direwolf (geen AGW-poort): zo lang op 144,800 blijven
ZEND_SEC_HF = 15                                 # idem op HF: 300 baud is traag (een baken duurt al 3-4 s)
MAX_ZEND_SEC = 65                                # Direwolf geeft het na 60 s bezet kanaal op en gooit het frame weg
TERUG_POGINGEN = 10                              # na het uitstapje: zo vaak (1-2 s ertussen) proberen terug te zetten
ECHO_SEC = 5                                     # na het zenden zo lang luisteren of een digipeater het herhaalt
ECHO_GELDIG = 60                                 # een herhaling die later binnenkomt telt niet meer
GPS_VERS = 30                                    # een GPS-positie ouder dan 30 s telt niet
VERPLAATST_M = 200                               # pas na 200 m telt het als een andere positie (GPS verspringt wat)
STIL_SEC = 3600                                  # stilstaand (als aangezet): eens per uur
TELEFOON_VERS = 60                               # een positie van de telefoon ouder dan 60 s telt niet
BRONNEN = [("gps", M("GPS-ontvanger (USB)")), ("telefoon", M("GPS van de telefoon (app AX25Chat)")),
           ("handmatig", M("Vaste positie (hieronder)"))]
TELEFOON = {"pos": None}                         # laatste positie van de app: {'lat', 'lon', 'kmh', 'koers', 'tijd'}


def telefoon_positie(d, nu=None):
    """Positie van de app (/api/positie) bewaren. d: {'lat', 'lon', 'kmh'?, 'koers'?}. Geeft een fout of ''."""
    try:
        lat, lon = float(d.get("lat")), float(d.get("lon"))
    except (TypeError, ValueError):
        return T("lat en lon als getal")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return T("positie buiten bereik")
    def getal(k, hoogst):
        try:
            v = float(d.get(k))
        except (TypeError, ValueError):
            return None
        return v if 0 <= v <= hoogst else None
    TELEFOON["pos"] = {"lat": lat, "lon": lon, "kmh": getal("kmh", 400), "koers": getal("koers", 360),
                       "tijd": nu or time.time()}
    return ""


def telefoon_vers(nu=None):
    p = TELEFOON["pos"]
    return p if p and (nu or time.time()) - p["tijd"] < TELEFOON_VERS else None


def instellingen():
    b = dict(STANDAARD)
    b.update(radio.station().get("baken") or {})
    return b


def op_hf(b):
    return b.get("band") == "hf"


def baken_freq(b):
    """(Hz, baud, mode) waarop het baken zendt."""
    return (rig.APRS_HF_FREQ, 300, "USB-D") if op_hf(b) else (rig.aprs_freq(), 1200, "FM-D")


# ---------------------------------------------------------------------------
# GPS (NMEA)
# ---------------------------------------------------------------------------

def zendtijd(lengte, baud, txdelay_ms):
    """Seconden dat de PTT aan blijft voor één frame van 'lengte' bytes: TXDELAY, de bits (plus vlaggen, FCS en
    bitstuffing), TXTAIL (100 ms), en een halve seconde speling."""
    return (txdelay_ms or 300) / 1000 + (lengte + 6) * 8 * 1.1 / (baud or 1200) + 0.1 + 0.5


digipeater = aprs.digipeater                     # wie het baken herhaalde


def nmea_ok(regel):
    """Klopt de checksum van deze NMEA-regel?"""
    m = re.fullmatch(r"\$([^*]+)\*([0-9A-Fa-f]{2})", regel.strip())
    if not m:
        return False
    som = 0
    for c in m.group(1):
        som ^= ord(c)
    return som == int(m.group(2), 16)


def _graden(waarde, halfrond):
    if not waarde:
        return None
    punt = waarde.index(".") if "." in waarde else len(waarde)
    g = int(waarde[:punt - 2]) + float(waarde[punt - 2:]) / 60
    return -g if halfrond in ("S", "W") else g


def lees_rmc(regel):
    """$GPRMC/$GNRMC -> {'lat', 'lon', 'kmh', 'koers'} of None (geen geldige positie)."""
    if not nmea_ok(regel):
        return None
    d = regel.strip()[1:].split("*")[0].split(",")
    if len(d) < 9 or not d[0].endswith("RMC") or d[2] != "A":
        return None
    try:
        lat, lon = _graden(d[3], d[4]), _graden(d[5], d[6])
        kmh = float(d[7] or 0) * 1.852
        koers = float(d[8]) if d[8] else None
    except (ValueError, IndexError):
        return None
    if lat is None or lon is None:
        return None
    return {"lat": lat, "lon": lon, "kmh": kmh, "koers": koers}


def _open_serieel(pad, baud=9600):
    return systeem.open_serieel(pad, baud)


def is_gps(pad, seconden=3):
    """Komt er NMEA uit deze poort? (voor Zoek GPS)"""
    try:
        fd = _open_serieel(pad)
    except OSError:
        return False
    try:
        buf, eind = b"", time.time() + seconden
        while time.time() < eind:
            if select.select([fd], [], [], 0.5)[0]:
                buf += os.read(fd, 1024)
                if re.search(rb"\$G[PNLA](RMC|GGA)", buf):
                    return True
        return False
    except OSError:
        return False
    finally:
        os.close(fd)


def kandidaat_poorten():
    """Seriële poorten die geen CAT- of PTT-poort van de set zijn (die openen kan de set laten zenden)."""
    r = radio.instellingen()
    bezet = {os.path.realpath(p) for p in (r.get("cat_poort"), r.get("ptt_poort")) if p}
    return [p for p in usb.seriele_poorten() if os.path.realpath(p) not in bezet]


def zoek_gps():
    return next((p for p in kandidaat_poorten() if is_gps(p)), "")


class Gps:
    """Leest NMEA van de ingestelde poort en onthoudt de laatste geldige positie."""

    def __init__(self, lees_poort, log=print):
        self.lees_poort = lees_poort
        self.log = log
        self.fix = None                       # {'lat', 'lon', 'kmh', 'koers', 'tijd'}
        self.stand = T("geen GPS ingesteld")
        threading.Thread(target=self._run, daemon=True).start()

    def positie(self):
        f = self.fix
        return f if f and time.time() - f["tijd"] < GPS_VERS else None

    def _run(self):
        while True:
            pad = self.lees_poort()
            if not pad:
                self.stand, self.fix = T("geen GPS ingesteld"), None
                time.sleep(3)
                continue
            try:
                fd = _open_serieel(pad)
            except OSError as e:
                self.stand = T("GPS niet gevonden ({0}): {1}", os.path.basename(pad), e.strerror or e)
                time.sleep(5)
                continue
            self.stand = T("GPS gevonden, wacht op een positie (buiten, vrij zicht op de lucht)")
            buf = b""
            try:
                while self.lees_poort() == pad:
                    if not select.select([fd], [], [], 2)[0]:
                        continue
                    data = os.read(fd, 1024)
                    if not data:
                        raise OSError(T("GPS losgehaald"))
                    buf = (buf + data)[-4096:]
                    while b"\n" in buf:
                        regel, buf = buf.split(b"\n", 1)
                        p = lees_rmc(regel.decode("ascii", "replace"))
                        if p:
                            p["tijd"] = time.time()
                            self.fix = p
                            self.stand = T("GPS heeft een positie")
                        elif b"RMC," in regel and b",V," in regel:
                            self.stand = T("GPS gevonden, nog geen positie (buiten, vrij zicht op de lucht)")
            except OSError as e:
                self.stand = T("GPS-verbinding weg: {0}", e)
                self.fix = None
                time.sleep(3)
            finally:
                try:
                    os.close(fd)
                except OSError:
                    pass


# ---------------------------------------------------------------------------
# APRS
# ---------------------------------------------------------------------------

def aprs_positie(lat, lon, symbool=">", commentaar="", koers=None, kmh=None):
    """APRS-positie zonder tijd, met berichten ('='): '=5212.34N/00612.34E>088/036AX25Chat'."""
    la, lo = abs(lat), abs(lon)
    lat_t = f"{int(la):02d}{(la - int(la)) * 60:05.2f}{'N' if lat >= 0 else 'S'}"
    lon_t = f"{int(lo):03d}{(lo - int(lo)) * 60:05.2f}{'E' if lon >= 0 else 'W'}"
    if lat_t[2:4] == "60":                     # afronden kan 60,00 minuten geven
        lat_t = f"{int(la) + 1:02d}00.00{lat_t[-1]}"
    if lon_t[3:5] == "60":
        lon_t = f"{int(lo) + 1:03d}00.00{lon_t[-1]}"
    ext = ""
    if koers is not None and kmh is not None and kmh >= TRAAG_KMH:
        ext = f"{(round(koers) % 360) or 360:03d}/{min(999, round(kmh / 1.852)):03d}"
    return f"={lat_t}/{lon_t}{symbool}{ext}{commentaar}"


def hoek(a, b):
    v = abs((a - b) % 360)
    return min(v, 360 - v)


def afstand(a, b):
    """Meters tussen twee posities (genoeg voor een paar km)."""
    dy = (a["lat"] - b["lat"]) * 111195
    dx = (a["lon"] - b["lon"]) * 111195 * math.cos(math.radians((a["lat"] + b["lat"]) / 2))
    return math.hypot(dx, dy)


def moet_bakenen(nu, laatst, b, pos, vorige_koers, vorige_pos=None):
    """Is het tijd? Geeft de reden ('' = nee). Alleen als de positie verandert (of stilstaand eens per uur, als aangezet)."""
    if not laatst or vorige_pos is None:
        return "eerste"
    sinds = nu - laatst
    if sinds < MIN_SEC:
        return ""
    if op_hf(b):                               # HF: vast interval, ook stilstaand (als aangezet); geen SmartBeaconing
        vast = int(b.get("interval_hf") or 30) * 60
        if sinds < vast:
            return ""
        if afstand(pos, vorige_pos) < VERPLAATST_M:
            return "stilstaand" if b.get("stilstaand") else ""
        return "interval"
    if afstand(pos, vorige_pos) < VERPLAATST_M:
        return "stilstaand" if b.get("stilstaand") and sinds >= STIL_SEC else ""
    vast = int(b.get("interval") or 20) * 60
    if not b.get("slim") or pos.get("kmh") is None or pos["kmh"] < TRAAG_KMH:
        return "interval" if sinds >= vast else ""
    kmh = pos["kmh"]
    tempo = SNEL_SEC if kmh >= SNEL_KMH else max(SNEL_SEC, min(vast, SNEL_SEC * SNEL_KMH / kmh))
    if sinds >= tempo:
        return "rijden"
    if pos.get("koers") is not None and vorige_koers is not None and sinds >= BOCHT_MIN_SEC:
        if hoek(pos["koers"], vorige_koers) > BOCHT_MIN_GRADEN + BOCHT_HELLING / kmh:
            return "bocht"
    return ""


class Baken:
    def __init__(self, chat, gps=None, log=print, klok=time.time, start=True, verbonden=lambda: "", wacht=time.sleep,
                 melder=agw.EigenZenden.open):
        self.chat = chat
        self.wacht = wacht
        self.melder = melder                  # () -> agw.EigenZenden (meldt wanneer Direwolf echt zendt) of None
        self.bezig = threading.Lock()         # niet twee bakens tegelijk (knop Nu terwijl het baken net zendt)
        self.gezonden = None                  # tijd waarop Direwolf het laatste baken echt zond; None = onbekend
        self.niet_gezonden = False            # Direwolf meldde het laatste baken niet binnen MAX_ZEND_SEC
        self.echo, self.echo_tijd = "", 0     # wie het laatste baken herhaalde, en wanneer
        self.laatst_pad = []
        self.echo_gehoord = threading.Event()
        if hasattr(chat, "eigen_gehoord"):
            chat.eigen_gehoord.append(self.eigen_gehoord)
        self.weg = False                      # True terwijl de set even op 144,800 (of 10,1476) staat
        self.verbonden = verbonden            # roepnaam van een lopende BBS-/nodeverbinding, of ''
        self.laatst_pos = None
        self.log = log
        self.klok = klok
        self.gps = gps
        self.laatst = 0
        self.laatst_info = ""
        self.vorige_koers = None
        self.stand = ""
        self.nu_gevraagd = False
        if start:
            self.gps = gps or Gps(lambda: (instellingen().get("gps_poort") if instellingen().get("bron") == "gps" else ""), log)
            threading.Thread(target=self._run, daemon=True).start()

    def positie(self, b):
        if b.get("bron") == "telefoon":
            return telefoon_vers(self.klok())
        if b.get("bron") == "gps":
            return self.gps.positie() if self.gps else None
        if b.get("lat") is None or b.get("lon") is None:
            return None
        return {"lat": b["lat"], "lon": b["lon"], "kmh": None, "koers": None}

    def klok_verzet(self):
        """De klok van de Pi is net gelijkgezet: een tijd 'in de toekomst' van het vorige baken zou anders lang wachten."""
        if self.laatst > self.klok():
            self.laatst = 0

    def stap(self):
        """Eén keer kijken of er gebakend moet worden. Geeft de verzonden info of ''."""
        if not self.bezig.acquire(blocking=False):
            return ""                                   # er wordt al een baken verzonden
        try:
            return self._stap()
        finally:
            self.bezig.release()

    def eigen_gehoord(self, van, pad, tekst):
        """Door de chat aangeroepen als een eigen frame terugkomt, bijv. herhaald door een digipeater."""
        if not self.laatst_info or tekst.strip() != self.laatst_info or self.klok() - (self.gezonden or self.laatst) > ECHO_GELDIG:
            return
        wie = digipeater(pad)
        if wie:
            if not self.echo or self.echo == T("een digipeater"):
                self.echo = wie
            self.echo_tijd = self.klok()
            self.echo_gehoord.set()

    def na_het_zenden(self):
        """Wat er met het laatste baken gebeurde, voor op de pagina."""
        if self.niet_gezonden:
            return T("Direwolf heeft dit baken niet gezonden (geen vrij kanaal).")
        if not self.gezonden:
            return ""
        t = T("Door Direwolf gezonden om ") + time.strftime("%H:%M:%S", time.localtime(self.gezonden))
        if self.echo:
            return t + T(", herhaald door {0}.", self.echo)
        if self.laatst_pad:
            return t + T(". (Nog) geen digipeater gehoord die het herhaalde.")
        return t + "."

    def _stap(self):
        b, nu = instellingen(), self.klok()
        if self.laatst > nu:                  # klok is teruggezet (gelijkgezet met de telefoon)
            self.laatst = 0
        if not b.get("aan") and not self.nu_gevraagd:
            self.stand = T("Baken staat uit.")
            return ""
        sessie = self.verbonden()
        if sessie:
            self.stand = T("Gepauzeerd: er is een verbinding met {0} (tabblad BBS). Na het verbreken gaat het baken verder.", sessie)
            self.nu_gevraagd = False
            return ""
        pos = self.positie(b)
        if not pos:
            self.stand = (T("Wacht op de GPS: ") + (self.gps.stand if self.gps else T("geen GPS"))) if b.get("bron") == "gps" \
                else (T("Wacht op de positie van de telefoon: staat de app aan, met 'GPS van de telefoon' aan en "
                      "verbonden met de {0}?", systeem.TOESTEL)) if b.get("bron") == "telefoon" \
                else T("Vul je positie in (breedte- en lengtegraad).")
            self.nu_gevraagd = False
            return ""
        reden = "nu" if self.nu_gevraagd else moet_bakenen(nu, self.laatst, b, pos, self.vorige_koers, self.laatst_pos)
        self.nu_gevraagd = False
        if not reden:
            stil = self.laatst_pos and afstand(pos, self.laatst_pos) < VERPLAATST_M
            self.stand = T("Baken staat aan") + (T(", wacht tot je positie verandert.") if stil else ".")
            return ""
        freq = radio.station().get("frequentie")
        doel, _, _ = baken_freq(b)
        waarom = "" if freq == doel else self.kan_niet_wisselen(freq, b)
        if waarom:
            self.stand = T("Wacht: ") + waarom
            return ""
        info = aprs_positie(pos["lat"], pos["lon"], b.get("symbool") or ">", (b.get("commentaar") or "")[:40],
                            pos.get("koers"), pos.get("kmh"))
        pad = [p for p in re.split(r"[ ,]+", (b.get("pad_hf" if op_hf(b) else "pad") or "").upper()) if p]
        link = self.chat.link
        link.mycall = self.chat.aprs_call()

        r = radio.instellingen()
        duur = zendtijd(len(ax25.ax25_ui(link.mycall, ax25.TOCALL, info, pad)), baken_freq(b)[1],
                        r.get("txdelay_ms"))
        melder = self.melder() if self.melder else None
        vorige = (self.laatst, self.laatst_info)
        self.laatst_pad = pad
        self.laatst_info, self.echo, self.echo_tijd, self.gezonden, self.niet_gezonden = info, "", 0, None, False
        self.laatst = nu                          # ook als het misgaat: niet elke 5 s opnieuw proberen
        self.echo_gehoord.clear()

        def zend():
            return link.send_info(info, dest=ax25.TOCALL, via=pad)

        def klaar():
            """Wachten tot het baken echt de lucht in is. Geeft False als Direwolf het niet meldde."""
            if not melder:                        # oude Direwolf of geen AGW-poort: vaste tijd zoals vroeger
                self.wacht(ZEND_SEC_HF if rig.is_hf(doel) else ZEND_SEC)
                return True
            self.gezonden = melder.wacht(link.mycall, info, MAX_ZEND_SEC)
            if not self.gezonden:
                self.niet_gezonden = True
                return False
            self.wacht(duur)                      # Direwolf meldt het bij het begin van het zenden
            return True
        try:
            if freq == doel:
                ok = zend()
                fout = "" if not ok else ("" if klaar() else "niet_gezonden")
                ok = ok and not fout
            else:
                ok, fout = self.via_aprs(zend, doel, klaar, wacht_echo=bool(pad))
        finally:
            if melder:
                melder.close()
        if not ok:
            if self.niet_gezonden:
                self.stand = (T("Baken niet gezonden: Direwolf kreeg binnen {0} s geen vrij kanaal op "
                              "{1} (of hij zendt niet). Het volgende baken probeert het opnieuw.",
                    MAX_ZEND_SEC, rig.mhz(doel)))
                self.log(f"[-] Baken ({reden}) niet gezonden: geen melding van Direwolf binnen {MAX_ZEND_SEC} s")
            else:
                self.laatst, self.laatst_info = vorige      # bijv. Direwolf niet bereikbaar: zo meteen opnieuw
                self.stand = T("Baken niet verzonden: ") + (fout or T("Direwolf is niet bereikbaar."))
            return ""
        self.vorige_koers, self.laatst_pos = pos.get("koers"), dict(pos)
        self.stand = T("Baken staat aan.")
        try:                                    # in de Monitor laten zien wat er de lucht in ging
            self.chat._meld("monitor", self.chat.opslag.monitor_toe(link.mycall, ax25.TOCALL, pad, info))
        except Exception:
            pass
        self.log(f"Baken ({reden}): {info}" + (f" (herhaald door {self.echo})" if self.echo else ""))
        return info

    def kan_niet_wisselen(self, freq, b=None):
        """Waarom de set niet even naar de bakenfrequentie kan ('' = het kan)."""
        r = radio.instellingen()
        doel, baud, _ = baken_freq(b or instellingen())
        hf = rig.is_hf(doel)
        waar = rig.mhz(freq) if freq else T("een zelf ingestelde frequentie")
        if not rig.cat_actief(r):
            return (T("de set staat op {0} en heeft geen CAT, dus AX25Chat kan hem niet even naar "
                    "{1} zetten. Zet Station (of de set) op {1}.", waar, rig.mhz(doel)))
        model = int(r.get("cat_model") or 0)
        if model in (rig.GEEN_HF if hf else rig.ALLEEN_HF):
            return (T("de {0} kan niet op {1}. Kies bij het baken "
                    "'Waar zenden' {2}, of zet het baken uit.",
                rig.MODEL_NAAM.get(model, 'set'), 'HF' if hf else '2 m', '2 m' if hf else 'HF 30 m'))
        if radio.modem(r) != baud:
            terug = T("10,1476 of een andere HF-frequentie met 300 baud") if hf else T("{0} of een 1200-baudfrequentie", rig.mhz(doel))
            return (T("op {0} wordt {1} baud gebruikt; voor het baken ({2} baud) zou Direwolf twee keer "
                    "opnieuw moeten starten. Het baken zendt weer als Station op {3} staat.",
                waar, radio.modem(r), baud, terug))
        return ""

    def via_aprs(self, zend, doel=None, klaar=None, wacht_echo=False):
        """Set even naar de bakenfrequentie (144,800 FM-D of 10,1476 USB-D), zenden, wachten tot Direwolf echt
        gezonden heeft (klaar), eventueel nog even luisteren naar een digipeater, en terug naar waar hij stond.
        Geeft (ok, fout)."""
        doel = doel or rig.aprs_freq()
        r = radio.instellingen()
        terug_hz = radio.station().get("frequentie")
        voor = rig.status() if not terug_hz else {}
        self.weg = True
        self.chat.gepauzeerd = True                   # chatberichten niet op de APRS-frequentie uitzenden
        try:
            rig.TIJDELIJK = doel
            meld = rig.zet_set(r)
            mis = [m for m in meld if isinstance(m, rig.Mislukt)]
            if mis:
                return False, "; ".join(mis)
            self.wacht(OVERSCHAKEL_SEC)
            if not zend():
                return False, T("Direwolf is niet bereikbaar.")
            if klaar is None:
                self.wacht(ZEND_SEC_HF if rig.is_hf(doel) else ZEND_SEC)
            elif not klaar():
                return False, "niet_gezonden"
            if wacht_echo and self.gezonden:      # alleen hier hoor je de digipeater: zo meteen staat de set terug
                self.echo_gehoord.wait(ECHO_SEC)
            return True, ""
        finally:
            rig.TIJDELIJK = None
            try:
                self.terugzetten(r, terug_hz, voor, doel)
            except Exception as fout:                  # nooit de chat op pauze laten staan
                self.log(f"[-] Set terugzetten na het uitstapje: {fout}")
            finally:
                self.chat.gepauzeerd = False
                self.weg = False
                if hasattr(self.chat, "wek"):
                    self.chat.wek.set()                              # wachtende chatberichten nu versturen

    def terugzetten(self, r, terug_hz, voor, doel):
        """Na het uitstapje de set terug naar Station (of waar hij stond). Blijft het even proberen: vlak na het
        zenden kan de PTT nog aan staan (Direwolf laat hem via CAT los, dat duurt even), en dan weigert zet_set.
        Zo bleef een FT-991A op 144,800 staan. Controleert daarna of de set echt terug is."""
        naar = terug_hz or voor.get("frequentie")
        if not naar:
            return
        fout = ""
        for _ in range(TERUG_POGINGEN):
            if terug_hz:
                meld = rig.zet_set(r)
            else:                                              # Station: zelf ingesteld, maar wel CAT
                ok, uit = rig.opdracht(f"F {voor['frequentie']}")
                meld = [] if ok else [rig.Mislukt(T("Frequentie zetten lukte niet: ") + " ".join(uit))]
                if ok and voor.get("mode"):
                    rig.zet_mode(r, rig._FAMILIE.get(voor["mode"], voor["mode"]))
            zendt = any(isinstance(m, rig.ZendtNog) for m in meld)
            mis = [m for m in meld if isinstance(m, rig.Mislukt)]
            if not mis:
                st = rig.status()
                if "fout" in st or abs(st["frequentie"] - naar) <= 100:
                    if fout:
                        rig.log(T("Na het baken terug naar {0} (na: {1})", rig.mhz(naar), fout))
                    return
                fout = T("set stond nog op {0}", rig.mhz(st['frequentie']))
            else:
                fout = "; ".join(mis)
            self.wacht(1 if zendt else 2)
        tekst = T("Na het baken lukte terugzetten van {0} naar {1} niet: {2}", rig.mhz(doel), rig.mhz(naar), fout)
        rig.log(tekst)
        self.log("[-] " + tekst)

    def nu(self):
        self.nu_gevraagd = True
        return self.stap()

    def _run(self):
        time.sleep(20)                          # eerst Direwolf en de set laten opstarten
        while True:
            try:
                self.stap()
            except Exception as e:
                self.log(f"[-] Baken: {e}")
            time.sleep(5)


# ---------------------------------------------------------------------------
# Tabblad Radio
# ---------------------------------------------------------------------------

def lees_graad(t, maximum):
    t = (t or "").strip().replace(",", ".")
    try:
        v = float(t)
    except ValueError:
        return None
    return v if -maximum <= v <= maximum else None


def verwerk(f):
    """Formulier van het tabblad Radio. Geeft (fouten, melding)."""
    b = instellingen()
    fouten = []
    b["aan"] = f.get("aan") == "1"
    b["bron"] = f.get("bron") if f.get("bron") in dict(BRONNEN) else "gps"
    poort = f.get("gps_poort") or ""
    if poort and poort not in kandidaat_poorten():
        fouten.append(T("Kies een GPS-poort uit de lijst."))
    b["gps_poort"] = poort
    lat, lon = (f.get("lat") or "").strip(), (f.get("lon") or "").strip()
    if lat or lon:
        b["lat"], b["lon"] = lees_graad(lat, 90), lees_graad(lon, 180)
        if b["lat"] is None or b["lon"] is None:
            fouten.append(T("Positie: breedte- en lengtegraad als getal, bijv. 52,1234 en 6,1234."))
    else:
        b["lat"] = b["lon"] = None
    if b["aan"] and b["bron"] == "handmatig" and b["lat"] is None:
        fouten.append(T("Vul je positie in, of kies GPS."))
    if b["aan"] and b["bron"] == "gps" and not poort:
        fouten.append(T("Kies de poort van de GPS (of gebruik Zoek GPS)."))
    try:
        b["interval"] = int(f.get("interval") or 20)
    except ValueError:
        b["interval"] = 20
    if b["interval"] not in INTERVALLEN:
        b["interval"] = 20
    b["band"] = f.get("band") if f.get("band") in dict(BANDEN) else "2m"
    try:
        b["interval_hf"] = int(f.get("interval_hf") or 30)
    except ValueError:
        b["interval_hf"] = 30
    if b["interval_hf"] not in INTERVALLEN_HF:
        b["interval_hf"] = 30
    b["slim"] = f.get("slim") == "1"
    b["stilstaand"] = f.get("stilstaand") == "1"
    b["symbool"] = f.get("symbool") if f.get("symbool") in dict(SYMBOLEN) else ">"
    b["ssid"] = f.get("ssid") if f.get("ssid") in dict(SSIDS) else ""
    b["commentaar"] = re.sub(r"[^\w \-./:()@#,+]", "", (f.get("commentaar") or "").strip())[:40]
    pad = [x for x in re.split(r"[ ,]+", (f.get("pad") or "").strip().upper()) if x]
    if len(pad) > 2 or not all(radio.ROEPNAAM_RE.match(x) for x in pad):
        fouten.append(T("Pad: bijv. WIDE1-1,WIDE2-1 (hoogstens twee), of leeg."))
    b["pad"] = ",".join(pad)
    pad_hf = [x for x in re.split(r"[ ,]+", (f.get("pad_hf") or "").strip().upper()) if x]
    if len(pad_hf) > 1 or not all(radio.ROEPNAAM_RE.match(x) for x in pad_hf):
        fouten.append(T("Pad op HF: leeg (gebruikelijk), of hoogstens één, bijv. WIDE1-1."))
    b["pad_hf"] = ",".join(pad_hf)
    aprs_hz = rig.aprs_freq()
    if "aprs_freq" in f:
        tekst = (f.get("aprs_freq") or "").strip()
        aprs_hz = rig.lees_mhz(tekst) if tekst else rig.APRS_FREQ       # leeg = standaard
        if not aprs_hz or not rig.APRS_BAND[0] <= aprs_hz <= rig.APRS_BAND[1]:
            fouten.append(T("APRS-frequentie: in MHz tussen 144 en 146, bijv. 144,800 (Europa) of 144,390 "
                          "(Noord-Amerika). Leeg = 144,800."))
    if fouten:
        return fouten, None
    s = radio.station()
    s["baken"] = b
    s.pop("aprs_freq", None)
    if aprs_hz != rig.APRS_FREQ:                      # alleen een afwijkende frequentie bewaren
        s["aprs_freq"] = aprs_hz
    radio.schrijf(radio.STATION_FILE, s)
    return [], (T("Baken opgeslagen") + (" (HF 30 m, 10,1476 MHz)." if op_hf(b) else f" (2 m, {rig.mhz(aprs_hz)}).")
                + ("" if b["aan"] else T(" (Het baken staat uit.)")))


def html(verborgen, baken=None):
    e = radio.e
    b = instellingen()
    poorten = kandidaat_poorten()
    opties = T('<option value="">(geen)</option>') + "".join(
        f'<option value="{e(p)}"{" selected" if p == b["gps_poort"] else ""}>{e(usb.korte_naam(p))}</option>' for p in poorten)
    if b["gps_poort"] and b["gps_poort"] not in poorten:
        opties += T('<option value="{0}" selected>{1} (niet aangesloten)</option>',
            e(b["gps_poort"]), e(usb.korte_naam(b["gps_poort"])))
    sym = "".join(f'<option value="{e(k)}"{" selected" if k == b["symbool"] else ""}>{e(T(n))}</option>' for k, n in SYMBOLEN)
    ssid = "".join(f'<option value="{k}"{" selected" if k == str(b.get("ssid") or "") else ""}>{e(T(n))}</option>' for k, n in SSIDS)
    iv = "".join(T('<option value="{0}"{1}>elke {0} minuten</option>', m, " selected" if m == b["interval"] else "") for m in INTERVALLEN)
    iv_hf = "".join(T('<option value="{0}"{1}>elke {0} minuten</option>', m, " selected" if m == b.get("interval_hf") else "")
                    for m in INTERVALLEN_HF)
    band = "".join(f'<option value="{k}"{" selected" if k == b.get("band") else ""}>{e(T(t).format(aprs=rig.mhz(rig.aprs_freq())))}</option>'
                   for k, t in BANDEN)
    doel, baud, mode = baken_freq(b)
    stand, laatst = "", ""
    if baken:
        stand = baken.stand or ""
        if b.get("bron") == "telefoon":
            p = telefoon_vers()
            stand += (T(" Telefoon: ") + f"{p['lat']:.5f}, {p['lon']:.5f}" + (f", {p['kmh']:.0f} km/h" if p["kmh"] is not None else "")
                      + "." if p else T(" Nog geen (verse) positie van de telefoon."))
        if baken.gps and b.get("bron") == "gps":
            p = baken.gps.positie()
            stand += f" {baken.gps.stand}" + (f": {p['lat']:.5f}, {p['lon']:.5f}, {p['kmh']:.0f} km/h" if p else ".")
        if baken.laatst and baken.laatst_info:
            laatst = (T("<p class='uitleg mono'>Laatste baken om {0}: "
                      "{1}</p>", time.strftime('%H:%M', time.localtime(baken.laatst)), e(baken.laatst_info)))
            na = baken.na_het_zenden()
            if na:
                laatst += f"<p class='uitleg'>{e(na)}</p>"
    bronnen = "".join(f'<option value="{k}"{" selected" if k == b["bron"] else ""}>{e(T(t))}</option>' for k, t in BRONNEN)
    lat = "" if b["lat"] is None else f'{b["lat"]:.5f}'.replace(".", ",")
    lon = "" if b["lon"] is None else f'{b["lon"]:.5f}'.replace(".", ",")
    return T("""<section id="baken"><h2>APRS-baken</h2><p class="uitleg">Zendt je positie op {0} ({1}, {2} baud),
zodat je op kaarten als aprs.fi verschijnt. Niet tijdens een BBS-verbinding. Staat
de set op een andere frequentie, dan gaat hij even naar {0} en daarna terug (met CAT).</p>
<p class="melding {3}" style="margin:0 0 8px">{4}</p>{5}
<form method="post" action="/baken">{6}
<label><input type="checkbox" name="aan" value="1"{7} style="width:auto"> Baken aan</label>
<div class="rij"><div><label>Waar zenden <small>2 m of HF</small></label><select name="band">{8}</select></div>
<div><label>Hoe vaak op HF <small>vast interval</small></label><select name="interval_hf">{9}</select></div></div>
<div class="rij"><div><label>Positie uit</label><select name="bron">{10}</select></div>
<div><label>GPS-poort <small>of gebruik Zoek GPS</small></label><select name="gps_poort">{11}</select></div></div>
<div class="rij"><div><label>Breedtegraad <small>vaste positie, bijv. 52,1234</small></label><input type="text" name="lat" value="{12}"></div>
<div><label>Lengtegraad <small>bijv. 6,1234</small></label><input type="text" name="lon" value="{13}"></div></div>
<div class="rij"><div><label>Hoe vaak op 2 m <small>tijdens het rijden</small></label><select name="interval">{14}</select></div>
<div><label>Symbool <small>op de kaart</small></label><select name="symbool">{15}</select></div></div>
<label><input type="checkbox" name="slim" value="1"{16} style="width:auto"> Vaker tijdens het rijden
<small>(tot elke 3 minuten bij 90 km/h, en na een bocht)</small></label>
<label><input type="checkbox" name="stilstaand" value="1"{17} style="width:auto"> Ook stilstaand eens per uur
<small>(op HF: zo vaak als bij Hoe vaak op HF; anders alleen als je positie verandert)</small></label>
<div class="rij"><div><label>APRS-SSID <small>voor baken, chat en APRS-berichten</small></label><select name="ssid">{18}</select></div>
<div><label>APRS-frequentie op 2 m <small>MHz; in Europa 144,800</small></label><input type="text" name="aprs_freq" inputmode="decimal" value="{19}" placeholder="144,800"></div></div>
{20}
<div class="rij"><div><label>Commentaar <small>max. 40 tekens</small></label><input type="text" name="commentaar" maxlength="40" value="{21}"></div>
<div><label>Pad <small>digipeaters op 2 m</small></label><input type="text" name="pad" value="{22}" placeholder="WIDE1-1,WIDE2-1"></div></div>
<div class="rij"><div><label>Pad op HF <small>meestal leeg</small></label><input type="text" name="pad_hf" value="{23}" placeholder="(geen)"></div>
<div></div></div>
<div class="balk"><button type="submit" name="actie" value="opslaan">Opslaan</button>
<button type="submit" name="actie" value="zoek" class="licht">Zoek GPS</button>
<button type="submit" name="actie" value="nu" class="licht">Nu een baken zenden</button></div></form></section>""",
        rig.mhz(doel), mode, baud, 'ok' if b['aan'] and stand.startswith(T('Baken staat aan')) else 'let',
        e(stand.strip() or (T('Baken staat aan.') if b['aan'] else T('Baken staat uit.'))), laatst,
        verborgen, ' checked' if b['aan'] else '', band, iv_hf, bronnen, opties, lat, lon, iv, sym,
        ' checked' if b['slim'] else '', ' checked' if b['stilstaand'] else '', ssid,
        rig.mhz(rig.aprs_freq()).replace(' MHz', ''), radio.html_roepnamen(), e(b['commentaar']),
        e(b['pad']), e(b.get('pad_hf') or ''))
