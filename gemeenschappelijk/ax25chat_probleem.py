"""
ax25chat_probleem.py - Status → Probleem melden: de gebruiker beschrijft wat er misging, AX25Chat doet de logboeken
erbij en stuurt het naar de maker. Alleen standaard-Python.

Versturen gaat via de server van de setprofielen (ied.nl, POST /wp-json/setprofielen/v1/probleem). Die mailt het
meteen door naar de maker en bewaart niets. Zo hoeft de gebruiker geen mailprogramma te hebben (een mailto-link kan
geen bijlage meesturen en werkt op veel Windows-PC's niet). Lukt versturen niet (geen internet, bijv. de Pi als
hotspot), dan kan de gebruiker de melding opslaan als bestand of kopiëren en zelf mailen.

Er gaat alleen iets weg na de klik op Versturen. De gebruiker kan vooraf zien wat er meegaat. Er staan geen
wachtwoorden in: de logboeken van AX25Chat, Direwolf en rigctld bevatten die niet, en de instellingen gaan als
samenvatting mee (set, CAT, PTT, frequentie), niet als bestand.
"""

import html
import json
import os
import platform
import re
import time
import urllib.error
import urllib.request

import ax25chat_over as over
import ax25chat_radio as radio
import ax25chat_rig as rig
import ax25chat_setprofielen as setprofielen
import ax25chat_systeem as systeem
from ax25chat_taal import T

e = html.escape

URL = os.environ.get("AX25CHAT_PROBLEEM_URL") or "https://ied.nl/wp-json/setprofielen/v1/probleem"
AGENT = "AX25Chat-probleem (+https://github.com/ieddev/AX25Chat)"
EMAIL = over.EMAIL
# (logboek, titel, laatste n regels). Op de Pi via journalctl, op de PC uit logboek/<naam>.log.
LOGBOEKEN = [("ax25chat-web" if systeem.IS_PI else "ax25chat", "AX25Chat", 400),
             (radio.DW, "Direwolf", 300),
             (radio.RIGD, "rigctld (CAT)", 150)]
MAX_OMSCHRIJVING = 4000
MAX_CONTACT = 120
MAX_BIJLAGE = 240_000                    # tekens; de server weigert boven 300 kB
CONTACT_FILE = os.path.join(systeem.MAP, "probleem.json")      # het eigen e-mailadres, om niet steeds te typen
EMAIL_RE = re.compile(r"^[^@\s<>\"']{1,64}@[^@\s<>\"']{1,180}\.[A-Za-z]{2,}$")


def contact():
    try:
        with open(CONTACT_FILE, encoding="utf-8") as f:
            c = str((json.load(f) or {}).get("contact") or "")
        return c if EMAIL_RE.match(c) else ""
    except (OSError, ValueError, AttributeError):
        return ""


def bewaar_contact(c):
    try:
        os.makedirs(os.path.dirname(CONTACT_FILE), exist_ok=True)
        with open(CONTACT_FILE, "w", encoding="utf-8") as f:
            json.dump({"contact": c}, f)
    except OSError:
        pass


def _staart(tekst, regels):
    lijst = (tekst or "").splitlines()[-regels:]
    return "\n".join(lijst)


def _logboek(naam, regels):
    try:
        return systeem.logboek(naam, regels=regels, met_tijd=True, timeout=10) or ""
    except Exception as fout:                      # bijv. journalctl antwoordt niet
        return f"(logboek ophalen lukte niet: {fout})"


def _samenvatting():
    """Een paar regels over dit systeem en de set, zonder wachtwoorden of adressen."""
    regels = []
    try:
        r = radio.instellingen()
        s = radio.station()
    except Exception as fout:
        return [f"Instellingen lezen lukte niet: {fout}"]
    regels.append(f"Roepnaam: {s.get('roepnaam') or '-'}")
    regels.append(f"Set: {r.get('set_naam') or '-'}")
    cat = r.get("cat_model")
    regels.append("CAT: " + (f"Hamlib-model {cat} op {r.get('cat_poort') or '?'}, {r.get('cat_baud') or '?'} baud"
                             + (f", handshake {r.get('cat_handshake')}" if r.get("cat_handshake") else "")
                             if cat else "geen"))
    regels.append(f"PTT: {r.get('ptt_methode') or '-'}" + (f" op {r.get('ptt_poort')}" if r.get("ptt_poort") else ""))
    regels.append(f"Geluidskaart: {r.get('geluidskaart') or '-'}")
    try:
        regels.append(f"Frequentie: {radio.stand(r)['kort']}")
    except Exception:
        pass
    try:
        regels.append(f"Hamlib: {rig.hamlib_versie() or '-'}")
    except Exception:
        pass
    try:
        regels.append("Diensten: " + ", ".join(f"{d} {radio.dienst_status(d)}" for d, _ in radio.DIENSTEN))
    except Exception:
        pass
    return regels


