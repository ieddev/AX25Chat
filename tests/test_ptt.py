"""PTT en PTT met toon (Handmatig instellen): de set moet altijd weer stoppen, en zonder vinkje nooit zenden."""

import io
import os
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("AX25CHAT_MAP", tempfile.mkdtemp(prefix="ax25chat-ptt-"))
HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))

import ax25chat_radio as radio  # noqa: E402

AIOC = dict(radio.STANDAARD, geluidskaart="AIOC Audio", ptt_methode="AIOC", ptt_poort="COM6", modem="1200")


class Nep:
    """Direwolf met -x. code: al gestopt met deze code (None: blijft zenden)."""

    def __init__(self, uitvoer=b"Press control-C to terminate.\n", code=None):
        self.stdout, self.code, self.gedaan = io.BytesIO(uitvoer), code, []

    def poll(self):
        return self.code

    def send_signal(self, s):
        self.gedaan.append("ctrl-c")
        self.code = 0

    def kill(self):
        self.gedaan.append("kill")
        self.code = 1

    def wait(self, timeout=None):
        return self.code


class TestPtt(unittest.TestCase):
    def setUp(self):
        self.stappen, self.conf, self.r, self.p = [], "", dict(AIOC), Nep()

        def start(cmd):
            self.stappen.append("-x " + cmd[-1])
            with open(cmd[cmd.index("-c") + 1], encoding="utf-8") as f:
                self.conf = f.read()
            if isinstance(self.p, OSError):
                raise self.p
            return self.p
        for wat, door in {"instellingen": lambda: dict(self.r), "_ptt_start": start, "PTT_SECONDEN": {"ptt": 0.1, "toon": 0.1},
                          "PTT_CONF": os.path.join(tempfile.mkdtemp(prefix="ax25chat-ptt-"), "ptt.conf"),
                          "dienst": lambda actie, naam: self.stappen.append(f"{actie} {naam[9:]}") or (True, ""),
                          "dienst_status": lambda naam: "active"}.items():
            p = mock.patch.object(radio, wat, door)
            p.start()
            self.addCleanup(p.stop)
        for wat, door in {"zend_verbod": lambda: "", "opdracht": lambda c: self.stappen.append(c) or (True, [])}.items():
            p = mock.patch.object(radio.rig, wat, door)
            p.start()
            self.addCleanup(p.stop)

    def test_zendt_en_stopt(self):
        for soort, letter in (("ptt", "p"), ("toon", "a")):
            self.stappen, self.p = [], Nep()
            gelukt, tekst = radio.ptt_test("PD3PAM", soort, True)
            self.assertTrue(gelukt, tekst)
            self.assertEqual(self.stappen, ["stop direwolf", "-x " + letter, "start direwolf"])
            self.assertEqual(len(self.p.gedaan), 1)
            self.assertIn("PTT COM6 DTR -RTS\n", self.conf)
            self.assertFalse(os.path.exists(radio.PTT_CONF))

    def test_windows(self):
        """Daar bestaat Ctrl-C voor een programma zonder venster niet: stoppen sluit de poort."""
        with mock.patch.object(radio.usb, "WINDOWS", True):
            self.assertTrue(radio.ptt_test("PD3PAM", "ptt", True)[0])
        self.assertEqual(self.p.gedaan, ["kill"])

    def test_cat_zet_ptt_uit(self):
        self.r.update(ptt_methode="CAT", cat_model=3073, cat_poort="COM5", cat_baud=115200)
        self.assertTrue(radio.ptt_test("PD3PAM", "ptt", True)[0])
        self.assertEqual(self.stappen, ["stop direwolf", "-x p", "T 0", "start direwolf"])

    def test_niet_zenden(self):
        self.assertIn("vinkje", radio.ptt_test("PD3PAM", "ptt", False)[1])
        self.assertIn("roepnaam", radio.ptt_test("N0CALL", "ptt", True)[1])
        self.assertFalse(radio.ptt_test("PD3PAM", "iets", True)[0])
        with mock.patch.object(radio.rig, "zend_verbod", lambda: "CB: alleen luisteren"):
            self.assertIn("CB", radio.ptt_test("PD3PAM", "toon", True)[1])
        self.r["ptt_poort"] = ""
        self.assertIn("PTT-poort", radio.ptt_test("PD3PAM", "ptt", True)[1])
        self.r["ptt_methode"] = "VOX"
        self.assertIn("VOX", radio.ptt_test("PD3PAM", "ptt", True)[1])
        self.assertEqual(self.stappen, [])
        self.assertTrue(radio.ptt_test("PD3PAM", "toon", True)[0])           # met VOX kan de toon wel

    def test_direwolf_stopt_te_vroeg(self):
        self.p = Nep(b"Dire Wolf\nERROR can't open device COM6 for channel 0 PTT control.\n", 1)
        gelukt, tekst = radio.ptt_test("PD3PAM", "ptt", True)
        self.assertFalse(gelukt)
        self.assertIn("can't open device COM6", tekst)
        self.assertEqual(self.stappen[-1], "start direwolf")
        self.stappen, self.p = [], OSError("weg")
        self.assertFalse(radio.ptt_test("PD3PAM", "ptt", True)[0])
        self.assertEqual(self.stappen[-1], "start direwolf")

    def test_9600_met_gewone_tonen(self):
        self.r["modem"] = "9600"
        self.assertTrue(radio.ptt_test("PD3PAM", "toon", True)[0])
        self.assertIn("\nMODEM 1200", self.conf)

    def test_pagina(self):
        html = radio.html_handmatig("", self.r)
        self.assertIn('action="/ptttest"', html)
        self.assertIn('<details id="handmatig"><summary>', html)
        self.assertIn('<details id="handmatig" open>', radio.html_handmatig("", self.r, (True, "klaar")))
        self.assertIn('value="ptt" class="licht" disabled', radio.html_ptt("", dict(self.r, ptt_methode="VOX")))

    def test_weg_naar_ptt(self):
        """Vanaf stap 4 en uit het menu; na de test springt de pagina naar het blok met de uitslag."""
        sys.path.insert(0, os.path.join(HIER, "..", "chat"))
        import ax25chat_web as web
        self.assertIn('<a href="#ptt">', radio.html_test("", self.r))
        self.assertIn('href="/set#ptt" class=sub', web.html_nav("set"))
        self.assertIn("ptt", web.SEGMENTEN)


if __name__ == "__main__":
    unittest.main()
