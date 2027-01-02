"""
ax25chat_zoek.py - Zoek mijn set met de zoekcode van RigReady (nieuw).

RigReady (github.com/ieddev/rigready) is de ene bron van Zoek mijn set. AX25Chat heeft een vaste kopie van drie bestanden:
rig_usb.py (USB-herkenning), rig_cat.py (zoeken via CAT) en rig_system.py (hulpprogramma's, bezette poorten). Die passen we
hier nooit aan: wijzigen gebeurt in RigReady, daarna overnemen met installatie/rigready_overnemen.py. In rigready-kopie.json
staat welke versie het is.

Dit bestand is de tussenlaag: RigReady geeft Engelse codes, de rest van AX25Chat verwacht de Nederlandse namen en zinnen van
ax25chat_usb.py en ax25chat_rig.py. Die roepen dit bestand aan als systeem.ZOEK_NIEUW waar is (de standaard);
met AX25CHAT_ZOEKCODE=oud draait hun eigen, oude zoekcode. Die blijft erin tot het nieuwe zoeken ook op de Pi een tijd goed gaat.
"""

import ax25chat_rig as rig
import ax25chat_systeem as systeem
import ax25chat_usb as usb
import rig_cat as cat
import rig_system
import rig_usb
from ax25chat_taal import T

SOORT = {"icom": "icom", "yaesu": "yaesu", "ptt": "ptt", "digirig": "digirig", "aioc": "aioc", "other": "overig", "serial": "serieel",
         "sound": "geluid"}
KIND = {v: k for k, v in SOORT.items()}


def _eigen(pid, poort):
    """Is dit een hulpprogramma van AX25Chat zelf? pid 0 (Windows): heeft een eigen programma deze poort open?"""
    return pid in systeem.eigen_pids() or systeem.eigen_rigctld(pid) if pid else systeem._eigen_gebruikt(poort)


rig_system.OWN_CHECKS.append(_eigen)


def _paden():
    """RigReady laten kijken waar AX25Chat kijkt (de tests en AX25CHAT_... kunnen dat veranderen)."""
    rig_usb.ASOUND_CARDS, rig_usb.SERIAL_BY_ID, rig_usb.SYS = usb.ASOUND_CARDS, usb.SERIAL_BY_ID, usb.SYS
    rig_usb.WINDOWS = usb.WINDOWS
    if cat.RIGCTL != rig.RIGCTL:
        cat.RIGCTL = rig.RIGCTL
        cat._HAMLIB.clear()


# ---------------------------------------------------------------------------
# USB
# ---------------------------------------------------------------------------

def _namen_overnemen():
    """Windows: de namen die RigReady aan PowerShell vroeg ook in ax25chat_usb zetten. Daar gebruiken naam(), usb_kenmerk(),
    geen_radio() en win_adevice() ze, ook buiten Zoek mijn set."""
    if not usb.WINDOWS:
        return
    richting = {"in": "in", "out": "uit"}
    for doel, bron in ((usb._NAMEN, rig_usb._NAMES), (usb._VIDPID, rig_usb._VIDPID), (usb._WIN_LABELS, rig_usb._WIN_LABELS),
                       (usb._WIN_KAARTEN, {k: {richting[r]: n for r, n in v.items()} for k, v in rig_usb._WIN_CARDS.items()})):
        for weg in set(doel) - set(bron):
            doel.pop(weg, None)
        doel.update(bron)


def windows_ruw(vers=False):
    """Wat Windows over geluidskaarten en poorten zegt, zoals usb._windows_ruw(), voor het zoeklog."""
    seriele_poorten(vers)                                 # vraagt het PowerShell, of gebruikt het antwoord van de laatste 30 s
    return [{"klasse": x.get("class", ""), "naam": x.get("name", ""), "id": x.get("id", ""), "usb": x.get("usb", ""),
             "pad": x.get("path", "")} for x in rig_usb.raw()["devices"]]


