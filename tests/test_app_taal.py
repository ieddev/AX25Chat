"""Vertalingen van de Android-app (android/app/src/main/assets/taal/en.json en de.json, gebruikt door Taal.kt).
python3 -m unittest tests.test_app_taal                elke tekst moet in alle talen bestaan
python3 tests/test_app_taal.py                         lijst met teksten die nog missen, als JSON om aan te vullen
"""
import glob
import json
import os
import re
import sys
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HIER, "..", "android", "app", "src", "main")
TALEN = ("en", "de")
STUK = r'"((?:[^"\\]|\\.)*)"'
# T("..." + "...", waarden) of M("..."): een tekst mag over meer regels verdeeld zijn
AANROEP = re.compile(rf'(?<![\w.])[TM]\(\s*({STUK}(?:\s*\+\s*{STUK})*)')


def kotlin():
    for pad in sorted(glob.glob(os.path.join(APP, "java", "**", "*.kt"), recursive=True)):
        with open(pad, encoding="utf-8") as f:
            yield os.path.basename(pad), f.read()


def sleutels():
    """{tekst: bestand}"""
    uit = {}
    for naam, kt in kotlin():
        for m in AANROEP.finditer(kt):
            uit.setdefault("".join(json.loads(f'"{s}"') for s in re.findall(STUK, m[1])), naam)
        if naam == "Over.kt":                     # vaste gegevens, pas in het venster Over met T(...)
            for t in re.findall(r'(?:OMSCHRIJVING|MAKERS|DONATIE_TEKST) = "([^"]+)"', kt) + re.findall(r'Onderdeel\("[^"]+", "([^"]+)"', kt):
                uit.setdefault(t, naam)
    uit.pop("BRT-Achtergrondkaart", None)         # een naam
    return uit


def lees(t):
    with open(os.path.join(APP, "assets", "taal", t + ".json"), encoding="utf-8") as f:
        return json.load(f)


if __name__ == "__main__" and not sys.argv[1:]:
    print(json.dumps({t: {s: w for s, w in sleutels().items() if s not in lees(t)} for t in TALEN}, ensure_ascii=False, indent=1))
    sys.exit()


class TestAppVertalingen(unittest.TestCase):
    def test_compleet_en_niets_over(self):
        s = set(sleutels())
        self.assertGreater(len(s), 80)
        for t in TALEN:
            self.assertEqual(s - set(lees(t)), set(), f"mist in {t}.json: python3 tests/test_app_taal.py")
            self.assertEqual(set(lees(t)) - s, set(), f"staat niet meer in de app: {t}.json")

    def test_plekken(self):
        for t in TALEN:
            for nl, v in lees(t).items():
                self.assertEqual(sorted(re.findall(r"\{\d\}", nl)), sorted(re.findall(r"\{\d\}", v)), nl)
                self.assertTrue(v.strip(), nl)

    def test_geen_losse_teksten(self):
        """Wat in beeld komt gaat altijd door T(...)."""
        for naam, kt in kotlin():
            for m in re.finditer(r'(?:(?<!\w)(?:text|hint|contentDescription|description) = |(?:setTitle|setMessage|label|uitleg|leeg|'
                                 r'setContentTitle|setPositiveButton|setNegativeButton|knop|zetFout)\()"([^"]*)"', kt):
                if m[1] not in ("", "AX25Chat", "OK", "✕"):
                    self.fail(f"{naam}: {m[0]}")


if __name__ == "__main__":
    unittest.main()
