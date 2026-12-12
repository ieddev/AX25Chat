"""
AX25Chat - set controleren: menu-instellingen van de set via CAT uitlezen en melden wat niet goed staat.

Alleen lezen: AX25Chat verandert niets in het menu van de set. Alleen bij sets die hun menu via CAT laten uitlezen
(Yaesu met EX-opdrachten, Icom met CI-V 1A 05); sets zonder CAT (UV-5R, GM-340) vallen af, net als de FT-817/818
(geen menu-opdracht via CAT).

Wat gecontroleerd wordt, staat per set in de setprofielen (veld 'controles', zie github.com/ieddev/setprofielen,
docs/BEHEER.md), dus een nieuwe controle of set kan erbij zonder nieuwe versie van AX25Chat. Eén per regel:

    opdracht | naam | goed | waarden | als | uitleg
    EX075 | FM OUT LEVEL | 55-70 | | mode=FM | Menu 075 FM OUT LEVEL op 55 tot 70.

De opdracht gaat ruw naar de set via Hamlib (opdracht W, send_cmd_rx): via rigctld als die draait (knop Set
controleren), of met een losse rigctl tijdens Zoek mijn set (rigctld wacht dan). Zo heeft maar één programma de
CAT-poort open, en werkt het op de Pi, Linux en Windows hetzelfde.
"""
import re
import subprocess
import sys

import ax25chat_rig as rig
import ax25chat_setprofielen as setprofielen
import ax25chat_systeem as systeem

TIMEOUT_MS = 800                       # Hamlib-timeout per opdracht (Icom met CI-V-echo: zie _icom_aantal)


# ---------------------------------------------------------------------------
# Regels uit het setprofiel
# ---------------------------------------------------------------------------

def lees_regels(tekst):
    """[{opdracht, naam, goed, waarden {getal: naam}, als, uitleg}] uit de tekst van het setprofiel."""
    uit = []
    for regel in (tekst or "").splitlines():
        regel = regel.strip()
        if not regel or regel.startswith("#"):
            continue
        v = [x.strip() for x in regel.split("|")]
        if len(v) > 6:
            v = v[:5] + [" | ".join(v[5:])]
        v += [""] * (6 - len(v))
        opdracht = v[0].upper().replace(" ", "")
        if not v[1] or not (re.fullmatch(r"[A-Z]{2}[0-9A-Z]{0,10}", opdracht) or re.fullmatch(r"([0-9A-F]{2}){1,6}", opdracht)):
            continue
        # "0=Link to [REMOTE] 1=Unlink from [REMOTE]": een naam loopt door tot het volgende getal=
        waarden = {int(k): n.strip() for k, n in re.findall(r"(\d+)=(.*?)(?=\s+\d+=|$)", v[3])}
        uit.append({"opdracht": opdracht, "naam": v[1], "goed": v[2].replace(" ", ""), "waarden": waarden,
                    "als": v[4], "uitleg": v[5]})
    return uit


def _sets_met_model(data, model):
    return [s for s in (data or {}).get("sets", []) if int(s.get("hamlib_model") or 0) == int(model or 0)]


def controles_voor(model):
    """De tekst met controles voor dit Hamlib-model: uit de opgehaalde setprofielen, anders uit de momentopname die
    AX25Chat bij zich heeft (ook als setprofielen ophalen uit staat: er gaat hiervoor niets over internet)."""
    if not model:
        return ""
    bronnen = []
    try:
        bronnen.append(setprofielen.lijst()[0])
    except Exception:
        pass
    bronnen.append(setprofielen._lees_json(setprofielen.MOMENTOPNAME) or {})
    for data in bronnen:
        for s in _sets_met_model(data, model):
            if (s.get("controles") or "").strip():
                return s["controles"]
    return ""


def kan(model):
    return bool(lees_regels(controles_voor(model)))


# ---------------------------------------------------------------------------
# Welke regels gelden nu (mode, PTT, modem, systeem)
# ---------------------------------------------------------------------------

