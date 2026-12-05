"""
ax25chat_tekstbaken.py - periodiek tekstbaken (ID-baken): een korte tekst als UI-frame, bijvoorbeeld
'PD3PAM mobiel bij Deventer, chat via AX25Chat', elke 30 minuten op een packetfrequentie zoals 144,925.

Zoals de nodes en BBS'en dat doen (in de Monitor bijv. 'PD5A-12>ID:PD5A VAN UIT APELDOORN'): wie de frequentie
in de gaten houdt, ziet dat je er bent. Los van het APRS-baken (positie op 144,800).

- Afzender: je roepnaam (zoals bij BBS en node, zonder de APRS-SSID); bestemming 'ID'; standaard zonder pad.
- Frequentie: waar Station staat, of een vaste frequentie (uit Mijn frequenties of de voorkeuzelijst). Staat
  Station op een andere frequentie, dan zet AX25Chat de set even daarheen en daarna terug (met CAT, alleen bij
  dezelfde snelheid) - net als het APRS-baken. Zonder CAT wacht het tekstbaken tot Station op die frequentie staat.
- Niet vaker dan elke 10 minuten (standaard 30). Niet tijdens een BBS-verbinding. Op CB (27 MHz) nooit.
- Het APRS-baken en het tekstbaken zenden nooit tegelijk (ze gebruiken hetzelfde slot).

Alleen standaard-Python.
"""

import re
import threading
import time

import ax25chat_ax25 as ax25
import ax25chat_baken as baken
import ax25chat_radio as radio
import ax25chat_rig as rig

INTERVALLEN = [10, 15, 20, 30, 45, 60, 120]     # minuten
BESTEMMING = "ID"                                # zoals nodes en BBS'en hun ID-baken sturen
MAX_TEKENS = 80
STANDAARD = {"aan": False, "tekst": "", "frequentie": 0, "interval": 30, "pad": ""}
TEKEN_RE = re.compile(r"[^ -~]")                 # alleen gewone tekens (ASCII): elke packetterminal kan ze lezen


def instellingen():
    t = dict(STANDAARD)
    t.update(radio.station().get("tekstbaken") or {})
    return t


def standaardtekst(call):
    return f"{call.split('-')[0]} - chat via AX25Chat"