def geluidskaarten(vers=False):
    _paden()
    uit = rig_usb.all_cards(vers)
    _namen_overnemen()
    return uit


def seriele_poorten(vers=False):
    _paden()
    uit = rig_usb.all_ports(vers)
    _namen_overnemen()
    return uit


def inventaris():
    """Zoals usb.inventaris()."""
    _paden()
    uit, groepen = [], rig_usb.inventory()
    _namen_overnemen()
    for g in groepen:
        soort = SOORT[g["kind"]]
        groep = {"hub": g["hub"], "kaart": g["card"], "kaart_tekst": g["card_text"], "soort": soort,
                 "poorten": [(p, SOORT[k]) for p, k in g["ports"]],
                 "naam": (g["name"] if soort != "overig" else "") or T(usb.GROEPNAAM[soort])}
        uit.append(dict(groep, gegokt=True) if g["guessed"] else groep)
    return uit


# ---------------------------------------------------------------------------
# CAT
# ---------------------------------------------------------------------------

def hamlib_kent(model):
    _paden()
    return cat.hamlib_knows(int(model))


def kandidaten(poortnaam, soort=""):
    return cat.candidates(poortnaam, KIND.get(soort, ""))


def zoeknaam(model):
    if model == cat.YAESU_SEARCH:
        return "Yaesu (het antwoord op ID; zegt welke)"
    return rig.MODEL_NAAM.get(model) or cat.MODEL_NAME.get(model, "")


def _leer(data):
    """Sets uit de setprofielen die RigReady nog niet kent."""
    for s in (data or {}).get("sets", []):
        try:
            model, civ = int(s.get("hamlib_model") or 0), rig.ICOM_ADRES.get(int(s.get("hamlib_model") or 0), 0)
            if model:
                cat.learn(model, s.get("merk") or "", s.get("model") or "", [str(x) for x in s.get("yaesu_id") or []], civ,
                          [int(p["cat_baud"]) for p in s.get("profielen") or [] if p.get("cat_baud")])
        except (TypeError, ValueError):
            continue


def _uitleg(x, eerder):
    """Wat er bij een poging gebeurde, voor het zoeklog. eerder: naam van een set die al gevonden was."""
    detail = x["detail"]
    tekst = {
        "skipped_loose": f"overgeslagen: losse seriële poort, er is al een set gevonden ({eerder})",
        "skipped_no_cat": f"overgeslagen: geen radio ({usb.geen_radio(x['port'])})" if detail == "other" else
                          f"overgeslagen: {SOORT.get(detail, 'PTT-poort')} (geen CAT)",
        "stuck": "rigctl hangt op deze poort en is niet te stoppen",
        "busy": "overgeslagen: poort bezet" + (f" ({detail} draait)" if detail else ""),
        "no_answer": "geen antwoord" + (f" ({detail.replace('timeout', 'gewacht:')})" if detail else ""),
        "error": f"fout: {detail or 'geen uitleg'}",
        "bad_answer": f"onverwacht antwoord: {detail or 'leeg'}",
        "no_hamlib": f"rigctl starten lukte niet ({detail})",
        "found": f"gevonden, set staat op {rig.mhz(x['hz'])}" + (f"; {detail}: {x.get('name')}" if detail else ""),
    }.get(x["result"], x["result"])
    if x["result"] == "found" and rig.hamlib_model(x["model"]) != x["model"]:
        tekst += f"; deze Hamlib kent die nog niet, dus als {rig.MODEL_NAAM[rig.hamlib_model(x['model'])]}"
    return tekst + (" (zonder handshake, RTS aan)" if x["result"] == "found" and x.get("handshake") else "")