def omstandigheden(r, mode=None):
    """mode: de mode waarmee AX25Chat de set gaat gebruiken (bij een voorstel van Zoek mijn set); anders de mode van
    de ingestelde frequentie."""
    mode = mode or rig.doelmode(r) or r.get("cat_mode") or "PKTFM"
    return {"mode": "FM" if mode.upper().startswith(("PKTFM", "FM")) else "DATA",
            "ptt": (r.get("ptt_methode") or "CAT").upper(),
            "modem": str(r.get("modem") or "1200").lower(),
            "systeem": "windows" if sys.platform == "win32" else "pi" if systeem.SOORT == "pi" else "linux"}


def geldt(regel, omst):
    for voorwaarde in regel["als"].split():
        if "=" not in voorwaarde:
            continue
        k, keuzes = voorwaarde.split("=", 1)
        if k.lower() in omst and omst[k.lower()].lower() not in [x.lower() for x in keuzes.split(",")]:
            return False
    return True


# ---------------------------------------------------------------------------
# Opdrachten naar de set (via Hamlib W)
# ---------------------------------------------------------------------------

def _is_icom(regel):
    """Icom-sets (Hamlib-modellen 3xxx) krijgen de opdracht als CI-V-bytes, de rest als tekst met ;."""
    return bool(regel.get("icom")) and bool(re.fullmatch(r"([0-9A-F]{2})+", regel["opdracht"]))


def _data_bytes(regel):
    """Hoeveel databytes het antwoord heeft: niveaus (0-255, als 0000-0255) 2, keuzes 1."""
    goed = regel["goed"]
    if goed.endswith("%") or (not goed and not regel["waarden"]):
        return 2
    return 1


def _icom_frame(adres, regel):
    b = bytes([0xFE, 0xFE, adres, 0xE0]) + bytes.fromhex(regel["opdracht"]) + b"\xFD"
    return "".join(f"\\0x{x:02X}" for x in b), len(b)


def _icom_aantal(regel, frame_len, echo):
    antwoord = 4 + len(bytes.fromhex(regel["opdracht"])) + _data_bytes(regel) + 1
    return antwoord + (frame_len if echo else 0)


def _opdrachten(regels, adres, echo):
    """De W-opdrachten voor Hamlib, in dezelfde volgorde als regels."""
    uit = []
    for rg in regels:
        if _is_icom(rg):
            frame, n = _icom_frame(adres, rg)
            uit.append(f"W {frame} {_icom_aantal(rg, n, echo)}")
        else:
            uit.append(f"W {rg['opdracht']}; ;")
    return uit


def _bytes_uit(tekst):
    """Hamlib schrijft binaire antwoorden als \\0xFE\\0xFE...; geeft de bytes."""
    return bytes(int(x, 16) for x in re.findall(r"\\0x([0-9A-Fa-f]{2})", tekst or ""))


def _icom_waarden(stroom, regels):
    """Antwoorden FE FE E0 <adres> <opdracht> <data> FD uit alle ontvangen bytes halen. Geeft {opdracht: int}."""
    uit = {}
    for m in re.finditer(rb"\xFE\xFE\xE0.(.+?)\xFD", stroom, re.S):
        body = m.group(1)
        for rg in regels:
            if not _is_icom(rg):
                continue
            cmd = bytes.fromhex(rg["opdracht"])
            if body.startswith(cmd) and len(body) > len(cmd):
                data = body[len(cmd):]
                try:
                    uit[rg["opdracht"]] = int(data.hex())          # BCD: 01 28 -> 128
                except ValueError:
                    pass
    return uit


def _tekst_waarden(tekst, regels):
    """Antwoorden als EX075045; uit de tekst halen. Geeft {opdracht: int of tekst}."""
    uit = {}
    for rg in regels:
        if _is_icom(rg):
            continue
        m = re.search(re.escape(rg["opdracht"]) + r"([0-9A-Z+\-]+);", tekst or "")
        if m:
            w = m.group(1)
            uit[rg["opdracht"]] = int(w) if w.isdigit() else w
    return uit