class TekstBaken:
    def __init__(self, chat, aprs, log=print, klok=time.time, start=True, verbonden=lambda: ""):
        self.chat = chat
        self.aprs = aprs                          # het APRS-baken: zijn slot (bezig) en zijn uitstapje (via_aprs)
        self.log = log
        self.klok = klok
        self.verbonden = verbonden
        self.laatst = 0
        self.laatst_info = ""
        self.laatst_freq = None
        self.stand = ""
        self.nu_gevraagd = False
        if start:
            threading.Thread(target=self._run, daemon=True).start()

    def doel(self, t):
        """(frequentie in Hz waarop gezonden wordt of None = zelf ingesteld, frequentie van Station)."""
        station = radio.station().get("frequentie") or None
        return (int(t.get("frequentie") or 0) or station), station

    def kan_niet_wisselen(self, doel, station):
        """Waarom de set niet even naar 'doel' kan ('' = het kan)."""
        r = radio.instellingen()
        waar = rig.mhz(station) if station else "een zelf ingestelde frequentie"
        if not rig.cat_actief(r):
            return (f"Station staat op {waar} en de set heeft geen CAT, dus AX25Chat kan hem niet even naar "
                    f"{rig.mhz(doel)} zetten. Het tekstbaken zendt als Station op {rig.mhz(doel)} staat.")
        model = int(r.get("cat_model") or 0)
        if model in (rig.GEEN_HF if rig.is_hf(doel) else rig.ALLEEN_HF):
            return f"de {rig.MODEL_NAAM.get(model, 'set')} kan niet op {rig.mhz(doel)}."
        if not station:
            return (f"Station staat op 'Zelf instellen'; AX25Chat weet niet waar de set daarna terug moet. Het "
                    f"tekstbaken zendt als Station op {rig.mhz(doel)} staat.")
        nu_baud, doel_baud = radio.modem(r, station), radio.modem(r, doel)
        if nu_baud != doel_baud:
            return (f"op {waar} wordt {nu_baud} baud gebruikt en op {rig.mhz(doel)} {doel_baud} baud; dan zou "
                    f"Direwolf twee keer opnieuw moeten starten. Het tekstbaken zendt als Station op "
                    f"{rig.mhz(doel)} staat (of op een frequentie met {doel_baud} baud).")
        return ""

    def stap(self):
        """Eén keer kijken of het tijd is. Geeft de verzonden tekst of ''."""
        if not self.aprs.bezig.acquire(blocking=False):  # het APRS-baken (of dit baken) is net bezig: zo meteen opnieuw
            if self.nu_gevraagd:
                self.nu_gevraagd = False
                self.stand = "Het APRS-baken zendt net. Probeer Nu zenden over een paar seconden opnieuw."
            return ""
        try:
            return self._stap()
        finally:
            self.aprs.bezig.release()

    def _stap(self):
        t, nu = instellingen(), self.klok()
        if self.laatst > nu:                      # klok is teruggezet (gelijkgezet met de telefoon)
            self.laatst = 0
        gevraagd, self.nu_gevraagd = self.nu_gevraagd, False
        if not t.get("aan") and not gevraagd:
            self.stand = "Tekstbaken staat uit."
            return ""
        sessie = self.verbonden()
        if sessie:
            self.stand = f"Gepauzeerd: er is een verbinding met {sessie} (tabblad BBS). Na het verbreken gaat het verder."
            return ""
        interval = int(t.get("interval") or 30) * 60
        if not gevraagd and self.laatst and nu - self.laatst < interval:
            volgende = time.strftime("%H:%M", time.localtime(self.laatst + interval))
            self.stand = f"Tekstbaken staat aan; het volgende om ongeveer {volgende}."
            return ""
        doel, station = self.doel(t)
        verbod = rig.zend_verbod(doel or None)
        if verbod:
            self.stand = "Wacht: " + verbod
            return ""
        waarom = "" if doel == station else self.kan_niet_wisselen(doel, station)
        if waarom:
            self.stand = "Wacht: " + waarom
            return ""
        call = self.chat.mijn_call()
        info = (t.get("tekst") or "").strip() or standaardtekst(call)
        pad = [p for p in re.split(r"[ ,]+", (t.get("pad") or "").upper()) if p]
        link = self.chat.link
        vorige = self.laatst
        self.laatst = nu                          # ook als het misgaat: niet elke 5 s opnieuw proberen

        def zend():
            link.mycall = call
            return link.send_info(info, dest=BESTEMMING, via=pad)

        if doel == station:
            ok, fout = zend(), ""
        else:
            ok, fout = self.aprs.via_aprs(zend, doel, self._klaar(call, info, doel))
        if not ok:
            if not fout or fout == "Direwolf is niet bereikbaar.":
                self.laatst = vorige              # Direwolf start nog op: zo meteen opnieuw
            self.stand = "Tekstbaken niet verzonden: " + (
                f"Direwolf kreeg geen vrij kanaal op {rig.mhz(doel)}." if fout == "niet_gezonden"
                else (fout or "Direwolf is niet bereikbaar."))
            return ""
        self.laatst_info, self.laatst_freq = info, doel
        self.stand = "Tekstbaken staat aan."
        try:                                      # in de Monitor laten zien wat er de lucht in ging
            self.chat._meld("monitor", self.chat.opslag.monitor_toe(call, BESTEMMING, pad, info))
        except Exception:
            pass
        self.log(f"Tekstbaken op {rig.mhz(doel)}: {info}")
        return info

    def _klaar(self, call, info, doel):
        """Bij een uitstapje: wachten tot Direwolf het frame echt zond (zoals het APRS-baken), dan pas terug."""
        def klaar():
            melder = self.aprs.melder() if self.aprs.melder else None
            if not melder:
                self.aprs.wacht(baken.ZEND_SEC_HF if rig.is_hf(doel) else baken.ZEND_SEC)
                return True
            try:
                if not melder.wacht(call, info, baken.MAX_ZEND_SEC):
                    return False
            finally:
                melder.close()
            lengte = len(ax25.ax25_ui(call, BESTEMMING, info))
            self.aprs.wacht(baken.zendtijd(lengte, radio.modem(radio.instellingen(), doel),
                                           radio.instellingen().get("txdelay_ms")))
            return True
        return klaar

    def nu(self):
        self.nu_gevraagd = True
        return self.stap()

    def _run(self):
        time.sleep(40)                            # eerst Direwolf, de set en het APRS-baken laten opstarten
        while True:
            try:
                self.stap()
            except Exception as e:
                self.log(f"[-] Tekstbaken: {e}")
            time.sleep(5)


# ---------------------------------------------------------------------------
# Tabblad Radio
# ---------------------------------------------------------------------------

