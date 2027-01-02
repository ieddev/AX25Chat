#!/usr/bin/env python3
"""
ax25chat_web.py - webserver van AX25Chat op de Pi.

Open via de wifi-hotspot van de Pi:   http://10.42.0.1
  Chat      (stap 2: berichten lezen en sturen; nu nog een overzicht)
  Kaart     gehoorde stations met een APRS-positie, op de offline kaart
  Radio     station, Zoek mijn set, mijn sets, luistertest, testuitzending   (inloggen: gebruiker beheer)
  Status    diensten, hotspot, bijwerken, log van Direwolf, Pi uitschakelen    (inloggen: gebruiker beheer)

Eenmalig een wachtwoord instellen:
    python3 ax25chat_web.py --wachtwoord

Alleen standaard-Python. De opzet (formulieren, wachtwoord, CSRF) komt uit Noodnet.
"""

import argparse
import base64
import getpass
import hashlib
import hmac
import html
import json
import math
import os
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

import queue

import ax25chat_baken as baken
import ax25chat_tekstbaken as tekstbaken
import ax25chat_bbs as bbs
import ax25chat_bbspagina as bbspagina
import ax25chat_bijwerken as bijwerken
import ax25chat_pcbijwerken as pcbijwerken
import ax25chat_chatpagina as chatpagina
import ax25chat_kaart as kaart
import ax25chat_klok as klok
import ax25chat_kaartpagina as kaartpagina
import ax25chat_locator as locator
import ax25chat_over as over
import ax25chat_probleem as probleem
import ax25chat_radio as radio
import ax25chat_rapportage as rapportage
import ax25chat_setcontrole as setcontrole
import ax25chat_systeem as systeem
import ax25chat_telefoon as telefoon
import ax25chat_wakker as wakker
import rig_https
import ax25chat_taal as taal
from ax25chat_taal import JS, M, T, js

rig = radio.rig
e = html.escape
MAP = radio.MAP
WW_FILE = os.path.join(MAP, "web_wachtwoord.json")
CSRF = secrets.token_urlsafe(24)
ZOEK_LOCK = threading.Lock()
KLAAR = None                               # PC: wordt aangeroepen met het adres zodra de webserver luistert
LOKAAL = False                             # PC zonder thuisnetwerk: alleen bereikbaar vanaf de PC zelf, geen inlog
POORT = 8080
SERVER = None                              # de ThreadingHTTPServer; op een PC opnieuw gestart bij Telefoon aan/uit
HERBIND = threading.Event()                # main(): opnieuw binden in plaats van stoppen
GEBONDEN = threading.Event()               # main(): de nieuwe server luistert weer
TELEFOON_FOUT = ""                         # PC: waarom Bereikbaar vanaf telefoon niet lukte
CHAT = None                                # ax25chat_chat.Chat, gestart in main()
BBS = None                                 # ax25chat_bbs.Sessie (connected mode), gestart in main()
BAKEN = None                               # ax25chat_baken.Baken (APRS-positie), gestart in main()
TEKSTBAKEN = None                          # ax25chat_tekstbaken.TekstBaken (ID-baken), gestart in main()
RAPPORTAGE = None                          # ax25chat_rapportage.Rapportage (PSKReporter, alleen PC), gestart in main()

CSS = """
:root{--bg:#f6f7f9;--kaart:#fff;--tekst:#1b1f24;--zacht:#5b6470;--lijn:#dde1e6;--rood:#b3261e;--rood-z:#fbe9e7;
--groen:#1e7a3a;--groen-z:#e6f4ea;--oranje:#a85d00;--oranje-z:#fff3e0;--blauw:#1d4f91;--blauw-z:#e8eef8;--knop:#1d4f91;
--gevaar:#b3261e;--kop:#1d4f91;color-scheme:light}
@media (prefers-color-scheme:dark){:root:not([data-thema=licht]){--bg:#14171b;--kaart:#1d2126;--tekst:#e8eaed;--zacht:#a0a8b3;--lijn:#30353c;--rood:#f28b82;--rood-z:#3b1d1b;
--groen:#81c995;--groen-z:#16301f;--oranje:#f6ae55;--oranje-z:#3a2a12;--blauw:#8ab4f8;--blauw-z:#1c2a40;--knop:#3d6fb6;--gevaar:#a8322b;
--kop:#173a6b;color-scheme:dark}}
:root[data-thema=donker]{--bg:#14171b;--kaart:#1d2126;--tekst:#e8eaed;--zacht:#a0a8b3;--lijn:#30353c;--rood:#f28b82;--rood-z:#3b1d1b;
--groen:#81c995;--groen-z:#16301f;--oranje:#f6ae55;--oranje-z:#3a2a12;--blauw:#8ab4f8;--blauw-z:#1c2a40;--knop:#3d6fb6;--gevaar:#a8322b;
--kop:#173a6b;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tekst);font:16px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header{background:var(--kop);color:#fff;padding:12px 16px;display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px}
header b{font-size:18px}header>span{opacity:.85;font-size:14px}
header .stand{margin-left:auto;opacity:1;background:rgba(255,255,255,.16);padding:2px 10px;border-radius:999px;
white-space:nowrap;font-variant-numeric:tabular-nums}header .stand b{font-size:15px}header .smal{display:none}
header label.stand{position:relative;display:inline-flex;align-items:center;gap:6px;margin-top:0;margin-bottom:0;font-weight:400;
cursor:pointer}header label.stand:hover{background:rgba(255,255,255,.26)}
header label.stand:focus-within{outline:2px solid #fff;outline-offset:2px}
header .stand .pijl{display:inline-block;border:5px solid transparent;border-top-color:currentColor;border-bottom:0;margin-top:2px}
header .stand.bezig{opacity:.6}
header #freqkeuze{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer;padding:0;border:0;font-size:16px}
@media(max-width:560px){header{padding:10px 12px}header .breed{display:none}header .smal{display:inline}}
nav{display:flex;flex-wrap:wrap;gap:4px;padding:8px 12px;background:var(--kaart);border-bottom:1px solid var(--lijn);position:sticky;top:0;z-index:1100}
nav a{padding:8px 12px;border-radius:8px;color:var(--tekst);text-decoration:none;font-weight:500}nav a.actief{background:var(--blauw-z);color:var(--blauw)}
main{max-width:880px;margin:0 auto;padding:16px}
section{background:var(--kaart);border:1px solid var(--lijn);border-radius:12px;padding:16px;margin-bottom:16px}
h2{margin:0 0 4px;font-size:18px}h3{font-size:16px;margin:12px 0 4px}p.uitleg{margin:0 0 12px;color:var(--zacht);font-size:14px}
label{display:block;font-weight:600;margin:12px 0 4px}label small{font-weight:400;color:var(--zacht)}
input[type=text],input[type=number],input[type=password],input[type=email],select,textarea.veld{width:100%;padding:10px;border:1px solid var(--lijn);border-radius:8px;background:var(--bg);color:var(--tekst);font-size:16px}
.rij{display:grid;grid-template-columns:1fr 1fr;gap:12px}@media(max-width:560px){.rij{grid-template-columns:1fr}}
button,.knop{display:inline-block;padding:10px 18px;border:0;border-radius:8px;background:var(--knop);color:#fff;font-size:16px;font-weight:600;cursor:pointer;text-decoration:none}
button.licht,a.knop.licht{background:transparent;color:var(--blauw);border:1px solid var(--lijn)}button.gevaar{background:var(--gevaar)}
.balk{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px}
.zoekt{display:flex;align-items:center;gap:12px;margin-top:14px}.zoekt[hidden]{display:none}.zoekt .tijd{font-variant-numeric:tabular-nums}
.rondje{flex:none;width:28px;height:28px;border:4px solid var(--lijn);border-top-color:var(--blauw);border-radius:50%;animation:rond 1s linear infinite}@keyframes rond{to{transform:rotate(360deg)}}
.uitslag .kop{font-size:1.1em}.uitslag ol{margin:8px 0;padding-left:22px;line-height:1.6}.melding details{margin-top:8px}
.melding{padding:12px 14px;border-radius:8px;margin-bottom:12px}.ok{background:var(--groen-z);color:var(--groen)}
.fout{background:var(--rood-z);color:var(--rood)}.let{background:var(--oranje-z);color:var(--oranje)}
table{width:100%;border-collapse:collapse;font-size:15px}th,td{text-align:left;padding:8px 6px;border-bottom:1px solid var(--lijn);vertical-align:middle}
th{color:var(--zacht);font-weight:600;font-size:13px}
.punt{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}.p-ok{background:var(--groen)}.p-uit{background:var(--rood)}.p-let{background:var(--oranje)}
.mono{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:13px;word-break:break-all}
pre{background:var(--bg);border:1px solid var(--lijn);border-radius:8px;padding:10px;overflow:auto;max-height:420px;font-size:12.5px;white-space:pre-wrap}
details summary{cursor:pointer;color:var(--blauw);font-weight:600;margin:8px 0}
.stapbalk{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 8px}.stap{padding:6px 12px;border-radius:999px;
border:1px solid var(--lijn);color:var(--tekst);text-decoration:none;font-size:15px}.stap b{display:inline-block;
min-width:1.4em;text-align:center}.stap.nu{background:var(--blauw);border-color:var(--blauw);color:#fff}
.stap.klaar{background:var(--groen-z);color:var(--groen);border-color:transparent}
.werkte,.voorstel{border:2px solid var(--blauw);border-radius:10px;padding:10px 14px;margin-top:12px}
.werkte h3,.voorstel h3{margin:0 0 4px}
html{scroll-padding-top:72px}
nav details.navmenu{position:relative}
nav summary{list-style:none;margin:0;padding:8px 12px;border-radius:8px;color:var(--tekst);font-weight:500;user-select:none}
nav summary::-webkit-details-marker{display:none}
nav summary::after{content:"";display:inline-block;margin-left:7px;border:5px solid transparent;border-top-color:currentColor;
border-bottom:0;vertical-align:2px}
nav summary.actief{background:var(--blauw-z);color:var(--blauw)}nav details[open]>summary{background:var(--lijn)}
nav .menulijst{position:absolute;top:calc(100% + 6px);left:0;min-width:240px;background:var(--kaart);border:1px solid var(--lijn);
border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,.2);padding:6px;z-index:20}
nav .menulijst a{display:block;padding:10px 12px;font-weight:600}nav .menulijst a.sub{padding-left:30px;font-weight:400}
nav .menulijst a:hover,nav .menulijst a:focus{background:var(--blauw-z);color:var(--blauw)}
@media(max-width:560px){nav{padding:8px}nav a,nav summary{padding:8px 10px}nav details.navmenu{position:static}
nav .menulijst{left:8px;right:8px;top:100%;min-width:0}}
.laden p.uitleg{font-style:italic}
nav a.overknop{margin-left:auto}
dialog#over{border:1px solid var(--lijn);border-radius:12px;padding:18px 20px;max-width:min(480px,calc(100vw - 32px));
background:var(--kaart);color:var(--tekst);box-shadow:0 10px 40px rgba(0,0,0,.25)}
dialog#over::backdrop{background:rgba(0,0,0,.35)}
dialog#nieuwversie{border:1px solid var(--lijn);border-radius:12px;padding:18px 20px;max-width:min(440px,calc(100vw - 32px));
background:var(--kaart);color:var(--tekst);box-shadow:0 10px 40px rgba(0,0,0,.25)}
dialog#nieuwversie::backdrop{background:rgba(0,0,0,.35)}
header a.nieuwversie{background:#fff3e0;color:#a85d00;padding:3px 12px;border-radius:999px;white-space:nowrap;
font-size:14px;font-weight:600;text-decoration:none;margin:0 auto}
@media(max-width:960px){header a.nieuwversie{order:5;flex-basis:100%;text-align:center;border-radius:8px;padding:5px 10px;
margin:6px 0 0;white-space:normal}header a.nieuwversie~.stand{margin-left:auto}}
a{color:var(--blauw)}
nav .thema summary{display:flex;align-items:center;gap:6px}nav .thema svg{flex:none}
@media(max-width:560px){nav .thema .breed{display:none}nav .thema summary::after{display:none}}
nav .thema .menulijst{left:auto;right:0;min-width:200px}nav .thema .menulijst a::before{content:"";display:inline-block;width:20px}
nav .thema .menulijst a.gekozen::before{content:"✓"}
nav .thema .menulijst hr{border:0;border-top:1px solid var(--lijn);margin:6px 4px}
nav .thema .menulijst i{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:8px;vertical-align:-1px}
@media(max-width:560px){nav .thema .menulijst{left:auto;right:8px;width:220px}}
table.over{border-collapse:collapse;width:100%}table.over th{text-align:left;font-weight:600;padding:3px 12px 3px 0;
white-space:nowrap;vertical-align:top}table.over td{padding:3px 0}ul.over{margin:0;padding-left:20px}
"""