def _via_rigctld(opdrachten):
    tekst = []
    for o in opdrachten:
        ok, regels = rig.opdracht(o, timeout=4)
        tekst.append(" ".join(regels))
    return "\n".join(tekst)


def _via_rigctl(r, opdrachten):
    model = int(r.get("cat_model") or 0)
    cmd = [rig.RIGCTL, "-m", str(rig.hamlib_model(model)), "-r", rig.hamlib_poort(r.get("cat_poort")),
           "-s", str(r.get("cat_baud") or 0), "-C",
           rig._conf(model, r.get("cat_handshake") or "").replace("timeout=500", f"timeout={TIMEOUT_MS}"), "-"]
    try:
        p = subprocess.run(cmd, input="\n".join(opdrachten) + "\n", capture_output=True, text=True,
                           timeout=6 + len(opdrachten) * 2, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as fout:
        return "", f"rigctl: {fout}"
    if p.returncode != 0 and not p.stdout.strip():
        return "", rig._rigctl_fout(p.stderr) or f"rigctl fout {p.returncode}"
    return p.stdout, ""


def lees_waarden(r, regels, via_rigctld=True):
    """Leest de opdrachten uit de set. Geeft ({opdracht: waarde}, fouttekst)."""
    model = int(r.get("cat_model") or 0)
    adres = rig.ICOM_ADRES.get(model, 0)
    icom = [rg for rg in regels if _is_icom(rg)]
    if icom and not adres:
        regels = [rg for rg in regels if not _is_icom(rg)]
        icom = []
    waarden, fout, flush = {}, "", False
    # Icom: eerst zonder CI-V-echo (standaard). Staat 'CI-V USB Echo Back' aan, dan komt onze eigen opdracht ook
    # terug en klopt het aantal bytes niet: dan nog één keer, met de echo erbij geteld.
    for echo in ((False, True) if icom else (False,)):
        # Na een poging met te weinig bytes staat er nog wat in de buffer: een gewone opdracht (frequentie) leegt die.
        opdr = (["f"] if flush else []) + _opdrachten(regels, adres, echo)
        if via_rigctld:
            tekst = _via_rigctld(opdr)
        else:
            tekst, fout = _via_rigctl(r, opdr)
            if fout:
                return waarden, fout
        waarden.update(_tekst_waarden(tekst, regels))
        waarden.update(_icom_waarden(_bytes_uit(tekst), icom))
        mist = [rg for rg in icom if rg["opdracht"] not in waarden]
        if not mist:
            break
        echo_gezien = bytes([0xFE, 0xFE, adres, 0xE0]) in _bytes_uit(tekst)
        if not echo_gezien:
            break
        regels = mist
        icom = mist
        flush = True
    return waarden, fout


# ---------------------------------------------------------------------------
# Beoordelen
# ---------------------------------------------------------------------------

def _waarde_tekst(regel, w):
    if isinstance(w, int) and regel["goed"].endswith("%"):
        return f"{round(w * 100 / 255)}%"
    if isinstance(w, int) and w in regel["waarden"]:
        return regel["waarden"][w]
    if isinstance(w, int) and _is_icom(regel) and _data_bytes(regel) == 2:      # Icom-niveau 0-255 als procent
        return f"{round(w * 100 / 255)}%"
    return str(w)


def _goed_tekst(regel):
    g = regel["goed"]
    if not g:
        return ""
    if "-" in g:
        return g.replace("-", " tot ")
    keuzes = [int(x) for x in g.split(",") if x.isdigit()]
    return " of ".join(regel["waarden"].get(k, str(k)) for k in keuzes)


def beoordeel(regel, w):
    """'goed', 'let' (staat anders dan aangeraden) of 'info' (alleen laten zien)."""
    g = regel["goed"]
    if not g or not isinstance(w, int):
        return "info"
    if "-" in g:
        laag, hoog = (int(x) for x in g.rstrip("%").split("-"))
        x = round(w * 100 / 255) if g.endswith("%") else w
        return "goed" if laag <= x <= hoog else "let"
    return "goed" if w in [int(x) for x in g.split(",") if x.isdigit()] else "let"


def controleer(r, via_rigctld=True, mode=None):
    """Leest de menu-instellingen en beoordeelt ze. Geeft {'set', 'uitslagen': [...], 'fout', 'kan'}.
    Een uitslag: {naam, opdracht, waarde, status goed/let/info/onbekend, goed (tekst), uitleg}."""
    model = int(r.get("cat_model") or 0)
    naam = rig.MODEL_NAAM.get(model, f"Hamlib-model {model}")
    uit = {"set": naam, "uitslagen": [], "fout": "", "kan": False}
    if r.get("ptt_methode") not in ("CAT", "RTS", "DTR") or not model or not r.get("cat_poort"):
        uit["fout"] = "Geen CAT ingesteld: AX25Chat kan het menu van de set niet uitlezen."
        return uit
    alle = lees_regels(controles_voor(model))
    for rg in alle:
        rg["icom"] = model // 1000 == 3
    if not alle:
        uit["fout"] = f"Voor de {naam} zijn (nog) geen controles bekend."
        return uit
    uit["kan"] = True
    omst = omstandigheden(r, mode)
    regels = [rg for rg in alle if geldt(rg, omst)]
    # Zelfde opdracht maar één keer uitlezen
    uniek = list({rg["opdracht"]: rg for rg in regels}.values())
    try:
        waarden, fout = lees_waarden(r, uniek, via_rigctld)
    except Exception as e:                                # uitlezen mag Zoek mijn set nooit laten mislukken
        waarden, fout = {}, str(e)
    uit["fout"] = fout
    for rg in regels:
        w = waarden.get(rg["opdracht"])
        status = "onbekend" if w is None else beoordeel(rg, w)
        uit["uitslagen"].append({"naam": rg["naam"], "opdracht": rg["opdracht"],
                                 "waarde": "" if w is None else _waarde_tekst(rg, w), "ruw": "" if w is None else w,
                                 "status": status,
                                 "goed": _goed_tekst(rg), "uitleg": rg["uitleg"]})
    if not waarden and not fout:
        uit["fout"] = "De set gaf geen antwoord op de menuvragen."
    return uit


def samenvatting(uit):
    """Eén zin: hoeveel goed, hoeveel om naar te kijken."""
    if not uit.get("kan"):
        return uit.get("fout") or ""
    let = [x for x in uit["uitslagen"] if x["status"] == "let"]
    goed = [x for x in uit["uitslagen"] if x["status"] == "goed"]
    if let:
        return (f"{len(let)} menu-instellingen van de {uit['set']} staan" if len(let) > 1 else
                f"1 menu-instelling van de {uit['set']} staat") + " anders dan aangeraden."
    if goed:
        return f"De menu-instellingen van de {uit['set']} staan goed voor packet."
    return uit.get("fout") or "Niets uit te lezen."


def tekst_regels(uit):
    """Voor het zoeklog."""
    regels = [f"Set controleren ({uit.get('set')}): {samenvatting(uit)}"]
    if uit.get("fout") and uit.get("kan"):
        regels.append(f"  fout: {uit['fout']}")
    teken = {"goed": "ok ", "let": "!! ", "info": "   ", "onbekend": "?  "}
    for x in uit.get("uitslagen", []):
        ruw = f" [{x['ruw']}]" if x.get("ruw") not in (None, "") and str(x["ruw"]) != x["waarde"] else ""
        regels.append(f"  {teken.get(x['status'], '   ')}{x['naam']} ({x['opdracht']}): {x['waarde'] or 'geen antwoord'}{ruw}"
                      + (f" (aangeraden: {x['goed']})" if x["goed"] and x["status"] != "goed" else ""))
    return regels
