"""
AX25Chat - setprofielen: gedeelde, werkende instellingen per transceiver (https://github.com/ieddev/setprofielen).

De lijst staat op ied.nl (WordPress-plugin Setprofielen). AX25Chat:
- heeft een momentopname bij zich (setprofielen-meegeleverd.json naast dit bestand), zodat het zonder internet ook werkt;
- haalt bij Zoek mijn set (en met de knop Nu bijwerken) de nieuwste lijst op, met een korte wachttijd, en bewaart
  die in de gegevensmap (setprofielen.json). Geen internet: dan de bewaarde lijst of de momentopname;
- laat Zoek mijn set de profielen voor de gevonden USB-apparaten als eerste proberen, en vult het voorstel aan met
  mode, modem en de tips (menu-instellingen op de set).

Uit te zetten op Set → Zoek mijn set → Setprofielen (station.json: "setprofielen": false).
Bij het ophalen gaat alleen mee: programma en versie, platform (pi/linux/windows) en een willekeurig installatienummer
(setprofielen-id.txt in de gegevensmap), zodat de beheerder anoniem kan tellen hoeveel stations de lijst gebruiken.
Geen roepnaam, geen IP-adres in de telling, geen gegevens over de set.

Delen (stap 3): de vraag staat standaard AAN (station.json "setprofielen_delen"; vanaf win-v0.40, daarvoor uit). Dan
vraagt AX25Chat op Set (blok "Werkt je set?", en na een testuitzending "Werkte het?") en met een strook op Chat of de
gebruiker wil delen, en laat precies zien wat er naar ied.nl gaat (melding()). Er gaat NIETS vanzelf: pas na een klik op
Ja of Nee gaat het weg (stuur()), of zodra er internet is (verstuur_wachtend()): het Hamlib-model, de CAT-snelheid, PTT, mode, modem, TXDELAY, de naam van de geluidskaart, de USB-chip
van de CAT-poort (zonder serienummer), programma/versie/platform/Hamlib-versie en het installatienummer.
Nooit de computernaam of een serienummer. De roepnaam alleen als de gebruiker die zelf invult bij het delen, om op de
openbare deelnemerslijst op ied.nl te komen (roepnaam()); AX25Chat vult daar nooit zelf iets in.
"""
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request

import ax25chat_systeem as systeem
from ax25chat_taal import M, T

URL = os.environ.get("AX25CHAT_SETPROFIELEN_URL") or "https://ied.nl/wp-json/setprofielen/v1/alle"
AGENT = "AX25Chat-setprofielen (+https://github.com/ieddev/AX25Chat)"
CACHE = os.path.join(systeem.MAP, "setprofielen.json")
ID_FILE = os.path.join(systeem.MAP, "setprofielen-id.txt")
MOMENTOPNAME = os.path.join(systeem.CODE, "setprofielen-meegeleverd.json")
STATION_FILE = os.path.join(systeem.MAP, "station.json")
GEDEELD_FILE = os.path.join(systeem.MAP, "setprofielen-gedeeld.json")
WACHT_FILE = os.path.join(systeem.MAP, "setprofielen-wacht.json")      # gedeeld zonder internet: {sleutel: melding}
VERSTUURD_FILE = os.path.join(systeem.MAP, "setprofielen-verstuurd.json")      # uitkomst van later versturen, tot de gebruiker hem zag
MELDING_URL = os.environ.get("AX25CHAT_SETPROFIELEN_MELDING_URL") or re.sub(r"/alle/?$", "/melding", URL)
BAUD = (1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200)
ZICHTBAAR = ("bevestigd", "goedgekeurd")

LAATSTE = {"tekst": "", "gelukt": None, "tijd": 0.0}      # uitkomst van het laatste ophalen (voor zoeklog en pagina)