def verzamel(omschrijving="", met_logboek=True):
    """De hele melding als platte tekst: wat de gebruiker schreef, het systeem, de set en de laatste logregels."""
    kop = [f"AX25Chat probleemmelding, {time.strftime('%Y-%m-%d %H:%M:%S %z')}",
           f"Versie: {setprofielen.versie() or 'onbekend'} · {over.soort_tekst()}",
           f"Systeem: {platform.platform()} · Python {platform.python_version()}"]
    tekst = "\n".join(kop + _samenvatting())
    tekst += "\n\n==== Wat ging er mis ====\n" + ((omschrijving or "").strip() or "(niets ingevuld)") + "\n"
    if met_logboek:
        for naam, titel, n in LOGBOEKEN:
            log = _logboek(naam, n).strip()
            tekst += f"\n==== Logboek {titel} (laatste {n} regels) ====\n{log or '(leeg)'}\n"
        zoek = radio.lees_zoeklog().strip()
        if zoek:
            tekst += f"\n==== Zoeklog (laatste keer Zoek mijn set) ====\n{_staart(zoek, 300)}\n"
    if len(tekst) > MAX_BIJLAGE:                     # te lang: het begin (samenvatting) en het eind (nieuwste) houden
        tekst = tekst[:MAX_BIJLAGE // 3] + "\n\n[... ingekort ...]\n\n" + tekst[-(MAX_BIJLAGE * 2 // 3):]
    return tekst


def controleer(omschrijving, contact_):
    """Geeft een foutmelding of ''."""
    if len((omschrijving or "").strip()) < 5:
        return T("Schrijf eerst kort wat er misging.")
    if len(omschrijving) > MAX_OMSCHRIJVING:
        return T("De beschrijving is te lang (meer dan {0} tekens).", MAX_OMSCHRIJVING)
    if contact_ and (len(contact_) > MAX_CONTACT or not EMAIL_RE.match(contact_)):
        return T("Dat e-mailadres klopt niet. Laat het leeg als je geen antwoord wilt.")
    return ""


def stuur(omschrijving, contact_="", met_logboek=True, timeout=20):
    """Versturen naar de maker (alleen na de klik van de gebruiker). Geeft (gelukt, tekst)."""
    omschrijving = (omschrijving or "").strip()
    contact_ = (contact_ or "").strip()
    fout = controleer(omschrijving, contact_)
    if fout:
        return False, fout
    bewaar_contact(contact_)
    try:
        roepnaam = str(radio.station().get("roepnaam") or "")
    except Exception:
        roepnaam = ""
    body = {"installatie": setprofielen.installatie(), "programma": "AX25Chat", "versie": setprofielen.versie(),
            "platform": setprofielen.platform(), "roepnaam": "" if roepnaam.startswith("N0CALL") else roepnaam,
            "contact": contact_, "omschrijving": omschrijving, "bijlage": verzamel(omschrijving, met_logboek)}
    kop = {"User-Agent": AGENT, "Accept": "application/json", "Content-Type": "application/json"}
    try:
        req = urllib.request.Request(URL, data=json.dumps(body).encode("utf-8"), headers=kop, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            antw = json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as f:
        try:
            reden = setprofielen.van_server(json.loads(f.read().decode("utf-8")).get("fout")).rstrip(".")
        except (OSError, ValueError, AttributeError):
            reden = ""
        if f.code == 404:
            reden = T("de server kent deze melding nog niet")
        return False, (T("Versturen lukte niet ({0}). Sla de melding op als bestand "
                       "en mail die naar {1}.", reden or 'HTTP ' + str(f.code), EMAIL))
    except (OSError, ValueError) as f:
        return False, (T("Versturen lukte niet (geen internet? {0}). Sla de melding op als "
                       "bestand en mail die naar {1}, of probeer het later nog eens.",
            getattr(f, 'reason', f), EMAIL))
    if not isinstance(antw, dict) or not antw.get("ok"):
        return False, T("Versturen lukte niet: ") + (setprofielen.van_server((antw or {}).get("fout")) or T("onverwacht antwoord"))
    return True, setprofielen.van_server(antw.get("uitleg")) or (T("Dank je, je melding is verstuurd naar de maker.") +
                                        (T(" Je krijgt antwoord op {0}.", contact_) if contact_ else ""))


def html_sectie(verborgen, omschrijving="", contact_=None, met_logboek=True, mislukt=False):
    """Het blok Probleem melden op het tabblad Status. Opslaan als bestand en Zelf mailen staan er alleen na een
    mislukte poging (mislukt=True): anders lijkt het of de gebruiker ook nog zelf moet mailen."""
    noodweg = uitleg_nood = ""
    if mislukt:
        noodweg = (T('<a class="knop licht" href="/probleem.txt" download="ax25chat-probleem.txt" id="probleem-bewaar">'
                   'Opslaan als bestand</a>\n<a class="knop licht" href="mailto:{0}" target="_blank" data-extern '
                   'id="probleem-mail">Zelf mailen</a>', e(EMAIL)))
        uitleg_nood = (T('<p class="uitleg">Lukt versturen niet (geen internet, bijvoorbeeld de Pi als hotspot)? Tik op '
                       '<b>Opslaan als bestand</b> en stuur dat bestand later mee in een mail aan {0}, of tik op '
                       '<b>Zelf mailen</b>.</p>', e(EMAIL)))
    return T("""<section id="probleem"><h2>Probleem melden</h2>
<p class="uitleg">Werkt iets niet zoals je verwacht? Schrijf hieronder wat je deed en wat er gebeurde. AX25Chat stuurt
het naar de maker ({0}), samen met de laatste regels van de logboeken. Dat helpt enorm bij het vinden van de
oorzaak. Er staan geen wachtwoorden in. Je hoeft geen mailprogramma te hebben: alleen op Versturen tikken.</p>
<form method="post" action="/probleem" id="probleem-form">{1}
<label for="probleem-tekst">Wat ging er mis?</label>
<textarea id="probleem-tekst" class="veld" name="omschrijving" rows="5" maxlength="{2}" style="font-family:inherit"
 placeholder="Bijvoorbeeld: ik heb een FT-991A. Na wisselen van 2 m naar 20 m zendt hij niet meer.">{3}</textarea>
<label for="probleem-contact">Je e-mailadres (mag leeg, dan kan de maker je niet antwoorden)</label>
<input id="probleem-contact" name="contact" type="email" maxlength="{4}" value="{5}" autocomplete="email">
<label style="display:flex;gap:8px;align-items:center;margin-top:8px;font-weight:normal">
<input type="checkbox" name="logboek" value="1"{6} style="width:auto"> Logboeken meesturen (aanbevolen)</label>
<div class="balk"><button type="submit">{7}</button>
{8}</div>{9}
<details id="probleem-inhoud"><summary>Bekijk wat er meegaat</summary>
<textarea id="probleem-voorbeeld" class="mono" readonly rows="14" style="width:100%;white-space:pre;font-size:12px">Tik om te laden…</textarea>
</details></form>
<script>(function () {{
  var f = document.getElementById('probleem-form'), tekst = document.getElementById('probleem-tekst');
  var bewaar = document.getElementById('probleem-bewaar'), mail = document.getElementById('probleem-mail');
  var inhoud = document.getElementById('probleem-inhoud'), voorbeeld = document.getElementById('probleem-voorbeeld');
  function adres() {{ return '/probleem.txt?omschrijving=' + encodeURIComponent(tekst.value) +
                            (f.logboek.checked ? '' : '&zonder=1'); }}
  function laad() {{ if (!inhoud.open) return; voorbeeld.value = 'Bezig met verzamelen…';
    fetch(adres(), {{credentials: 'same-origin'}}).then(function (r) {{ return r.text(); }})
      .then(function (t) {{ voorbeeld.value = t; }}).catch(function () {{ voorbeeld.value = 'Laden lukte niet.'; }}); }}
  inhoud.addEventListener('toggle', laad);
  f.logboek.addEventListener('change', laad);
  if (bewaar) bewaar.addEventListener('click', function (ev) {{
    var api = window.pywebview && window.pywebview.api;
    if (api && api.bewaar) {{                        // eigen venster op de PC: opslaan via het systeem
      ev.preventDefault();
      fetch(adres(), {{credentials: 'same-origin'}}).then(function (r) {{ return r.text(); }}).then(function (t) {{
        return api.bewaar('ax25chat-probleem.txt', t); }});
    }} else bewaar.href = adres();
  }});
  if (mail) {{
    mail.addEventListener('mousedown', function () {{ maak(); }});
    mail.addEventListener('touchstart', function () {{ maak(); }}, {{passive: true}});
    mail.addEventListener('focus', function () {{ maak(); }});
  }}
  function maak() {{
    mail.href = 'mailto:{0}?subject=' + encodeURIComponent('AX25Chat: probleem') + '&body=' +
      encodeURIComponent('Hallo Gert,\\n\\n' + (tekst.value || 'Wat ging er mis: ') +
        '\\n\\n(Voeg het bestand ax25chat-probleem.txt toe: knop Opslaan als bestand in AX25Chat.)\\n');
  }}
  f.addEventListener('submit', function () {{
    var k = f.querySelector('button[type=submit]'); k.disabled = true; k.textContent = 'Bezig met versturen…';
  }});
}})();</script></section>""",
        e(EMAIL), verborgen, MAX_OMSCHRIJVING, e(omschrijving), MAX_CONTACT,
        e(contact() if contact_ is None else contact_), " checked" if met_logboek else "",
        T("Opnieuw versturen") if mislukt else T("Versturen"), noodweg, uitleg_nood)
