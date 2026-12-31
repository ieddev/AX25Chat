"""
ax25chat_aprs.py - posities uit gehoorde APRS-frames halen, voor de kaart.

Drie vormen komen in de lucht voor, en alle drie worden gelezen:

    !5212.34N/00612.34E>088/036 commentaar      gewone positie (ook = / @, met of zonder tijd)
    =/5L!!<*e7>7P[ commentaar                   gecomprimeerd (o.a. trackers en sommige APRSdroid-instellingen)
    `c_Vm6hk/`"49}...  (bestemming T2SP0W)      Mic-E: Kenwood, Yaesu en veel trackers; de breedte staat in de bestemming

Objecten (;) en items ()) slaan we voorlopig over. Alleen standaard-Python.
"""

import re

from ax25chat_taal import T

KNOOP_KMH = 1.852
_ONGECOMP = re.compile(r"^(\d{2})([\d ]{2})\.([\d ]{2})([NS])(.)(\d{3})([\d ]{2})\.([\d ]{2})([EW])(.)")
_TABEL = re.compile(r"[/\\A-Za-j0-9]")
_KOERS = re.compile(r"^(\d{3})/(\d{3})")


def _b91(t):
    v = 0
    for c in t:
        n = ord(c) - 33
        if not 0 <= n <= 90:
            raise ValueError
        v = v * 91 + n
    return v


def _ongecomprimeerd(t):
    m = _ONGECOMP.match(t)
    if not m:
        return None
    lat = int(m.group(1)) + float(m.group(2).replace(" ", "0") + "." + m.group(3).replace(" ", "0")) / 60
    lon = int(m.group(6)) + float(m.group(7).replace(" ", "0") + "." + m.group(8).replace(" ", "0")) / 60
    if m.group(4) == "S":
        lat = -lat
    if m.group(9) == "W":
        lon = -lon
    rest = t[m.end():]
    p = {"lat": lat, "lon": lon, "symbool": m.group(5) + m.group(10), "koers": None, "kmh": None}
    k = _KOERS.match(rest)
    if k and p["symbool"][1] != "_":                    # bij weerstations is dit wind, geen koers
        p["koers"], p["kmh"] = int(k.group(1)) % 360, round(int(k.group(2)) * KNOOP_KMH)
        rest = rest[7:]
    p["commentaar"] = rest
    return p


def _gecomprimeerd(t):
    if len(t) < 13 or not _TABEL.match(t[0]):
        return None
    try:
        lat = 90 - _b91(t[1:5]) / 380926
        lon = -180 + _b91(t[5:9]) / 190463
    except ValueError:
        return None
    p = {"lat": lat, "lon": lon, "symbool": t[0] + t[9], "koers": None, "kmh": None, "commentaar": t[13:]}
    c, s = ord(t[10]) - 33, ord(t[11]) - 33
    if t[10] != " " and 0 <= c <= 89 and 0 <= s <= 90 and not (ord(t[12]) - 33) & 0x18 == 0x10:
        p["koers"], p["kmh"] = (c * 4) % 360, round((1.08 ** s - 1) * KNOOP_KMH)
    return p


def _mic_e(info, bestemming):
    d = bestemming.split("-")[0].upper()
    if len(d) != 6 or len(info) < 9:
        return None
    cijfers = []
    for c in d:
        if c.isdigit():
            cijfers.append(int(c))
        elif "A" <= c <= "J":
            cijfers.append(ord(c) - ord("A"))
        elif "P" <= c <= "Y":
            cijfers.append(ord(c) - ord("P"))
        elif c in "KLZ":
            cijfers.append(0)                            # positie-ambiguïteit: tellen als 0
        else:
            return None
    lat = cijfers[0] * 10 + cijfers[1] + (cijfers[2] * 10 + cijfers[3] + (cijfers[4] * 10 + cijfers[5]) / 100) / 60
    noord = "P" <= d[3] <= "Z"
    plus100 = "P" <= d[4] <= "Z"
    west = "P" <= d[5] <= "Z"
    b = [ord(c) - 28 for c in info[1:7]]
    graden = b[0] + (100 if plus100 else 0)
    if 180 <= graden <= 189:
        graden -= 80
    elif 190 <= graden <= 199:
        graden -= 190
    minuten = b[1] - 60 if b[1] >= 60 else b[1]
    lon = graden + (minuten + b[2] / 100) / 60
    if not (0 <= lat <= 90 and 0 <= lon <= 180 and 0 <= minuten < 60):
        return None
    knopen = b[3] * 10 + b[4] // 10
    if knopen >= 800:
        knopen -= 800
    koers = (b[4] % 10) * 100 + b[5]
    if koers >= 400:
        koers -= 400
    commentaar = info[9:]
    if commentaar[:1] in (">", "]", "`", "'"):          # soort set (Kenwood/Yaesu), niet interessant
        commentaar = commentaar[1:]
    return {"lat": lat if noord else -lat, "lon": -lon if west else lon, "symbool": info[8] + info[7],
            "koers": koers % 360 if knopen else None, "kmh": round(knopen * KNOOP_KMH) if knopen else None,
            "commentaar": commentaar}


