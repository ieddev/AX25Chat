"""
ax25chat_rig.py - besturing van de set via hamlib (rigctld). Overgenomen uit Noodnet (noodnet_rig.py).

  rigctld (dienst ax25chat-rigctld) is de enige die de CAT-poort opent. Direwolf (PTT RIG 2
  localhost:4532) en de webpagina praten via TCP met rigctld.

  - frequentie: tabblad Radio, onderdeel Station (of "zelf instellen" voor sets zonder CAT)
  - set instellen: frequentie, datamode (PKTFM / PKTUSB), zendvermogen
  - bewaker: zet de set terug als iemand eraan draait (niet tijdens zenden)
  - Zoek mijn set: probeert bekende modellen/snelheden op de USB-poorten

Alleen standaard-Python.
"""

import html as _html
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time

import ax25chat_systeem as systeem
import ax25chat_usb as usb
from ax25chat_taal import M, T, getal

MAP = systeem.MAP
ENV_FILE = os.path.join(MAP, "rigctld.env")
LOG_FILE = os.path.join(MAP, "rig_log.json")
STATION_FILE = os.path.join(MAP, "station.json")
RADIO_FILE = os.path.join(MAP, "radio_instellingen.json")
RIGCTL = systeem.programma("rigctl")
HOST, POORT = "127.0.0.1", int(os.environ.get("AX25CHAT_RIGCTLD_POORT", "4532"))

# 2 m: 144,850 - 144,950 MHz op het 12,5 kHz-raster (afgesproken 25-11-2026). Staan, met HF en 70 cm, in de
# voorkeuzelijst (voorkeuze.json, zelf aan te passen); dit is de standaard daarvan.
FREQ_2M = list(range(144850000, 144950001, 12500))
VOORKEUZE_FILE = os.path.join(MAP, "voorkeuze.json")
APRS_FREQ = 144800000                     # APRS op 2 m in Europa: de standaard. Zelf te kiezen, zie aprs_freq()
APRS_HF_FREQ = 10147600                   # HF-APRS op 30 m: dial USB-D, 300 baud (tonen 1600/1800 Hz)
APRS_BAND = (144000000, 146000000)        # daarbinnen mag je de APRS-frequentie kiezen
STANDAARD_FREQ = 144900000
PAKKET_MODES = {"PKTFM", "FM-D", "FMD", "DATA-FM", "FM-DATA", "PKTUSB", "PKTLSB", "USB-D", "LSB-D"}
# Keuze bij Station (naast de frequentie). "" = automatisch: FM-D op 2 m en 70 cm, USB-D op HF.
MODES = [("", M("Automatisch (FM-D, op HF USB-D)")), ("PKTFM", M("FM-D / PKT (FM-packet, bijv. 1200 baud; FT-817/818: PKT)")),
         ("PKTUSB", M("USB-D (SSB-packet)")), ("PKTLSB", M("LSB-D")), ("FM", M("FM (set zonder datamode)"))]
_FAMILIE = {"PKTFM": "PKTFM", "FM-D": "PKTFM", "FMD": "PKTFM", "DATA-FM": "PKTFM", "FM-DATA": "PKTFM",
            "PKTUSB": "PKTUSB", "USB-D": "PKTUSB", "PKTLSB": "PKTLSB", "LSB-D": "PKTLSB", "FM": "FM"}
MODE_NAAM = {"PKTFM": "FM-D", "PKTUSB": "USB-D", "PKTLSB": "LSB-D", "FM": "FM"}
_GEEN_DATAMODE = set()                    # sets (hamlib-model) die PKTFM weigerden; daar is FM goed
# Sets met een eigen PKT-mode die Hamlib als PKTFM zet (FT-817/818/857/897): nooit terugvallen op FM, want in FM
# komt het packet-geluid niet van de datapoort achterop
MET_PKT = {1020, 1041, 1022, 1023, 1043}
HF_GRENS = 30000000                       # onder 30 MHz: HF, modem 300 baud, mode PKTUSB

# (hamlib-nummer, merk, model, snelheden om te proberen). Gecontroleerd met Hamlib 4.5 (rigctl -l).
MODELLEN = [
    (3081, "Icom", "IC-9700", [115200, 19200, 9600]),
    (3073, "Icom", "IC-7300", [115200, 19200, 9600]),
    (3085, "Icom", "IC-705", [115200, 19200, 9600]),
    (3070, "Icom", "IC-7100", [19200, 115200, 9600]),
    (3068, "Icom", "IC-9100", [19200, 115200, 9600]),
    (3044, "Icom", "IC-910", [19200, 9600]),
    (3071, "Icom", "ID-5100", [19200, 9600]),
    (1035, "Yaesu", "FT-991 / FT-991A", [4800, 38400, 9600, 19200]),   # menu 031 CAT RATE, standaard 4800
    (1037, "Yaesu", "FTDX3000", [4800, 38400, 9600, 19200]),           # menu 038 CAT RATE; 037 CAT SELECT = USB
    (1051, "Yaesu", "FTX-1", [38400, 4800, 115200, 9600, 19200]),       # CAT-1 RATE, standaard 38400; Hamlib 4.7 of nieuwer
    (1041, "Yaesu", "FT-818", [38400, 9600, 4800]),
    (1020, "Yaesu", "FT-817", [38400, 9600, 4800]),
    (1022, "Yaesu", "FT-857", [38400, 9600, 4800]),
    (1043, "Yaesu", "FT-897D", [38400, 9600, 4800]),
    (1023, "Yaesu", "FT-897", [38400, 9600, 4800]),
    (1001, "Yaesu", "FT-847", [57600, 9600, 4800]),
    (2014, "Kenwood", "TS-2000", [57600, 9600, 38400]),
    (2034, "Kenwood", "TM-D710", [57600, 9600]),
    (2035, "Kenwood", "TM-V71", [57600, 9600]),
    (2042, "Kenwood", "TH-D74", [9600, 57600]),
    (2007, "Kenwood", "TS-790", [4800, 9600]),
]
MODEL_NAAM = {m: f"{merk} {naam}" for m, merk, naam, _ in MODELLEN}
# Sets waarvoor Hamlib RTS/CTS-handshake gebruikt (serial_handshake HARDWARE). Daar weigert Hamlib rts_state=OFF met
# "cannot set RTS with hardware handshake" (Invalid configuration): zo werd bijv. een FT-991 nooit gevonden.
# Bij deze sets bij het zoeken RTS met rust laten, net zoals rigctld ze later opent.
HANDSHAKE_HW = {1035, 1037, 2014, 2034, 2007}      # FT-991/991A, FTDX3000, TS-2000, TM-D710, TS-790
# Lukt het met die handshake niet (de set zet CTS niet, bijv. door menu CAT RTS of de driver), dan nog een keer zonder
# handshake, met RTS vast aan (een FT-991A met CAT RTS op ENABLE luistert alleen als RTS aan staat).
# Werkt dat, dan krijgt rigctld dezelfde instelling mee (radio_instellingen.json: cat_handshake 'geen').
CONF_GEEN_HANDSHAKE = "serial_handshake=None,rts_state=ON"
# Yaesu-sets met het 'newcat'-protocol (FA; ID; ...): het antwoord op ID; zegt welk model het echt is. Zo wordt een
# FTDX3000 die op het FT-991-model antwoordt (of andersom) toch goed herkend.
# FTX-1: ID0840 (Field Head en Optima/SPA-1 hetzelfde).
YAESU_ID = {"0570": 1035, "0670": 1035, "0462": 1037, "0840": 1051}
YAESU_NEWCAT = {1035, 1037, 1051}
# Sets die pas in een nieuwe Hamlib zitten, met een oudere set die (bijna) hetzelfde CAT-protocol spreekt.
# De FTX-1 zit in Hamlib vanaf 4.7.0 (model 1051); de Windows-versie heeft 4.7.2, maar Raspberry Pi OS en veel
# Linux-versies hebben via apt nog 4.5/4.6. Daar regelt rigctld de FTX-1 als FT-991 (frequentie FA, mode MD met
# dezelfde letters voor DATA-FM/DATA-U, zenden TX1): genoeg voor AX25Chat.
VERVANGER = {1051: 1035}
CAT_SNELHEDEN = [4800, 9600, 19200, 38400, 57600, 115200]
ALLEEN_HF = {3073, 1037}                       # IC-7300, FTDX3000: HF en 6 m, geen 2 m
GEEN_HF = {3081, 3044, 3071, 2034, 2035, 2042, 2007}   # alleen 2 m / 70 cm: IC-9700, IC-910, ID-5100, TM-D710, TM-V71, TH-D74, TS-790
# Standaard CI-V-adres per Icom (hamlib-nummer). Nodig voor het vangnet in zet_mode().
ICOM_ADRES = {3081: 0xA2, 3073: 0x94, 3085: 0xA4, 3070: 0x88, 3068: 0x7C, 3044: 0x60, 3071: 0x8C}
_ICOM_MODE = {"PKTLSB": 0x00, "PKTUSB": 0x01, "PKTFM": 0x05, "FM": 0x05}                        # sets zonder 2 m (IC-7300: HF + 6 m)


