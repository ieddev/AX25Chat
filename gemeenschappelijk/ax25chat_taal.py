"""
ax25chat_taal.py - AX25Chat in het Nederlands, Engels en Duits.

De Nederlandse tekst staat gewoon in de code en is meteen de sleutel. De vertalingen staan per taal in één bestand:
taal/en.json en taal/de.json, elk {"Nederlandse tekst": "vertaling"}.

  T("Kies een frequentie uit de lijst.")            de tekst in de gekozen taal
  T("Set naar {0}...", rig.mhz(hz))                 met waarden; {0}, {1} zoals bij str.format (dus {{ voor een {)
  T("<h2>Kaart</h2><p>Nog <b>geen</b> kaart.</p>")  HTML: elk stukje tekst tussen de blokken wordt los opgezocht, hier
                                                    'Kaart' en 'Nog <b>geen</b> kaart.'. Ook title, placeholder, alt en
                                                    aria-label, en de teksten in <script> en onclick.
  M("Lichte modus")                                 alleen merken: voor lijsten die al bij het laden gemaakt worden.
                                                    Bij het tonen staat er dan T(naam).
  JS("...")                                         hetzelfde voor een heel JavaScript-blok; tonen met taal.js(naam).

In JavaScript worden teksten tussen aanhalingstekens vertaald. Eén los woord in kleine letters ('uit', 'net') kan ook een
waarde zijn en blijft staan, behalve met /*T*/ ervoor.

Niet vertaald: commando's voor nodes en BBS'en, wat er over de radio gaat, en de logboeken (die leest de maker).
Ontbreekt een vertaling, dan blijft de Nederlandse tekst staan; tests/test_taal.py keurt dat af.

De taal geldt voor het hele programma (niet per browser), want meldingen van de achtergrond, zoals de stand van het
baken, worden ook al gemaakt als er niemand kijkt.
"""

import functools
import json
import locale
import os
import re
import sys

import ax25chat_systeem as systeem

TALEN = [("nl", "Nederlands"), ("en", "English"), ("de", "Deutsch")]
MAP = os.path.join(systeem.CODE, "taal")
FILE = os.path.join(systeem.MAP, "taal.json")


