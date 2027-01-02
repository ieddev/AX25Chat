"""
ax25chat_over.py - het venster "Over AX25Chat" (knop Over in de menubalk): naam, versie, makers, contact,
licentie en de onderdelen van anderen die AX25Chat gebruikt. Alleen standaard-Python.
De Android-app toont hetzelfde (android/.../Over.kt); tests/test_over.py controleert dat ze gelijk blijven.
"""

import html

import ax25chat_systeem as systeem
from ax25chat_taal import M, T

e = html.escape

NAAM = "AX25Chat"
OMSCHRIJVING = M("Packet-radio chatstation: chat, CQ, APRS-berichten en BBS'en via Direwolf.")
MAKERS = M("Gert de Haan (PD3PAM) en Claude.AI")
EMAIL = "ieddev@gmail.com"
GITHUB = "https://github.com/ieddev/AX25Chat"
# Adres van de PayPal-pagina voor een vrijwillige bijdrage. Leeg = geen regel in Over.
DONATIE = "https://www.paypal.biz/ieddev"
DONATIE_TEKST = M("Een bijdrage is welkom, maar hoeft niet. AX25Chat blijft gratis.")
LICENTIE = "EUPL-1.2 (European Union Public Licence)"
# (naam, wat het doet, licentie, waar)
ONDERDELEN = [
    ("Direwolf", M("softwaremodem en TNC"), "GPLv2", "https://github.com/wb2osz/direwolf"),
    ("Hamlib", M("CAT-besturing van de set (rigctl, rigctld)"), "LGPL", "https://github.com/Hamlib/Hamlib"),
    ("Leaflet", M("kaart"), "BSD-2", "https://leafletjs.com"),
    ("PDOK / Kadaster", "BRT-Achtergrondkaart", "CC BY 4.0", "https://www.pdok.nl"),
    ("OpenStreetMap", M("online kaart buiten Nederland"), "ODbL", "https://www.openstreetmap.org/copyright"),
]


def soort_tekst():
    if systeem.IS_PI:
        return "Raspberry Pi"
    import sys
    if sys.platform == "win32":
        return "Windows"
    return T("Linux-PC")


def html_dialoog(versie=""):
    """De popup (een <dialog>) die de knop Over in de menubalk opent."""
    onderdelen = "".join(f'<li><a href="{e(url)}" target="_blank" rel="noopener" data-extern>{e(n)}</a>: {e(T(wat))} ({e(lic)})</li>'
                         for n, wat, lic, url in ONDERDELEN)
    donatie = T('''<tr><th>Doneren</th><td><a href="{0}" target="_blank" rel="noopener" data-extern>Doneren via PayPal</a><br>{1}</td></tr>
''', e(DONATIE), e(T(DONATIE_TEKST))) if DONATIE else ""
    return T("""<dialog id="over" aria-labelledby="over_titel"><form method="dialog">
<h2 id="over_titel" style="margin:0 0 2px">{0}</h2>
<p class="uitleg" style="margin:0 0 10px">{1}</p>
<table class="over"><tr><th>Versie</th><td>{2} · {3}</td></tr>
<tr><th>Gemaakt door</th><td>{4}</td></tr>
<tr><th>Contact</th><td><a href="mailto:{5}" target="_blank" data-extern>{5}</a></td></tr>
<tr><th>Broncode</th><td><a href="{6}" target="_blank" rel="noopener" data-extern>{7}</a></td></tr>
{10}<tr><th>Licentie</th><td>{8}</td></tr></table>
<p style="margin:12px 0 4px"><b>Met dank aan</b></p><ul class="over">{9}</ul>
<div class="balk" style="margin-top:12px"><button type="submit">Sluiten</button>
<a class="knop licht" href="/status#probleem">Probleem melden…</a></div></form></dialog>""",
        e(NAAM), e(T(OMSCHRIJVING)), e(versie or T("onbekend")), e(soort_tekst()), e(T(MAKERS)), e(EMAIL),
        e(GITHUB), e(GITHUB.replace("https://", "")), e(LICENTIE), onderdelen, donatie)