def _lees_json(pad):
    try:
        with open(pad, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and d.get("formaat") == 1 and isinstance(d.get("sets"), list) else None
    except (OSError, ValueError):
        return None


def aan():
    """Gebruikt AX25Chat de setprofielen? Standaard ja."""
    d = _lees_json_los(STATION_FILE)
    return d.get("setprofielen", True) is not False


def _lees_json_los(pad):
    try:
        with open(pad, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def delen():
    """Mag AX25Chat vragen om de instellingen te delen? Standaard ja (vanaf win-v0.40); versturen gebeurt
    toch pas na een klik van de gebruiker. Uitgezet (False in station.json) blijft uit."""
    return _lees_json_los(STATION_FILE).get("setprofielen_delen") is not False


def zet_aan(waarde, delen_=None):
    d = _lees_json_los(STATION_FILE)
    d["setprofielen"] = bool(waarde)
    if delen_ is not None:
        d["setprofielen_delen"] = bool(delen_)
    os.makedirs(os.path.dirname(STATION_FILE), exist_ok=True)
    tmp = STATION_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATION_FILE)


def lijst():
    """De lijst die AX25Chat gebruikt: de opgehaalde, of de momentopname als die nieuwer is. Dat gaat op de datum die de
    server in de lijst zet, niet op die van het bestand: elke installatie op de Pi zet de momentopname opnieuw neer.
    Uit: een lege lijst. Geeft (data, bron) met bron 'opgehaald', 'meegeleverd' of ''."""
    if not aan():
        return {"formaat": 1, "versie": 0, "sets": []}, ""
    cache, mee = _lees_json(CACHE), _lees_json(MOMENTOPNAME)
    if cache and (not mee or (cache.get("bijgewerkt") or "") >= (mee.get("bijgewerkt") or "")):
        return cache, "opgehaald"
    if mee:
        return mee, "meegeleverd"
    return {"formaat": 1, "versie": 0, "sets": []}, ""


def installatie():
    """Het willekeurige installatienummer (één keer gemaakt). Zegt niets over wie je bent."""
    try:
        with open(ID_FILE, encoding="utf-8") as f:
            nr = f.read().strip()
        if re.fullmatch(r"[0-9a-f]{32}", nr):
            return nr
    except OSError:
        pass
    import uuid
    nr = uuid.uuid4().hex
    try:
        os.makedirs(os.path.dirname(ID_FILE), exist_ok=True)
        with open(ID_FILE, "w", encoding="utf-8") as f:
            f.write(nr + "\n")
    except OSError:
        pass
    return nr


def versie():
    """'win-v0.33' op Windows, anders het begin van versie.txt (bijv. de git-commit), of ''."""
    for map_ in (systeem.MAP, systeem.CODE):
        try:
            with open(os.path.join(map_, "versie.txt"), encoding="utf-8") as f:
                eerste = (f.read().split() or [""])[0]
            eerste = re.sub(r"[^\w.\-]", "", eerste)[:24]
            return ("win-v" + eerste) if platform() == "windows" and re.match(r"\d", eerste) else eerste
        except OSError:
            pass
    return ""


def koppen():
    """De koppen voor de anonieme telling op de server."""
    v = versie()
    return {"X-Setprofielen-Programma": "AX25Chat" + ("/" + v if v else ""),
            "X-Setprofielen-Platform": platform(), "X-Setprofielen-Installatie": installatie()}


def bijwerken(timeout=4):
    """De lijst ophalen van ied.nl (met If-None-Match: niets veranderd = niets downloaden). Geeft (gelukt, tekst)."""
    if not aan():
        return False, T("Setprofielen staan uit.")
    cache = _lees_json(CACHE)
    kop = {"User-Agent": AGENT, "Accept": "application/json", **koppen()}
    if cache and cache.get("_etag"):
        kop["If-None-Match"] = cache["_etag"]
    try:
        req = urllib.request.Request(URL, headers=kop)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
            etag = r.headers.get("ETag", "")
        if not (isinstance(data, dict) and data.get("formaat") == 1 and isinstance(data.get("sets"), list)):
            raise ValueError(T("onverwacht antwoord"))
        data["_etag"], data["_opgehaald"] = etag, time.time()
        tmp = CACHE + ".tmp"
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, CACHE)
        tekst = T("Setprofielen opgehaald: versie {0}, {1} sets.", data.get('versie'), len(data['sets']))
        gelukt = True
    except urllib.error.HTTPError as fout:
        if fout.code == 304 and cache:
            cache["_opgehaald"] = time.time()
            with open(CACHE, "w", encoding="utf-8") as f:
                json.dump(cache, f, ensure_ascii=False)
            tekst, gelukt = T("Setprofielen zijn bij (versie {0}).", cache.get('versie')), True
        else:
            tekst, gelukt = T("Setprofielen ophalen lukte niet (HTTP {0}); de bewaarde lijst wordt gebruikt.", fout.code), False
    except (OSError, ValueError) as fout:
        reden = getattr(fout, "reason", fout)
        tekst, gelukt = T("Setprofielen ophalen lukte niet (geen internet? {0}); de bewaarde lijst wordt gebruikt.", reden), False
    LAATSTE.update(tekst=tekst, gelukt=gelukt, tijd=time.time())
    return gelukt, tekst