def _melding(m):
    pad = m.get("port", "")
    return {
        "port_busy": lambda: systeem.bezet_tekst(pad, m.get("programs") or []),
        "port_stuck": lambda: rig.hangt_tekst(pad),
        "time_up": lambda: T("Zoeken gestopt na anderhalve minuut; kies de set eventueel zelf in de lijst."),
        "no_hamlib": lambda: T("Hamlib (rigctl) is niet gevonden, dus zoeken via CAT kan niet. ")
                             + (T("Installeer AX25Chat opnieuw.") if usb.WINDOWS else T("Draai het installatiescript opnieuw.")),
        "no_permission": lambda: T("{0} mag niet geopend worden. ", pad)
                                 + (T("Start de Pi één keer opnieuw") if systeem.IS_PI else T("Log één keer uit en weer in")) + T("; helpt dat niet, draai dan het "
                                 "installatiescript opnieuw (je gebruiker moet in de groep dialout zitten)."),
    }[m["code"]]()


def zoek(poorten, max_seconden=90, proeven=None, los=(), samen=()):
    """Zoals rig.zoek(): ([(pad, model, baud, hz[, 'geen'])], [meldingen]), en elke poging in proeven."""
    _paden()
    proeven = [] if proeven is None else proeven
    sp, data = rig._setprofielen()
    _leer(data)
    uit_profiel = set()                                   # (model, baud, handshake) die uit een setprofiel kwamen

    def voorkeur(kenmerk):
        """Wat bij anderen werkte. In de setprofielen staat een Yaesu met zijn eigen model (FT-991: 1035). Daarmee openen kan
        in het menu van een andere Yaesu schrijven, dus zoeken gaat altijd met cat.YAESU_SEARCH."""
        if not sp:
            return []
        try:
            rondes = [(cat.YAESU_SEARCH if m in cat.YAESU_NEWCAT else m, b, "none" if h == "geen" else "")
                      for m, b, h in sp.rondes(kenmerk, cat.hamlib_version(), data)]
        except Exception:
            return []
        uit_profiel.update(rondes)
        return list(dict.fromkeys(rondes))

    pogingen = []

    def voortgang(poort, naam, baud):
        rig.zoekstand_poging(poort, T(rig.FAMILIE_817) if naam == cat.MODEL_NAME[1041] else naam, baud,
                             [x["name"] for x in pogingen if x["result"] == "found"])

    gevonden, gebeurd = cat.search([(p, KIND.get(s, "serial")) for p, s in poorten], los, voorkeur, pogingen, voortgang,
                                   max_seconds=max_seconden, together=samen)
    eerder = rig.MODEL_NAAM.get(gevonden[0]["model"], gevonden[0]["name"]) if gevonden else ""
    for x in pogingen:
        uitleg = _uitleg(x, eerder)
        gezocht = cat.YAESU_SEARCH if x["model"] in cat.YAESU_NEWCAT else x["model"]
        if x["model"] and (gezocht, x["baud"], x.get("handshake", "")) in uit_profiel:
            uitleg += T(" (uit setprofiel)")
        proeven.append({"pad": x["port"], "model": x["model"], "baud": x["baud"], "hz": x["hz"], "uitleg": uitleg,
                        "seconden": x["seconds"]})
    uit, meld = [], [_melding(m) for m in gebeurd]
    for f in gevonden:
        model = f["model"]
        if model == cat.G90:
            meld.append(T("{0}: een Xiegu G90 gevonden. AX25Chat kan die nog niet gebruiken.", usb.korte_naam(f['port'])))
            continue
        if f.get("unidentified"):
            if f["detail"]:                               # een ID die we niet kennen: niet als een andere set openen
                meld.append(T("{0}: een Yaesu gevonden die AX25Chat nog niet kent ({1}). "
                            "Stuur het zoeklog naar de maker, dan kan hij erbij.",
                    usb.korte_naam(f['port']), f['detail']))
                continue
            model = 1035                                  # geen ID gekregen: als FT-991, zoals altijd
        uit.append((f["port"], model, f["baud"], f["hz"]) + (("geen",) if f["handshake"] else ()))
    return uit, meld