# Accentkleur (zoals DDAC-Exporter): balk, knoppen, links en gekozen tabblad. Per kleur licht (balk en knoppen,
# accent, accent zacht) en donker (balk, knoppen, accent, accent zacht). Blauw is de standaard en staat al in CSS
# hierboven. Achtergrond, tekst en de kleuren voor goed/fout/let op veranderen niet.
KLEUREN = [("blauw", M("Blauw")), ("groen", M("Groen")), ("oranje", M("Oranje")), ("paars", M("Paars")), ("antraciet", M("Antraciet"))]
KLEUR_WAARDEN = {
    "groen": (("#1e6b45", "#1e6b45", "#e4f2ea"), ("#17402c", "#2c7a52", "#7fd1a3", "#15301f")),
    "oranje": (("#a34e0c", "#a34e0c", "#fcede1"), ("#6b3510", "#a8540f", "#f5a86a", "#3a2414")),
    "paars": (("#5b3ea6", "#5b3ea6", "#efebf8"), ("#35246b", "#6a4fc0", "#b9a6f2", "#272040")),
    "antraciet": (("#3b434d", "#3b434d", "#eceef1"), ("#2a3038", "#56606d", "#c3cad3", "#2a2f36")),
}


# Gekleurde stip in het menu: de kleur van de balk in licht
KLEUR_STIP = {"blauw": "#1d4f91", **{k: v[0][0] for k, v in KLEUR_WAARDEN.items()}}


def _kleur_css():
    licht, donker = "", ""
    for k, ((kop, acc, z), (dkop, dknop, dacc, dz)) in KLEUR_WAARDEN.items():
        licht += f":root[data-kleur={k}]{{--kop:{kop};--knop:{kop};--blauw:{acc};--blauw-z:{z}}}\n"
        d = f"{{--kop:{dkop};--knop:{dknop};--blauw:{dacc};--blauw-z:{dz}}}"
        donker += (f"@media (prefers-color-scheme:dark){{:root[data-kleur={k}]:not([data-thema=licht]){d}}}\n"
                   f":root[data-kleur={k}][data-thema=donker]{d}\n")
    return licht + donker                   # donker na licht en specifieker, zodat donker wint


CSS += _kleur_css()

PAGINAS = [("chat", M("Chat")), ("bbs", M("BBS")), ("kaart", M("Kaart")), ("radio", M("Radio")), ("set", M("Set")), ("status", M("Status"))]
if not systeem.IS_PI:                      # PC: melden aan PSKReporter (de Pi heeft als hotspot geen internet)
    PAGINAS.insert(5, ("rapportage", M("Rapportage")))
# Dropdownmenu's in de balk: (id van het segment, naam, ingesprongen onder Set)
MENU = {"radio": [("station", M("Station"), 0), ("frequenties", M("Mijn frequenties"), 0), ("baken", M("APRS-baken"), 0),
                  ("tekstbaken", M("Tekstbaken"), 0),
                  ("kaarten", M("Kaart"), 0)],
        "set": [("stappen", M("In 5 stappen"), 0), ("set", M("Huidige set"), 0), ("zoek", M("Zoek mijn set"), 0),
                ("setprofielen", M("Setprofielen"), 1), ("sets", M("Mijn sets"), 0), ("luister", M("Luistertest"), 0),
                ("test", M("Testuitzending"), 0), ("handmatig", M("Handmatig instellen"), 0), ("ptt", M("PTT testen"), 1)],
        "status": [("diensten", M("Diensten"), 0), ("hotspot", M("Wifi-hotspot"), 0), ("bijwerken", M("Bijwerken"), 0),
                   ("log", M("Log van Direwolf"), 0), ("pi", M("Raspberry Pi"), 0), ("probleem", M("Probleem melden"), 0)]}
if not systeem.IS_PI:                      # PC: geen hotspot, geen Pi uitzetten; bijwerken gaat anders; wel Telefoon
    MENU["status"] = [x for x in MENU["status"] if x[0] not in ("hotspot", "pi")]
    MENU["status"].insert(1, ("telefoon", M("Telefoon en app"), 0))
    MENU["status"].insert(2, ("wakker", M("Wakker houden"), 0))
# Segmenten waar een melding bij kan staan: alles uit de menu's, plus onderdelen die niet in een menu staan
# (Werkte het? verschijnt alleen na een testuitzending)
SEGMENTEN = {i for lijst in MENU.values() for i, _, _ in lijst} | {"werkte", "deelvraag"}
# Oude links naar de set op het tabblad Radio (/radio#zoek, ook in de app en de handleiding) gaan naar Set
NAAR_SET = [i for i, _, _ in MENU["set"]]