def _lees(pad):
    try:
        with open(pad, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


TEKSTEN = {"nl": {}, **{t: _lees(os.path.join(MAP, t + ".json")) for t, _ in TALEN if t != "nl"}}


def systeemtaal():
    """De taal van Windows of Linux als AX25Chat die spreekt, anders Engels."""
    if sys.platform == "win32":
        try:
            import ctypes
            code = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
        except (OSError, AttributeError):
            code = ""
    else:
        code = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    return code[:2].lower() if code[:2].lower() in TEKSTEN else "en"


def beginwaarde():
    """De gekozen taal. Nog niets gekozen: Nederlands op de Pi en voor wie AX25Chat al gebruikte (die kreeg altijd
    Nederlands), en bij een nieuwe installatie op een PC de taal van het systeem."""
    for gekozen in (os.environ.get("AX25CHAT_TAAL"), _lees(FILE).get("taal")):      # de eerste is voor de tests
        if gekozen in TEKSTEN:
            return gekozen
    if systeem.IS_PI or os.path.exists(os.path.join(systeem.MAP, "station.json")):
        return "nl"
    return systeemtaal()


NU = beginwaarde()


def kies(taal):
    """Wisselen van taal, en onthouden. False als AX25Chat die taal niet kent."""
    global NU
    if taal not in TEKSTEN:
        return False
    os.makedirs(systeem.MAP, exist_ok=True)
    with open(FILE + ".nieuw", "w", encoding="utf-8") as f:
        json.dump({"taal": taal}, f)
    os.replace(FILE + ".nieuw", FILE)
    NU = taal
    return True


def M(tekst):
    return tekst


JS = M


def getal(tekst):
    """'144,800' met een punt in het Engels (en een komma in het Nederlands en Duits)."""
    return tekst.replace(",", ".") if NU == "en" else tekst


# ---------------------------------------------------------------------------
# Een tekst in stukjes verdelen en vertalen
# ---------------------------------------------------------------------------

IN_DE_ZIN = r"(?:a|b|i|em|strong|small|span|code|br|u)"      # hoort bij de zin; alle andere tags scheiden stukjes
TAG = r"<!?/?[a-zA-Z](?:[^<>\"']|\"[^\"]*\"|'[^']*')*>"
_SCRIPT = re.compile(r"(<script>.*?</script>|<style>.*?</style>)", re.S)
_BLOK = re.compile(rf"((?!</?{IN_DE_ZIN}(?![a-zA-Z])){TAG})")
_TAG = re.compile(TAG)
_ATTR = re.compile(r"""(\s(?:title|placeholder|aria-label|alt|data-bezig|on[a-z]+)=)("[^"]*"|'[^']*')""")
_PLEK = re.compile(r"(?<!\{)((?:\{\{)*)\{(\d+)((?:![rsa])?(?::[^{}]*)?)\}")
_LETTERS = re.compile(r"[A-Za-zÀ-ÿ]{2}")
# Wat om een stukje heen mag blijven staan: witruimte, ok:/fout:/let: (meldingen), losse tags en tekens
_RAND = re.compile(rf"^(\s*(?:(?:ok|fout|let):)?\s*(?:<span[^<>]*></span>\s*|<br>\s*|[·—–:]\s+)*)(.*?)((?:\s|<br>)*)$", re.S)
_EROMHEEN = re.compile(r"^<(b|i|em|strong|small|span|a|code)((?:\s[^<>]*)?)>((?:(?!</?\1[\s>]).)*)</\1>$", re.S)


def kaal(stuk):
    """(voor, sleutel, na, plekken): de sleutel is het stukje tekst zonder rand, met de plekken vanaf {0} genummerd."""
    voor, kern, na = _RAND.match(stuk).groups()
    while True:
        m = _EROMHEEN.match(kern)
        if not m:
            break
        voor, na = voor + f"<{m[1]}{m[2]}>", f"</{m[1]}>" + na
        kern = m[3]
        v, kern, n = _RAND.match(kern).groups()
        voor, na = voor + v, n + na
    plekken = []

    def nummer(m):
        if m[2] + m[3] not in plekken:
            plekken.append(m[2] + m[3])
        return f"{m[1]}{{{plekken.index(m[2] + m[3])}}}"
    kern = _PLEK.sub(nummer, kern)
    return voor, re.sub(r"\s+", " ", kern), na, plekken


def _vertaal_stuk(stuk, zoek):
    if not _LETTERS.search(_PLEK.sub("", _TAG.sub("", stuk))):
        return stuk
    voor, sleutel, na, plekken = kaal(stuk)
    if not sleutel:
        return stuk
    nieuw = zoek(sleutel)
    if nieuw is None:
        return stuk
    return voor + re.sub(r"(?<!\{)((?:\{\{)*)\{(\d+)\}", lambda m: f"{m[1]}{{{plekken[int(m[2])]}}}", nieuw) + na


def _vertaal_html(tekst, zoek):
    uit = []
    for i, deel in enumerate(_SCRIPT.split(tekst)):
        if i % 2:
            uit.append("<script>" + _vertaal_js(deel[8:-9], zoek) + "</script>" if deel.startswith("<script>") else deel)
            continue
        uit += [s if j % 2 else _vertaal_stuk(s, zoek) for j, s in enumerate(_BLOK.split(deel))]
    return _TAG.sub(lambda t: _ATTR.sub(lambda m: _vertaal_attr(m, zoek), t[0]), "".join(
        d for d in uit)) if "=" in tekst else "".join(uit)


def _vertaal_attr(m, zoek):
    q, waarde = m[2][0], m[2][1:-1]
    if m[1].strip().startswith("on"):
        nieuw = _vertaal_js(waarde, zoek)
    else:
        nieuw = _vertaal_stuk(waarde, zoek)
    if nieuw == waarde:
        return m[0]
    return m[1] + q + nieuw.replace(q, "&quot;" if q == '"' else "&#39;") + q


_JS_DEEL = re.compile(r"""
    (?P<weg>//[^\n]*|/\*(?!T\*/).*?\*/)
  | (?P<re>(?<=[(,=:\[!&|?{};])\s*/(?![/*])(?:[^/\\\n\[]|\\.|\[(?:[^\]\\\n]|\\.)*\])+/[a-z]*)
  | (?P<merk>/\*T\*/\s*)?(?P<str>'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*")
""", re.S | re.X)


# Selectors, adressen, klassen en halve tags in JavaScript: geen tekst
_TECHNISCH = re.compile(r"[a-z0-9_.-]*|nav details\.navmenu|Escape|header a\.nieuwversie|melding (?:ok|fout|let)?|&\w+=.*|mailto:.*|[/\[.#;][^\s].*|[\w-]+\[.*|<[^>]*|POST|Content-Type|application/json|var\(.*\)|light dark|"
                        r"ax-?[\w-]*=?|stn |\s(?:selected|mislukt|oud|blok|loc|loc oud)", re.S)
# "...title='Weg'>Verwijderen</button><button data-x='": staart van een tag ervoor en begin van een tag erachter
_STUK = re.compile(r"^((?:[\"'][^<>]*)?>)?(.*?)(<[a-zA-Z][^<>]*)?$", re.S)


def _vertaal_js(tekst, zoek):
    def een(m):
        if not m["str"]:
            return m[0]
        q, waarde = m["str"][0], m["str"][1:-1]
        if not m["merk"] and _TECHNISCH.fullmatch(waarde):
            return m[0]
        plat = waarde.replace("\\" + q, q)
        voor, kern, na = _STUK.match(plat).groups()
        nieuw = (_ATTR.sub(lambda x: _vertaal_attr(x, zoek), voor or "") + _vertaal_html(kern, zoek) +
                 _ATTR.sub(lambda x: _vertaal_attr(x, zoek), na or ""))
        return m[0] if nieuw == plat else (m["merk"] or "") + q + nieuw.replace(q, "\\" + q) + q
    return _JS_DEEL.sub(een, tekst)


@functools.lru_cache(maxsize=4000)
def _vertaald(tekst, taal):
    return _vertaal_html(tekst, TEKSTEN[taal].get)


def T(tekst, *waarden):
    if NU != "nl" and tekst:
        tekst = _vertaald(tekst, NU)
    return tekst.format(*waarden) if waarden else tekst


@functools.lru_cache(maxsize=50)
def _js(tekst, taal):
    return _vertaal_js(tekst, TEKSTEN[taal].get)


def js(tekst):
    """Een JavaScript-blok (gemerkt met JS) in de gekozen taal."""
    return tekst if NU == "nl" else _js(tekst, NU)


def stukjes(tekst, is_js=False):
    """Alle stukjes die in een tekst vertaald worden: voor tests/test_taal.py."""
    uit = []
    (_vertaal_js if is_js else _vertaal_html)(tekst, uit.append)
    return uit