def verwerk(f):
    """Formulier van het tabblad Radio. Geeft (fouten, melding)."""
    t = instellingen()
    fouten = []
    t["aan"] = f.get("aan") == "1"
    tekst = " ".join((f.get("tekst") or "").split())
    if TEKEN_RE.search(tekst):
        fouten.append("Tekst: alleen gewone letters, cijfers en leestekens (geen é, ë of emoji); "
                      "niet elke packetterminal kan die lezen.")
    t["tekst"] = TEKEN_RE.sub("", tekst)[:MAX_TEKENS]
    try:
        hz = int(f.get("frequentie") or 0)
    except ValueError:
        hz = 0
    if hz and hz not in rig.frequentie_keuzes():
        fouten.append("Kies een frequentie uit de lijst.")
    elif hz and rig.zend_verbod(hz):
        fouten.append("Op CB (27 MHz) zendt AX25Chat niet; kies een amateurfrequentie.")
    t["frequentie"] = hz
    try:
        t["interval"] = int(f.get("interval") or 30)
    except ValueError:
        t["interval"] = 30
    if t["interval"] not in INTERVALLEN:
        t["interval"] = 30
    pad = [x for x in re.split(r"[ ,]+", (f.get("pad") or "").strip().upper()) if x]
    if len(pad) > 2 or not all(radio.ROEPNAAM_RE.match(x) for x in pad):
        fouten.append("Pad: leeg (gebruikelijk), of hoogstens twee digipeaters/nodes, bijv. PD4R-12.")
    t["pad"] = ",".join(pad)
    if fouten:
        return fouten, None
    s = radio.station()
    s["tekstbaken"] = t
    radio.schrijf(radio.STATION_FILE, s)
    waar = rig.mhz(hz) if hz else "de frequentie van Station"
    return [], (f"Tekstbaken opgeslagen: elke {t['interval']} minuten op {waar}."
                + ("" if t["aan"] else " (Het tekstbaken staat uit.)"))


def html_frequentie(huidig):
    """Keuzelijst zoals bij Station, maar met als eerste 'waar Station staat' en zonder CB."""
    keuze = rig.html_frequentie_keuze(huidig or 0)
    keuze = re.sub(r'<option value="0"[^>]*>.*?</option>',
                   f'<option value="0"{" selected" if not huidig else ""}>Waar Station staat (de huidige frequentie)</option>',
                   keuze, count=1, flags=re.S)
    keuze = re.sub(r'<option value="(\d+)"[^>]*>.*?</option>',
                   lambda m: "" if rig.zend_verbod(int(m.group(1)) or None) and m.group(1) != "0" else m.group(0),
                   keuze, flags=re.S)
    return re.sub(r'<optgroup label="[^"]*"></optgroup>', "", keuze)


def html(verborgen, tb=None):
    e = radio.e
    t = instellingen()
    call = tb.chat.mijn_call() if tb else (radio.station().get("roepnaam") or "PD3PAM")
    iv = "".join(f'<option value="{m}"{" selected" if m == t["interval"] else ""}>elke {m} minuten</option>'
                 for m in INTERVALLEN)
    stand, laatst = (tb.stand if tb else "") or ("Tekstbaken staat aan." if t["aan"] else "Tekstbaken staat uit."), ""
    if tb and tb.laatst and tb.laatst_info:
        laatst = (f"<p class='uitleg mono'>Laatste om {time.strftime('%H:%M', time.localtime(tb.laatst))} op "
                  f"{e(rig.mhz(tb.laatst_freq))}: {e(call)}&gt;{BESTEMMING}:{e(tb.laatst_info)}</p>")
    return f"""<section id="tekstbaken"><h2>Tekstbaken</h2><p class="uitleg">Zendt elke zoveel minuten een korte tekst,
zoals nodes en BBS'en doen (bijv. <span class="mono">PD5A-12&gt;ID:PD5A VAN UIT APELDOORN</span>), zodat anderen in hun
monitor zien dat je er bent. Los van het APRS-baken. Niet tijdens een BBS-verbinding. Staat Station op een andere
frequentie, dan gaat de set even naar de gekozen frequentie en daarna terug (met CAT, bij dezelfde snelheid).</p>
<p class="melding {'ok' if t['aan'] and 'aan' in stand else 'let'}" style="margin:0 0 8px">{e(stand)}</p>{laatst}
<form method="post" action="/tekstbaken">{verborgen}
<label><input type="checkbox" name="aan" value="1"{' checked' if t['aan'] else ''} style="width:auto"> Tekstbaken aan</label>
<label>Tekst <small>max. {MAX_TEKENS} tekens; leeg = "{e(standaardtekst(call))}"</small></label>
<input type="text" name="tekst" maxlength="{MAX_TEKENS}" value="{e(t['tekst'])}" placeholder="{e(standaardtekst(call))}">
<label>Frequentie</label>{html_frequentie(t['frequentie'])}
<div class="rij"><div><label>Hoe vaak <small>niet te vaak: het kanaal is van iedereen</small></label><select name="interval">{iv}</select></div>
<div><label>Pad <small>meestal leeg</small></label><input type="text" name="pad" value="{e(t['pad'])}" placeholder="(geen)"></div></div>
<div class="balk"><button type="submit" name="actie" value="opslaan">Opslaan</button>
<button type="submit" name="actie" value="nu" class="licht">Nu zenden</button></div></form></section>"""