# Voor elke pagina: menu's open/dicht, melding naar het segment waar je op Opslaan tikte, trage delen later laden
PAGINA_JS = JS("""(function () {
  var nav = document.querySelector('nav'), menus = nav.querySelectorAll('details.navmenu');
  var over = document.getElementById('over');
  // Eigen venster op de PC (pywebview): links naar buiten (e-mail, GitHub) via het systeem openen
  document.querySelectorAll('a[data-extern]').forEach(function (a) {
    a.addEventListener('click', function (ev) {
      var api = window.pywebview && window.pywebview.api;
      if (api && api.extern) { ev.preventDefault(); api.extern(a.href); }
    });
  });
  nav.querySelectorAll('[data-over]').forEach(function (a) {
    a.addEventListener('click', function (ev) {
      ev.preventDefault();
      if (over && over.showModal) over.showModal(); else if (over) over.setAttribute('open', '');
    });
  });
  // Licht / Donker / Systeem volgen (menu ◐): meteen toepassen en in een cookie onthouden voor deze browser
  nav.querySelectorAll('[data-thema]').forEach(function (a) {
    a.addEventListener('click', function (ev) {
      ev.preventDefault();
      var t = a.getAttribute('data-thema'), html = document.documentElement;
      if (t === 'systeem') html.removeAttribute('data-thema'); else html.setAttribute('data-thema', t);
      var m = document.querySelector('meta[name=color-scheme]');
      if (m) m.content = t === 'licht' ? 'light' : t === 'donker' ? 'dark' : 'light dark';
      document.cookie = 'ax25chat-thema=' + t + ';path=/;max-age=' + (10 * 365 * 86400) + ';SameSite=Lax';
      nav.querySelectorAll('[data-thema]').forEach(function (b) { b.classList.toggle('gekozen', b === a); });
    });
  });
  // Accentkleur (Blauw, Groen, Oranje, Paars, Antraciet): net zo, in een eigen cookie
  nav.querySelectorAll('[data-kleur]').forEach(function (a) {
    a.addEventListener('click', function (ev) {
      ev.preventDefault();
      var k = a.getAttribute('data-kleur'), html = document.documentElement;
      if (k === 'blauw') html.removeAttribute('data-kleur'); else html.setAttribute('data-kleur', k);
      document.cookie = 'ax25chat-kleur=' + k + ';path=/;max-age=' + (10 * 365 * 86400) + ';SameSite=Lax';
      nav.querySelectorAll('[data-kleur]').forEach(function (b) { b.classList.toggle('gekozen', b === a); });
    });
  });
  // Taal: geldt voor het hele programma, dus opslaan en de pagina opnieuw ophalen
  nav.querySelectorAll('[data-taal]').forEach(function (a) {
    a.addEventListener('click', function (ev) {
      ev.preventDefault();
      fetch('/api/taal', {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                          body: JSON.stringify({taal: a.getAttribute('data-taal')})})
        .then(function (r) { if (!r.ok) throw r.status; location.href = a.href; }).catch(function () {});
    });
  });
  function ruimte() { document.documentElement.style.scrollPaddingTop = (nav.offsetHeight + 8) + 'px'; }
  ruimte(); addEventListener('resize', ruimte);
  function sluit(behalve) { menus.forEach(function (d) { if (d !== behalve) d.open = false; }); }
  menus.forEach(function (d) { d.addEventListener('toggle', function () { if (d.open) sluit(d); }); });
  document.addEventListener('click', function (ev) { if (!ev.target.closest('nav details.navmenu')) sluit(); });
  document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape') sluit(); });
  // Onderdeel openklappen, ook als het in een dichtgeklapt blok zit (PTT testen zit in Handmatig instellen)
  function open(id) {
    var el = id && document.getElementById(id);
    for (var d = el && el.closest('details'); d; d = d.parentElement.closest('details')) d.open = true;
    return el;
  }
  // Scherm van Windows Instellingen openen op de PC (luistertest); de uitslag blijft in beeld
  document.addEventListener('click', function (ev) {
    var k = ev.target.closest('button[data-windows]');
    if (k) {
      kijkTot = Date.now() + 180000;
      var csrf = document.querySelector('input[name=csrf]');
      fetch('/windowsgeluid', {method: 'POST', credentials: 'same-origin',
        body: new URLSearchParams({csrf: csrf ? csrf.value : '', welk: k.getAttribute('data-windows')})})
        .then(function (r) { return r.json(); }).then(function (d) { if (!d.ok) throw 0; })
        .catch(function () { k.textContent = 'Lukte niet: open zelf Instellingen, Systeem, Geluid'; });
    }
  });
  // Audioverbeteringen: de melding volgt de echte stand. Na de knop hierboven een paar minuten lang elke 2 s kijken, en
  // altijd als je terugkomt in dit venster
  var kijkTot = 0;
  function verbetering() {
    document.querySelectorAll('[data-verbetering]').forEach(function (el) {
      fetch('/deel/verbetering?' + el.getAttribute('data-verbetering'), {credentials: 'same-origin'})
        .then(function (r) { if (!r.ok) throw r.status; return r.text(); })
        .then(function (t) {
          var nieuw = document.createElement('div'), oud = el.querySelector('details'); nieuw.innerHTML = t;
          if (oud && oud.open && nieuw.querySelector('details')) nieuw.querySelector('details').open = true;
          if (nieuw.innerHTML !== el.innerHTML) el.innerHTML = nieuw.innerHTML;
        }).catch(function () {});
    });
  }
  if (document.querySelector('[data-verbetering]')) {
    addEventListener('focus', verbetering);
    setInterval(function () { if (Date.now() < kijkTot) verbetering(); }, 2000);
  }
  // Naar een onderdeel springen en er blijven, ook als erboven nog iets geladen wordt (de geluidskaarten kunnen op
  // Windows lang duren). Zodra je zelf scrolt, klikt of typt, laat de pagina je met rust.
  var vast = null, y = 0, hoog = 0, wortel = document.documentElement;
  function houd() { if (vast) { vast.scrollIntoView(); y = scrollY; hoog = wortel.scrollHeight; } }
  function spring(id) {
    vast = open(id) || null; houd();
    return vast;
  }
  ['wheel', 'touchstart', 'pointerdown', 'keydown'].forEach(function (s) {
    addEventListener(s, function () { vast = null; }, {capture: true, passive: true});
  });
  // De schuifbalk slepen geeft geen klik: de pagina is even hoog gebleven en toch verschoven
  addEventListener('scroll', function () {
    if (vast && wortel.scrollHeight === hoog && Math.abs(scrollY - y) > 2) vast = null;
  }, {passive: true});
  if (window.ResizeObserver) new ResizeObserver(houd).observe(document.body);
  addEventListener('load', houd);
  document.querySelectorAll('a[href^="#"]').forEach(function (a) {
    a.addEventListener('click', function () { spring(a.hash.slice(1)); });
  });
  // Link in een popup (Over…, Nieuwe versie): popup dicht. Sta je al op die pagina, dan laadt er niets opnieuw en bleef hij staan
  document.querySelectorAll('a').forEach(function (a) {
    if (!a.closest('dialog') || a.hasAttribute('data-extern')) return;
    a.addEventListener('click', function () {
      var dlg = a.closest('dialog');
      if (dlg.close) dlg.close(); else dlg.removeAttribute('open');
      if (a.pathname === location.pathname) spring(a.hash.slice(1));
    });
  });
  nav.querySelectorAll('.menulijst a').forEach(function (a) {
    a.addEventListener('click', function () { sluit(); if (a.pathname === location.pathname) spring(a.hash.slice(1)); });
  });
  if (location.pathname === '/radio' && NAAR_SET.indexOf(location.hash.slice(1)) >= 0) {
    location.replace('/set' + location.hash); return;
  }
  var bij = document.body.getAttribute('data-bij'), doel = spring(bij || location.hash.slice(1)), m = document.getElementById('meld');
  if (bij && doel) {
    if (m && m.children.length) {
      var h = doel.querySelector('h2');
      if (h) h.after(m); else (doel.querySelector('section') || doel).prepend(m);
    }
    houd();
    if (history.replaceState) history.replaceState(null, '', location.pathname + '#' + bij);
  }
  // Popup 'Nieuwe versie beschikbaar': één keer per sessie; na Later niet opnieuw (tot er weer een nieuwere is).
  // Niet op het tabblad Status, daar staat Bijwerken al.
  function toonNieuweVersie() {
    var dlg = document.getElementById('nieuwversie');
    if (!dlg || location.pathname === '/status') return;
    var kenmerk = dlg.getAttribute('data-kenmerk') || '1';
    try { if (sessionStorage.getItem('ax-nieuwversie-gezien') === kenmerk) return; } catch (x) {}
    function gezien() { try { sessionStorage.setItem('ax-nieuwversie-gezien', kenmerk); } catch (x) {} }
    dlg.addEventListener('close', gezien);
    var bw = dlg.querySelector('[data-bijwerken]');
    if (bw) bw.addEventListener('click', gezien);
    if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', '');
  }
  toonNieuweVersie();
  // Frequentie, mode en snelheid in de balk: live bijwerken als ze wisselen (ook vanuit de app)
  var stand = document.getElementById('stand');
  var keuze = document.getElementById('freqkeuze');
  function zetStand(d) {
    if (d && d.html) stand.innerHTML = d.html;
    if (d && keuze && d.huidig !== undefined && keuze.querySelector('option[value="' + d.huidig + '"]')) keuze.value = String(d.huidig);
  }
  // Keuzelijst over de frequentie in de balk: meteen wisselen (zelfde route als de app), melding bovenaan de pagina
  if (keuze) {
    var vorige = keuze.value;
    function meld(soort, tekst) {
      var m = document.getElementById('meld');
      if (!m) return;
      var el = document.createElement('div');
      el.className = 'melding ' + soort; el.textContent = tekst;
      m.querySelectorAll('.freqmeld').forEach(function (x) { x.remove(); });
      el.classList.add('freqmeld'); m.prepend(el);
      if (soort === 'ok') setTimeout(function () { el.remove(); }, 8000);
    }
    keuze.addEventListener('change', function () {
      if (keuze.value === 'beheer') { keuze.value = vorige; location.href = '/radio#frequenties'; return; }
      var hz = +keuze.value, lbl = keuze.parentNode;
      lbl.classList.add('bezig'); keuze.disabled = true;
      fetch('/api/frequentie', {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                                body: JSON.stringify({hz: hz, bron: 'balk'})})
        .then(function (r) { return r.json(); })
        .then(function (d) {
          if (d.html) zetStand(d);
          if (d.fout && !d.html) { keuze.value = vorige; meld('fout', d.fout); return; }
          vorige = keuze.value;
          var st = d.stand || {};
          if (d.fout) meld('let', d.fout);
          else if (!hz) meld('ok', 'Opgeslagen. Stel de frequentie zelf in op de set.');
          else if (st.luisteren) meld('let', (d.cat ? 'Gewisseld naar ' : 'Opgeslagen: ') + st.kort.replace(/ · [^·]*$/, '') +
                                      '. CB 27 MHz: alleen luisteren, AX25Chat zendt hier niet.' + (d.cat ? '' : ' Zet de set zelf op deze frequentie.'));
          else if (d.cat) meld('ok', 'Gewisseld naar ' + st.kort + '.');
          else meld('let', 'Opgeslagen: ' + st.kort + '. Je set heeft geen CAT: zet hem zelf op deze frequentie.');
        })
        .catch(function () { keuze.value = vorige; meld('fout', 'Wisselen lukte niet: geen verbinding met AX25Chat.'); })
        .then(function () { lbl.classList.remove('bezig'); keuze.disabled = false; });
    });
  }
  if (stand && window.EventSource) {
    var bron = axLive();
    bron.addEventListener('frequentie', function (ev) { zetStand(JSON.parse(ev.data)); });
    bron.addEventListener('open', function () {           // na een onderbreking: misschien iets gemist
      fetch('/api/frequenties').then(function (r) { return r.json(); }).then(zetStand).catch(function () {});
    });
    // Nieuwe versie gevonden terwijl de pagina al openstaat: melding in de balk en de popup meteen tonen.
    // De melding gaat vóór het hele frequentieblok, nooit erin: daar ligt de onzichtbare keuzelijst overheen.
    bron.addEventListener('nieuweversie', function (ev) {
      var d = JSON.parse(ev.data);
      if (d.html && !document.querySelector('header a.nieuwversie'))
        (stand.closest('label.stand') || stand).insertAdjacentHTML('beforebegin', d.html);
      if (d.popup && !document.getElementById('nieuwversie')) {
        document.body.insertAdjacentHTML('beforeend', d.popup);
        toonNieuweVersie();
      }
    });
  }
  // Melding 'Direwolf start nog op / draait niet' (chatpagina): live bijwerken, verdwijnt vanzelf
  var dw = document.getElementById('dwmelding');
  if (dw && window.EventSource) {
    axLive().addEventListener('direwolf', function (ev) {
      var d = JSON.parse(ev.data);
      if (dw.innerHTML !== d.html) dw.innerHTML = d.html;
    });
  }
  // Strook 'menu-instellingen van je set staan niet goed': live na het automatisch controleren; 'Verbergen' onthouden
  var sm = document.getElementById('setmelding');
  function zetSet(h) {
    if (!sm) return;
    sm.innerHTML = h || '';
    var m = sm.querySelector('[data-kenmerk]');
    if (m && localStorage.getItem('ax-setstrook-weg') === m.getAttribute('data-kenmerk')) sm.innerHTML = '';
  }
  if (sm) {
    zetSet(sm.innerHTML);
    if (window.EventSource) axLive().addEventListener('setcontrole', function (ev) { zetSet(JSON.parse(ev.data).html); });
  }
  // Een ander station maakte verbinding met jou: strook op elke pagina, behalve BBS (daar zie je het in de terminal)
  if (window.EventSource && location.pathname !== '/bbs') {
    axLive().addEventListener('gebeld', function (ev) {
      var call = JSON.parse(ev.data).call, m = document.getElementById('meld');
      document.querySelectorAll('.gebeldmeld').forEach(function (x) { x.remove(); });
      if (!call || !m) return;
      var el = document.createElement('div'), a = document.createElement('a');
      el.classList.add('melding', 'let', 'gebeldmeld'); el.setAttribute('role', 'status');
      el.textContent = call + ' heeft verbinding met je gemaakt. ';
      a.href = '/bbs'; a.textContent = 'Openen op het tabblad BBS';
      el.appendChild(a); m.prepend(el);
    });
  }
  document.querySelectorAll('[data-deel]').forEach(function (el) {
    if (el.getAttribute('data-deel') === 'deelstrook' && +localStorage.getItem('ax-deel-later') > Date.now()) return;
    fetch('/deel/' + el.getAttribute('data-deel'), {credentials: 'same-origin'})
      .then(function (r) { if (!r.ok) throw r.status; return r.text(); })
      .then(function (t) {
        el.innerHTML = t; el.style.minHeight = '';
        houd();                                              // het gekozen onderdeel blijft in beeld
      })
      .catch(function () { el.innerHTML = el.hasAttribute('data-stil') ? '' : "<p class='uitleg'>Laden lukte niet. Ververs de pagina.</p>"; });
  });
})();""")
# Pi zonder internettijd: de klok van de telefoon (of laptop) meesturen; de Pi beslist zelf of hij hem gebruikt
KLOK_JS = """<script>(function () {
  try { if (Date.now() - (+sessionStorage.getItem('axKlok') || 0) < 600000) return;
        sessionStorage.setItem('axKlok', Date.now()); } catch (e) {}
  fetch('/api/tijd', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ms: Date.now(), bron: 'telefoon'})}).catch(function () {});
})();</script>"""
STATISCH = {"leaflet/leaflet.js": "application/javascript; charset=utf-8", "leaflet/leaflet.css": "text/css; charset=utf-8"}


# ---------------------------------------------------------------------------
# Wachtwoord (uit Noodnet)
# ---------------------------------------------------------------------------

def wachtwoord_ok(gebruiker, ww):
    data = radio.lees(WW_FILE)
    if not data:
        return False
    try:
        zout = base64.b64decode(data["zout"])
        verwacht = base64.b64decode(data["hash"])
        poging = hashlib.pbkdf2_hmac("sha256", ww.encode(), zout, int(data.get("rondes", 200000)))
        return hmac.compare_digest(poging, verwacht) and gebruiker == data.get("gebruiker", "beheer")
    except Exception:
        return False


# Het wachtwoord controleren (200.000 rondes PBKDF2) kost op een Pi Zero bijna een seconde, en de browser stuurt het
# bij elke pagina en elk formulier opnieuw mee. Een goedgekeurde inlog onthouden we daarom 12 uur, alleen in het
# geheugen en alleen als hash. Wordt het wachtwoord gewijzigd, dan vervalt alles.
INLOG_DUUR = 12 * 3600
_INLOGS = {}


def _ww_stempel():
    try:
        return os.path.getmtime(WW_FILE)
    except OSError:
        return None


def inlog_bekend(kop):
    h = hashlib.sha256(kop.encode()).hexdigest()
    x = _INLOGS.get(h)
    return bool(x and x[0] > time.time() and x[1] == _ww_stempel())


def onthoud_inlog(kop):
    nu = time.time()
    for h in [h for h, x in _INLOGS.items() if x[0] < nu]:
        _INLOGS.pop(h, None)
    if len(_INLOGS) < 50:
        _INLOGS[hashlib.sha256(kop.encode()).hexdigest()] = (nu + INLOG_DUUR, _ww_stempel())


def zet_wachtwoord(w1, w2):
    """Geeft een foutmelding, of '' als het wachtwoord is opgeslagen."""
    if w1 != w2:
        return T("De twee wachtwoorden zijn niet gelijk.")
    if len(w1) < 8:
        return T("Het wachtwoord moet minstens 8 tekens hebben.")
    zout = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", w1.encode(), zout, 200000)
    radio.schrijf(WW_FILE, {"gebruiker": "beheer", "zout": base64.b64encode(zout).decode(),
                            "hash": base64.b64encode(h).decode(), "rondes": 200000})
    try:
        os.chmod(WW_FILE, 0o600)
    except OSError:
        pass
    _INLOGS.clear()
    return ""