# Sets die Zoek mijn set met de code van RigReady ook vindt. Allemaal alleen HF en 6 m. Alleen met die zoekcode in gebruik
# (zie breid_uit): de oude zoekcode leert ze uit de setprofielen.
MODELLEN_RIGREADY = [
    (3078, "Icom", "IC-7610", [115200, 19200, 9600]),
    (3063, "Icom", "IC-7600", [19200, 9600]),
    (3067, "Icom", "IC-7410", [19200, 9600]),
    (3061, "Icom", "IC-7200", [19200, 9600]),
    (1049, "Yaesu", "FT-710", [38400, 4800, 9600, 19200]),
    (1036, "Yaesu", "FT-891", [38400, 4800, 9600, 19200]),
    (1042, "Yaesu", "FTDX10", [38400, 4800, 9600, 19200]),
    (1040, "Yaesu", "FTDX101D", [38400, 4800, 9600, 19200]),
    (1044, "Yaesu", "FTDX101MP", [38400, 4800, 9600, 19200]),
    (1034, "Yaesu", "FTDX1200", [38400, 4800, 9600, 19200]),
    (1032, "Yaesu", "FTDX5000", [38400, 4800, 9600, 19200]),
    (1029, "Yaesu", "FT-2000", [38400, 4800, 9600, 19200]),
    (1028, "Yaesu", "FT-950", [38400, 4800, 9600, 19200]),
    (1027, "Yaesu", "FT-450", [38400, 4800, 9600, 19200]),
]


def breid_uit():
    """De extra sets toevoegen aan de tabellen hierboven, met wat AX25Chat van ze moet weten."""
    import rig_cat
    for model, merk, naam, snelheden in MODELLEN_RIGREADY:
        if all(m != model for m, *_ in MODELLEN):
            MODELLEN.append((model, merk, naam, snelheden))
        MODEL_NAAM[model] = f"{merk} {naam}"
        ALLEEN_HF.add(model)
        if merk == "Yaesu":
            YAESU_NEWCAT.add(model)
        else:
            ICOM_ADRES[model] = rig_cat.ICOM_ADDRESS[model]
        if model in rig_cat.HANDSHAKE_HW:
            HANDSHAKE_HW.add(model)
    VERVANGER.update(rig_cat.SUBSTITUTE)


if systeem.ZOEK_NIEUW:
    breid_uit()


# ---------------------------------------------------------------------------
# Instellingen
# ---------------------------------------------------------------------------

def _lees(pad):
    try:
        with open(pad, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


TIJDELIJK = None        # Hz: de set staat even ergens anders (APRS-baken op 144,800/10,1476, of het tekstbaken); de bewaker volgt dat


def doelfrequentie():
    """Frequentie in Hz uit station.json, of None als de gebruiker de set zelf instelt."""
    return TIJDELIJK or ingestelde_frequentie()


def ingestelde_frequentie():
    """Zoals doelfrequentie, maar zonder het korte uitstapje van het baken naar 144,800."""
    d = _lees(STATION_FILE)
    if isinstance(d, dict) and "frequentie" in d:
        try:
            return int(d["frequentie"]) or None
        except (TypeError, ValueError):
            return STANDAARD_FREQ
    return STANDAARD_FREQ


def aprs_freq():
    """De APRS-frequentie op 2 m in Hz: zelf ingesteld bij het APRS-baken ('aprs_freq' in station.json, voor landen
    buiten Europa, bijv. 144,390), anders 144,800."""
    d = _lees(STATION_FILE)
    try:
        hz = int(d["aprs_freq"])
    except (TypeError, ValueError, KeyError):
        return APRS_FREQ
    return hz if APRS_BAND[0] <= hz <= APRS_BAND[1] else APRS_FREQ


def mhz(hz):
    """144925000 -> '144,925 MHz'; 144937500 -> '144,9375 MHz' (12,5 kHz-raster)."""
    if not hz:
        return T("zelf ingesteld")
    t = f"{hz / 1e6:.4f}"
    if t.endswith("0"):
        t = t[:-1]
    return getal(t.replace(".", ",")) + " MHz"


# Amateurbanden (Hz) waarin je zelf frequenties mag toevoegen (Mijn frequenties)
BANDEN = [(1810000, 2000000), (3500000, 3800000), (7000000, 7200000), (10100000, 10150000), (14000000, 14350000),
          (18068000, 18168000), (21000000, 21450000), (24890000, 24990000), (28000000, 29700000),
          (50000000, 52000000), (144000000, 146000000), (430000000, 440000000)]
SNELHEDEN = [("auto", M("Automatisch (HF 300, anders 1200)")), ("1200", M("1200 baud")), ("300", M("300 baud")),
             ("9600", M("9600 baud"))]


def eigen_frequenties():
    """Zelf toegevoegde frequenties: [{'hz', 'mode', 'baud', 'naam'}], gesorteerd op frequentie."""
    d = _lees(STATION_FILE)
    lijst = d.get("eigen") if isinstance(d, dict) else None
    uit = []
    for x in lijst or []:
        try:
            uit.append({"hz": int(x["hz"]), "mode": x.get("mode") if x.get("mode") in MODE_NAAM else "",
                        "baud": x.get("baud") if x.get("baud") in dict(SNELHEDEN) else "auto",
                        "naam": str(x.get("naam") or "")[:30]})
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
    return sorted(uit, key=lambda x: x["hz"])


def eigen(hz):
    """De eigen frequentie met deze waarde, of None."""
    return next((x for x in eigen_frequenties() if x["hz"] == hz), None)


def lees_mhz(tekst):
    """'144,775' of '7.0449' -> Hz (hoogstens 4 cijfers achter de komma), of None."""
    t = (tekst or "").strip().lower().replace("mhz", "").strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,3}(\.\d{1,4})?", t):
        return None
    heel, _, deel = t.partition(".")
    return int(heel) * 1000000 + int((deel + "0000")[:4]) * 100


def in_band(hz):
    return any(a <= hz <= b for a, b in BANDEN)


# CB 27 MHz (11 m, kanaal 1-40). Mag in de lijsten, maar alleen om te luisteren: in Nederland mag je op CB alleen
# zenden met een goedgekeurde CB-set, niet met een amateurset en niet met je amateurroepnaam.
CB_BAND = (26965000, 27405000)


def is_cb(hz):
    return bool(hz) and CB_BAND[0] <= hz <= CB_BAND[1]


def mag_in_lijst(hz):
    """Amateurband, of CB (alleen luisteren)."""
    return in_band(hz) or is_cb(hz)


def zend_verbod(hz=None):
    """Waarom AX25Chat nu niet mag zenden ('' = zenden mag). Op CB 27 MHz wordt alleen geluisterd."""
    hz = hz or doelfrequentie()
    if is_cb(hz):
        return (T("{0} is CB (27 MHz): daar luistert AX25Chat alleen. Zenden op CB mag alleen met een "
                "goedgekeurde CB-set, niet met een amateurset of je amateurroepnaam. Kies een amateurfrequentie om te zenden.",
            mhz(hz)))
    return ""