# ---------------------------------------------------------------------------
# Zoeken in de lijst (dezelfde regels als de server, zie docs/API.md in ieddev/setprofielen)
# ---------------------------------------------------------------------------

def platform():
    if sys.platform == "win32" or os.environ.get("AX25CHAT_WIN_USB_JSON"):
        return "windows"
    return "pi" if systeem.IS_PI else "linux"


def _platforms(p):
    return {"pi": ("alle", "linux", "pi"), "linux": ("alle", "linux"), "windows": ("alle", "windows")}.get(p, ("alle",))


def _versie_ok(minimaal, heeft):
    if not minimaal or not heeft:
        return True
    getal = lambda v: [int(x) for x in re.findall(r"\d+", v)[:3]]
    return getal(heeft) >= getal(minimaal)


def _usb_past(kenmerk, u):
    """Past het USB-kenmerk van een set ({vid_pid, naam}) bij dit apparaat ('10c4:ea60 ... IC-9700 ...')?"""
    tekst = (kenmerk or "").lower()
    if not tekst.startswith(u.get("vid_pid", "").lower() + " ") and tekst != u.get("vid_pid", "").lower():
        return False
    naam = (u.get("naam") or "").lower()
    if not naam:
        return True
    plat = lambda x: re.sub(r"[\s\-_]", "", x)
    return naam in tekst or plat(naam) in plat(tekst)


def sets_voor(kenmerk, data=None):
    """De sets uit de lijst die bij dit USB-apparaat passen."""
    data = data or lijst()[0]
    return [s for s in data.get("sets", []) if any(_usb_past(kenmerk, u) for u in s.get("usb", []))]


def _score(p, eigen):
    status = {"goedgekeurd": 3000, "bevestigd": 2000}.get(p.get("status"), 1000)
    precies = 500 if p.get("platform") == eigen else (250 if eigen == "pi" and p.get("platform") == "linux" else 0)
    return status + precies + min(400, 10 * int(p.get("werkt", 0))) - min(900, 20 * int(p.get("mislukt", 0)))


def profielen_voor(kenmerk, hamlib="", data=None, eigen=None):
    """[(profiel, set)] voor dit USB-apparaat, beste eerst (alleen bevestigd/goedgekeurd, eigen platform, Hamlib)."""
    eigen = eigen or platform()
    uit = []
    for s in sets_voor(kenmerk, data):
        for p in s.get("profielen", []):
            if p.get("status") in ZICHTBAAR and p.get("platform") in _platforms(eigen) \
                    and _versie_ok(p.get("hamlib_min", ""), hamlib) and int(p.get("cat_model") or 0) > 0:
                uit.append((p, s))
    uit.sort(key=lambda x: (-_score(x[0], eigen), x[0].get("id", 0)))
    return uit


def rondes(kenmerk, hamlib="", data=None):
    """Wat Zoek mijn set eerst probeert: [(hamlib-model, baud, handshake)] uit de profielen, zonder dubbele."""
    uit = []
    for p, _ in profielen_voor(kenmerk, hamlib, data):
        r = (int(p["cat_model"]), int(p["cat_baud"]), "geen" if p.get("cat_handshake") == "geen" else "")
        if r not in uit:
            uit.append(r)
    return uit


