"""Tests voor het periodieke tekstbaken (ID-baken)."""

import os
import sys
import tempfile
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))
sys.path.insert(0, os.path.join(HIER, "..", "chat"))
sys.path.insert(0, HIER)

import ax25chat_baken as baken            # noqa: E402
import ax25chat_radio as radio            # noqa: E402
import ax25chat_rig as rig                # noqa: E402
import ax25chat_tekstbaken as tekstbaken  # noqa: E402
from test_baken import NepChat            # noqa: E402


class NepChatBbs(NepChat):
    def mijn_call(self):
        return "PD3PAM"

    def aprs_call(self):
        return "PD3PAM-9"


class TestTekstBaken(unittest.TestCase):
    def setUp(self):
        self.map = tempfile.mkdtemp()
        self.oud = (radio.STATION_FILE, rig.STATION_FILE, radio.RADIO_FILE)
        radio.STATION_FILE = rig.STATION_FILE = os.path.join(self.map, "station.json")
        radio.RADIO_FILE = os.path.join(self.map, "radio.json")
        self.nu, self.bezig = 100000.0, ""
        self.chat = NepChatBbs()
        self.aprs = baken.Baken(self.chat, start=False, klok=lambda: self.nu, log=lambda t: None,
                                wacht=lambda s: None, melder=lambda: None)
        self.tb = tekstbaken.TekstBaken(self.chat, self.aprs, log=lambda t: None, klok=lambda: self.nu, start=False,
                                        verbonden=lambda: self.bezig)
        self.zet(144925000)

    def tearDown(self):
        radio.STATION_FILE, rig.STATION_FILE, radio.RADIO_FILE = self.oud

    def zet(self, station, **t):
        inst = dict(tekstbaken.STANDAARD, aan=True, tekst="PD3PAM mobiel bij Deventer")
        inst.update(t)
        radio.schrijf(radio.STATION_FILE, {"roepnaam": "PD3PAM", "frequentie": station, "tekstbaken": inst})

    def test_zendt_met_interval(self):
        self.assertEqual(self.tb.stap(), "PD3PAM mobiel bij Deventer")
        self.assertEqual(self.chat.link.verzonden[0], ("PD3PAM", "ID", [], "PD3PAM mobiel bij Deventer"))
        self.nu += 29 * 60
        self.assertEqual(self.tb.stap(), "")
        self.assertIn("het volgende om", self.tb.stand)
        self.nu += 60
        self.assertTrue(self.tb.stap())
        self.assertTrue(self.tb.nu())                          # knop Nu: altijd
        self.assertEqual(len(self.chat.link.verzonden), 3)

    def test_uit_bbs_en_standaardtekst(self):
        self.zet(144925000, aan=False)
        self.assertEqual(self.tb.stap(), "")
        self.assertIn("uit", self.tb.stand)
        self.zet(144925000, tekst="")
        self.bezig = "PD4R-12"
        self.assertEqual(self.tb.stap(), "")
        self.assertIn("Gepauzeerd", self.tb.stand)
        self.bezig = ""
        self.assertEqual(self.tb.stap(), "PD3PAM - chat via AX25Chat")

    def test_niet_tegelijk_met_aprs_baken(self):
        self.aprs.bezig.acquire()
        try:
            self.assertEqual(self.tb.nu(), "")
            self.assertIn("APRS-baken zendt net", self.tb.stand)
        finally:
            self.aprs.bezig.release()
        self.assertTrue(self.tb.stap())

    def test_andere_frequentie_zonder_cat(self):
        self.zet(144900000, frequentie=144925000)
        self.assertEqual(self.tb.stap(), "")
        self.assertIn("geen CAT", self.tb.stand)
        self.assertEqual(self.chat.link.verzonden, [])

    def test_cb_nooit(self):
        self.zet(27235000)
        self.assertEqual(self.tb.stap(), "")
        self.assertIn("CB", self.tb.stand)
        fouten, _ = tekstbaken.verwerk({"aan": "1", "frequentie": "27235000", "interval": "30"})
        self.assertTrue(fouten)
        self.assertNotIn('value="27235000"', tekstbaken.html_frequentie(0))

    def met_cat(self, baud=(1200, 1200)):
        self.set_log = []
        oud = (rig.zet_set, rig.cat_actief, radio.modem, radio.instellingen)
        self.addCleanup(lambda: setattr(rig, "zet_set", oud[0]) or setattr(rig, "cat_actief", oud[1])
                        or setattr(radio, "modem", oud[2]) or setattr(radio, "instellingen", oud[3]))
        rig.zet_set = lambda r, freq=None: self.set_log.append(("set", rig.doelfrequentie(), rig.doelmode(r))) or []
        rig.cat_actief = lambda r: True
        radio.modem = lambda r, doel=None: baud[0] if doel == radio.station().get("frequentie") else baud[1]
        radio.instellingen = lambda: {"cat_model": 3081}
        stuur = self.chat.link.send_info

        def send_info(info, dest=None, via=()):
            self.set_log.append(("zend", rig.doelfrequentie(), self.chat.gepauzeerd))
            return stuur(info, dest, via)
        self.chat.link.send_info = send_info

    def test_even_naar_andere_frequentie(self):
        self.met_cat()
        self.zet(144800000, frequentie=144925000)
        self.assertTrue(self.tb.stap())
        self.assertEqual([x[:2] for x in self.set_log], [("set", 144925000), ("zend", 144925000), ("set", 144800000)])
        self.assertTrue(self.set_log[1][2])                    # chat wacht zolang de set weg is
        self.assertIsNone(rig.TIJDELIJK)
        self.assertFalse(self.aprs.weg)
        self.assertEqual(self.tb.laatst_freq, 144925000)

    def test_niet_bij_andere_snelheid(self):
        self.met_cat(baud=(9600, 1200))
        self.zet(438175000, frequentie=144925000)
        self.assertEqual(self.tb.stap(), "")
        self.assertIn("baud", self.tb.stand)

    def test_verwerk(self):
        fouten, melding = tekstbaken.verwerk({"aan": "1", "tekst": "  PD3PAM   mobiel ", "frequentie": "144925000",
                                              "interval": "5", "pad": ""})
        self.assertEqual(fouten, [])
        t = tekstbaken.instellingen()
        self.assertEqual((t["tekst"], t["frequentie"], t["interval"]), ("PD3PAM mobiel", 144925000, 30))
        self.assertIn("144,925", melding)
        self.assertTrue(tekstbaken.verwerk({"tekst": "Groetjes uit Deventer é"})[0])
        self.assertTrue(tekstbaken.verwerk({"frequentie": "145000000"})[0])
        self.assertTrue(tekstbaken.verwerk({"pad": "A,B,C"})[0])
        self.assertIn("Tekstbaken", tekstbaken.html("", self.tb))


class TestModeBijUitstapje(unittest.TestCase):
    def test_mode_van_de_frequentie(self):
        try:
            rig.TIJDELIJK = 14102500                              # voorkeuzelijst: USB-D
            self.assertEqual(rig.doelmode({}), "PKTUSB")
            rig.TIJDELIJK = 144925000
            self.assertEqual(rig.doelmode({}), "PKTFM")
        finally:
            rig.TIJDELIJK = None


if __name__ == "__main__":
    unittest.main()