# ---------------------------------------------------------------------------
# Voorkeuzelijst: bekende packetfrequenties, in voorkeuze.json zodat je ze zelf kunt aanpassen
# ---------------------------------------------------------------------------

# HF-dials (USB-D, tonen 1600/1800 Hz, signaal op dial + 1,7 kHz), nagezocht 27-11-2026:
#  30 m 10,1476: HF-APRS, wereldwijd (G6GVI, M1GEO, SA7SKY). 20 m 14,1025: PD3PAM werkend met het station op
#  14,103 (M1GEO noemt 14,1023 USB). 40 m 7,0476: Europa (SA7SKY). 80 m 3,6103: Duitsland (SA7SKY).
# CB-packet (29-11-2026): kanaal 24 (27,235) en 39 (27,395) als packetkanalen 1200 baud (NED-HQ), 24 en 25 in Duitsland
#  (Duitse kanalen 41-80 mogen in NL niet). FM, 1200 baud. Alleen luisteren, zie zend_verbod().
STANDAARD_VOORKEUZE = {
    "uitleg": M("Voorkeuzelijst van AX25Chat. Pas dit bestand gerust aan: frequenties weghalen, toevoegen of "
               "een groep erbij. 'mhz' met komma of punt, hoogstens 4 cijfers achter de komma. 'mode': FM-D, "
               "USB-D, LSB-D, FM of leeg (automatisch). 'baud': 300, 1200, 9600 of leeg (automatisch: HF 300, "
               "anders 1200). Weg met dit bestand = weer de standaardlijst."),
    "groepen": [
        {"naam": "2 m", "frequenties": [{"mhz": "144,800", "mode": "", "baud": "1200", "naam": "APRS"}] + [
            {"mhz": mhz(hz).replace(" MHz", ""), "mode": "", "baud": "",
             "naam": M("standaard") if hz == STANDAARD_FREQ else ""} for hz in FREQ_2M]},
        {"naam": "70 cm", "frequenties": [{"mhz": "438,175", "mode": "FM-D", "baud": "9600", "naam": ""}]},
        {"naam": M("HF (300 baud, USB-D)"), "frequenties": [
            {"mhz": "14,1025", "mode": "USB-D", "baud": "300", "naam": M("20 m packet")},
            {"mhz": "10,1476", "mode": "USB-D", "baud": "300", "naam": "30 m HF-APRS"},
            {"mhz": "7,0476", "mode": "USB-D", "baud": "300", "naam": M("40 m packet")},
            {"mhz": "3,6103", "mode": "USB-D", "baud": "300", "naam": M("80 m packet")}]},
        {"naam": M("CB 27 MHz (alleen luisteren)"), "frequenties": [
            {"mhz": "27,235", "mode": "FM-D", "baud": "1200", "naam": M("CB kanaal 24")},
            {"mhz": "27,245", "mode": "FM-D", "baud": "1200", "naam": M("CB kanaal 25")},
            {"mhz": "27,395", "mode": "FM-D", "baud": "1200", "naam": M("CB kanaal 39")}]},
    ],
}
_MODE_CODE = {v: k for k, v in MODE_NAAM.items()}
VOORKEUZE_FOUT = ""          # tekst als voorkeuze.json niet te lezen is (dan geldt de standaardlijst)


def lees_voorkeuze(data):
    """Controleert een voorkeuzelijst (dict zoals in voorkeuze.json). Geeft (groepen, fouten);
    groepen = [(naam, [{'hz', 'mode', 'baud', 'naam'}])]. Foute regels vallen weg en staan in fouten."""
    fouten, groepen, gezien = [], [], set()
    if not isinstance(data, dict) or not isinstance(data.get("groepen"), list):
        return [], [T("Het bestand moet een 'groepen'-lijst hebben.")]
    for g in data["groepen"]:
        if not isinstance(g, dict) or not isinstance(g.get("frequenties"), list):
            fouten.append(T("Een groep zonder 'frequenties'-lijst is overgeslagen."))
            continue
        naam = str(g.get("naam") or T("Voorkeuze"))[:40]
        lijst = []
        for x in g["frequenties"]:
            if not isinstance(x, dict):
                continue
            hz = lees_mhz(str(x.get("mhz") or ""))
            mode = str(x.get("mode") or "").strip().upper()
            mode = _MODE_CODE.get(mode, mode)
            baud = str(x.get("baud") or "auto").strip().lower()
            if not hz or not mag_in_lijst(hz):
                fouten.append(T("{0}: '{1}' is geen frequentie in een amateurband (of CB 27 MHz).", naam, x.get('mhz')))
            elif mode and mode not in MODE_NAAM:
                fouten.append(T("{0}: mode '{1}' bij {2} ken ik niet (FM-D, USB-D, LSB-D, FM of leeg).", naam, x.get('mode'), mhz(hz)))
            elif baud not in dict(SNELHEDEN):
                fouten.append(T("{0}: baud '{1}' bij {2} kan niet (300, 1200, 9600 of leeg).", naam, x.get('baud'), mhz(hz)))
            elif hz in gezien:
                fouten.append(T("{0} staat twee keer in de lijst; de tweede is overgeslagen.", mhz(hz)))
            else:
                gezien.add(hz)
                lijst.append({"hz": hz, "mode": mode, "baud": baud, "naam": str(x.get("naam") or "")[:30]})
        if lijst:
            groepen.append((naam, lijst))
    return groepen, fouten


