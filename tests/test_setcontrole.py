"""
Set controleren: regels uit het setprofiel lezen, voorwaarden, antwoorden van de set ontleden en beoordelen.
Zonder set en zonder Hamlib (zie test_ic9700 voor de proef met de echte rigctld).
"""

import os
import sys
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))

import ax25chat_setcontrole as sc  # noqa: E402

FT991 = """# commentaar
EX077 | FM PKT PORT SELECT | 2 | 1=DATA 2=USB | mode=FM | Menu 077 op USB.
EX075 | FM OUT LEVEL | 55-70 | | mode=FM | Menu 075 op 55 tot 70.
EX079 | FM PKT MODE | 0 | 0=1200 1=9600 | mode=FM modem=1200,auto | 1200
EX076 | FM PKT PTT SELECT | 1 | 0=DAKY 1=RTS 2=DTR | mode=FM ptt=RTS | RTS
EX072 | DATA PORT SELECT | 2 | 1=DATA 2=USB | mode=DATA | USB
dit is geen regel
"""


class TestSetcontrole(unittest.TestCase):
    def test_regels_lezen(self):
        regels = sc.lees_regels(FT991)
        self.assertEqual([r["opdracht"] for r in regels], ["EX077", "EX075", "EX079", "EX076", "EX072"])
        self.assertEqual(regels[0]["waarden"], {1: "DATA", 2: "USB"})
        icom = sc.lees_regels("1A 05 01 29 | CI-V USB Port | 1 | 0=Link to [REMOTE] 1=Unlink from [REMOTE] | | x")
        self.assertEqual(icom[0]["opdracht"], "1A050129")
        self.assertEqual(icom[0]["waarden"], {0: "Link to [REMOTE]", 1: "Unlink from [REMOTE]"})

    def test_voorwaarden(self):
        regels = {r["opdracht"]: r for r in sc.lees_regels(FT991)}
        fm_cat = {"mode": "FM", "ptt": "CAT", "modem": "1200", "systeem": "pi"}
        self.assertTrue(sc.geldt(regels["EX077"], fm_cat))
        self.assertFalse(sc.geldt(regels["EX076"], fm_cat), "PTT-lijn alleen bij PTT via RTS")
        self.assertTrue(sc.geldt(regels["EX076"], dict(fm_cat, ptt="RTS")))
        self.assertFalse(sc.geldt(regels["EX079"], dict(fm_cat, modem="9600")))
        self.assertFalse(sc.geldt(regels["EX072"], fm_cat), "DATA-USB-menu niet bij DATA-FM")

    def test_yaesu_antwoord(self):
        regels = sc.lees_regels(FT991)
        tekst = "W EX075; ; EX075045;\nW EX077; ; EX0772;\nW EX079; ; ?;"
        w = sc._tekst_waarden(tekst, regels)
        self.assertEqual(w, {"EX075": 45, "EX077": 2})
        per = {r["opdracht"]: r for r in regels}
        self.assertEqual(sc.beoordeel(per["EX075"], 45), "let")          # PA7HS: 45 is te laag
        self.assertEqual(sc.beoordeel(per["EX075"], 60), "goed")
        self.assertEqual(sc.beoordeel(per["EX077"], 2), "goed")
        self.assertEqual(sc._waarde_tekst(per["EX077"], 1), "DATA")

    def test_icom_antwoord_met_en_zonder_echo(self):
        regels = sc.lees_regels("1A050116 | DATA MOD | 3 | 0=MIC 3=USB | | x\n1A050113 | USB MOD Level | 20-80% | | | y")
        for r in regels:
            r["icom"] = True
        frame, n = sc._icom_frame(0xA2, regels[0])
        self.assertEqual(n, 9)
        self.assertEqual(sc._icom_aantal(regels[0], n, echo=False), 10)
        self.assertEqual(sc._icom_aantal(regels[1], n, echo=True), 9 + 11)
        echo = bytes.fromhex("FEFEA2E01A050116FD")
        stroom = echo + bytes.fromhex("FEFEE0A21A05011603FD") + bytes.fromhex("FEFEE0A21A0501130128FD")
        w = sc._icom_waarden(stroom, regels)
        self.assertEqual(w, {"1A050116": 3, "1A050113": 128})
        self.assertEqual(sc._waarde_tekst(regels[1], 128), "50%")
        self.assertEqual(sc.beoordeel(regels[1], 128), "goed")
        self.assertEqual(sc.beoordeel(regels[1], 20), "let")              # 8%
        tekst = "Reply: " + "".join(f"\\0x{b:02X}" for b in stroom)
        self.assertEqual(sc._bytes_uit(tekst), stroom)

    def test_controles_in_momentopname(self):
        for model in (1035, 3081, 3073):
            self.assertTrue(sc.lees_regels(sc.controles_voor(model)), model)
        self.assertEqual(sc.controles_voor(0), "")

    def test_zonder_cat(self):
        uit = sc.controleer({"ptt_methode": "RTS", "cat_model": 0, "cat_poort": ""})
        self.assertFalse(uit["kan"])
        self.assertIn("Geen CAT", uit["fout"])