def lees_positie(info, bestemming=""):
    """Positie uit het info-veld van een APRS-frame: {'lat', 'lon', 'symbool', 'koers', 'kmh', 'commentaar'} of None.
    symbool is twee tekens: tabel ('/' of '\\') en code (bijv. '>' auto, '-' huis)."""
    if isinstance(info, (bytes, bytearray)):
        info = info.decode("latin-1")
    if not info:
        return None
    try:
        soort = info[0]
        if soort in "`'\x1c\x1d":
            p = _mic_e(info, bestemming)
        elif soort in "!=/@":
            t = info[8:] if soort in "/@" else info[1:]       # / en @: eerst een tijd van 7 tekens
            p = _ongecomprimeerd(t) if t[:1].isdigit() else _gecomprimeerd(t)
        else:
            return None
    except (IndexError, ValueError):
        return None
    if not p or not (-90 <= p["lat"] <= 90 and -180 <= p["lon"] <= 180) or (p["lat"] == 0 and p["lon"] == 0):
        return None
    p["lat"], p["lon"] = round(p["lat"], 5), round(p["lon"], 5)
    p["commentaar"] = "".join(c for c in p["commentaar"] if c.isprintable()).strip()[:80]
    return p


_DERDE = re.compile(r"^([A-Z0-9]{1,6}(?:-[0-9]{1,2})?)>([A-Z0-9]{1,6}(?:-[0-9]{1,2})?)((?:,[A-Za-z0-9-]{1,9}\*?)*)$")


APRS_FREQ = 144800000               # Hz: de APRS-frequentie op 2 m (standaard; zie rig.aprs_freq)
CHAT_BESTEMMING = "APZAXC"          # AX.25-bestemming van AX25Chat (ax25chat_ax25.TOCALL): chat, geen APRS-net
# Eerste teken van het info-veld bij APRS (APRS 1.0.1, hoofdstuk 5): positie, Mic-E, object, item, status,
# weer, telemetrie, doorgegeven frame (}) enz. Een bericht (:) telt alleen als het niet van AX25Chat komt.
_APRS_SOORT = set("!=/@;)`'>_<#$*{}[\x1c\x1d")


def is_aprs(bestemming, info):
    """Komt dit frame uit het APRS-net (posities, Mic-E, objecten, APRS-berichten van APRSdroid of een set)?
    De chat van AX25Chat gebruikt ook het APRS-berichtformaat, maar met bestemming APZAXC: dat is chat, geen APRS.
    Gewone tekst, zoals het baken van een node, is ook geen APRS."""
    if isinstance(info, (bytes, bytearray)):
        info = info.decode("utf-8", "replace")
    if not info:
        return False
    if info[0] == ":":
        return str(bestemming or "").upper().split("-")[0] != CHAT_BESTEMMING
    if info.startswith("T#"):                                     # telemetrie
        return True
    if info[0] == "?":                                            # vraag, bijv. ?APRS? of ?IGATE?
        return bool(re.match(r"^\?[A-Z]+\?", info))
    return info[0] in _APRS_SOORT


def derde_partij(info):
    """Een frame dat een ander doorgeeft (APRS 'third party', begint met '}'), meestal van een iGate die een
    bericht van internet op de lucht zet: '}PA1ABC-9>APDR16,TCPIP,PD0XYZ*::PD3PAM-9 :Hoi{12'.
    Geeft (van, aan, [pad], info) van het ingepakte frame, of None."""
    if isinstance(info, (bytes, bytearray)):
        info = info.decode("utf-8", "replace")
    if not info.startswith("}"):
        return None
    kop, sep, rest = info[1:].partition(":")
    m = _DERDE.match(kop.strip().upper()) if sep else None
    if not m:
        return None
    return m.group(1), m.group(2), [p for p in m.group(3).split(",") if p], rest


def digipeater(pad):
    """Wie een frame herhaald heeft, uit het pad (bijv. ['PI1APA*', 'WIDE1*', 'WIDE2-1'] -> 'PI1APA').
    '' als er niets herhaald is; 'een digipeater' als die zijn roepnaam niet in het pad zette."""
    gedaan = [p.rstrip("*") for p in pad if p.endswith("*")]
    if not gedaan:
        return ""
    namen = [p for p in gedaan if not re.match(r"^(WIDE|TRACE|RELAY|TEMP)\d*(-\d+)?$", p)]
    return namen[-1] if namen else T("een digipeater")


def route(pad, igate=""):
    """Hoe een frame binnenkwam, voor bij een bericht: '' (rechtstreeks), 'via PI1APA', of
    'via internet (iGate PD0XYZ)'."""
    if igate:
        return T("via internet (iGate {0})", igate) if any(p.rstrip("*").upper() == "TCPIP" for p in pad) \
            else f"via {igate}"
    wie = digipeater(pad)
    return f"via {wie}" if wie else ""