def voorkeuze_groepen():
    """De voorkeuzelijst uit voorkeuze.json. Bestaat het bestand nog niet, dan wordt de standaard daar neergezet
    (zodat je hem zelf kunt aanpassen). Is het stuk, dan geldt de standaard en staat de fout in VOORKEUZE_FOUT."""
    global VOORKEUZE_FOUT
    if not os.path.exists(VOORKEUZE_FILE):
        schrijf_voorkeuze(STANDAARD_VOORKEUZE)
    try:
        with open(VOORKEUZE_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except OSError:
        data = STANDAARD_VOORKEUZE
    except ValueError as fout:
        VOORKEUZE_FOUT = T("voorkeuze.json is geen geldige JSON ({0}); de standaardlijst wordt gebruikt.", fout)
        return lees_voorkeuze(STANDAARD_VOORKEUZE)[0]
    groepen, fouten = lees_voorkeuze(data)
    VOORKEUZE_FOUT = " ".join(fouten)
    return groepen


def schrijf_voorkeuze(data):
    try:
        tmp = VOORKEUZE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(voorkeuze_tekst(data))
        os.replace(tmp, VOORKEUZE_FILE)
    except OSError:
        pass


def voorkeuze_tekst(data):
    """JSON met één frequentie per regel, zodat het bestand met een teksteditor goed te lezen is."""
    d = lambda x: json.dumps(x, ensure_ascii=False)
    if not (isinstance(data, dict) and isinstance(data.get("groepen"), list)
            and all(isinstance(g, dict) and isinstance(g.get("frequenties"), list) for g in data["groepen"])):
        return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    rest = [f'  {d(k)}: {d(v)},' for k, v in data.items() if k != "groepen"]
    groepen = []
    for g in data["groepen"]:
        extra = "".join(f' {d(k)}: {d(v)},' for k, v in g.items() if k not in ("naam", "frequenties"))
        regels = ",\n".join(f"      {d(x)}" for x in g["frequenties"])
        groepen.append(f'    {{"naam": {d(g.get("naam", ""))},{extra} "frequenties": [\n{regels}\n    ]}}')
    return "{\n" + "\n".join(rest) + ('\n' if rest else '') + '  "groepen": [\n' + ",\n".join(groepen) + "\n  ]\n}\n"


def voorkeuzes():
    return [x for _, lijst in voorkeuze_groepen() for x in lijst]


def instelling(hz):
    """Mode, snelheid en naam bij deze frequentie: uit Mijn frequenties, anders uit de voorkeuzelijst, of None."""
    return eigen(hz) or next((x for x in voorkeuzes() if x["hz"] == hz), None)


def frequentie_keuzes():
    lijst = [aprs_freq()] + [x["hz"] for x in voorkeuzes()] + [x["hz"] for x in eigen_frequenties()]
    return list(dict.fromkeys(lijst))


def eigen_tekst(x):
    """'144,775 MHz · USB-D · PD4R'"""
    delen = [mhz(x["hz"])]
    if x["mode"]:
        delen.append(MODE_NAAM[x["mode"]])
    if x["baud"] != "auto":
        delen.append(x["baud"] + " baud")
    if x["naam"]:
        delen.append(T(x["naam"]))
    return " · ".join(delen)


def html_frequentie_keuze(huidig, naam="frequentie"):
    """Keuzelijst: de vaste 2 m-kanalen, of 'zelf instellen' (sets zonder CAT, of een andere band)."""
    opties, let = html_frequentie_opties(huidig)
    return f'{let}<select name="{naam}">{opties}</select>'


def html_frequentie_opties(huidig, balk=""):
    """De <option>s van de frequentiekeuze. Geeft (opties, waarschuwing). Tabblad Radio: 'zelf instellen' bovenaan en
    Mijn frequenties onderaan. Keuzelijst in de balk (balk = extra opties): Mijn frequenties bovenaan, onderaan een
    groep 'Anders' met 'zelf instellen' en de extra opties."""
    zelf = (T('<option value="0"{0}>Zelf instellen op de set '
            '(geen CAT, of een andere band)</option>', " selected" if not huidig else ""))
    opties = "" if balk else zelf
    mijn = eigen_frequenties()
    eigen_hz = {x["hz"] for x in mijn}
    groepen = voorkeuze_groepen()
    aprs_hz = aprs_freq()
    if not any(x["hz"] == aprs_hz for _, lijst in groepen for x in lijst):     # het baken heeft hem nodig
        groepen = [("2 m", [{"hz": aprs_hz, "mode": "", "baud": "1200", "naam": "APRS"}])] + groepen
    for groep, lijst in groepen:
        lijst = [x for x in lijst if x["hz"] not in eigen_hz]   # staat bij Mijn frequenties: die gaat voor
        if not lijst:
            continue
        opties += f'<optgroup label="{_html.escape(T(groep))}">' + "".join(
            f'<option value="{x["hz"]}" data-mode="{_html.escape(MODE_NAAM.get(x["mode"], ""))}"'
            f'{" selected" if x["hz"] == huidig else ""}>{_html.escape(eigen_tekst(x))}</option>'
            for x in lijst) + '</optgroup>'
    mijn_html = ('<optgroup label="Mijn frequenties">' + "".join(
        f'<option value="{x["hz"]}" data-mode="{_html.escape(MODE_NAAM.get(x["mode"], ""))}"'
        f'{" selected" if x["hz"] == huidig else ""}>{_html.escape(eigen_tekst(x))}</option>'
        for x in mijn) + '</optgroup>') if mijn else ""
    if balk:
        opties = mijn_html + opties + f'<optgroup label="Anders">{zelf}{balk}</optgroup>'
    else:
        opties += mijn_html
    let = ""
    if huidig and huidig not in frequentie_keuzes():
        opties += T('<option value="{0}" selected>{1} (eerder ingesteld)</option>', int(huidig), _html.escape(mhz(huidig)))
        let = (T('<p class="melding let" style="margin:6px 0">De ingestelde frequentie staat niet (meer) in de lijst. '
               'Kies er een en sla op, of voeg hem toe bij Mijn frequenties.</p>'))
    return opties, let


def is_hf(hz):
    return bool(hz) and hz < HF_GRENS


def doelmode(r, doel=None):
    """De mode waarin de set moet staan: die van de frequentie (Mijn frequenties of voorkeuzelijst), anders de keuze bij
    Station, anders automatisch op basis van de frequentie. Met doel: de mode bij die frequentie (0 = zelf ingesteld)."""
    if doel is None:
        if TIJDELIJK:                         # uitstapje van een baken: de mode van die frequentie, anders data
            x = instelling(TIJDELIJK)
            return x["mode"] if x and x["mode"] else ("PKTUSB" if is_hf(TIJDELIJK) else "PKTFM")
        doel = doelfrequentie()
    x = instelling(doel) if doel else None
    if x and x["mode"]:
        return x["mode"]
    d = _lees(STATION_FILE)
    gekozen = d.get("mode") if isinstance(d, dict) else ""
    if gekozen in MODE_NAAM:
        return gekozen
    if doel and not is_hf(doel) and r.get("cat_mode") == "FM":    # set zonder datamode (uit het setprofiel)
        return "FM"
    if doel:
        return "PKTUSB" if is_hf(doel) else "PKTFM"
    return r.get("cat_mode") or "PKTFM"


def lees_mode():
    """Mode zoals de set hem nu heeft. Hamlib onthoudt de laatst gezette mode een halve seconde (cache) en
    zou anders de gevraagde mode teruggeven in plaats van wat de set echt doet: cache dus uit."""
    opdracht("\\set_cache 0")
    ok, m = opdracht("m")
    return _waarde(m, "Mode") if ok else None


def _lees_mode_wacht(mode, keer=4, pauze=0.3):
    """Terugkijken na het zetten. Trage sets (FT-817/818 via de SCU-17) geven vlak na het omzetten nog de oude mode
    terug; zonder wachten dacht AX25Chat dat PKT niet kon en zette hij de set op FM."""
    nu = lees_mode()
    for _ in range(keer - 1):
        if _FAMILIE.get((nu or "").upper()) == mode:
            break
        time.sleep(pauze)
        nu = lees_mode()
    return nu


# Yaesu (FT-991/991A, FTDX3000, FTX-1) in DATA-USB/LSB: met doorlaat 0 ('normaal') kiest Hamlib het smalle
# RTTY/DATA-filter van 500 Hz en zet de set op NARROW. Daar vallen de HF-packettonen (1600/1800 Hz) half buiten,
# en het geluid naar de PC wordt veel zachter. Daarom vragen we daar 3000 Hz (WIDE), net als je met FT8 zelf doet.
HF_DOORLAAT = 3000


def doorlaat(r, mode):
    """De doorlaat (Hz) bij 'M mode doorlaat'. 0 = wat Hamlib normaal vindt; alleen Yaesu op HF-packet krijgt breed."""
    if mode in ("PKTUSB", "PKTLSB") and int(r.get("cat_model") or 0) in YAESU_NEWCAT:
        return HF_DOORLAAT
    return 0


def zet_mode(r, mode):
    """Zet de mode en controleer hem door terug te lezen. Geeft (gelukt, mode van de set, fouttekst).

    Hamlib 4.5 op een Icom (IC-9700) zegt 'gelukt' terwijl alleen de datamode verandert als de set het
    nieuwe modecommando (0x26) weigert: FM-D wordt dan nooit USB-D. Daarom terugkijken, en bij een Icom
    de mode zelf met het oude CI-V-commando 0x06 zetten en daarna de datamode via hamlib.
    """
    ok, uit = opdracht(f"M {mode} {doorlaat(r, mode)}")
    fout = "" if ok else " ".join(uit)
    nu = _lees_mode_wacht(mode) if ok else lees_mode()
    if _FAMILIE.get((nu or "").upper()) == mode:
        return True, nu, ""
    adres = ICOM_ADRES.get(int(r.get("cat_model") or 0))
    if adres and mode in _ICOM_MODE:
        civ = "".join(f"\\0x{b:02X}" for b in (0xFE, 0xFE, adres, 0xE0, 0x06, _ICOM_MODE[mode], 0x01, 0xFD))
        ok, uit = opdracht("w " + civ)
        if ok:
            ok, uit = opdracht(f"M {mode} 0")                    # datamode aan of uit
        fout = fout or ("" if ok else " ".join(uit))
        nu = lees_mode()
        if _FAMILIE.get((nu or "").upper()) == mode:
            return True, nu, ""
    return False, nu, fout


def mode_goed(r, mode):
    """Staat de set in de gekozen mode? (FM-D en USB-D zijn niet hetzelfde: de bewaker zet het terug.)"""
    nu, doel = _FAMILIE.get((mode or "").upper()), doelmode(r)
    if nu == doel:
        return True
    return doel == "PKTFM" and nu == "FM" and int(r.get("cat_model") or 0) in _GEEN_DATAMODE


def cat_actief(r):
    return r.get("ptt_methode") == "CAT" and r.get("cat_model") and r.get("cat_poort")


def schrijf_env(r):
    """rigctld.env voor de dienst ax25chat-rigctld; zonder CAT wordt het bestand verwijderd (dienst wacht dan)."""
    if cat_actief(r):
        tmp = ENV_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"MODEL={hamlib_model(r['cat_model'])}\nPOORT={r['cat_poort']}\nBAUD={int(r.get('cat_baud') or 19200)}\n"
                    + (f"CONF={CONF_GEEN_HANDSHAKE}\n" if r.get("cat_handshake") == "geen" else ""))
        os.replace(tmp, ENV_FILE)
    elif os.path.exists(ENV_FILE):
        os.remove(ENV_FILE)