class TestStrook(unittest.TestCase):
    """De bewaarde uitslag en de oranje strook op de chatpagina."""

    def setUp(self):
        import tempfile
        import ax25chat_radio as radio
        self.radio = radio
        self.map = tempfile.mkdtemp()
        self.oud = radio.CONTROLE_FILE
        radio.CONTROLE_FILE = os.path.join(self.map, "setcontrole.json")
        self.r = {"ptt_methode": "CAT", "cat_model": 1035, "cat_poort": "COM3", "cat_mode": "PKTFM", "modem": "1200"}

    def tearDown(self):
        self.radio.CONTROLE_FILE = self.oud

    def uit(self, *status):
        return {"set": "FT-991", "kan": True, "fout": "", "uitslagen": [
            {"naam": f"MENU {i}", "opdracht": f"EX07{i}", "waarde": "x", "ruw": i, "status": st, "goed": "1", "uitleg": ""}
            for i, st in enumerate(status)]}

    def test_strook(self):
        radio = self.radio
        self.assertEqual(radio.html_setstrook(self.r), "", "nog niets gecontroleerd")
        radio.bewaar_controle(self.r, self.uit("goed", "let", "let"))
        h = radio.html_setstrook(self.r)
        self.assertIn("2 menu-instellingen van je set staan niet goed", h)
        self.assertIn("/set#set", h)
        self.assertIn("data-kenmerk='EX071=1;EX072=2'", h)
        self.assertIn("Laatst uitgelezen", radio.html_knop_controle("", self.r))
        # Andere poort of PTT: de oude uitslag geldt niet meer
        self.assertEqual(radio.html_setstrook(dict(self.r, ptt_methode="RTS")), "")
        self.assertIsNone(radio.laatste_controle(dict(self.r, cat_poort="COM4")))
        # Alles goed: geen strook
        radio.bewaar_controle(self.r, self.uit("goed", "info"))
        self.assertEqual(radio.html_setstrook(self.r), "")
        # Niets uitgelezen (set uit): oude uitslag blijft staan
        leeg = self.uit("onbekend")
        leeg["uitslagen"][0]["waarde"] = ""
        radio.bewaar_controle(self.r, leeg)
        self.assertIsNotNone(radio.laatste_controle(self.r))

    def test_automatisch_opnieuw(self):
        """Na het starten altijd kijken (ook als er al een uitslag bewaard is), daarna elke minuut bij een
        afwijking en elk kwartier als alles goed stond; alleen zolang iemand de pagina open heeft."""
        radio = self.radio
        uitslagen = [self.uit("let"), self.uit("goed"), self.uit("goed"), self.uit("let")]
        gedaan = []
        oud_controleer, oud_kan = radio.setcontrole.controleer, radio.setcontrole.kan
        radio.setcontrole.controleer = lambda r, via_rigctld=True, mode=None: (gedaan.append(1), uitslagen[len(gedaan) - 1])[1]
        radio.setcontrole.kan = lambda m: True
        radio._AUTO.update(sleutel=None, tijd=0.0)
        try:
            radio.bewaar_controle(self.r, self.uit("goed"))            # oude uitslag van een vorige keer
            self.assertIsNotNone(radio.automatisch_controleren(self.r, nu=1000), "na het starten altijd")
            self.assertIn("staat niet goed", radio.html_setstrook(self.r))
            self.assertIsNone(radio.automatisch_controleren(self.r, nu=1030))
            self.assertIsNone(radio.automatisch_controleren(self.r, iemand_kijkt=False, nu=1100))
            self.assertIsNotNone(radio.automatisch_controleren(self.r, nu=1061), "afwijking: na een minuut opnieuw")
            self.assertEqual(radio.html_setstrook(self.r), "", "menu aangepast: strook weg")
            self.assertIsNone(radio.automatisch_controleren(self.r, nu=1061 + 600))
            self.assertIsNotNone(radio.automatisch_controleren(self.r, nu=1061 + 901), "goed: na een kwartier")
            self.assertIsNotNone(radio.automatisch_controleren(dict(self.r, modem="9600"), nu=1061 + 905),
                                 "andere instellingen: meteen")
            self.assertEqual(len(gedaan), 4)
        finally:
            radio.setcontrole.controleer, radio.setcontrole.kan = oud_controleer, oud_kan

    def test_automatisch_alleen_met_rigctld(self):
        self.assertIsNone(self.radio.automatisch_controleren(dict(self.r, ptt_methode="RTS")))


if __name__ == "__main__":
    unittest.main()
