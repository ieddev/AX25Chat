"""Vertalingen (gemeenschappelijk/ax25chat_taal.py, taal/en.json en taal/de.json).
python3 -m unittest tests.test_taal                    elke tekst moet in alle talen bestaan
python3 tests/test_taal.py                             lijst met teksten die nog missen, als JSON om aan te vullen
"""
import ast
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
WORTEL = os.path.join(HIER, "..")
GEMEEN = os.path.join(WORTEL, "gemeenschappelijk")
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path[:0] = [GEMEEN, os.path.join(WORTEL, "chat")]

import ax25chat_taal as taal  # noqa: E402

ANDERE = [t for t, _ in taal.TALEN if t != "nl"]
FUNCTIES = {"T": False, "M": False, "JS": True, "M_JS": True}


def aanroepen():
    """(bestand, regel, tekst, is_js) van elke T("..."), M("...") en JS("...") in de code."""
    for pad in sorted(glob.glob(os.path.join(GEMEEN, "ax25chat_*.py")) + glob.glob(os.path.join(WORTEL, "chat", "*.py")) +
                      glob.glob(os.path.join(WORTEL, "pc", "*.py"))):
        if os.path.basename(pad) == "ax25chat_taal.py":
            continue
        with open(pad, encoding="utf-8") as f:
            boom = ast.parse(f.read())
        for n in ast.walk(boom):
            if not isinstance(n, ast.Call) or not n.args:
                continue
            naam = n.func.id if isinstance(n.func, ast.Name) else getattr(n.func, "attr", "")
            if naam in FUNCTIES and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                yield os.path.basename(pad), n.lineno, n.args[0].value, FUNCTIES[naam]


def tips():
    """De meegeleverde setprofielen: tips en uitleg bij de menucontrole (die worden regel voor regel opgezocht)."""
    with open(os.path.join(GEMEEN, "setprofielen-meegeleverd.json"), encoding="utf-8") as f:
        data = json.load(f)
    import ax25chat_setcontrole as sc
    for s in data["sets"]:
        yield from (r.strip() for r in (s.get("tips") or "").splitlines() if r.strip())
        yield from (rg["uitleg"] for rg in sc.lees_regels(s.get("controles")) if rg["uitleg"])


def sleutels():
    """{sleutel: waar hij voor het eerst staat}"""
    uit = {}
    for bestand, regel, tekst, is_js in aanroepen():
        for s in taal.stukjes(tekst, is_js):
            uit.setdefault(s, f"{bestand}:{regel}")
    for t in tips():
        for s in taal.stukjes(t):
            uit.setdefault(s, "setprofielen")
    return uit


if __name__ == "__main__" and not sys.argv[1:]:
    print(json.dumps({t: {s: w for s, w in sleutels().items() if s not in taal.TEKSTEN[t]} for t in ANDERE},
                     ensure_ascii=False, indent=1))
    sys.exit()


def in_taal(t):
    return mock.patch.object(taal, "NU", t)


def plekken(tekst):
    return set(re.findall(r"\{\w*\}", tekst))


def tags(tekst):
    return sorted(m[0] for m in re.finditer(r"</?[a-zA-Z][^\s<>]*(?:\s(?:href|class|id)=(?:\"[^\"]*\"|'[^']*'))*", tekst))


class TestVertalingen(unittest.TestCase):
    def test_alles_vertaald(self):
        nodig = sleutels()
        for t in ANDERE:
            mist = {s: w for s, w in nodig.items() if not taal.TEKSTEN[t].get(s)}
            self.assertEqual(mist, {}, f"{t}.json mist teksten (python3 tests/test_taal.py geeft de lijst)")

    def test_niets_over(self):
        nodig = sleutels()
        for t in ANDERE:
            self.assertEqual([s for s in taal.TEKSTEN[t] if s not in nodig], [], f"{t}.json heeft teksten die nergens staan")

    def test_plekken_en_tags(self):
        for t in ANDERE:
            for nl, tekst in taal.TEKSTEN[t].items():
                with self.subTest(taal=t, tekst=nl[:60]):
                    self.assertEqual(plekken(nl), plekken(tekst))
                    self.assertEqual(tags(nl), tags(tekst))

    def test_alles_te_maken(self):
        """Elke tekst vertalen; wat met .format gevuld wordt, moet daarna nog dezelfde plekken hebben."""
        for t in ANDERE:
            for bestand, regel, tekst, is_js in aanroepen():
                nieuw = taal._vertaal_js(tekst, taal.TEKSTEN[t].get) if is_js else taal._vertaald(tekst, t)
                self.assertEqual(set(re.findall(r"(?<!\{)\{\d[^{}]*\}", tekst)) if not is_js else set(),
                                 set(re.findall(r"(?<!\{)\{\d[^{}]*\}", nieuw)) if not is_js else set(), f"{bestand}:{regel}")

    @unittest.skipUnless(shutil.which("node"), "node nodig om JavaScript na te kijken")
    def test_javascript_geldig(self):
        for t in ANDERE:
            stukken = []
            for _, _, tekst, is_js in aanroepen():
                if is_js:
                    stukken.append(taal._vertaal_js(tekst, taal.TEKSTEN[t].get).replace("SNEL_KNOPPEN", "{}").replace("NODE_UITLEG", "{}"))
                elif "<script>" in tekst and re.search(r"\{\d", tekst) is None or "{{" in tekst and "<script>" in tekst:
                    nieuw = re.sub(r"(?<!\{)\{\d+\}", "0", taal._vertaald(tekst, t)).replace("{{", "{").replace("}}", "}")
                    stukken += re.findall(r"<script>(.*?)</script>", nieuw, re.S)
            self.assertGreater(len(stukken), 5)
            with tempfile.TemporaryDirectory() as d:
                for i, s in enumerate(stukken):
                    pad = os.path.join(d, f"{i}.js")
                    with open(pad, "w", encoding="utf-8") as f:
                        f.write("function f(){" + s + "\n}")
                    r = subprocess.run(["node", "--check", pad], capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, f"{t}: {r.stderr[:600]}")