# ---------------------------------------------------------------------------
# Praten met rigctld
# ---------------------------------------------------------------------------

def opdracht(cmd, timeout=4):
    """Stuurt één opdracht in het uitgebreide protocol (+). Geeft (ok, [regels]).
    rigctld verbreekt soms een nieuwe verbinding meteen (connection reset): dan één keer opnieuw."""
    for poging in range(2):
        ok, regels = _opdracht(cmd, timeout)
        if ok or poging or not regels or "reset by peer" not in regels[0]:
            return ok, regels
        time.sleep(0.2)
    return ok, regels


def _opdracht(cmd, timeout):
    try:
        with socket.create_connection((HOST, POORT), timeout=timeout) as s:
            s.sendall(("+" + cmd + "\n").encode())
            data = b""
            eind = time.time() + timeout
            while time.time() < eind:
                try:
                    x = s.recv(4096)
                except socket.timeout:
                    break
                if not x:
                    break
                data += x
                if re.search(rb"RPRT -?\d+", data):
                    break
    except OSError as fout:
        return False, [T("geen verbinding met rigctld: {0}", fout)]
    regels = data.decode(errors="replace").strip().splitlines()
    m = re.search(r"RPRT (-?\d+)", regels[-1]) if regels else None
    return bool(m and m.group(1) == "0"), regels[1:-1] if m else regels


def _waarde(regels, sleutel=None):
    for r in regels:
        if sleutel and r.startswith(sleutel + ":"):
            return r.split(":", 1)[1].strip()
    return regels[0].strip() if regels and not sleutel else None


def lees_frequentie(timeout=2):
    """De frequentie waar de set nu echt op staat, in Hz (via CAT), of None als hij niet uit te lezen is."""
    ok, f = opdracht("f", timeout)
    try:
        return int(float(_waarde(f, "Frequency"))) if ok else None
    except (TypeError, ValueError):
        return None


def status():
    """Live gegevens van de set. Geeft dict; 'fout' als rigctld niet antwoordt."""
    ok, f = opdracht("f")
    if not ok:
        return {"fout": "; ".join(f) or T("geen antwoord van de set")}
    uit = {}
    try:
        uit["frequentie"] = int(float(_waarde(f, "Frequency")))
    except (TypeError, ValueError):
        return {"fout": T("onverwacht antwoord: ") + " ".join(f)}
    ok, m = opdracht("m")
    if ok:
        uit["mode"] = _waarde(m, "Mode")
    ok, t = opdracht("t")
    if ok:
        uit["ptt"] = _waarde(t, "PTT") == "1"
    for niveau, sleutel in (("STRENGTH", "s"), ("RFPOWER", "vermogen")):
        ok, v = opdracht("l " + niveau)
        if ok and v:
            try:
                uit[sleutel] = float(v[-1])
            except ValueError:
                pass
    if uit.get("vermogen") is not None and not 0 <= uit["vermogen"] <= 1:
        uit.pop("vermogen")                                  # bijv. FT-817/818: kan het vermogen niet uitlezen
    if uit.get("vermogen") is not None:                     # 0..1 -> watt (hamlib kent het maximum per set)
        ok, v = opdracht(f"\\power2mW {uit['vermogen']:.4f} {uit['frequentie']} {uit.get('mode') or 'FM'}")
        w = _waarde(v, "Power mW") if ok else None
        try:
            uit["watt"] = float(w) / 1000 if w is not None else None
        except ValueError:
            pass
    return uit


def watt_tekst(st):
    if st.get("watt"):
        return f"{st['watt']:g} W"
    return T("niet uit te lezen") if st.get("vermogen") is None else f"{int(round(st['vermogen'] * 100))}%"


def s_meter(db):
    """hamlib STRENGTH (dB t.o.v. S9) -> 'S7' of 'S9+10'."""
    if db is None:
        return "–"
    if db >= 0:
        return f"S9+{int(round(db / 10) * 10)}" if db >= 5 else "S9"
    return f"S{max(0, 9 + int(round(db / 6)))}"


class Mislukt(str):
    """Melding van zet_set: de set staat niet op de gevraagde frequentie (het baken hoeft de tekst dan niet te lezen)."""


class ZendtNog(Mislukt):
    """De set zendt nu; zo meteen opnieuw proberen."""


def zet_set(r, freq=None):
    """Zet frequentie (als die er is), datamode en (optioneel) vermogen. Geeft [meldingen]."""
    freq = freq if freq is not None else doelfrequentie()
    meld = []
    ok, t = opdracht("t")
    if ok and _waarde(t, "PTT") == "1":
        return [ZendtNog(T("De set zendt nu; probeer het zo opnieuw."))]
    if freq and int(r.get("cat_model") or 0) in ALLEEN_HF and not is_hf(freq):
        return [Mislukt(T("De {0} kan niet op {1}. Kies bij Station "
                          "'Zelf instellen op de set' en zet de set zelf op je HF-frequentie.",
                          MODEL_NAAM.get(int(r['cat_model']), 'set'), mhz(freq)))]
    if freq:
        ok, uit = opdracht(f"F {freq}")
        if not ok:
            waar = lees_frequentie()
            if waar and abs(waar - freq) > 100:           # de set antwoordt wel, maar wil deze frequentie niet
                return [Mislukt(T("Frequentie zetten lukte niet: de set weigert {0} en staat nog op {1}. "
                                  "Kan je set deze band wel? Kies anders bij Station een andere frequentie.",
                                  mhz(freq), mhz(waar)))]
            return [Mislukt(T("Frequentie zetten lukte niet: ") + (" ".join(uit) or T("de set gaf een fout")))]
    mode = doelmode(r)
    ok, nu, fout = zet_mode(r, mode)
    if not ok and mode == "PKTFM" and int(r.get("cat_model") or 0) not in MET_PKT:
        ok, nu, _ = zet_mode(r, "FM")
        if ok:
            _GEEN_DATAMODE.add(int(r.get("cat_model") or 0))
            meld.append(T("Deze set kent geen datamode via CAT; FM gekozen. Controleer of het geluid van USB komt."))
    if not ok:
        meld.append(T("Mode {0} zetten lukte niet: de set staat op {1}", MODE_NAAM.get(mode, mode), nu or '?')
                    + (f" ({fout})" if fout else "") + T(". Zet de mode op de set zelf."))
    watt = r.get("cat_watt")
    if watt and freq:
        deel = None
        for m in (mode, "FM"):                               # niet elke set kent de datamode in zijn zendbereik
            ok, uit = opdracht(f"\\mW2power {int(float(watt) * 1000)} {freq} {m}")
            try:
                deel = float(_waarde(uit, "Power [0.0..1.0]")) if ok else None
            except (TypeError, ValueError):
                deel = None
            if deel is not None:
                break
        if deel is None:
            meld.append(T("{0:g} W instellen lukte niet: meer dan deze set kan, of de set kent geen omrekening naar watt. "
                        "Vul minder in, of stel het vermogen op de set zelf in.", watt))
        else:
            if deel >= 0.999:
                meld.append(T("{0:g} W is het maximum van deze set (of meer); vermogen op maximaal gezet.", watt))
            ok, uit = opdracht(f"L RFPOWER {min(deel, 1.0):.3f}")
            if not ok:
                meld.append(T("Vermogen zetten lukte niet (niet elke set kan dat via CAT)."))
    return meld