def stel_wachtwoord_in():
    print(T("Wachtwoord voor de tabbladen Set, Radio en Status van AX25Chat (gebruiker: beheer)"))
    w1 = getpass.getpass(T("Nieuw wachtwoord: "))
    w2 = getpass.getpass(T("Nog een keer: "))
    fout = zet_wachtwoord(w1, w2)
    if fout:
        sys.exit(fout + T(" Niets gewijzigd."))
    print(T("Opgeslagen in {0}", WW_FILE))


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

def versie():
    for map_ in (MAP, systeem.CODE):          # Pi en Linux-PC: in de map met instellingen; Windows: bij het programma
        try:
            with open(os.path.join(map_, "versie.txt"), encoding="utf-8") as f:
                return f.read().strip()[:40]
        except OSError:
            pass
    return ""


def html_nav(actief):
    uit = ""
    for p, t in ((p, T(t)) for p, t in PAGINAS):
        kl = "actief" if p == actief else ""
        if p in MENU:
            items = "".join(f'<a href="/{p}#{i}"{" class=sub" if sub else ""}>{e(T(n))}</a>' for i, n, sub in MENU[p])
            uit += f'<details class="navmenu"><summary class="{kl}">{t}</summary><div class="menulijst">{items}</div></details>'
        else:
            uit += f'<a href="/{"" if p == "chat" else p}" class="{kl}">{t}</a>'
    gekozen = thema()
    keuzes = "".join(f'<a href="#" data-thema="{k}"{" class=gekozen" if k == gekozen else ""}>{T(n)}</a>' for k, n in THEMAS)
    kl = kleur()
    keuzes += "<hr>" + "".join(f'<a href="#" data-kleur="{k}"{" class=gekozen" if k == kl else ""}>'
                               f'<i style="background:{KLEUR_STIP[k]}"></i>{T(n)}</a>' for k, n in KLEUREN)
    talen = "".join(f'<a href="/{"" if actief == "chat" else actief}" data-taal="{k}" lang="{k}"'
                    f'{" class=gekozen" if k == taal.NU else ""}>{n}</a>' for k, n in taal.TALEN)
    return (uit + T('<a href="#over" class="overknop" data-over="1">Over…</a>'
            '<details class="navmenu thema"><summary title="Licht of donker, en kleur" aria-label="Thema: licht of donker, en kleur">'
            '<svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><circle cx="10" cy="10" r="8" fill="none" '
            'stroke="currentColor" stroke-width="2"/><path d="M10 2a8 8 0 0 1 0 16z" fill="currentColor"/></svg>'
            '<span class="breed">Thema</span></summary>'
            '<div class="menulijst">{0}</div></details>', keuzes)
            + f'<details class="navmenu thema taal"><summary title="Taal / Language / Sprache" '
              f'aria-label="Taal / Language / Sprache"><b>{taal.NU.upper()}</b></summary>'
              f'<div class="menulijst">{talen}</div></details>')


# Licht of donker: per browser (telefoon, laptop, venster op de PC) onthouden in een cookie, zodat de pagina
# meteen goed opent. Standaard volgt AX25Chat het systeem (donkere modus van telefoon of PC).
THEMAS = [("systeem", M("Systeem volgen")), ("licht", M("Licht")), ("donker", M("Donker"))]
VERZOEK = threading.local()                # per verzoek: het thema uit de cookie van de browser


def thema():
    t = getattr(VERZOEK, "thema", "systeem")
    return t if t in ("licht", "donker") else "systeem"


def kleur():
    k = getattr(VERZOEK, "kleur", "blauw")
    return k if k in KLEUR_STIP else "blauw"


def uit_cookie(kop, naam, standaard):
    for deel in (kop or "").split(";"):
        k, _, v = deel.strip().partition("=")
        if k == naam:
            return v.strip()
    return standaard


def thema_uit_cookie(kop):
    return uit_cookie(kop, "ax25chat-thema", "systeem")


def kleur_uit_cookie(kop):
    return uit_cookie(kop, "ax25chat-kleur", "blauw")


def pagina(actief, inhoud, melding="", bij=""):
    """bij = id van het segment (bijv. 'baken'): de melding komt daar te staan en de pagina springt erheen."""
    s = radio.station()
    nav = html_nav(actief)
    bij = bij if bij in SEGMENTEN else ""
    rn = "" if str(s.get("roepnaam")).startswith("N0CALL") else s.get("roepnaam")
    t = thema()
    schema = {"licht": "light", "donker": "dark"}.get(t, "light dark")
    kl = kleur()
    return T("""<!doctype html><html{0}{1}><head><meta charset="utf-8">
<meta name="color-scheme" content="{2}">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>AX25Chat {3}</title>
<style>{4}</style>
<script>window.axLive = function () {{ return window._axLive || (window._axLive = new EventSource('/api/live')); }};</script></head><body data-mij="{3}"{5}>
<header><b>AX25Chat</b><span>{6}{7}</span>{8}
{9}</header>
<nav>{10}</nav><main><div id="meld">{11}</div>{12}</main>{13}{14}
<script>var NAAR_SET = {15};{16}</script>{17}</body></html>""",
        f' lang="{taal.NU}"' + (f' data-thema="{t}"' if t != "systeem" else ''), f' data-kleur="{kl}"' if kl != "blauw" else '',
        schema, e(rn or ''), CSS, f' data-bij="{bij}"' if bij else '',
        e(rn or T('roepnaam nog niet ingesteld')),
        T('<span class=breed> · versie ') + e(versie()) + '</span>' if versie() else '',
        pcbijwerken.html_balk(), html_balkkeuze(), nav, melding, inhoud, over.html_dialoog(versie()),
        pcbijwerken.html_popup(), json.dumps(NAAR_SET), js(PAGINA_JS), KLOK_JS if systeem.IS_PI else '')


def html_balkkeuze():
    """Frequentie · mode · snelheid rechtsboven in de balk. Een onzichtbare keuzelijst ligt eroverheen: tikken opent de
    lijst (voorkeuzelijst en Mijn frequenties) en een keuze wisselt meteen, net als Radio → Station → Opslaan.
    Alleen op de PC (Linux en Windows); de Pi houdt de gewone balk."""
    if systeem.IS_PI:                       # alleen op de PC; op de Pi wissel je met de app of via Radio
        return T('<span class="stand" id="stand" title="Frequentie, mode en snelheid">{0}</span>', radio.html_stand())
    opties, _ = rig.html_frequentie_opties(radio.station().get("frequentie") or 0,
                                         balk=T('<option value="beheer">Frequenties beheren…</option>'))
    return (T('<label class="stand" title="Frequentie, mode en snelheid. Klik om een andere frequentie te kiezen.">'
            '<span id="stand">{0}</span><span class="pijl" aria-hidden="true"></span>'
            '<select id="freqkeuze" aria-label="Frequentie kiezen">{1}</select></label>',
        radio.html_stand(), opties))


def meldingen(ok=None, fouten=(), let=()):
    uit = f'<div class="melding ok">{e(ok)}</div>' if ok else ""
    uit += "".join(f'<div class="melding let">{e(x)}</div>' for x in let)
    return uit + "".join(f'<div class="melding fout">{e(f)}</div>' for f in fouten)


def verborgen():
    return f'<input type="hidden" name="csrf" value="{CSRF}">'


def html_chat():
    s, r = radio.station(), radio.instellingen()
    rn = s.get("roepnaam", "")
    klaar = not rn.startswith("N0CALL") and r.get("geluidskaart")
    stap = ("" if klaar else
            T("<div class='melding let'>Nog niet ingesteld: vul op <a href='/radio#station'>Radio</a> je roepnaam in en "
            "gebruik op <a href='/set#zoek'>Set</a> <b>Zoek mijn set</b>.</div>"))
    stap += f"<div id='dwmelding'>{html_direwolf()}</div>"
    stap += f"<div id='setmelding'>{_setstrook()}</div>"
    if klaar:                       # werkt de set al een poosje? Vragen om te delen (los opgehaald: kan even duren)
        stap += "<div data-deel='deelstrook' data-stil=''></div>"
    return chatpagina.html(stap)


# ---------------------------------------------------------------------------
# Melding 'Direwolf draait niet' op de chatpagina, live bijgewerkt
# ---------------------------------------------------------------------------
#
# Direwolf komt soms pas na een poosje op (eerst rigctld en de set, op Windows soms een keer opnieuw starten).
# Daarom: de eerste minuut na het starten van AX25Chat een oranje 'start nog op', pas daarna rood. Een draad
# kijkt elke paar seconden en stuurt bij een verandering het event 'direwolf' over /api/live, zodat de melding
# vanzelf verdwijnt (of verschijnt) zonder dat de pagina ververst hoeft te worden.

GESTART = time.time()
DW_GEDULD = 60          # seconden na het starten van AX25Chat waarin Direwolf mag opstarten


def html_direwolf():
    """Melding over Direwolf voor de chatpagina; leeg als Direwolf draait."""
    st = radio.dienst_status(radio.DW)
    if st in ("active", "onbekend", "niet nodig"):
        return ""
    if st in ("activating", "reloading") or time.time() - GESTART < DW_GEDULD:
        return (T("<div class='melding let'>Direwolf start nog op. Deze melding verdwijnt vanzelf zodra Direwolf "
                "draait.</div>"))
    return (T("<div class='melding fout'>Direwolf draait niet: er wordt niets verzonden of ontvangen. "
            "Zie tabblad Status.</div>"))


def bewaak_direwolf():
    vorige = None
    while True:
        time.sleep(3 if not systeem.IS_PI else 5)
        with CHAT.llock:
            iemand = bool(CHAT.luisteraars)
        if not iemand:                       # niemand kijkt: niets na te vragen (scheelt systemctl op de Pi)
            vorige = None
            continue
        try:
            h = html_direwolf()
        except Exception:
            continue
        if h != vorige:
            vorige = h
            CHAT._meld("direwolf", {"html": h})


def _setstrook():
    try:
        return radio.html_setstrook()
    except Exception:
        return ""


def bewaak_setcontrole():
    """Set controleren zonder dat iemand erom vraagt: kort na het starten, na elke andere set of instelling, en
    zolang de webpagina open is af en toe opnieuw (radio.automatisch_controleren). De strook op de chatpagina komt
    en gaat live mee."""
    time.sleep(20)
    vorige = None
    while True:
        try:
            with CHAT.llock:
                iemand = bool(CHAT.luisteraars)
            weg = bool(BAKEN and BAKEN.weg)                 # set staat even op de APRS-frequentie: niet storen
            if not weg and radio.dienst_status(radio.RIGD) == "active" and time.time() - GESTART > 30:
                uit = radio.automatisch_controleren(iemand_kijkt=iemand)
                if uit is not None:
                    h = _setstrook()
                    if h != vorige:                         # alleen in Laatste acties als er iets veranderde
                        rig.log(T("Set gecontroleerd: ") + setcontrole.samenvatting(uit))
                        vorige = h
                    CHAT._meld("setcontrole", {"html": h})
        except Exception as fout:
            print(f"Set controleren lukte niet: {fout}", flush=True)
        time.sleep(20)