class TestTaal(unittest.TestCase):
    def setUp(self):
        self.map = tempfile.TemporaryDirectory()
        self.addCleanup(self.map.cleanup)
        for naam, waarde in (("FILE", os.path.join(self.map.name, "taal.json")), ("NU", "nl")):
            p = mock.patch.object(taal, naam, waarde)
            p.start()
            self.addCleanup(p.stop)
        for p in (mock.patch.object(taal.systeem, "MAP", self.map.name), mock.patch.dict(os.environ)):
            p.start()
            self.addCleanup(p.stop)
        os.environ.pop("AX25CHAT_TAAL", None)

    def test_kiezen_en_onthouden(self):
        self.assertTrue(taal.kies("de"))
        self.assertEqual(taal.T("Kies een frequentie uit de lijst."), "Wähle eine Frequenz aus der Liste.")
        self.assertEqual(taal.beginwaarde(), "de")
        self.assertFalse(taal.kies("fr"))
        self.assertEqual(taal.NU, "de")

    def test_beginwaarde(self):
        with mock.patch.object(taal.systeem, "IS_PI", False), mock.patch.object(taal.sys, "platform", "linux"):
            for lang, moet in (("de_DE.UTF-8", "de"), ("nl_NL.UTF-8", "nl"), ("fr_FR.UTF-8", "en"), ("C", "en")):
                os.environ.pop("LC_ALL", None), os.environ.pop("LC_MESSAGES", None)
                os.environ["LANG"] = lang
                self.assertEqual(taal.beginwaarde(), moet)
            with open(os.path.join(self.map.name, "station.json"), "w") as f:      # had AX25Chat al: blijft Nederlands
                f.write("{}")
            self.assertEqual(taal.beginwaarde(), "nl")
        with mock.patch.object(taal.systeem, "IS_PI", True):
            self.assertEqual(taal.beginwaarde(), "nl")

    def test_nederlands_blijft_gelijk(self):
        for _, _, tekst, _ in aanroepen():
            self.assertIs(taal.T(tekst), tekst)

    def test_stukjes(self):
        self.assertEqual(taal.stukjes("<h2>Kaart</h2><p title='Weg'>Nog <b>{3}</b> van {1}.</p>"),
                         ["Kaart", "Nog <b>{0}</b> van {1}.", "Weg"])
        self.assertEqual(taal.stukjes("fout: Niet opgeslagen"), ["Niet opgeslagen"])
        self.assertEqual(taal.stukjes("var a = 'uit', b = 'Nog niets', c = /*T*/'net'; // 'Niet dit'", True), ["Nog niets", "net"])

    def test_antwoorden_van_ied_nl(self):
        """De server kent alleen Nederlands: elk antwoord moet hier vertaald in beeld komen (31-12-2026)."""
        import io
        import urllib.error
        import ax25chat_radio as radio
        import ax25chat_setprofielen as sp
        nl = sp.SERVERTEKSTEN
        body = {"uitkomst": "werkt", "profiel": {}}
        for t in ANDERE:
            with self.subTest(taal=t), in_taal(t), mock.patch.object(sp, "_schrijf_json"), \
                    mock.patch.object(sp, "koppen", return_value={}):
                for zin in sp.SERVERTEKSTEN:
                    self.assertNotEqual(sp.van_server(zin), zin)
                    with mock.patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps({"ok": True, "uitleg": zin}).encode())):
                        self.assertEqual(sp._verstuur(body, 1), ("ok", taal.TEKSTEN[t][zin]))
                    fout = urllib.error.HTTPError("", 400, "", {}, io.BytesIO(json.dumps({"fout": zin}).encode()))
                    with mock.patch("urllib.request.urlopen", side_effect=fout):
                        self.assertIn(taal.TEKSTEN[t][zin], sp._verstuur(body, 1)[1])
                mail = "Dank je, je melding is verstuurd naar de maker. Je krijgt antwoord op a.b@example.org."
                self.assertNotIn("Je krijgt", sp.van_server(mail))
                self.assertTrue(sp.van_server(mail).endswith("a.b@example.org."), sp.van_server(mail))
                self.assertEqual(sp.van_server("Iets nieuws {x}"), "Iets nieuws {x}")
                self.assertEqual(sp.van_server(None), "")
                for niveau, zin in ((5, "te zacht"), (20, "bruikbaar"), (50, "goed"), (80, "bruikbaar"), (150, "te hard")):
                    self.assertEqual(radio.advies_kort(niveau), taal.TEKSTEN[t][zin])
                later = [{"gelukt": True, "tekst": nl[0], "tijd": 1, "uitkomst": "werkt", "set_naam": "X"},
                         {"gelukt": False, "tekst": nl[3], "tijd": 1, "uitkomst": "mislukt", "set_naam": "X"}]
                with mock.patch.object(sp, "later_verstuurd", return_value=later):
                    html = radio.html_later_verstuurd("")
                for zin in (nl[0], nl[3], "<b>werkt", "<b>mislukt"):
                    self.assertNotIn(zin, html)

    def test_getal(self):
        self.assertEqual(taal.getal("144,800"), "144,800")
        with in_taal("en"):
            self.assertEqual(taal.getal("144,800"), "144.800")

    def test_onbekende_tekst(self):
        with in_taal("en"):
            self.assertEqual(taal.T("Deze tekst kent niemand {0}", 1), "Deze tekst kent niemand 1")


if __name__ == "__main__":
    unittest.main()