def log(tekst):
    regels = _lees(LOG_FILE) or []
    regels.append([time.strftime("%d-%m %H:%M:%S"), tekst])
    tmp = LOG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(regels[-30:], f, ensure_ascii=False)
    os.replace(tmp, LOG_FILE)


def logregels(n=8):
    return (_lees(LOG_FILE) or [])[-n:][::-1]


def bewaak(r):
    """Staat de set niet (meer) op de ingestelde frequentie en datamode? Dan terugzetten. Geeft tekst of None."""
    doel = doelfrequentie()
    if not cat_actief(r) or not doel:
        return None
    st = status()
    if "fout" in st or st.get("ptt"):
        return None
    if abs(st["frequentie"] - doel) <= 100 and mode_goed(r, st.get("mode")):
        return None
    was = f"{mhz(st['frequentie'])} {st.get('mode') or '?'}"
    meld = zet_set(r, doel)
    tekst = T("Set stond op {0}; teruggezet naar {1}", was, mhz(doel)) + (f" ({'; '.join(meld)})" if meld else "")
    log(tekst)
    return tekst


def start_bewaker(lees_instellingen, schrijf_log=None, interval=60):
    """Achtergrondtaak in de webserver: elke minuut controleren."""
    def lus():
        time.sleep(20)
        while True:
            try:
                uit = bewaak(lees_instellingen())
                if uit and schrijf_log:
                    schrijf_log(uit)
            except Exception as fout:        # nooit de webserver laten vallen
                if schrijf_log:
                    schrijf_log(f"bewaker set: {fout}")
            time.sleep(interval)
    threading.Thread(target=lus, daemon=True, name="rig-bewaker").start()


# ---------------------------------------------------------------------------
# Zoek mijn set (CAT-deel; het herkennen van USB-apparaten staat in ax25chat_usb.py)
# ---------------------------------------------------------------------------

def kandidaten(poortnaam, soort=""):
    """Modellen om te proberen voor een USB-poort, op basis van de naam en (indien bekend) de soort aansluiting."""
    if systeem.ZOEK_NIEUW:
        import ax25chat_zoek
        return ax25chat_zoek.kandidaten(poortnaam, soort)
    n = poortnaam.lower()
    if soort in ("digirig", "aioc", "ptt", "overig"):  # AIOC: elke CAT-poging laat de portofoon kort zenden
        return []          # DigiRig: alleen PTT (RTS), geen CAT. SCU-17 poort B: PTT-poort. Overig: geen radio.
    if "cp2105" in n and "if01" in n:
        return []          # Yaesu SCU-17 / FT-991 poort B: dat is de PTT-poort (RTS = zenden). Nooit openen.
    for m, merk, naam, _ in MODELLEN:
        kern = naam.split()[0].lower()
        if kern in n or kern.replace("-", "") in n:
            return [m]
    if "cp2105" in n:            # FT-991A / FTDX3000 / FTX-1 (Enhanced COM) of Yaesu SCU-17 (FT-817/818/857/897)
        # Een FTDX3000 of FTX-1 antwoordt ook op het FT-991-model; aan zijn ID (0462, 0840) wordt hij dan herkend.
        # Zo kost hij geen extra proeven (elke mislukte kost tot 4 s, en het zoeken stopt na 90 s). Alleen de FTX-1
        # krijgt daarna nog één eigen proef op zijn standaardsnelheid (ZOEK_SNELHEDEN), voor als het FT-991-model niet
        # lukt; als de Hamlib hier hem niet kent, heeft dat geen zin.
        # FT-817, 818, 857 en 897 antwoorden gelijk: één ervan proberen (de FT-818) is genoeg.
        return [1035] + ([1051] if hamlib_kent(1051) else []) + [1041]
    if "silicon_labs" in n or "cp210" in n:               # Icom-sets met ingebouwde USB
        return [3081, 3073, 3085, 3070, 3068, 3044]
    return [m for m, *_ in MODELLEN]


_HAMLIB_MODELLEN = None