def html_status(**probleem_velden):
    """probleem_velden: wat de gebruiker in Probleem melden had ingevuld (terug na een mislukte poging)."""
    melden = probleem.html_sectie(verborgen(), **probleem_velden)
    rijen = ""
    for d, titel in radio.DIENSTEN:
        st = radio.dienst_status(d)
        kl = "p-ok" if st == "active" else ("p-let" if st in ("activating", "reloading") else "p-uit")
        if st == "niet nodig":
            kl = "p-ok"
        tekst = {"active": T("draait"), "inactive": T("staat uit"), "failed": T("GESTOPT MET FOUT"), "activating": T("start op..."),
                 "niet nodig": T("niet nodig (geen CAT)") if d == radio.RIGD else T("wacht op instellingen (tabblad Set)")}.get(st, st)
        knop = "" if d == "ax25chat-web" else (
            T("<form method='post' action='/herstart' style='margin:0'>{0}<input type='hidden' name='dienst' "
            "value='{1}'><button class='licht' type='submit'>Herstart</button></form>", verborgen(), e(d)))
        rijen += f"<tr><td><span class='punt {kl}'></span>{e(T(titel))}</td><td>{e(tekst)}</td><td style='text-align:right'>{knop}</td></tr>"
    laden = radio.LADEN.format
    if not systeem.IS_PI:
        return T("""<section id="diensten"><h2>Diensten</h2><table>{0}</table>
{1}</section>
{2}
{3}
{4}
<section id="log"><h2>Log van Direwolf</h2>{5}</section>
{6}""",
            rijen, laden(deel="setkort", tekst=T("De set wordt uitgelezen…"), hoog=40),
            telefoon.html_sectie(verborgen(), POORT, bool(radio.lees(WW_FILE)), not LOKAAL, TELEFOON_FOUT),
            wakker.html_sectie(verborgen()), pcbijwerken.html_sectie(verborgen()),
            laden(deel="log", tekst=T("Het log wordt opgehaald…"), hoog=200), melden)
    h = radio.hotspot_status()
    hotspot = (T("<p><span class='punt {0}'></span><b>{1}</b>"
               "{2}</p>"
               "<div class='rij'><div><label>Netwerknaam</label><div class='mono'>{3}</div></div>"
               "<div><label>Wachtwoord</label><div class='mono'>{4}</div></div></div>"
               "<p class='uitleg' style='margin-top:10px'>Adres: http://10.42.0.1 · Android meldt \"geen internet\": "
               "kies <i>Verbonden blijven</i>.</p>",
        'p-ok' if h['aan'] else 'p-let', T('Hotspot aan') if h['aan'] else T('Hotspot uit'),
        ' · ' + str(h['clients']) + T(' apparaat/apparaten verbonden') if h['aan'] else T(' (de Pi gebruikt een ander netwerk)'),
        e(h['ssid'] or '-'), e(h['wachtwoord'] or '-')))
    return T("""<section id="diensten"><h2>Diensten</h2><table>{0}</table>
{1}</section>
<section id="hotspot"><h2>Wifi-hotspot</h2>{2}</section>
{3}
<section id="log"><h2>Log van Direwolf</h2>{4}</section>
<section id="pi"><h2>Raspberry Pi</h2><p><b>Klok:</b> {5} · {6}</p>
<p class="uitleg">Haal nooit zomaar de stroom eraf: dan kan de SD-kaart beschadigen.
Schakel de Pi hier uit en wacht tot het groene lampje niet meer knippert (± 20 seconden).</p>
<form method="post" action="/pi" class="balk" style="margin-top:0">{7}
<button type="submit" name="actie" value="uit" class="gevaar" onclick="return confirm('Pi uitschakelen?')">Pi uitschakelen</button>
<button type="submit" name="actie" value="herstart" class="licht" onclick="return confirm('Pi herstarten? Duurt ongeveer 2 minuten.')">Pi herstarten</button></form></section>
{8}""",
        rijen, laden(deel="setkort", tekst=T("De set wordt uitgelezen…"), hoog=40), hotspot,
        bijwerken.html_sectie(verborgen()),
        laden(deel="log", tekst=T("Het log wordt opgehaald…"), hoog=200), e(klok.beschrijving()[0]),
        e(klok.beschrijving()[1]), verborgen(), melden)


def html_log():
    log = systeem.logboek(radio.DW, regels=40).strip()
    log = log.replace("<0x0d><0x0a>", "\n").replace("<0x0d>", "\n").replace("<0x0a>", "\n")   # regeleinden in banners
    return f"<pre>{e(log or T('(geen logregels)'))}</pre>"


# Trage delen van Radio en Status: de pagina haalt ze los op (GET /deel/<naam>), zodat hij zelf meteen verschijnt
DELEN = {"set": lambda: radio.html_set_live(), "deelstrook": radio.html_deelstrook, "gehoord": radio.html_gehoord, "log": html_log,
         "setkort": lambda: "<table>" + radio.html_set_kort() + "</table>"}


def station_opslaan(f):
    """Station opslaan (webpagina of app) en de set en Direwolf erop zetten. Geeft (fouten, meldingen)."""
    fouten, s2 = radio.verwerk_station(f)
    if fouten:
        return fouten, []
    r = radio.instellingen()
    mis = radio.pas_toe(r, s2["roepnaam"], met_rig=False) if r.get("geluidskaart") else []
    if rig.cat_actief(r) and rig.doelfrequentie():
        mis += rig.zet_set(r)
    STAND_WEK.set()
    return [], mis


def frequenties():
    """Voor de app: de huidige frequentie en de keuzes (voorkeuzelijst en Mijn frequenties)."""
    eigen = {x["hz"]: x for x in rig.eigen_frequenties()}
    keuzes = [{"hz": 0, "tekst": T("Zelf instellen op de set"), "eigen": False}]
    for hz in rig.frequentie_keuzes():
        if hz in eigen:
            keuzes.append({"hz": hz, "tekst": rig.eigen_tekst(eigen[hz]), "eigen": True})
        elif not any(k["hz"] == hz for k in keuzes):
            x = rig.instelling(hz)
            tekst = rig.eigen_tekst(x) if x else rig.mhz(hz) + (" (APRS)" if hz == rig.aprs_freq() else "")
            keuzes.append({"hz": hz, "tekst": tekst, "eigen": False})
    keuzes.sort(key=lambda k: (not k["eigen"], k["hz"]) if k["hz"] else (False, -1))
    s = radio.station()
    st = radio.stand()
    return {"huidig": s.get("frequentie") or 0, "tekst": rig.mhz(s.get("frequentie")), "keuzes": keuzes,
            "cat": st["cat"], "stand": st, "kort": st["kort"], "html": radio.html_stand(st)}


STAND_WEK = threading.Event()               # meteen kijken (na Opslaan), niet pas na een paar seconden


def volg_stand(interval=3):
    """Houdt frequentie, mode en snelheid in de gaten (webpagina, app, BBS-lijst, met de hand in station.json) en
    meldt een wijziging live aan de balk van de webpagina en de app. Kost alleen het lezen van twee kleine bestanden."""
    def lus():
        vorige = None
        while True:
            try:
                st = radio.stand()
                if vorige is not None and st != vorige and CHAT:
                    CHAT._meld("frequentie", frequenties())
                vorige = st
            except Exception:
                pass
            STAND_WEK.wait(interval)
            STAND_WEK.clear()
    threading.Thread(target=lus, daemon=True, name="balk").start()


def stations_kaart(sinds=0):
    """Voor de kaart: stations met een APRS-positie, stations met alleen een locator (uit hun baken of zelf
    ingevuld) en gehoorde roepnamen zonder positie (om er een locator bij in te vullen).
    Op de kaart gaat een echte APRS-positie altijd voor een locator."""
    stations = CHAT.opslag.stations(sinds)
    gehoord, zelf = CHAT.opslag.gehoord(), locator.handmatig(radio.station())
    locs = []
    for call, loc in zelf.items():
        locs.append(dict(locator.info(loc), call=call, bron="handmatig", tekst="", tijd=gehoord.get(call)))
    for r in CHAT.opslag.locators(sinds):
        if r["call"] not in zelf and locator.info(r["locator"]):
            locs.append(dict(locator.info(r["locator"]), call=r["call"], bron="baken", tekst=r["tekst"],
                             tijd=max(r["tijd"], gehoord.get(r["call"]) or 0)))
    bekend = {x["call"] for x in stations} | {x["call"] for x in locs}
    grens = time.time() - 86400
    zonder = sorted((c for c, t in gehoord.items() if t > grens and c not in bekend and not CHAT.is_mij(c)),
                    key=lambda c: -gehoord[c])[:50]
    return {"nu": time.time(), "stations": stations, "locators": locs, "zonder": zonder}


def km_tussen(a, b):
    """Afstand in km over de aarde (ook goed voor HF-afstanden van duizenden km)."""
    la1, la2 = math.radians(a["lat"]), math.radians(b["lat"])
    d = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin(math.radians(b["lon"] - a["lon"]) / 2) ** 2
    return 6371 * 2 * math.asin(min(1, math.sqrt(d)))


def onlangs_gehoord(uren=24):
    """Lijst 'Onlangs gehoord': elke roepnaam die de Pi hoorde, met hoe (rechtstreeks of via welke digipeater),
    hoe vaak, op welke frequentie en, als de positie bekend is, hoe ver weg (bij alleen een locator: ongeveer)."""
    sinds = time.time() - uren * 3600
    k = stations_kaart(time.time() - 7 * 86400)
    pos = {s["call"]: (s, False) for s in k["locators"]}
    pos.update({s["call"]: (s, True) for s in k["stations"]})
    mij = eigen_positie()
    uit = []
    for g in CHAT.opslag.gehoord_lijst(sinds):
        if CHAT.is_mij(g["call"]):
            continue
        p, precies = pos.get(g["call"], (None, False))
        if p:
            g.update(lat=p["lat"], lon=p["lon"], precies=precies, symbool=p.get("symbool"),
                     locator=None if precies else p.get("locator"))
            if mij:
                g["km"] = round(km_tussen(mij, p), 1)
        uit.append(g)
    return {"nu": time.time(), "uren": uren, "mij": mij, "gehoord": uit}


def eigen_positie():
    """Mijn positie voor de kaart: van de GPS of de vaste positie van het baken (ook als het baken uit staat)."""
    b = baken.instellingen()
    pos = None
    if BAKEN:
        try:
            pos = BAKEN.positie(b)
        except Exception:
            pos = None
    if not pos and b.get("lat") is not None and b.get("lon") is not None:
        pos = {"lat": b["lat"], "lon": b["lon"]}
    if not pos:
        return None
    return {"lat": round(pos["lat"], 5), "lon": round(pos["lon"], 5), "symbool": "/" + (b.get("symbool") or ">")}


def pi_actie(actie):
    if actie not in ("uit", "herstart") or not systeem.kan("uitzetten"):
        return None

    def later():
        time.sleep(2)
        systeem.pi_uitzetten(actie)
    threading.Thread(target=later, daemon=True).start()
    if actie == "uit":
        return pagina("status", bij="pi", melding=meldingen(ok=T("De Pi wordt uitgeschakeld. Wacht tot het groene lampje niet meer knippert "
                                             "(ongeveer 20 seconden); daarna mag de stroom eraf.")))
    return pagina("status", bij="pi", melding=meldingen(ok=T("De Pi wordt herstart. Over ongeveer 2 minuten is alles weer actief; verbind "
                                         "dan opnieuw met de hotspot.")))