def beste(kenmerk, model, baud, handshake="", hamlib="", data=None):
    """Het profiel (met zijn set) dat past bij wat Zoek mijn set vond. Bij meer profielen voor dezelfde combinatie
    gaat PTT via CAT voor (de IC-9700 kan op Windows ook via RTS op poort B, maar CAT is eenvoudiger).
    Zonder passend profiel: (None, set) als precies één set met dit model bij het apparaat past, anders (None, None)."""
    lijst_ = profielen_voor(kenmerk, hamlib, data)
    passend = [(p, s) for p, s in lijst_ if int(p["cat_model"]) == int(model) and int(p["cat_baud"]) == int(baud)
               and (p.get("cat_handshake") or "") == (handshake or "")]
    if not passend:
        passend = [(p, s) for p, s in lijst_ if int(p["cat_model"]) == int(model)]
    passend.sort(key=lambda x: 0 if x[0].get("ptt_methode") == "CAT" else 1)        # stabiel: volgorde blijft verder
    if passend:
        return passend[0]
    sets = [s for s in sets_voor(kenmerk, data) if int(s.get("hamlib_model") or 0) == int(model)]
    return (None, sets[0]) if len(sets) == 1 else (None, None)


def tips_voor(kenmerk, data=None):
    """De tips als er precies één set bij het apparaat past (bijv. een Icom aan zijn naam), anders ''."""
    sets = sets_voor(kenmerk, data)
    return (sets[0].get("tips") or "") if len(sets) == 1 else ""


def vul_rig(rig, data=None):
    """Sets die AX25Chat zelf nog niet kent (nieuw in de lijst) toevoegen aan de tabellen in ax25chat_rig: naam,
    Yaesu-ID en banden. Wat in de code staat, gaat voor."""
    data = data or lijst()[0]
    for s in data.get("sets", []):
        model = int(s.get("hamlib_model") or 0)
        if not model or model in rig.MODEL_NAAM:
            continue
        rig.MODEL_NAAM[model] = f"{s.get('merk', '')} {s.get('model', '')}".strip()
        for yid in s.get("yaesu_id", []):
            rig.YAESU_ID.setdefault(str(yid), model)
        if s.get("alleen_hf"):
            rig.ALLEEN_HF.add(model)
        if s.get("geen_hf"):
            rig.GEEN_HF.add(model)


# ---------------------------------------------------------------------------
# Sets zonder CAT (DigiRig, losse geluidskaart): AX25Chat weet niet welke set eraan hangt, de gebruiker zegt het
# ---------------------------------------------------------------------------

AANSLUITINGEN = {"digirig": M("DigiRig"), "geluidskaart": M("USB-geluidskaart (VOX)"), "anders": M("PTT-kabel (RTS/DTR)")}


def setnaam(s):
    return f"{s.get('merk', '')} {s.get('model', '')}".strip()


# Portofoons zonder CAT die nog niet op ied.nl staan, maar wel in de keuzelijst horen (bijv. aan een AIOC)
SETS_ERBIJ = ("Quansheng UV-K1", "Quansheng UV-K5")


def sets_keuze(data=None):
    """['Merk Model'] voor de keuzelijst 'Welke set hangt eraan?': alle sets met een merk (zoals /sets).
    Op naam, niet op nummer: de meegeleverde lijst kan andere nummers hebben dan ied.nl."""
    data = data or lijst()[0]
    return sorted({setnaam(s) for s in data.get("sets", []) if s.get("merk")} | set(SETS_ERBIJ), key=str.lower)


def _zelfde_set(naam, s):
    n = re.sub(r"\s+", " ", (naam or "")).strip().lower()
    return bool(n) and n in (setnaam(s).lower(), str(s.get("model") or "").lower())


def zonder_cat(aansluiting, data=None, eigen=None):
    """[(profiel, set)] van sets zonder CAT voor deze aansluiting (bevestigd/goedgekeurd, eigen platform), beste eerst."""
    data = data or lijst()[0]
    eigen = eigen or platform()
    uit = []
    for s in data.get("sets", []):
        for p in s.get("profielen", []):
            if int(p.get("cat_model") or 0) == 0 and p.get("aansluiting") == aansluiting \
                    and p.get("status") in ZICHTBAAR and p.get("platform") in _platforms(eigen):
                uit.append((p, s))
    uit.sort(key=lambda x: (-_score(x[0], eigen), setnaam(x[1]).lower()))
    return uit