def hamlib_modellen():
    """De modelnummers die de geïnstalleerde Hamlib kent (rigctl -l), eenmaal opgevraagd. Lege set = onbekend."""
    global _HAMLIB_MODELLEN
    if _HAMLIB_MODELLEN is None:
        try:
            r = subprocess.run([RIGCTL, "-l"], capture_output=True, text=True, timeout=10,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            _HAMLIB_MODELLEN = {int(m) for m in re.findall(r"^\s*(\d{1,6})\s", r.stdout or "", re.M)}
        except (OSError, subprocess.TimeoutExpired):
            _HAMLIB_MODELLEN = set()
    return _HAMLIB_MODELLEN


_HAMLIB_VERSIE = None


def hamlib_versie():
    """'4.5.5' uit rigctl --version, eenmaal opgevraagd; '' als onbekend."""
    global _HAMLIB_VERSIE
    if _HAMLIB_VERSIE is None:
        try:
            r = subprocess.run([RIGCTL, "--version"], capture_output=True, text=True, timeout=10,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            m = re.search(r"Hamlib\s+(\d+(?:\.\d+){0,2})", r.stdout or "")
            _HAMLIB_VERSIE = m.group(1) if m else ""
        except (OSError, subprocess.TimeoutExpired):
            _HAMLIB_VERSIE = ""
    return _HAMLIB_VERSIE


def hamlib_kent(model):
    """Kent de geïnstalleerde Hamlib dit model? Bij twijfel (rigctl -l gaf niets): ja."""
    if systeem.ZOEK_NIEUW:
        import ax25chat_zoek
        return ax25chat_zoek.hamlib_kent(model)            # weet ook dat 1051 in Hamlib 4.6 nog een andere set is
    bekend = hamlib_modellen()
    return not bekend or int(model) in bekend


def hamlib_model(model):
    """Het model dat rigctl/rigctld echt krijgt: model zelf, of de VERVANGER als deze Hamlib het model niet kent."""
    model = int(model or 0)
    return VERVANGER[model] if model in VERVANGER and not hamlib_kent(model) else model


# Snelheden bij Zoek mijn set als die anders zijn dan in MODELLEN (daar staan ze voor Handmatig).
ZOEK_SNELHEDEN = {1051: [38400]}


def hamlib_poort(poort):
    """Windows: COM10 en hoger moeten voor Hamlib als \\\\.\\COM10."""
    return "\\\\.\\" + poort if re.fullmatch(r"COM\d{2,}", poort or "") else poort


def probeer(model, poort, baud, timeout=4):
    """rigctl -m model -r poort -s baud f -> frequentie in Hz of None."""
    return probeer_uitleg(model, poort, baud, timeout)[0]


def _rigctl_fout(tekst):
    """De laatste zinnige regel van wat rigctl meldt (bijv. 'rig_open: error = Communication timed out')."""
    regels = [r.strip() for r in (tekst or "").splitlines() if r.strip()]
    return regels[-1][:200] if regels else ""


def _conf(model, handshake=""):
    """De -C-instelling voor rigctl bij het zoeken. handshake 'geen': zonder RTS/CTS-handshake, RTS aan."""
    if handshake == "geen":
        return "timeout=500,retry=0," + CONF_GEEN_HANDSHAKE + ",dtr_state=OFF"
    return "timeout=500,retry=0,dtr_state=OFF" if model in HANDSHAKE_HW else \
        "timeout=500,retry=0,rts_state=OFF,dtr_state=OFF"


def probeer_uitleg(model, poort, baud, timeout=4, handshake=""):
    """Als probeer(), maar geeft (hz of None, uitleg) voor het zoeklog."""
    return probeer_model(model, poort, baud, timeout, handshake)[:2]


def probeer_model(model, poort, baud, timeout=4, handshake=""):
    """Als probeer_uitleg(), plus het model dat de set zelf opgeeft (Yaesu: antwoord op ID;), anders model zelf.
    Geeft (hz of None, uitleg, model)."""
    if hangt(poort):
        return None, "overgeslagen: rigctl hangt nog op deze poort", model
    cmd = [RIGCTL, "-m", str(hamlib_model(model)), "-r", hamlib_poort(poort), "-s", str(baud), "-C", _conf(model, handshake), "f"]
    if model in YAESU_NEWCAT:
        cmd.append("_")                                   # get_info: bij newcat het antwoord op ID; (bijv. ID0670)
    try:
        r = systeem.draai(cmd, timeout=timeout)
    except OSError as fout:
        return None, f"rigctl starten lukte niet ({RIGCTL}): {fout}", model
    except systeem.Hangt as fout:
        _HANGT[poort] = fout.proces
        return None, f"geen antwoord binnen {timeout} s, en rigctl is niet te stoppen", model
    except subprocess.TimeoutExpired:
        return None, f"geen antwoord binnen {timeout} s", model
    if r.returncode != 0:
        fout = _rigctl_fout(r.stderr) or _rigctl_fout(r.stdout) or "geen uitleg"
        return None, f"fout {r.returncode}: " + fout, model
    regels = r.stdout.strip().splitlines()
    try:
        hz = int(float(regels[0]))
    except (ValueError, IndexError):
        return None, "onverwacht antwoord: " + (_rigctl_fout(r.stdout) or "leeg"), model
    if not 1000000 <= hz <= 10000000000:
        return None, f"onwaarschijnlijke frequentie {hz} Hz", model
    uitleg = f"gevonden, set staat op {mhz(hz)}"
    m = re.search(r"ID(\d{4})", " ".join(regels[1:]))
    if m and model in YAESU_NEWCAT:
        echt = YAESU_ID.get(m.group(1))
        if echt and echt != model:
            uitleg += f"; de set noemt zich ID{m.group(1)}: dat is een {MODEL_NAAM[echt]}"
            if hamlib_model(echt) != echt:
                uitleg += (f" (de Hamlib op dit toestel kent die nog niet; rigctld gebruikt het "
                           f"{MODEL_NAAM[hamlib_model(echt)]}-model)")
            model = echt
        elif not echt:
            uitleg += f"; de set noemt zich ID{m.group(1)} (onbekend model; als {MODEL_NAAM[model]} gebruikt)"
    if handshake == "geen":
        uitleg += " (zonder handshake, RTS aan)"
    return hz, uitleg, model


_HANGT = {}                # poort -> de rigctl die erop blijft hangen


def hangt(pad):
    """Hangt er nog een rigctl van een eerdere poging op deze poort? Nog eens proberen maakt er alleen een bij."""
    if pad in _HANGT and _HANGT[pad].poll() is not None:
        del _HANGT[pad]
    return pad in _HANGT


def hangt_tekst(pad):
    return (T("{0} reageert niet en hield het zoeken op; die poort is overgeslagen. Hoort dit apparaat niet bij je set, "
            "trek dan de USB-kabel ervan los en zoek opnieuw. Is het je set wel, zet hem dan uit en weer aan.",
        pad))


def _bezet(pad):
    """poort_bezet() die nooit het zoeken laat mislukken."""
    try:
        return systeem.poort_bezet(pad)
    except Exception:
        return None


# Wat rigctld (of rigctl) meldt als een ander programma de poort al openheeft
BEZET_RE = re.compile(r"access is denied|toegang geweigerd|permission denied|device or resource busy|"
                      r"resource busy|in use", re.I)


def bezet_uitleg(r, logtekst=""):
    """Tekst als de CAT-poort bezet is door een ander programma (HRD, WSJT-X, een andere rigctld ...), anders ''.
    logtekst: de laatste regels van rigctld; staat daar 'toegang geweigerd', dan is de poort bezet, ook als onze
    eigen rigctld nog draait (Windows zegt niet wie de poort openheeft)."""
    pad = r.get("cat_poort") or ""
    if not cat_actief(r):
        return ""
    bezet = _bezet(pad)
    if bezet is None and BEZET_RE.search(logtekst or ""):
        try:
            bezet = systeem.cat_programmas() if usb.WINDOWS else []
        except Exception:
            bezet = []
    return systeem.bezet_tekst(pad, bezet) if bezet is not None else ""


ZOEKSTAND = {"tekst": "", "gevonden": []}      # wat Zoek mijn set nu doet; de pagina vraagt dit elke seconde op


FAMILIE_817 = M("Yaesu FT-817, 818, 857 of 897")             # die antwoorden gelijk; welke het is, vraagt het voorstel


def zoekstand(tekst, gevonden=()):
    if systeem.ZOEK_NIEUW:
        gevonden = [T(FAMILIE_817) if x == MODEL_NAAM[1041] else x for x in gevonden]
    ZOEKSTAND.update(tekst=tekst, gevonden=list(gevonden))


def zoekstand_poging(pad, naam_, baud, gevonden):
    waar = pad if usb.WINDOWS else os.path.basename(os.path.realpath(pad))      # COM5, ttyUSB1
    zoekstand(T("{0}: {1} op {2} baud proberen", waar, naam_, baud), gevonden)


def zoek(poorten, max_seconden=90, proeven=None, los=(), samen=()):
    """poorten: [(pad, soort)]. Geeft (gevonden [(pad, model, baud, freq)] of, als het alleen zonder handshake lukte,
    (pad, model, baud, freq, 'geen'), [meldingen]).
    proeven: lijst waar elke poging in komt (voor het zoeklog): {pad, model, baud, hz, uitleg, seconden};
    een poort zonder kandidaten krijgt één regel met model 0.
    los: poorten zonder geluidskaart erbij en zonder herkende set; die komen als laatste en worden overgeslagen als
    er al een set via CAT gevonden is.
    samen: [[pad, ...]] poorten aan één hubje, dus van één set of interface (alleen voor de zoekcode van RigReady)."""
    if systeem.ZOEK_NIEUW:
        import ax25chat_zoek
        return ax25chat_zoek.zoek(poorten, max_seconden, proeven, los, samen)
    gevonden, meld, begin = [], [], time.time()
    proeven = [] if proeven is None else proeven
    sp, data = _setprofielen()
    snelheden = {**{m: b for m, _, _, b in MODELLEN}, **ZOEK_SNELHEDEN}
    # Herkende sets (Icom, Yaesu) eerst; een losse USB-seriële poort zonder naam (bijv. een kabel of DigiRig zonder
    # geluidskaart erbij) daarna. Is er dan al een set via CAT gevonden, dan wordt die losse poort overgeslagen:
    # daar alle modellen en snelheden proberen kost elk 4 s (bij Gerts IC-9700 + losse CP2102 ruim een minuut).
    los = set(los or ())
    dicht = set()                                         # poorten waar we klaar mee zijn

    def niet_nodig(pad, soort):
        """Klaar met deze poort, of overbodig door wat er op een andere gevonden is?"""
        if pad in dicht or soort == "icom" and any(_zelfde_set(pad, g[0]) for g in gevonden):
            return True        # IC-705/IC-9700: CAT al gevonden op poort A, poort B hoeft niet (scheelt tot 12 s)
        if pad in los and gevonden:
            dicht.add(pad)
            proeven.append({"pad": pad, "model": 0, "baud": 0, "hz": None, "seconden": 0,
                            "uitleg": T("overgeslagen: losse seriële poort, er is al een set gevonden "
                                      "({0})", MODEL_NAAM.get(gevonden[0][1], gevonden[0][1]))})
            return True
        return False

    def te_proberen(pad, soort):
        """[(model, baud, handshake, uit setprofiel)] voor deze poort; [] als we eraf moeten blijven."""
        lijst = kandidaten(usb.naam(pad), soort)
        if not lijst:
            proeven.append({"pad": pad, "model": 0, "baud": 0, "hz": None, "seconden": 0,
                            "uitleg": "overgeslagen: geen radio ({0})".format(usb.geen_radio(pad)) if soort == "overig" else
                            "overgeslagen: {0} (geen CAT)".format(soort or 'PTT-poort')})
            return []
        if hangt(pad):
            proeven.append({"pad": pad, "model": 0, "baud": 0, "hz": None, "seconden": 0,
                            "uitleg": "overgeslagen: rigctl hangt nog op deze poort"})
            meld.append(hangt_tekst(pad))
            return []
        bezet = _bezet(pad)
        if bezet is not None:
            # Een ander programma (HRD, WSJT-X, een andere rigctld ...) heeft de poort open: proberen heeft geen zin.
            proeven.append({"pad": pad, "model": 0, "baud": 0, "hz": None, "seconden": 0,
                            "uitleg": "overgeslagen: poort bezet" + (f" ({', '.join(bezet)} draait)" if bezet else "")})
            meld.append(systeem.bezet_tekst(pad, bezet))
            return []
        # Eerst gewoon; sets met RTS/CTS-handshake daarna nog eens zonder handshake (RTS aan). Dat laatste alleen
        # op een poort die als Yaesu/Icom herkend is: op een onbekend serieel apparaat kost het alleen tijd.
        hw = soort in ("yaesu", "icom") or len(lijst) == 1
        rondes = [(m, b, h) for m in lijst for h in (("", "geen") if m in HANDSHAKE_HW and hw else ("",))
                  for b in snelheden.get(m, [19200, 9600])]
        # Setprofielen (werkende combinaties van andere gebruikers) eerst, als deze Hamlib het model kent.
        voorkeur = []
        if sp:
            try:
                voorkeur = [x for x in sp.rondes(usb.usb_kenmerk(pad), hamlib_versie(), data)
                            if hamlib_kent(x[0]) or x[0] in VERVANGER]
            except Exception:
                voorkeur = []
        return [(*x, True) for x in voorkeur] + [(*x, False) for x in rondes if x not in voorkeur]

    def om_de_beurt(groep):
        """(pad, model, baud, handshake, uit setprofiel): op elke poort van de groep om de beurt één proef. Een SCU-17
        zonder set heeft dezelfde USB-chip als een FT-991A en zwijgt alleen maar; met alle proeven achter elkaar kostte
        hij ruim een minuut, en kwam de poort van de set niet meer aan de beurt. De poorten van één set (IC-9700) gaan
        wel na elkaar: meestal antwoordt de eerste, en dan blijft de tweede dicht."""
        rijen = []
        for pad, soort in groep:
            zelfde = next((r for r in rijen if any(_zelfde_set(pad, x[0]) for x in r)), None)
            if zelfde:
                zelfde.append([pad, soort, None])
            else:
                rijen.append([[pad, soort, None]])
        while rijen:
            for rij in list(rijen):
                while rij:
                    pad, soort, todo = rij[0]
                    if not niet_nodig(pad, soort):
                        if todo is None:
                            todo = rij[0][2] = list(te_proberen(pad, soort))
                        if todo:
                            yield (pad, *todo.pop(0))
                            break
                    rij.pop(0)
                if not rij:
                    rijen.remove(rij)

    herkend = [x for x in poorten if x[0] not in los and x[1] in ("icom", "yaesu")]
    groepen = [herkend, [x for x in poorten if x[0] not in los and x not in herkend], [x for x in poorten if x[0] in los]]
    for pad, model, baud, handshake, uit_profiel in (x for groep in groepen for x in om_de_beurt(groep)):
        if time.time() - begin > max_seconden:
            meld.append(T("Zoeken gestopt na anderhalve minuut; kies de set eventueel zelf in de lijst."))
            proeven.append({"pad": pad, "model": model, "baud": baud, "hz": None, "seconden": 0,
                            "uitleg": T("niet meer geprobeerd: tijd op")})
            return gevonden, meld
        t, bezet = time.time(), None
        zoekstand_poging(pad, MODEL_NAAM.get(model, str(model)), baud, [MODEL_NAAM.get(x[1], str(x[1])) for x in gevonden])
        hz, uitleg, echt = probeer_model(model, pad, baud, handshake=handshake)
        if uit_profiel:
            uitleg += T(" (uit setprofiel)")
        if not hz and re.search(r"denied|toegang|permission|in use|busy", uitleg, re.I):
            bezet = _bezet(pad)                           # tijdens het zoeken geopend door een ander programma
            if bezet is not None:
                uitleg += T(" (poort bezet)")
        proeven.append({"pad": pad, "model": model, "baud": baud, "hz": hz, "uitleg": uitleg,
                        "seconden": round(time.time() - t, 1)})
        if hz:
            # Alleen zonder handshake gelukt met het FT-991-model, maar de set blijkt een FTX-1 (die Hamlib zonder
            # handshake opent): dan geen 'geen' bewaren, tenzij rigctld hem toch als FT-991 moet openen.
            if handshake and hamlib_model(echt) not in HANDSHAKE_HW:
                handshake = ""
            gevonden.append((pad, echt, baud, hz) + ((handshake,) if handshake else ()))
            dicht.add(pad)
        elif hangt(pad):
            meld.append(hangt_tekst(pad))
            dicht.add(pad)
        elif bezet is not None:
            meld.append(systeem.bezet_tekst(pad, bezet))
            dicht.add(pad)
    return gevonden, meld


def zoeknaam(model):
    """Naam van een model in het zoeklog. De zoekcode van RigReady zoekt elke Yaesu met ID; met één model (1040)."""
    if systeem.ZOEK_NIEUW:
        import ax25chat_zoek
        return ax25chat_zoek.zoeknaam(model)
    return MODEL_NAAM.get(model, "")


def _zelfde_set(pad1, pad2):
    """Twee poorten van dezelfde set (poort A en B van een IC-9700 of IC-705), aan hun naam te zien."""
    kern = lambda p: re.sub(r"(_[AB])?-if0\d.*$", "", usb.naam(p))
    return pad1 != pad2 and kern(pad1) == kern(pad2) and "-if0" in usb.naam(pad1)


def _setprofielen():
    """(module, lijst) van de setprofielen, met de sets die de code nog niet kent toegevoegd; (None, None) als het
    niet lukt of uit staat. Zoek mijn set mag hier nooit op vastlopen."""
    try:
        import ax25chat_setprofielen as sp
        data, bron = sp.lijst()
        if not bron:
            return None, None
        sp.vul_rig(sys.modules[__name__], data)
        return sp, data
    except Exception:
        return None, None


def wacht_en_zet(max_s=25):
    """Door ax25chat-direwolf.service bij het starten: bij CAT wachten tot rigctld antwoordt, dan de set instellen."""
    r = _lees(RADIO_FILE) or {}
    if not cat_actief(r):
        return "geen CAT"
    eind = time.time() + max_s
    while time.time() < eind:
        ok, _ = opdracht("f", timeout=2)
        if ok:
            meld = zet_set(r)
            doel = doelfrequentie()
            tekst = (T("Set ingesteld op {0}", mhz(doel)) if doel else T("Set in datamode gezet (frequentie stel je zelf in)")) + \
                (f" ({'; '.join(meld)})" if meld else "")
            log(tekst)
            return tekst
        time.sleep(1)
    bezet = bezet_uitleg(r, _rigctld_log())
    log(bezet or T("rigctld antwoordt niet: is de set aan en klopt de CAT-poort?"))
    return bezet or "rigctld antwoordt niet"


def _rigctld_log():
    try:
        return systeem.logboek("ax25chat-rigctld", regels=15) or ""
    except Exception:
        return ""



# Alles wat via Direwolf zendt (chat, CQ, ack, baken, BBS) vraagt eerst zend_verbod(): op CB wordt niet gezonden.
try:
    import ax25chat_agw as _agw
    import ax25chat_ax25 as _ax25
    _ax25.ZEND_VERBOD = _agw.ZEND_VERBOD = zend_verbod
except ImportError:
    pass

if __name__ == "__main__":
    import sys
    if "--status" in sys.argv:
        print(status())
    if "--wacht" in sys.argv:
        print(wacht_en_zet())