# ---------------------------------------------------------------------------
# Webserver
# ---------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server_version = "AX25Chat/1"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    def _auth(self):
        if LOKAAL or (not systeem.IS_PI and self.client_address[0] in ("127.0.0.1", "::1")):
            return True                    # PC: wie op de PC zelf zit, hoeft niet in te loggen
        kop = self.headers.get("Authorization", "")
        if kop.startswith("Basic "):
            if inlog_bekend(kop):
                return True
            try:
                g, w = base64.b64decode(kop[6:]).decode().split(":", 1)
                if wachtwoord_ok(g, w):
                    onthoud_inlog(kop)
                    return True
            except Exception:
                pass
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="AX25Chat", charset="UTF-8"')
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(T("Inloggen vereist (gebruiker: beheer).").encode())
        return False

    def _stuur(self, data, code=200, soort="text/html; charset=utf-8"):
        if isinstance(data, str):
            data = data.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", soort)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.end_headers()
        self.wfile.write(data)

    def _bestand(self, pad, soort, bewaar):
        try:
            with open(pad, "rb") as f:
                data = f.read()
        except OSError:
            return self._stuur(T("Niet gevonden"), 404, "text/plain; charset=utf-8")
        self.send_response(200)
        self.send_header("Content-Type", soort)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", f"max-age={bewaar}")
        self.end_headers()
        self.wfile.write(data)

    def _terug(self, waar, melding="", bij=""):
        """Terug naar de pagina; met bij komt de melding bij dat segment te staan."""
        q = "&".join(x for x in (("m=" + quote(melding)) if melding else "", ("bij=" + bij) if bij else "") if x)
        self.send_response(303)
        self.send_header("Location", waar + ("?" + q if q else ""))
        self.end_headers()

    def do_GET(self):
        VERZOEK.thema = thema_uit_cookie(self.headers.get("Cookie"))
        VERZOEK.kleur = kleur_uit_cookie(self.headers.get("Cookie"))
        url = urlparse(self.path)
        pad = url.path.strip("/")
        m = parse_qs(url.query).get("m", [""])[0]
        bij = parse_qs(url.query).get("bij", [""])[0]
        meld = ""
        if m.startswith("fout:"):
            meld = meldingen(fouten=[m[5:]])
        elif m.startswith("ok:"):
            meld = meldingen(ok=m[3:])
        if pad in ("", "chat"):
            return self._stuur(pagina("chat", html_chat(), meld))
        if pad == "bbs":
            return self._stuur(pagina("bbs", bbspagina.html(meld)))
        if pad == "kaart":
            return self._stuur(pagina("kaart", kaartpagina.html_pagina(kaart.voor_kaart()), meld))
        if pad.startswith("tegels/"):
            delen = pad.split("/")
            bestand = kaart.tegel_pad(*delen[1:4]) if len(delen) == 4 else None
            if not bestand:
                return self._stuur(b"", 404, "text/plain")
            return self._bestand(bestand, "image/png", 86400)
        if pad in STATISCH:
            return self._bestand(os.path.join(systeem.CODE, pad), STATISCH[pad], 86400)
        if pad.startswith("api/"):
            return self._api_get(pad[4:], parse_qs(url.query))
        if pad == "status.json":                      # voor de webapp (stap 3)
            s, r = radio.station(), radio.instellingen()
            return self._stuur(json.dumps({"roepnaam": s.get("roepnaam"), "frequentie": rig.doelfrequentie(),
                                           "set": r.get("set_naam"), "direwolf": radio.dienst_status(radio.DW)}),
                               soort="application/json; charset=utf-8")
        if pad == "zoekstand.json":                   # tijdens Zoek mijn set: wat hij nu probeert
            return self._stuur(json.dumps(rig.ZOEKSTAND), soort="application/json; charset=utf-8")
        if pad not in ("radio", "set", "status", "rapportage", "bijwerken", "bijwerken.json", "zoeklog.txt",
                       "probleem.txt") and not pad.startswith("deel/"):
            return self._stuur(T("Niet gevonden"), 404, "text/plain; charset=utf-8")
        if pad == "deel/deelstrook":              # strook op de chatpagina (die is ook zonder inloggen open)
            try:
                return self._stuur(radio.html_deelstrook())
            except Exception:
                return self._stuur("")
        if not self._auth():
            return
        if pad == "deel/verbetering":                # Windows: staan Audioverbeteringen aan bij deze geluidskaarten?
            return self._stuur(radio.html_verbetering(parse_qs(url.query).get("kaart", [])[:8]))
        if pad.startswith("deel/"):
            maak = DELEN.get(pad[5:])
            if not maak:
                return self._stuur(T("Niet gevonden"), 404, "text/plain; charset=utf-8")
            try:
                return self._stuur(maak())
            except Exception as fout:                  # bijv. journalctl of de set antwoordt niet op tijd
                return self._stuur(T("<div class='melding fout'>Ophalen lukte niet: {0}</div>", e(str(fout))))
        if pad == "zoeklog.txt":                      # Set → Zoek mijn set → Opslaan
            tekst = radio.lees_zoeklog()
            if not tekst:
                return self._stuur(T("Nog geen zoeklog: tik eerst op Zoek mijn set."), 404, "text/plain; charset=utf-8")
            data = tekst.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="zoeklog.txt"')
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if pad == "probleem.txt":                     # Status → Probleem melden → Opslaan als bestand / Bekijk
            q = parse_qs(url.query)
            tekst = probleem.verzamel(q.get("omschrijving", [""])[0][:probleem.MAX_OMSCHRIJVING],
                                      met_logboek=not q.get("zonder"))
            data = tekst.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="ax25chat-probleem.txt"')
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if pad == "bijwerken":
            return self._stuur(pagina("status", bijwerken.html_voortgang(), meld))
        if pad == "bijwerken.json":
            return self._stuur(bijwerken.als_json(), soort="application/json; charset=utf-8")
        if pad == "radio":
            return self._stuur(pagina("radio", radio.html_radio(verborgen()), meld, bij))
        if pad == "rapportage":
            return self._stuur(pagina("rapportage", rapportage.html(verborgen(), RAPPORTAGE), meld))
        if pad == "set":
            stap = bij if bij in ("zoek", "luister", "test") else ""          # de stap waar de melding bij hoort
            return self._stuur(pagina("set", radio.html_setpagina(verborgen(), stap=stap), meld, bij))
        return self._stuur(pagina("status", html_status(), meld, bij))

    def _formulier(self):
        lengte = min(int(self.headers.get("Content-Length", 0) or 0), 100000)
        ruw = self.rfile.read(lengte).decode("utf-8", "replace")
        return {k: v[-1] for k, v in parse_qs(ruw, keep_blank_values=True).items()}

    def _json(self, data, code=200):
        return self._stuur(json.dumps(data, ensure_ascii=False), code, "application/json; charset=utf-8")

    def _api_get(self, pad, q):
        if pad == "kaart":
            return self._json(dict(kaart.voor_kaart(), download=kaart.stand_json()))
        if CHAT is None:
            return self._json({"fout": T("chat niet gestart")}, 503)
        if pad == "berichten":
            try:
                sinds = float(q.get("sinds", ["0"])[0])
            except ValueError:
                sinds = 0
            nu = time.time()
            return self._json({"nu": nu, "mij": CHAT.mijn_call(), "toestel": systeem.TOESTEL,
                               "berichten": CHAT.opslag.lijst(sinds)})
        if pad == "monitor":
            return self._json(CHAT.opslag.monitor(200))
        if pad == "frequenties":
            return self._json(frequenties())
        if pad == "stations":
            try:
                sinds = float(q.get("sinds", ["0"])[0])
            except ValueError:
                sinds = 0
            return self._json(dict(stations_kaart(sinds), mij=eigen_positie()))
        if pad == "gehoord":
            try:
                uren = max(1, min(168, float(q.get("uren", ["24"])[0])))
            except ValueError:
                uren = 24
            return self._json(onlangs_gehoord(uren))
        if pad == "live":
            return self._live()
        if pad == "bbs" and BBS:
            return self._json(BBS.overzicht())
        if pad == "bbslog":                        # één sessielog als tekst; met download=1 als bestand
            naam = q.get("naam", [""])[0]
            bestand = bbs.log_pad(naam)
            if not bestand:
                return self._json({"fout": T("Dat sessielog is er niet (meer).")}, 404)
            with open(bestand, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            if q.get("download", [""])[0]:
                self.send_header("Content-Disposition", f'attachment; filename="{naam}"')
            self.end_headers()
            self.wfile.write(data)
            return None
        return self._json({"fout": "onbekend"}, 404)

    def _live(self):
        """Server-sent events: elk nieuw of gewijzigd bericht en elk gehoord frame, zodra het er is."""
        rij = queue.Queue(maxsize=500)

        def nieuw(soort, data):
            try:
                rij.put_nowait((soort, data))
            except queue.Full:
                pass
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        CHAT.luister(nieuw)
        try:
            self.wfile.write(b"retry: 3000\n\n")
            try:                             # meteen de stand van Direwolf (ook na een onderbreking)
                self.wfile.write(("event: direwolf\ndata: " + json.dumps({"html": html_direwolf()}) + "\n\n").encode())
            except Exception:
                pass
            if BBS:                          # en of er nu iemand met je verbonden is (strook op elke pagina, melding in de app)
                nieuw("gebeld", {"call": BBS.tegen if BBS.inkomend else ""})
            self.wfile.flush()
            while True:
                try:
                    soort, data = rij.get(timeout=20)
                    regel = f"event: {soort}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
                except queue.Empty:
                    regel = ": hartslag\n\n"
                self.wfile.write(regel.encode("utf-8"))
                self.wfile.flush()
        except (OSError, ValueError):
            pass
        finally:
            CHAT.stop_luisteren(nieuw)

    def _api_post(self, pad):
        # Alleen JSON: een formulier van een andere website kan dat niet sturen (geen CSRF nodig)
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._json({"fout": T("alleen JSON")}, 415)
        if CHAT is None:
            return self._json({"fout": T("chat niet gestart")}, 503)
        lengte = min(int(self.headers.get("Content-Length", 0) or 0), 20000)
        try:
            d = json.loads(self.rfile.read(lengte).decode("utf-8") or "{}")
        except ValueError:
            return self._json({"fout": T("ongeldige JSON")}, 400)
        if pad == "berichten":
            fouten, uit = CHAT.verstuur(str(d.get("aan", "")), str(d.get("tekst", "")))
            return self._json({"fouten": fouten, "berichten": uit}, 400 if fouten else 200)
        if pad == "taal":                          # menu Taal in de balk: nl, en of de, voor het hele programma
            ok = taal.kies(d.get("taal"))
            return self._json({"ok": ok, "taal": taal.NU}, 200 if ok else 400)
        if pad == "wis":
            return self._json({"ok": CHAT.wis(d.get("gesprek"))})
        if pad == "tijd":                          # klok van de telefoon: zet de Pi gelijk als die geen internettijd heeft
            uit = klok.van_telefoon(d.get("ms"), "app" if d.get("bron") == "app" else "telefoon")
            if uit.get("gezet") and BAKEN:
                BAKEN.klok_verzet()
            return self._json(uit, 400 if uit.get("reden") == "ongeldig" else 200)
        if pad == "positie":                       # GPS van de telefoon (Android-app), voor het baken en de kaart
            fout = baken.telefoon_positie(d)
            return self._json({"fout": fout} if fout else {"ok": True, "bron": baken.instellingen().get("bron")},
                              400 if fout else 200)
        if pad == "frequentie":                    # frequentie wisselen uit de app (Mijn frequenties)
            if BAKEN and BAKEN.weg:
                return self._json({"fout": T("Het APRS-baken zendt net. Probeer het over een paar seconden opnieuw.")})
            if d.get("bron") == "balk" and BBS and BBS.stand != "verbroken":     # alleen de balk op de PC; app ongewijzigd
                return self._json({"fout": T("Je bent verbonden met {0}. Verbreek eerst de verbinding "
                                           "(tabblad BBS) en wissel dan van frequentie.",
                    BBS.tegen or T('een BBS'))})
            s = radio.station()
            f = {"roepnaam": s.get("roepnaam", ""), "frequentie": str(d.get("hz") or 0), "pad": s.get("pad") or ""}
            if d.get("bron") == "balk":     # mode op Automatisch: zonder eigen mode volgt hij de band (2 m FM-D, HF USB-D)
                f["mode"] = ""
            fouten, mis = station_opslaan(f)
            if fouten:
                return self._json({"fout": "; ".join(fouten)})
            uit = frequenties()
            if mis:
                uit["fout"] = T("Opgeslagen, maar ") + "; ".join(mis)
            return self._json(uit)
        if pad == "locator":                       # locator per station zelf invullen of weghalen (tabblad Kaart)
            s = radio.station()
            fout = locator.zet_handmatig(s, d.get("call"), d.get("locator"))
            if fout:
                return self._json({"fout": fout}, 400)
            radio.schrijf(radio.STATION_FILE, s)
            CHAT._meld("locator", {"call": str(d.get("call") or "").upper()})
            return self._json({"ok": True, "handmatig": locator.handmatig(s)})
        if pad == "bbs" and BBS:
            return self._api_bbs(d)
        if pad in ("opnieuw", "stop"):
            try:
                return self._json({"ok": (CHAT.opnieuw if pad == "opnieuw" else CHAT.stop)(int(d.get("id")))})
            except (TypeError, ValueError):
                return self._json({"fout": T("ongeldig id")}, 400)
        return self._json({"fout": "onbekend"}, 404)

    def _api_bbs(self, d):
        actie = d.get("actie")
        if actie in ("toevoegen", "weg"):
            if actie == "weg":
                try:
                    hz = int(d["hz"]) if d.get("hz") is not None else None
                except (TypeError, ValueError):
                    hz = None
                bbs.haal_weg(str(d.get("call", "")), hz)
                fouten = []
            else:
                fouten, _ = bbs.voeg_toe(d.get("call"), d.get("hz"), d.get("naam"), d.get("na"), d.get("post"),
                                         d.get("via"))
            if fouten:
                return self._json({"fout": "; ".join(fouten)})
            CHAT._meld("bbslijst", bbs.lijst())
            return self._json({"ok": True, "lijst": bbs.lijst()})
        if actie == "verbind":
            try:
                hz = int(d.get("hz") or 0)
            except (TypeError, ValueError):
                hz = 0
            call, via, fout = bbs.splits_doel(d.get("call"))       # handmatig mag 'PD4R-12 via PD0ABC'
            x = bbs.zoek(call, hz) or {}
            if x and not via:                                       # uit de lijst: het via-pad dat erbij bewaard is
                via = x["via"]
            if not fout:
                fout = BBS.verbind(call, hz, via=via, na=bbs.na_commandos(x.get("na")), post=x.get("post"))
            if not fout and d.get("onthoud") and call not in [x["call"] for x in bbs.lijst()]:
                if not bbs.voeg_toe(call, 0, "", via=via)[0]:         # nieuwe roepnaam: in de keuzelijst bewaren
                    CHAT._meld("bbslijst", bbs.lijst())
        elif actie == "stuur":
            fout = BBS.stuur(d.get("tekst"))
        elif actie == "verbreek":
            fout = BBS.verbreek()
        elif actie == "wis":
            fout = BBS.wis() or ""
        elif actie == "bericht":
            fout = BBS.schrijf_bericht(d.get("soort"), d.get("aan"), d.get("onderwerp"), d.get("tekst"))
        elif actie == "herverbinden":
            bbs.zet_herverbinden(bool(d.get("aan")))
            CHAT._meld("bbsopnieuw", bbs.herverbinden_aan())
            fout = ""
        elif actie == "gebeld":
            fout = BBS.zet_gebeld(bool(d.get("aan")), d.get("welkom"))
            if not fout:
                CHAT._meld("bbsgebeld", BBS.gebeld_info())
        elif actie == "logweg":
            if d.get("naam") == BBS.lognaam:
                fout = T("Dit log hoort bij de verbinding van nu; verbreek eerst.")
            else:
                bbs.log_weg(d.get("naam"))
                CHAT._meld("bbslogs", {"logs": bbs.logs(), "nu": BBS.lognaam})
                fout = ""
        else:
            return self._json({"fout": T("onbekende actie")}, 400)
        return self._json({"fout": fout} if fout else {"ok": True})

    def do_POST(self):
        VERZOEK.thema = thema_uit_cookie(self.headers.get("Cookie"))
        VERZOEK.kleur = kleur_uit_cookie(self.headers.get("Cookie"))
        pad = urlparse(self.path).path.strip("/")
        if pad.startswith("api/"):
            return self._api_post(pad[4:])
        if not self._auth():
            return
        f = self._formulier()
        if not hmac.compare_digest(f.get("csrf", ""), CSRF):
            return self._terug("/radio", T("fout:Formulier verlopen, probeer het opnieuw."))
        pad = urlparse(self.path).path.strip("/")
        s = radio.station()
        if pad == "station":
            fouten, mis = station_opslaan(f)
            if fouten:
                return self._stuur(pagina("radio", radio.html_radio(verborgen()), meldingen(fouten=fouten), "station"))
            return self._terug("/radio", (T("fout:") + "; ".join(mis)) if mis else T("ok:Station opgeslagen."), "station")
        if pad == "baken":
            if f.get("actie") == "zoek":
                gevonden = baken.zoek_gps()
                if not gevonden:
                    return self._terug("/radio", T("fout:Geen GPS gevonden. Zit hij in de USB, en is het een GPS met NMEA (bijv. u-blox)?"), "baken")
                b = baken.instellingen()
                b.update(gps_poort=gevonden, bron="gps")
                s["baken"] = b
                radio.schrijf(radio.STATION_FILE, s)
                return self._terug("/radio", T("ok:GPS gevonden: ") + radio.usb.korte_naam(gevonden) + T(". Zet het baken aan en sla op."), "baken")
            fouten, melding = baken.verwerk(f)
            if fouten:
                return self._terug("/radio", T("fout:") + "; ".join(fouten), "baken")
            if f.get("actie") == "nu" and BAKEN:
                info = BAKEN.nu()
                melding = (T("Baken verzonden: ") + info) if info else BAKEN.stand
                return self._terug("/radio", (T("ok:") if info else T("fout:")) + melding, "baken")
            return self._terug("/radio", T("ok:") + melding, "baken")
        if pad == "rapportage":
            fouten, melding = rapportage.verwerk(f)
            if not fouten and RAPPORTAGE:
                RAPPORTAGE.stand = ""                # meteen de nieuwe stand, niet de oude melding
            return self._terug("/rapportage", (T("fout:") + "; ".join(fouten)) if fouten else (T("ok:") + melding))
        if pad == "tekstbaken":
            fouten, melding = tekstbaken.verwerk(f)
            if fouten:
                return self._terug("/radio", T("fout:") + "; ".join(fouten), "tekstbaken")
            if f.get("actie") == "nu" and TEKSTBAKEN:
                info = TEKSTBAKEN.nu()
                return self._terug("/radio", (T("ok:Tekstbaken verzonden: ") + info) if info else (T("fout:") + TEKSTBAKEN.stand),
                                   "tekstbaken")
            return self._terug("/radio", T("ok:") + melding, "tekstbaken")
        if pad == "kaartbron":
            fout = kaart.zet_kaartbron(f.get("kaartbron", ""))
            return self._terug("/radio", (T("fout:") + fout) if fout else T("ok:Opgeslagen. Open het tabblad Kaart om het te zien."),
                               "kaarten")
        if pad == "kaart":
            fout = kaart.start_download(f.get("plaats"), f.get("straal"), f.get("zoom"), _vaste_positie())
            return self._terug("/radio", (T("fout:") + fout) if fout else T("ok:Download gestart. Dit duurt een paar minuten."), "kaarten")
        if pad == "frequentie":
            fouten, melding = radio.verwerk_eigen(f)
            return self._terug("/radio", (T("fout:") + "; ".join(fouten)) if fouten else T("ok:") + melding, "frequenties")
        if pad == "set_zoek":
            if not ZOEK_LOCK.acquire(blocking=False):
                return self._terug("/set", T("fout:Er wordt al gezocht; wacht even."), "zoek")
            try:
                vs, meld = radio.zoek_mijn_set(s["roepnaam"], versie())
            finally:
                ZOEK_LOCK.release()
            zonder_cat = not any(v["ptt_methode"] == "CAT" for v in vs)      # dan het zoeklog meteen open
            return self._stuur(pagina("set", radio.html_setpagina(verborgen(), voorstellen=radio.html_voorstellen(vs, meld, verborgen()),
                                                                  zoeklog_open=zonder_cat, kaarten=[v.get("geluidskaart") for v in vs], stap="gebruik" if vs else "zoek"),
                                      bij="zoek"))
        if pad == "setprofielen":
            gelukt, melding = radio.verwerk_setprofielen(f)
            return self._terug("/set", (T("ok:") if gelukt else T("fout:")) + melding, "setprofielen")
        if pad == "set_kies":
            fouten, let = radio.kies_voorstel(f)
            if fouten:
                return self._stuur(pagina("set", radio.html_setpagina(verborgen()), meldingen(fouten=fouten, let=let), "zoek"))
            return self._terug("/set", T("ok:Set ingesteld en bewaard. Stap 3: doe de luistertest (komt er geluid van de set "
                                       "binnen?), of ga meteen door naar de testuitzending."), "luister")
        if pad == "profiel":
            actie, naam = f.get("actie"), f.get("naam", "")
            if actie == "gebruik":
                fouten, let = radio.gebruik_profiel(naam)
                return self._stuur(pagina("set", radio.html_setpagina(verborgen()),
                                          meldingen(ok=None if fouten else T("{0} in gebruik.", naam), fouten=fouten, let=let), "sets"))
            if actie == "weg":
                radio.verwijder_profiel(naam)
                return self._terug("/set", T("ok:Profiel verwijderd."), "sets")
            fout = radio.bewaar_profiel(naam, radio.instellingen())
            if not fout:
                r = radio.instellingen()
                r["set_naam"] = naam.strip()[:40]
                radio.schrijf(radio.RADIO_FILE, r)
            return self._terug("/set", (T("fout:") + fout) if fout else T("ok:Profiel bewaard."), "sets")
        if pad == "radio":
            fouten, r = radio.verwerk_handmatig(f)
            if fouten:
                return self._stuur(pagina("set", radio.html_setpagina(verborgen()), meldingen(fouten=fouten), "handmatig"))
            mis = radio.pas_toe(r)
            return self._terug("/set", (T("fout:Opgeslagen, maar ") + "; ".join(mis)) if mis else T("ok:Opgeslagen; Direwolf is herstart."),
                               "handmatig")
        if pad == "setprofiel_delen":
            gelukt, melding = radio.verwerk_delen(f)
            return self._terug("/set", (T("ok:") if gelukt else T("fout:")) + melding,
                               "deelvraag" if f.get("plek") == "deelvraag" else "test")
        if pad == "luistertest":
            if f.get("niveau_ontvang") not in (None, ""):     # schuif bij de luistertest: eerst opslaan
                radio.bewaar_niveaus({"niveau_ontvang": f.get("niveau_ontvang")})
            uitslag = radio.luistertest()
            if uitslag and uitslag[0] == "ok":          # geluid komt goed binnen: door naar stap 4
                return self._stuur(pagina("set", radio.html_setpagina(verborgen(), luister=uitslag, stap="test"),
                                          meldingen(ok=T("Luistertest goed. Stap 4: doe nu een testuitzending om te zien of "
                                                       "de set goed reageert.")), "test"))
            return self._stuur(pagina("set", radio.html_setpagina(verborgen(), luister=uitslag, stap="luister"), bij="luister"))
        if pad == "radiotest":
            uitslag = radio.verwerk_test(s["roepnaam"], f)
            werkte = radio.DELEN_PLEK in uitslag                  # testuitzending gelukt: door naar stap 5
            return self._stuur(pagina("set", radio.html_setpagina(verborgen(), test=uitslag, stap="werkte" if werkte else "test"),
                                      bij="werkte" if werkte else "test"))
        if pad == "windowsgeluid":                    # knop 'Geluid in Windows openen' (fetch, de pagina blijft staan)
            gelukt = radio.wingeluid.open_scherm(f.get("welk"), radio.instellingen().get("geluidskaart") or "")
            return self._json({"ok": gelukt})
        if pad == "ptttest":
            uitslag = radio.ptt_test(s["roepnaam"], f.get("soort"), f.get("akkoord") == "1")
            return self._stuur(pagina("set", radio.html_setpagina(verborgen(), ptt=uitslag), bij="ptt"))
        if pad == "set_controle":
            uit = radio.controleer_set()
            CHAT._meld("setcontrole", {"html": _setstrook()})        # strook op Chat meteen mee
            rig.log(T("Set gecontroleerd: ") + setcontrole.samenvatting(uit))
            return self._stuur(pagina("set", radio.html_setpagina(verborgen(), controle=uit), bij="set"))
        if pad == "set_nu":
            meld = rig.zet_set(radio.instellingen())
            rig.log(T("Set ingesteld via de webpagina") + (": " + "; ".join(meld) if meld else ""))
            return self._terug("/set", (T("fout:") + "; ".join(meld)) if meld else T("ok:Set ingesteld."), "set")
        if pad == "herstart":
            ok, fout = radio.dienst("restart", f.get("dienst", ""))
            return self._terug("/status", T("ok:Dienst herstart.") if ok else T("fout:Herstart lukte niet: ") + fout, "diensten")
        if pad == "bijwerken" and systeem.kan("bijwerken_wifi"):
            uit = bijwerken.verwerk(f, verborgen())
            if uit[0] == "naar":
                return self._terug(uit[1], uit[2], "bijwerken" if uit[1] == "/status" else "")
            return self._stuur(pagina("status", uit[1]))
        if pad == "bijwerken_pc" and not systeem.IS_PI:
            soort, tekst = pcbijwerken.verwerk(f)
            if f.get("stap") == "bijwerken" and soort == "ok":
                wacht = T("""<script>setTimeout(function kijk(){fetch('/status.json').then(function(r){if(r.ok)
location.href='/status#bijwerken';else setTimeout(kijk,2000)}).catch(function(){setTimeout(kijk,2000)})},5000)</script>""")
                return self._stuur(pagina("status", meldingen(ok=tekst) + wacht))
            return self._terug("/status", (soort + ":" + tekst) if tekst else "", "bijwerken")
        if pad == "telefoon" and not systeem.IS_PI:
            return self._terug("/status", telefoon_actie(f), "telefoon")
        if pad == "wakker" and not systeem.IS_PI:
            return self._terug("/status", wakker.actie(f, log=lambda t: print(t, flush=True)), "wakker")
        if pad == "probleem":
            tekst, adres, met = f.get("omschrijving", ""), f.get("contact", "").strip(), f.get("logboek") == "1"
            gelukt, uitleg = probleem.stuur(tekst, adres, met)
            if gelukt:
                if f.get("terug") == "set":           # vanaf het zoeklog (Set → Zoek mijn set)
                    return self._terug("/set", T("ok:") + uitleg, "zoek")
                return self._terug("/status", T("ok:") + uitleg, "probleem")
            return self._stuur(pagina("status", html_status(omschrijving=tekst, contact_=adres, met_logboek=met,
                                                                  mislukt=not probleem.controleer(tekst.strip(), adres)),
                                      meldingen(fouten=[uitleg]), "probleem"))
        if pad == "pi":
            uit = pi_actie(f.get("actie", ""))
            return self._stuur(uit) if uit else self._terug("/status", T("fout:Ongeldige opdracht."), "pi")
        self._stuur(T("Niet gevonden"), 404, "text/plain; charset=utf-8")


def telefoon_actie(f):
    """POST /telefoon (PC): Bereikbaar vanaf telefoon aan/uit, wachtwoord. Geeft de melding voor de pagina."""
    actie = f.get("actie", "")
    w1, w2 = f.get("ww1", ""), f.get("ww2", "")
    firewall = ""
    if actie == "wachtwoord" or (w1 or w2):
        fout = zet_wachtwoord(w1, w2)
        if fout:
            return T("fout:") + fout
        if actie == "wachtwoord":
            return T("ok:Wachtwoord opgeslagen.")
    if actie == "aan":
        if not radio.lees(WW_FILE):
            return T("fout:Kies eerst een wachtwoord (minstens 8 tekens).")
        telefoon.zet(True)
        firewall = telefoon.firewall_open(POORT)       # Windows: één keer de firewallregel (vraagt toestemming)
    elif actie == "uit":
        telefoon.zet(False)
    else:
        return T("fout:Onbekende opdracht.")
    herbind()
    if actie == "uit":
        return T("ok:Uit. AX25Chat is nu alleen nog op deze PC te zien.")
    if TELEFOON_FOUT:
        return T("fout:") + TELEFOON_FOUT
    return T("ok:Aan. AX25Chat is nu ook bereikbaar vanaf je telefoon.") + (T(" Let op: ") + firewall if firewall else "")


def herbind(wacht=5):
    """PC: de webserver opnieuw laten luisteren (alleen op de PC, of ook op het thuisnetwerk). Wacht tot dat klaar
    is, zodat de browser na het antwoord meteen de nieuwe server vindt."""
    if SERVER is None:
        return
    GEBONDEN.clear()
    HERBIND.set()
    SERVER.shutdown()                      # serve_forever() in main() stopt; main() bindt opnieuw
    GEBONDEN.wait(wacht)


def _maak_server():
    """PC: (server, lokaal). Lukt luisteren op het thuisnetwerk niet, dan alleen op de PC, met een melding."""
    global TELEFOON_FOUT
    TELEFOON_FOUT = ""
    if systeem.IS_PI:
        return ThreadingHTTPServer(("0.0.0.0", POORT), Handler), False
    wil = telefoon.aan()
    if wil and not radio.lees(WW_FILE):
        TELEFOON_FOUT = T("Bereikbaar vanaf telefoon staat aan, maar er is nog geen wachtwoord. Kies er een hieronder.")
        wil = False
    if wil:
        try:
            return ThreadingHTTPServer(("0.0.0.0", POORT), Handler), False
        except OSError as fout:
            TELEFOON_FOUT = T("Luisteren op het thuisnetwerk lukte niet ({0}). AX25Chat is nu alleen op de PC te zien.", fout)
            print("Let op: " + TELEFOON_FOUT, flush=True)
    return ThreadingHTTPServer(("127.0.0.1", POORT), Handler), True


def _vaste_positie():
    b = baken.instellingen()
    return (b["lat"], b["lon"]) if b.get("lat") is not None and b.get("lon") is not None else None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--poort", type=int, default=80 if systeem.IS_PI else 8080)
    ap.add_argument("--wachtwoord", action="store_true", help="wachtwoord instellen of wijzigen")
    ap.add_argument("--thuisnetwerk", action="store_true",
                    help="PC: zet 'Bereikbaar vanaf telefoon' aan (tabblad Status; Radio en Status met wachtwoord)")
    args = ap.parse_args(argv)
    rig_https.install()                         # Windows: verlopen certificaten in de Windows-opslag overslaan
    if args.wachtwoord:
        return stel_wachtwoord_in()
    global LOKAAL, POORT, SERVER
    POORT = args.poort
    if args.thuisnetwerk and not systeem.IS_PI:   # oude startoptie: zet Bereikbaar vanaf telefoon aan (blijft bewaard)
        telefoon.zet(True)
    if (systeem.IS_PI or args.thuisnetwerk) and not radio.lees(WW_FILE):
        sys.exit("Stel eerst een wachtwoord in:  python3 ax25chat_web.py --wachtwoord")
    if not systeem.IS_PI:                       # PC: Direwolf en rigctld zelf starten (op de Pi doet systemd dat)
        import atexit
        import signal
        if threading.current_thread() is threading.main_thread():   # (in het venster draait de server in een draad)
            signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # afsluiten: Direwolf en rigctld ook stoppen
        print(f"Instellingen en logboek: {MAP}", flush=True)
        for fout in systeem.start_diensten():
            print("Let op: " + fout, flush=True)
        atexit.register(systeem.stop_diensten)
        wakker.start(log=lambda t: print(t, flush=True))   # laptop: geen slaapstand zolang AX25Chat draait
        atexit.register(wakker.stop)
        radio.usb.win_vooraf()                  # Windows: USB-apparaten alvast opvragen (duurt even)
    rig.start_bewaker(radio.instellingen, lambda t: print("Set: " + t, flush=True))
    global CHAT
    import ax25chat_chat
    CHAT = ax25chat_chat.open_chat(MAP, radio.station, log=lambda t: print(t, flush=True),
                                   met_cat=lambda: bool(rig.cat_actief(radio.instellingen())), aprs_freq=rig.aprs_freq)
    r = radio.instellingen()
    if r.get("geluidskaart") and (not radio.direwolf_met_agw() or radio.aioc_op_dtr(r)):     # oudere direwolf.conf
        print("direwolf.conf bijwerken (AGW-poort 8000, AX.25 v2.0 voor BBS'en, AIOC)", flush=True)
        radio.pas_toe(r, met_rig=False)
    volg_stand()
    global BBS
    BBS = bbs.Sessie(radio.station, CHAT._meld, log=lambda t: print(t, flush=True), bezet=lambda: bool(BAKEN and BAKEN.weg))
    global BAKEN
    BAKEN = baken.Baken(CHAT, log=lambda t: print(t, flush=True),
                        verbonden=lambda: BBS.tegen if BBS.stand != "verbroken" else "")
    radio.NA_EIGEN.append(lambda verborgen: baken.html(verborgen, BAKEN))
    global TEKSTBAKEN
    TEKSTBAKEN = tekstbaken.TekstBaken(CHAT, BAKEN, log=lambda t: print(t, flush=True),
                                       verbonden=lambda: BBS.tegen if BBS.stand != "verbroken" else "")
    radio.NA_EIGEN.append(lambda verborgen: tekstbaken.html(verborgen, TEKSTBAKEN))
    global RAPPORTAGE
    if rapportage.kan_hier():
        RAPPORTAGE = rapportage.Rapportage(CHAT, mijn_positie=eigen_positie,
                                           software=lambda: ("AX25Chat " + versie()).strip(),
                                           log=lambda t: print(t, flush=True))
    radio.NA_EIGEN.append(lambda verborgen: kaart.html_beheer(verborgen, _vaste_positie()))
    SERVER, LOKAAL = _maak_server()
    if LOKAAL:
        print(f"AX25Chat op http://localhost:{args.poort}", flush=True)
    else:
        print(f"AX25Chat op http://0.0.0.0:{args.poort}" +
              "".join(f"  (telefoon/app: {ip}:{args.poort})" for ip in ([] if systeem.IS_PI else telefoon.adressen())),
              flush=True)
    threading.Thread(target=bewaak_direwolf, daemon=True).start()
    threading.Thread(target=bewaak_setcontrole, daemon=True, name="setcontrole").start()
    threading.Thread(target=radio.setprofielen.bewaak_wachtend, daemon=True, name="delen").start()
    if not systeem.IS_PI:
        pcbijwerken.BIJ_NIEUW.append(lambda h: CHAT._meld("nieuweversie", {"html": h, "popup": pcbijwerken.html_popup()}))   # live in de balk
        pcbijwerken.start_automatisch()          # bovenin melden als er een nieuwe versie is
    if KLAAR:
        KLAAR(f"http://localhost:{args.poort}/")
    try:
        while True:
            SERVER.serve_forever()
            SERVER.server_close()
            if not HERBIND.is_set():
                break
            HERBIND.clear()                      # Telefoon aan/uit: opnieuw luisteren, nu op het andere adres
            try:
                SERVER, LOKAAL = _maak_server()
            except OSError as fout:
                print(f"Opnieuw luisteren lukte niet: {fout}", flush=True)
                break
            finally:
                GEBONDEN.set()
            print(f"AX25Chat nu {'alleen op deze PC' if LOKAAL else 'ook op het thuisnetwerk'} (poort {args.poort})",
                  flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        if not systeem.IS_PI:
            systeem.stop_diensten()
            wakker.stop()


if __name__ == "__main__":
    main()