def profiel_zonder_cat(naam, aansluiting, data=None):
    """Het beste profiel voor de set met deze naam ('Baofeng UV-5R' of 'UV-5R') en deze aansluiting, of None."""
    return next((p for p, s in zonder_cat(aansluiting, data) if _zelfde_set(naam, s)), None)


def omschrijving():
    """Eén regel voor de pagina en het zoeklog: welke lijst, hoe oud."""
    data, bron = lijst()
    if not aan():
        return "uit"
    if not bron:
        return T("geen lijst")
    aantal = sum(len(s.get("profielen", [])) for s in data.get("sets", []))
    datum = (data.get("bijgewerkt") or "")[:10]
    return (f"{T('opgehaald van ied.nl') if bron == 'opgehaald' else T('meegeleverd met deze versie')}"
            f"{T(', bijgewerkt ') + datum if datum else ''}: {len(data.get('sets', []))} sets, {aantal} profielen")


# ---------------------------------------------------------------------------
# Delen: na een geslaagde (of mislukte) test, alleen met toestemming
# ---------------------------------------------------------------------------

def schoon_usb(kenmerk):
    """Het USB-kenmerk zonder serienummer (dat zou een apparaat herkenbaar maken)."""
    # ..._00A1B2C3-if00 / IC-9700_12001234_A-if00: een stuk van 8+ letters/cijfers met minstens één cijfer
    k = re.sub(r"_(?=[A-Za-z]*\d)[0-9A-Za-z]{8,}(?=[_-]|$)", "", kenmerk or "")
    k = re.sub(r"\b[0-9A-Fa-f]{12,}\b", "", k)                       # losse lange serienummers
    return re.sub(r"\s+", " ", k).strip()[:200]


def melding(r, usb_kenmerk="", ptt_letter="", hamlib="", aansluiting=""):
    """Wat er naar ied.nl zou gaan voor de instellingen r (radio.json). Geeft (melding of None, reden).
    De uitkomst ('werkt'/'mislukt') vult stuur() in. Een set zonder CAT (aansluiting digirig/geluidskaart/anders)
    gaat mee met de naam van de set die de gebruiker koos of intypte (r['set_type'])."""
    if aansluiting in AANSLUITINGEN and r.get("ptt_methode") in ("RTS", "DTR", "AIOC", "VOX"):
        return _melding_zonder_cat(r, usb_kenmerk, hamlib, aansluiting)
    if not (r.get("ptt_methode") == "CAT" and r.get("cat_model") and r.get("cat_poort")):
        return None, T("Delen kan alleen bij een set met CAT (Hamlib-model en CAT-poort), of met een DigiRig of geluidskaart.")
    try:
        model, baud = int(r.get("cat_model") or 0), int(r.get("cat_baud") or 0)
        tx = max(0, min(2000, int(r.get("txdelay_ms") or 300)))
    except (TypeError, ValueError):
        return None, T("De CAT-instellingen zijn onvolledig.")
    if baud not in BAUD:
        return None, T("CAT-snelheid {0} kan niet gedeeld worden.", baud)
    ptt = "RTS" if ptt_letter else "CAT"
    mode = (r.get("cat_mode") or "").upper()
    modem = r.get("modem") or ""
    v = versie()
    return {
        "installatie": installatie(),
        "programma": "AX25Chat", "versie": v, "platform": platform(), "hamlib": hamlib or "",
        "usb": schoon_usb(usb_kenmerk), "yaesu_id": "",
        "profiel": {"cat_model": model, "cat_baud": baud, "cat_handshake": "geen" if r.get("cat_handshake") == "geen" else "",
                    "ptt_methode": ptt, "ptt_letter": ptt_letter or "",
                    "cat_mode": mode if mode in ("PKTFM", "PKTUSB", "PKTLSB", "FM") else "",
                    "modem": modem if modem in ("auto", "300", "1200", "9600") else "",
                    "txdelay_ms": tx, "geluid": re.sub(r"\s+", " ", str(r.get("geluidskaart") or ""))[:60]},
    }, ""


