"""
AX25Chat - setprofielen: gedeelde, werkende instellingen per transceiver (https://github.com/ieddev/setprofielen).

De lijst staat op ied.nl (WordPress-plugin Setprofielen). AX25Chat:
- heeft een momentopname bij zich (setprofielen-meegeleverd.json naast dit bestand), zodat het zonder internet ook werkt;
- haalt bij Zoek mijn set (en met de knop Nu bijwerken) de nieuwste lijst op, met een korte wachttijd, en bewaart
  die in de gegevensmap (setprofielen.json). Geen internet: dan de bewaarde lijst of de momentopname;
- laat Zoek mijn set de profielen voor de gevonden USB-apparaten als eerste proberen, en vult het voorstel aan met
  mode, modem en de tips (menu-instellingen op de set).

Uit te zetten op Radio → Zoek mijn set → Setprofielen (station.json: "setprofielen": false).
Bij het ophalen gaat alleen mee: programma en versie, platform (pi/linux/windows) en een willekeurig installatienummer
(setprofielen-id.txt in de gegevensmap), zodat de beheerder anoniem kan tellen hoeveel stations de lijst gebruiken.
Geen roepnaam, geen IP-adres in de telling, geen gegevens over de set.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

import ax25chat_systeem as systeem

URL = os.environ.get("AX25CHAT_SETPROFIELEN_URL") or "https://ied.nl/wp-json/setprofielen/v1/alle"
AGENT = "AX25Chat-setprofielen (+https://github.com/ieddev/AX25Chat)"
CACHE = os.path.join(systeem.MAP, "setprofielen.json")
ID_FILE = os.path.join(systeem.MAP, "setprofielen-id.txt")
MOMENTOPNAME = os.path.join(systeem.CODE, "setprofielen-meegeleverd.json")
STATION_FILE = os.path.join(systeem.MAP, "station.json")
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


def zet_aan(waarde):
    d = _lees_json_los(STATION_FILE)
    d["setprofielen"] = bool(waarde)
    os.makedirs(os.path.dirname(STATION_FILE), exist_ok=True)
    tmp = STATION_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATION_FILE)


def lijst():
    """De lijst die AX25Chat gebruikt: de opgehaalde (als die er is en niet ouder is dan de momentopname), anders de
    momentopname (is AX25Chat bijgewerkt na het laatste ophalen, dan gaat de nieuwe momentopname voor).
    Uit: een lege lijst. Geeft (data, bron) met bron 'opgehaald', 'meegeleverd' of ''."""
    if not aan():
        return {"formaat": 1, "versie": 0, "sets": []}, ""
    cache, mee = _lees_json(CACHE), _lees_json(MOMENTOPNAME)
    if cache and (not mee or cache.get("_opgehaald", 0) >= _mtime(MOMENTOPNAME)):
        return cache, "opgehaald"
    if mee:
        return mee, "meegeleverd"
    return {"formaat": 1, "versie": 0, "sets": []}, ""


def _mtime(pad):
    try:
        return os.path.getmtime(pad)
    except OSError:
        return 0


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
        return False, "Setprofielen staan uit."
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
            raise ValueError("onverwacht antwoord")
        data["_etag"], data["_opgehaald"] = etag, time.time()
        tmp = CACHE + ".tmp"
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, CACHE)
        tekst = f"Setprofielen opgehaald: versie {data.get('versie')}, {len(data['sets'])} sets."
        gelukt = True
    except urllib.error.HTTPError as fout:
        if fout.code == 304 and cache:
            cache["_opgehaald"] = time.time()
            with open(CACHE, "w", encoding="utf-8") as f:
                json.dump(cache, f, ensure_ascii=False)
            tekst, gelukt = f"Setprofielen zijn bij (versie {cache.get('versie')}).", True
        else:
            tekst, gelukt = f"Setprofielen ophalen lukte niet (HTTP {fout.code}); de bewaarde lijst wordt gebruikt.", False
    except (OSError, ValueError) as fout:
        reden = getattr(fout, "reason", fout)
        tekst, gelukt = f"Setprofielen ophalen lukte niet (geen internet? {reden}); de bewaarde lijst wordt gebruikt.", False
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


def omschrijving():
    """Eén regel voor de pagina en het zoeklog: welke lijst, hoe oud."""
    data, bron = lijst()
    if not aan():
        return "uit"
    if not bron:
        return "geen lijst"
    aantal = sum(len(s.get("profielen", [])) for s in data.get("sets", []))
    datum = (data.get("bijgewerkt") or "")[:10]
    return (f"{'opgehaald van ied.nl' if bron == 'opgehaald' else 'meegeleverd met deze versie'}"
            f"{', bijgewerkt ' + datum if datum else ''}: {len(data.get('sets', []))} sets, {aantal} profielen")