def _melding_zonder_cat(r, usb_kenmerk, hamlib, aansluiting):
    try:
        tx = max(0, min(2000, int(r.get("txdelay_ms") or 300)))
    except (TypeError, ValueError):
        tx = 300
    set_type = re.sub(r"\s+", " ", str(r.get("set_type") or "")).strip()[:60]
    modem = r.get("modem") or ""
    m = {
        "installatie": installatie(),
        "programma": "AX25Chat", "versie": versie(), "platform": platform(), "hamlib": hamlib or "",
        "usb": schoon_usb(usb_kenmerk) if aansluiting == "digirig" else "", "yaesu_id": "",
        "profiel": {"cat_model": 0, "cat_baud": 0, "cat_handshake": "", "aansluiting": aansluiting,
                    "ptt_methode": "DTR" if r["ptt_methode"] == "AIOC" else r["ptt_methode"],      # de server kent AIOC niet
                    "ptt_letter": "", "cat_mode": "",
                    "modem": modem if modem in ("auto", "300", "1200", "9600") else "",
                    "txdelay_ms": tx, "geluid": re.sub(r"\s+", " ", str(r.get("geluidskaart") or ""))[:60]},
    }
    if set_type:
        m["set_naam"] = set_type          # de server zoekt de set op merk + model of alleen model
    return m, ""


VAST = ("cat_model", "cat_baud", "cat_handshake", "aansluiting", "ptt_methode", "ptt_letter", "cat_mode", "modem")


def _sleutel(m):
    """Waaraan AX25Chat herkent dat deze instellingen al gedeeld zijn. Alleen wat vast ligt: niet het USB-kenmerk (op
    Windows is dat vlak na het starten nog leeg), niet de geluidskaart of TXDELAY. Anders vroeg hij na elke herstart
    opnieuw om te delen."""
    p = m.get("profiel", {}) if isinstance(m, dict) else {}
    vast = {k: p.get(k) or "" for k in VAST}
    return "v2|" + json.dumps(vast, sort_keys=True) + (f"|{m['set_naam'].lower()}" if m.get("set_naam") else "")


def _oude_sleutel(k):
    """Sleutel van vóór win-v0.41 ('{profiel-json}|usb[|set_naam]') omzetten naar de nieuwe."""
    try:
        prof, _ = json.JSONDecoder().raw_decode(k)
    except ValueError:
        return ""
    rest = k[len(json.dumps(prof, sort_keys=True)):].split("|")
    return _sleutel({"profiel": prof, "set_naam": rest[2] if len(rest) > 2 else ""})


def gedeeld(m):
    """Eerder gedeeld voor precies deze instellingen? Geeft {'uitkomst', 'tijd', 'status'} of None."""
    if not m:
        return None
    d = _lees_json_los(GEDEELD_FILE)
    sleutel = _sleutel(m)
    x = d.get(sleutel)
    if not isinstance(x, dict):              # gedeeld met een oudere versie: andere sleutel
        x = next((v for k, v in d.items() if not k.startswith("v2|") and isinstance(v, dict)
                  and _oude_sleutel(k) == sleutel), None)
    return x


def roepnaam(tekst):
    """'pd3pam-7' of 'pd3pam/p' -> 'PD3PAM'; geen roepnaam -> ''. Zelfde regel als op de server (deelnemers.php van
    setprofielen) en in RigReady; hier mag er ook een SSID achter staan, die valt weg."""
    x = re.sub(r"\s+", "", str(tekst or "")).upper()
    x = re.sub(r"(-\d{1,2}|/(P|M|MM|AM|A|QRP))$", "", x)
    return x if re.fullmatch(r"(?=.*[A-Z])(?=.*[0-9])[A-Z0-9]{3,10}", x) else ""


def stuur(m, uitkomst, timeout=8, call=""):
    """De melding versturen (alleen na de klik van de gebruiker). Geeft (gelukt, tekst). call: de roepnaam voor de
    deelnemerslijst, als de gebruiker die invulde; alleen bij 'werkt'."""
    if not delen():
        return False, T("Delen staat uit (Set → Zoek mijn set → Setprofielen).")
    if uitkomst not in ("werkt", "mislukt"):
        return False, T("Ongeldige keuze.")
    if m.get("profiel", {}).get("cat_model") == 0 and not m.get("set_naam"):
        return False, T("Zeg eerst welke set er aan de DigiRig of geluidskaart hangt.")
    body = dict(m, uitkomst=uitkomst)
    if call and uitkomst == "werkt":
        body["roepnaam"] = call
    with _WACHT_SLOT:
        soort, tekst = _verstuur(body, timeout)
        if soort == "later":
            if not _schrijf_json(WACHT_FILE, dict(_lees_json_los(WACHT_FILE), **{_sleutel(m): body})):
                return False, T("Delen lukte niet ({0}). Probeer het later nog eens.", tekst)
            return True, (T("Er is nu geen internet. Je antwoord '{0}' is bewaard", T(uitkomst))
                          + (T(", met je roepnaam {0},", body['roepnaam']) if "roepnaam" in body else "")
                          + T(" en AX25Chat verstuurt het vanzelf zodra er internet is."))
        _haal_weg(WACHT_FILE, _sleutel(m))       # dit antwoord vervangt een bewaard antwoord
        _haal_weg(VERSTUURD_FILE, _sleutel(m))
    return soort == "ok", tekst


_WACHT_SLOT = threading.Lock()
WACHT_ELKE = 5 * 60          # zo vaak (seconden) kijken of een bewaard antwoord weg kan


def _schrijf_json(pad, d):
    try:
        os.makedirs(os.path.dirname(pad), exist_ok=True)
        with open(pad + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(pad + ".tmp", pad)
        return True
    except OSError:
        return False


# Wat de server (ieddev/setprofielen: api.php en probleem.php) antwoordt. Hij kent alleen Nederlands; de vertaling staat
# hier. Een zin die hier niet bij staat, blijft zoals de server hem gaf.
UITKOMSTEN = (M("werkt"), M("mislukt"))
SERVERTEKSTEN = (
    M("Dank je. Je melding telt mee."),
    M("Dank je. Het profiel wordt gedeeld zodra nog een station het bevestigt of de beheerder het goedkeurt."),
    M("Dank je. Dit profiel stond nog niet in de lijst."),
    M("Te veel meldingen vandaag vanaf dit adres. Probeer het morgen opnieuw."),
    M("Kies de set (set_id uit /sets) of vul de naam in (set_naam)."),
    M("roepnaam klopt niet: 3 tot 10 letters en cijfers."),
    M("Opslaan lukte niet."),
    M("Stuur JSON."),
    M("installatie ontbreekt of is ongeldig."),
    M("Schrijf kort wat er misging (5 tot 4000 tekens)."),
    M("Dat e-mailadres klopt niet."),
    M("De logboeken zijn te groot (meer dan 300 kB)."),
    M("Te veel meldingen vandaag vanaf dit adres. Probeer het morgen opnieuw, of mail zelf."),
    M("De server neemt vandaag geen meldingen meer aan. Mail zelf, of probeer het morgen."),
    M("De server kon de mail niet versturen. Sla de melding op als bestand en mail zelf."),
)
_ANTWOORD_OP = " Je krijgt antwoord op "


def van_server(tekst):
    """Een antwoord van ied.nl in de gekozen taal."""
    tekst = str(tekst or "")
    zin, op, adres = tekst.partition(_ANTWOORD_OP)
    if op and adres.endswith("."):
        return T(zin) + T(" Je krijgt antwoord op {0}.", adres[:-1])
    return T(tekst)


def _verstuur(body, timeout):
    """Geeft ('ok', uitleg), ('later', reden) zonder internet, ('storing', reden) als de
    server het nu niet kan, of ('fout', reden) als hij de melding niet wil."""
    kop = {"User-Agent": AGENT, "Accept": "application/json", "Content-Type": "application/json", **koppen()}
    try:
        req = urllib.request.Request(MELDING_URL, data=json.dumps(body).encode("utf-8"), headers=kop, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            antw = json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as fout:
        try:
            reden = van_server(json.loads(fout.read().decode("utf-8")).get("fout"))
        except (OSError, ValueError, AttributeError):
            reden = ""
        return "storing" if fout.code >= 500 or fout.code == 429 else "fout", T("Delen lukte niet (HTTP {0}{1}).", fout.code, ': ' + reden if reden else '')
    except (OSError, ValueError) as fout:                  # ValueError: een inlogpagina van een wifi-netwerk
        return "later", T("geen internet? {0}", getattr(fout, 'reason', fout))
    if not isinstance(antw, dict) or not antw.get("ok"):
        return "fout", T("Delen lukte niet: ") + (van_server(antw.get("fout") if isinstance(antw, dict) else "") or T("onverwacht antwoord"))
    _schrijf_json(GEDEELD_FILE, dict(_lees_json_los(GEDEELD_FILE), **{
        _sleutel(body): {"uitkomst": body["uitkomst"], "tijd": time.time(), "status": antw.get("status") or ""}}))
    lijst_ = {"nieuw": T(" {} komt op de deelnemerslijst op ied.nl zodra hij is nagekeken."),
              "goedgekeurd": T(" {} staat met deze set al op de deelnemerslijst op ied.nl.")}.get(antw.get("deelnemer"), "")
    return "ok", (van_server(antw.get("uitleg")) or T("Dank je, je melding is ontvangen.")) + lijst_.format(body.get("roepnaam", ""))


def _haal_weg(pad, sleutel):
    d = _lees_json_los(pad)
    if d.pop(sleutel, None) is not None:
        _schrijf_json(pad, d)


def later_verstuurd():
    """Bewaarde antwoorden die intussen weg zijn, voor de pagina: [{gelukt, tekst, tijd, uitkomst, cat_model, set_naam}]."""
    return [x for x in _lees_json_los(VERSTUURD_FILE).values() if isinstance(x, dict)]


def verstuurd_gezien():
    with _WACHT_SLOT:
        _schrijf_json(VERSTUURD_FILE, {})


def wacht(m):
    """Het bewaarde antwoord ('werkt'/'mislukt') voor deze instellingen dat nog weg moet, of ''."""
    return (_lees_json_los(WACHT_FILE).get(_sleutel(m)) or {}).get("uitkomst", "") if m else ""


def wacht_roepnaam(m):
    """De roepnaam die met het bewaarde antwoord meegaat, of ''."""
    return (_lees_json_los(WACHT_FILE).get(_sleutel(m)) or {}).get("roepnaam", "") if m else ""


def vergeet_wachtend(m):
    """Toch niet versturen."""
    with _WACHT_SLOT:
        _haal_weg(WACHT_FILE, _sleutel(m))


def verstuur_wachtend(timeout=8):
    """Bewaarde antwoorden versturen als er internet is. Geeft het aantal dat weg is. Weigert de server er een, dan
    vervalt die (en vraagt AX25Chat het later opnieuw)."""
    aantal = 0
    with _WACHT_SLOT:
        for sleutel, body in _lees_json_los(WACHT_FILE).items():
            if delen():
                soort, tekst = _verstuur(body, timeout)
                if soort in ("later", "storing"):
                    break
                print(f"Setprofielen: bewaard antwoord {'verstuurd' if soort == 'ok' else 'geweigerd'} ({tekst})", flush=True)
                _schrijf_json(VERSTUURD_FILE, dict(_lees_json_los(VERSTUURD_FILE), **{sleutel: {
                    "gelukt": soort == "ok", "tekst": tekst, "tijd": time.time(), "uitkomst": body.get("uitkomst", ""),
                    "cat_model": body.get("profiel", {}).get("cat_model") or 0, "set_naam": body.get("set_naam", "")}}))
                aantal += soort == "ok"
            _haal_weg(WACHT_FILE, sleutel)                            # ook als delen intussen uitgezet is
    return aantal


def bewaak_wachtend():
    """Draad van de webserver: kijkt af en toe of er iets te versturen is."""
    while True:
        try:
            verstuur_wachtend()
        except Exception as fout:
            print(f"Setprofielen: later versturen lukte niet: {fout}", flush=True)
        time.sleep(WACHT_ELKE)
