"""
Tests voor het APRS-baken: NMEA lezen, het APRS-formaat, wanneer er gebakend wordt, en een GPS op een pty.

    python3 -m unittest discover -s tests
"""

import os
import pty
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))
sys.path.insert(0, os.path.join(HIER, "..", "chat"))

import ax25chat_agw as agw      # noqa: E402
import ax25chat_ax25 as ax25    # noqa: E402
import ax25chat_baken as baken  # noqa: E402
import ax25chat_radio as radio  # noqa: E402
import ax25chat_rig as rig      # noqa: E402


def nmea(zin):
    som = 0
    for c in zin:
        som ^= ord(c)
    return f"${zin}*{som:02X}"


RMC = nmea("GPRMC,123519,A,5212.3400,N,00612.3400,E,48.6,084.4,261126,,")    # 48,6 knopen = 90 km/h


class NepLink:
    def __init__(self):
        self.mycall, self.verzonden = "", []

    def send_info(self, info, dest=None, via=()):
        self.verzonden.append((self.mycall, dest, list(via), info))
        return True


class NepOpslag:
    def monitor_toe(self, van, aan, pad, info):
        return {"van": van, "info": info}


class NepChat:
    def __init__(self):
        self.link, self.opslag = NepLink(), NepOpslag()
        self.eigen_gehoord = []

    def mijn_call(self):
        return "PD3PAM-9"

    aprs_call = mijn_call

    def _meld(self, soort, data):
        pass


class TestFormaat(unittest.TestCase):
    def test_nmea(self):
        self.assertTrue(baken.nmea_ok(RMC))
        self.assertFalse(baken.nmea_ok(RMC[:-1] + "0"))
        p = baken.lees_rmc(RMC)
        self.assertAlmostEqual(p["lat"], 52 + 12.34 / 60)
        self.assertAlmostEqual(p["lon"], 6 + 12.34 / 60)
        self.assertAlmostEqual(p["kmh"], 90.0, places=0)
        self.assertEqual(p["koers"], 84.4)
        self.assertIsNone(baken.lees_rmc(nmea("GPRMC,123519,V,,,,,,,261126,,")))           # nog geen positie
        self.assertEqual(baken.lees_rmc(nmea("GNRMC,1,A,3351.000,S,15112.000,W,0,,261126,,"))["lon"], -(151 + 12 / 60))

    def test_aprs(self):
        self.assertEqual(baken.aprs_positie(52 + 12.34 / 60, 6 + 12.34 / 60, ">", "AX25Chat"), "=5212.34N/00612.34E>AX25Chat")
        self.assertEqual(baken.aprs_positie(52.2, 6.2, ">", "", 84.4, 90), "=5212.00N/00612.00E>084/049")
        self.assertEqual(baken.aprs_positie(52.2, 6.2, ">", "", 84.4, 2), "=5212.00N/00612.00E>")        # stilstaand: geen koers
        self.assertEqual(baken.aprs_positie(-33.5, -151.2, "-", ""), "=3330.00S/15112.00W-")
        self.assertEqual(baken.aprs_positie(52.99999999, 6.2, ">", "")[1:9], "5300.00N")                  # afronden


class TestWanneer(unittest.TestCase):
    B = {"interval": 20, "slim": True, "stilstaand": False}
    THUIS = {"lat": 52.2, "lon": 6.2, "kmh": 0, "koers": None}

    def pos(self, meter_noord, kmh=50, koers=0):
        return {"lat": 52.2 + meter_noord / 111195, "lon": 6.2, "kmh": kmh, "koers": koers}

    def test_eerste_en_stilstaand(self):
        self.assertEqual(baken.moet_bakenen(1000, 0, self.B, self.THUIS, None, None), "eerste")
        self.assertEqual(baken.moet_bakenen(1000 + 7200, 1000, self.B, self.pos(50, 0), None, self.THUIS), "")   # 50 m: niet verplaatst
        b = dict(self.B, stilstaand=True)
        self.assertEqual(baken.moet_bakenen(1000 + 1800, 1000, b, self.THUIS, None, self.THUIS), "")
        self.assertEqual(baken.moet_bakenen(1000 + 3600, 1000, b, self.THUIS, None, self.THUIS), "stilstaand")

    def test_rijden(self):
        b = dict(self.B, slim=False)
        self.assertEqual(baken.moet_bakenen(1000 + 600, 1000, b, self.pos(5000), 0, self.THUIS), "")          # 10 min: te vroeg
        self.assertEqual(baken.moet_bakenen(1000 + 1200, 1000, b, self.pos(5000), 0, self.THUIS), "interval")
        self.assertEqual(baken.moet_bakenen(1000 + 30, 1000, self.B, self.pos(5000), 0, self.THUIS), "")       # nooit binnen 1 min
        self.assertEqual(baken.moet_bakenen(1000 + 180, 1000, self.B, self.pos(5000, 100), 0, self.THUIS), "rijden")
        self.assertEqual(baken.moet_bakenen(1000 + 180, 1000, self.B, self.pos(5000, 30), 0, self.THUIS), "")  # 30 km/h: elke 9 min
        self.assertEqual(baken.moet_bakenen(1000 + 540, 1000, self.B, self.pos(5000, 30), 0, self.THUIS), "rijden")
        self.assertEqual(baken.moet_bakenen(1000 + 90, 1000, self.B, self.pos(1000, 50, 90), 0, self.THUIS), "bocht")
        self.assertEqual(baken.moet_bakenen(1000 + 90, 1000, self.B, self.pos(1000, 50, 20), 0, self.THUIS), "")  # flauwe bocht


class TestBaken(unittest.TestCase):
    def setUp(self):
        self.map = tempfile.mkdtemp()
        self.oud = (radio.STATION_FILE, rig.STATION_FILE, radio.RADIO_FILE)
        radio.STATION_FILE = rig.STATION_FILE = os.path.join(self.map, "station.json")
        radio.RADIO_FILE = os.path.join(self.map, "radio.json")
        self.zet(rig.APRS_FREQ)
        self.nu, self.bezig = 100000.0, ""
        self.chat = NepChat()
        self.b = baken.Baken(self.chat, start=False, klok=lambda: self.nu, verbonden=lambda: self.bezig,
                                 log=lambda t: None, wacht=lambda s: None, melder=lambda: None)

    def tearDown(self):
        radio.STATION_FILE, rig.STATION_FILE, radio.RADIO_FILE = self.oud

    def zet(self, freq, **baken_inst):
        b = dict(baken.STANDAARD, aan=True, bron="handmatig", lat=52.2, lon=6.2)
        b.update(baken_inst)
        radio.schrijf(radio.STATION_FILE, {"roepnaam": "PD3PAM-9", "frequentie": freq, "baken": b})

    def test_handmatig(self):
        self.assertEqual(self.b.stap(), "=5212.00N/00612.00E>AX25Chat")
        self.assertEqual(self.chat.link.verzonden[0][:3], ("PD3PAM-9", "APZAXC", ["WIDE1-1", "WIDE2-1"]))
        self.nu += 7200
        self.assertEqual(self.b.stap(), "")                                   # zelfde positie: niets
        self.assertIn("wacht tot je positie verandert", self.b.stand)
        self.zet(rig.APRS_FREQ, lat=52.3)                                     # andere positie ingevuld
        self.assertTrue(self.b.stap())
        self.assertTrue(self.b.nu())                                          # knop Nu: altijd
        self.assertEqual(len(self.chat.link.verzonden), 3)

    def test_telefoon(self):
        baken.TELEFOON["pos"] = None
        self.zet(rig.APRS_FREQ, bron="telefoon")
        self.assertEqual(self.b.stap(), "")
        self.assertIn("telefoon", self.b.stand)
        self.assertEqual(baken.telefoon_positie({"lat": "52.25", "lon": 6.16, "kmh": 80, "koers": 90}, nu=self.nu), "")
        self.assertTrue(self.b.stap().startswith("=5215.00N/00609.60E>090/043"))
        self.nu += 120                                                       # app stuurt niets meer: te oud
        self.assertIsNone(self.b.positie(baken.instellingen()))
        self.assertTrue(baken.telefoon_positie({"lat": "x", "lon": 6}))
        self.assertTrue(baken.telefoon_positie({"lat": 0, "lon": 0}))
        f = {"aan": "1", "bron": "telefoon", "interval": "20", "symbool": ">", "pad": "WIDE1-1"}
        self.assertEqual(baken.verwerk(f)[0], [])                            # geen poort of positie nodig
        self.assertEqual(baken.instellingen()["bron"], "telefoon")
        baken.TELEFOON["pos"] = None

    def test_wacht_op_frequentie_en_bbs(self):
        self.zet(144925000)                                                   # geen CAT: kan niet even wisselen
        self.assertEqual(self.b.stap(), "")
        self.assertIn("144,925", self.b.stand)
        self.assertIn("geen CAT", self.b.stand)
        self.zet(rig.APRS_FREQ)
        self.bezig = "PD4R-12"
        self.assertEqual(self.b.stap(), "")
        self.assertIn("Gepauzeerd", self.b.stand)
        self.assertEqual(self.b.nu(), "")                                     # ook Nu niet tijdens een BBS-verbinding
        self.bezig = ""
        self.assertTrue(self.b.stap())

    def met_cat(self, modem=1200):
        """Doe alsof er een IC-9700 met CAT is; onthoud wat er met de set gebeurt."""
        self.set_log = []
        oud = (rig.zet_set, rig.cat_actief, radio.modem, radio.instellingen)
        self.addCleanup(lambda: setattr(rig, "zet_set", oud[0]) or setattr(rig, "cat_actief", oud[1])
                        or setattr(radio, "modem", oud[2]) or setattr(radio, "instellingen", oud[3]))
        rig.zet_set = lambda r, freq=None: self.set_log.append(("set", rig.doelfrequentie(), rig.doelmode(r))) or []
        rig.cat_actief = lambda r: True
        radio.modem = lambda r, doel=None: modem
        radio.instellingen = lambda: {"cat_model": 3081}
        stuur = self.chat.link.send_info

        def send_info(info, dest=None, via=()):
            self.set_log.append(("zend", rig.doelfrequentie(), self.chat.gepauzeerd))
            return stuur(info, dest, via)
        self.chat.link.send_info = send_info

    def test_even_naar_144800(self):
        self.met_cat()
        self.zet(144925000)
        self.assertTrue(self.b.stap())
        self.assertEqual(self.set_log, [("set", 144800000, "PKTFM"),          # even naar 144,800 FM-D
                                        ("zend", 144800000, True),            # zenden; chat wacht
                                        ("set", 144925000, rig.doelmode({}))])  # en terug
        self.assertIsNone(rig.TIJDELIJK)
        self.assertFalse(self.chat.gepauzeerd)
        self.assertFalse(self.b.weg)

    def test_eigen_aprs_frequentie(self):
        """Buiten Europa: baken op de zelf ingestelde APRS-frequentie (bijv. 144,390)."""
        self.met_cat()
        self.zet(144925000)
        radio.schrijf(radio.STATION_FILE, dict(radio.station(), aprs_freq=144390000))
        self.assertTrue(self.b.stap())
        self.assertEqual([x[:2] for x in self.set_log],
                         [("set", 144390000), ("zend", 144390000), ("set", 144925000)])

    def test_terug_als_ptt_nog_aan(self):
        # Vlak na het zenden staat de PTT (via CAT) soms nog aan: zet_set weigert dan. Blijven proberen tot het lukt.
        self.met_cat()
        self.zet(144925000)
        pogingen = []

        def zet_set(r, freq=None):
            if rig.doelfrequentie() == 144925000 and len(pogingen) < 2:
                pogingen.append(1)
                return [rig.ZendtNog("De set zendt nu; probeer het zo opnieuw.")]
            self.set_log.append(("set", rig.doelfrequentie(), rig.doelmode(r)))
            return []
        rig.zet_set = zet_set
        self.assertTrue(self.b.stap())
        self.assertEqual(len(pogingen), 2)
        self.assertEqual(self.set_log[-1][:2], ("set", 144925000))            # toch terug op 144,925

    def test_niet_bij_andere_snelheid(self):
        self.met_cat(modem=9600)
        self.zet(438175000)
        self.assertEqual(self.b.stap(), "")
        self.assertIn("9600 baud", self.b.stand)
        self.assertEqual(self.set_log, [])

    def test_hf_even_naar_10147(self):
        self.met_cat(modem=300)
        radio.instellingen = lambda: {"cat_model": 3073}                     # IC-7300: alleen HF
        self.zet(14102500, band="hf")
        self.assertTrue(self.b.stap())
        self.assertEqual(self.set_log, [("set", 10147600, "PKTUSB"),          # even naar 10,1476 USB-D
                                        ("zend", 10147600, True),
                                        ("set", 14102500, rig.doelmode({}))])
        self.assertEqual(self.chat.link.verzonden[0][2], [])                  # op HF standaard geen pad
        self.assertIsNone(rig.TIJDELIJK)

    def test_hf_weigeringen(self):
        self.met_cat(modem=1200)
        radio.instellingen = lambda: {"cat_model": 3070}                     # IC-7100: HF en 2 m
        self.zet(144925000, band="hf")                                        # 1200 baud: Direwolf zou moeten wisselen
        self.assertEqual(self.b.stap(), "")
        self.assertIn("300 baud", self.b.stand)
        radio.modem = lambda r, doel=None: 300
        radio.instellingen = lambda: {"cat_model": 3081}
        self.zet(14102500, band="hf")                                         # IC-9700 kan geen HF
        self.assertEqual(self.b.stap(), "")
        self.assertIn("kan niet op HF", self.b.stand)
        radio.instellingen = lambda: {"cat_model": 3073}
        self.zet(14102500)                                                    # IC-7300 en baken op 2 m
        self.assertEqual(self.b.stap(), "")
        self.assertIn("kan niet op 2 m", self.b.stand)
        self.assertEqual(self.set_log, [])

    def test_hf_interval(self):
        b = dict(baken.STANDAARD, band="hf", interval_hf=30)
        thuis, weg = {"lat": 52.2, "lon": 6.2}, {"lat": 52.3, "lon": 6.2, "kmh": 90, "koers": 0}
        self.assertEqual(baken.moet_bakenen(1000 + 1200, 1000, b, weg, 0, thuis), "")        # geen SmartBeaconing
        self.assertEqual(baken.moet_bakenen(1000 + 1800, 1000, b, weg, 0, thuis), "interval")
        self.assertEqual(baken.moet_bakenen(1000 + 1800, 1000, b, thuis, 0, thuis), "")      # stilstaand uit
        b["stilstaand"] = True
        self.assertEqual(baken.moet_bakenen(1000 + 1800, 1000, b, thuis, 0, thuis), "stilstaand")
        self.zet(rig.APRS_HF_FREQ, band="hf", pad_hf="")                     # Station al op 10,1476: meteen
        self.assertTrue(self.b.stap())

    def test_verwerk_hf(self):
        f = {"aan": "1", "bron": "handmatig", "lat": "52", "lon": "6", "band": "hf", "interval_hf": "60", "pad_hf": ""}
        self.assertEqual(baken.verwerk(f)[0], [])
        b = baken.instellingen()
        self.assertEqual((b["band"], b["interval_hf"], b["pad_hf"]), ("hf", 60, ""))
        self.assertTrue(baken.verwerk(dict(f, pad_hf="WIDE1-1,WIDE2-1"))[0])                 # op HF hoogstens één
        self.assertIn("10,1476", baken.html(""))

    def test_verwerk_aprs_frequentie(self):
        f = {"bron": "handmatig", "lat": "12,1", "lon": "-68,2"}
        self.assertEqual(baken.verwerk(dict(f, aprs_freq="144.390"))[0], [])
        self.assertEqual(rig.aprs_freq(), 144390000)
        self.assertIn("2 m: 144,390 MHz", baken.html(""))
        self.assertIn('value="144390000"', rig.html_frequentie_keuze(0))
        self.assertIn(144390000, rig.frequentie_keuzes())
        self.assertEqual(radio.verwerk_station({"roepnaam": "PJ4NX", "frequentie": "144390000"})[0], [])
        self.assertEqual(rig.aprs_freq(), 144390000)                          # Station opslaan laat hem staan
        self.assertEqual(baken.verwerk(f)[0], [])                             # formulier zonder dit veld ook
        self.assertEqual(rig.aprs_freq(), 144390000)
        for fout in ("10,1476", "438,175", "abc"):
            self.assertTrue(baken.verwerk(dict(f, aprs_freq=fout))[0])
        self.assertEqual(rig.aprs_freq(), 144390000)
        self.assertEqual(baken.verwerk(dict(f, aprs_freq=""))[0], [])         # leeg = weer 144,800
        self.assertEqual(rig.aprs_freq(), 144800000)
        self.assertNotIn("aprs_freq", radio.station())

    def test_uit(self):
        self.zet(rig.APRS_FREQ, aan=False)
        self.assertEqual(self.b.stap(), "")
        self.assertEqual(self.chat.link.verzonden, [])

    def test_verwerk(self):
        fouten, _ = baken.verwerk({"aan": "1", "bron": "handmatig", "lat": "52,1234", "lon": "6,5", "interval": "15",
                                   "symbool": "b", "commentaar": "Op de fiets", "pad": "wide1-1"})
        self.assertEqual(fouten, [])
        b = baken.instellingen()
        self.assertEqual((b["lat"], b["lon"], b["interval"], b["symbool"], b["pad"], b["slim"]),
                         (52.1234, 6.5, 15, "b", "WIDE1-1", False))
        self.assertTrue(baken.verwerk({"aan": "1", "bron": "handmatig"})[0])               # geen positie
        self.assertTrue(baken.verwerk({"lat": "95", "lon": "6"})[0])
        self.assertEqual(radio.station()["frequentie"], rig.APRS_FREQ)                    # Station blijft


class NepMelder:
    """Doet alsof Direwolf via AGW meldt wanneer hij zendt. tijd=None: Direwolf meldt niets (kanaal bezet)."""

    def __init__(self, tijd, bij_wachten=None):
        self.tijd, self.bij_wachten, self.gevraagd, self.dicht = tijd, bij_wachten, [], False

    def wacht(self, van, info, seconden):
        self.gevraagd.append((van, info, seconden))
        if self.bij_wachten:
            self.bij_wachten()
        return self.tijd

    def close(self):
        self.dicht = True


class TestEchtGezonden(TestBaken):
    """De set gaat pas terug als Direwolf meldt dat het baken de lucht in ging (plus de zendtijd)."""

    def melder(self, tijd, bij_wachten=None):
        self.m = NepMelder(tijd, bij_wachten)
        self.b.melder = lambda: self.m
        self.gewacht = []
        self.b.wacht = self.gewacht.append

    def test_wacht_op_direwolf(self):
        self.met_cat()
        self.zet(144925000, pad="")
        self.melder(self.nu + 2, bij_wachten=lambda: self.set_log.append(("wacht op Direwolf", rig.doelfrequentie())))
        info = self.b.stap()
        self.assertTrue(info)
        self.assertEqual([x[0] for x in self.set_log], ["set", "zend", "wacht op Direwolf", "set"])
        self.assertEqual(self.set_log[2][1], 144800000)                       # wachten gebeurt op 144,800
        self.assertEqual(self.m.gevraagd, [("PD3PAM-9", info, baken.MAX_ZEND_SEC)])
        self.assertEqual(self.gewacht[0], baken.OVERSCHAKEL_SEC)
        self.assertNotIn(baken.ZEND_SEC, self.gewacht)                        # geen vaste 6 s meer
        self.assertTrue(1 < self.gewacht[1] < 3)                               # zendtijd: TXDELAY + ~0,5 s data
        self.assertTrue(self.m.dicht)
        self.assertIn("Door Direwolf gezonden om", self.b.na_het_zenden())
        self.assertNotIn("digipeater", self.b.na_het_zenden())                # geen pad: niets te verwachten

    def test_niet_gezonden(self):
        self.met_cat()
        self.zet(144925000)
        self.melder(None)
        self.assertEqual(self.b.stap(), "")
        self.assertIn("geen vrij kanaal", self.b.stand)
        self.assertEqual(self.set_log[-1], ("set", 144925000, rig.doelmode({})))   # wel terug
        self.assertFalse(self.chat.gepauzeerd)
        self.assertEqual(self.b.laatst, self.nu)                              # niet elke 5 s opnieuw
        self.assertIn("niet gezonden", self.b.na_het_zenden())
        self.nu += 10
        self.assertEqual(self.b.stap(), "")

    def test_digipeater_herhaalt(self):
        self.met_cat()
        self.zet(144925000)                                                   # pad WIDE1-1,WIDE2-1

        def digi():                                                           # terwijl de set op 144,800 staat
            self.b.eigen_gehoord("PD3PAM-9", ["PI1APA*", "WIDE1*", "WIDE2-1"], self.b.laatst_info)
        self.melder(self.nu + 1, bij_wachten=digi)
        self.assertTrue(self.b.stap())
        self.assertEqual(self.b.echo, "PI1APA")
        self.assertIn("herhaald door PI1APA", self.b.na_het_zenden())
        self.assertIn("herhaald door PI1APA", baken.html("", self.b))

    def test_op_de_bakenfrequentie_zelf(self):
        self.melder(self.nu + 1)
        self.assertTrue(self.b.stap())
        self.assertEqual(len(self.m.gevraagd), 1)
        self.assertIn("(Nog) geen digipeater", self.b.na_het_zenden())
        self.b.eigen_gehoord("PD3PAM-9", ["WIDE1*", "WIDE2-1"], "iets anders")     # ander frame: telt niet
        self.assertEqual(self.b.echo, "")
        self.b.eigen_gehoord("PD3PAM-9", ["WIDE1*", "WIDE2-1"], self.b.laatst_info)  # later, zonder roepnaam
        self.assertEqual(self.b.echo, "een digipeater")
        self.b.eigen_gehoord("PD3PAM-9", ["PI1DTC*", "WIDE2*"], self.b.laatst_info)
        self.assertEqual(self.b.echo, "PI1DTC")

    def test_niet_twee_tegelijk(self):
        self.b.bezig.acquire()
        self.assertEqual(self.b.nu(), "")
        self.b.bezig.release()
        self.assertTrue(self.b.nu())


class TestHulp(unittest.TestCase):
    def test_digipeater(self):
        self.assertEqual(baken.digipeater(["WIDE1-1", "WIDE2-1"]), "")
        self.assertEqual(baken.digipeater(["PI1APA*", "WIDE1*", "WIDE2-1"]), "PI1APA")
        self.assertEqual(baken.digipeater(["PI1APA*", "PD4R-10*", "WIDE2*"]), "PD4R-10")
        self.assertEqual(baken.digipeater(["WIDE1*", "WIDE2-1"]), "een digipeater")

    def test_zendtijd(self):
        self.assertAlmostEqual(baken.zendtijd(60, 1200, 300), 0.3 + 66 * 8 * 1.1 / 1200 + 0.6, places=3)
        self.assertGreater(baken.zendtijd(60, 300, 300), 2)                   # HF: 300 baud is traag

    def test_eigen_zenden(self):
        """EigenZenden tegen een nagebootste AGW-poort: wacht op het 'T'-pakket van het eigen frame."""
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        m = agw.EigenZenden.open(srv.getsockname())
        c, _ = srv.accept()
        self.assertEqual(c.recv(36)[4:5], b"m")                              # monitor aan
        c.sendall(agw.pakket("U", "PA1XYZ", "APRS", " 1:Fm PA1XYZ To APRS <UI>[12:00:00]\r=5212.00N\r\0")
                  + agw.pakket("T", "PD3PAM-9", "APZAXC", " 1:Fm PD3PAM-9 To APZAXC <UI>[12:00:01]\r=520\r\0")
                  + agw.pakket("T", "PD3PAM-9", "APZAXC", " 1:Fm PD3PAM-9 To APZAXC <UI>[12:00:02]\r=5212.00N\r\0"))
        self.assertTrue(m.wacht("PD3PAM-9", "=5212.00N", 2))
        self.assertIsNone(m.wacht("PD3PAM-9", "=5212.00N", 0.3))              # niets meer: na de tijd None
        m.close()
        c.close()
        srv.close()
        self.assertIsNone(agw.EigenZenden.open(("127.0.0.1", 1)))             # niets op die poort


@unittest.skipUnless(shutil.which("direwolf"), "Direwolf niet geïnstalleerd")
class TestEchteDirewolf(unittest.TestCase):
    """Met een echte Direwolf (zonder geluidskaart): meldt hij een via KISS gezonden frame op de AGW-poort?"""

    def test_t_melding(self):
        map_ = tempfile.mkdtemp()
        conf = os.path.join(map_, "direwolf.conf")
        with open(conf, "w") as f:
            f.write("ADEVICE udp:17355 null\nACHANNELS 1\nCHANNEL 0\nMYCALL PD3PAM\nMODEM 1200\nTXDELAY 30\n"
                    "KISSPORT 18001\nAGWPORT 18000\n")
        p = subprocess.Popen(["direwolf", "-c", conf, "-t", "0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(p.wait)
        self.addCleanup(p.terminate)
        eind, m = time.time() + 10, None
        while time.time() < eind and not m:
            time.sleep(0.3)
            m = agw.EigenZenden.open(("127.0.0.1", 18000))
        self.assertIsNotNone(m)
        self.addCleanup(m.close)
        k = ax25.KissLink("127.0.0.1", 18001, "PD3PAM-9", lambda *a: None, log=lambda t: None)
        self.addCleanup(k.close)
        self.assertTrue(k.connected.wait(10))
        info = "=5212.00N/00612.00E>AX25Chat"
        t0 = time.time()
        self.assertTrue(k.send_info(info, via=["WIDE1-1"]))
        t = m.wacht("PD3PAM-9", info, 15)
        self.assertIsNotNone(t)
        self.assertLess(t - t0, 10)


class TestGps(unittest.TestCase):
    def test_pty(self):
        moeder, kind = pty.openpty()
        pad = os.ttyname(kind)
        g = baken.Gps(lambda: pad, log=lambda t: None)
        eind = time.time() + 5
        while time.time() < eind and not g.positie():
            os.write(moeder, (nmea("GPGGA,123519,5212.34,N,00612.34,E,1,08,0.9,10.0,M,46.9,M,,") + "\r\n" + RMC + "\r\n").encode())
            time.sleep(0.3)
        p = g.positie()
        self.assertIsNotNone(p)
        self.assertAlmostEqual(p["lat"], 52 + 12.34 / 60)

    def test_is_gps(self):
        moeder, kind = pty.openpty()
        os.write(moeder, (RMC + "\r\n").encode())
        self.assertTrue(baken.is_gps(os.ttyname(kind), 2))
        moeder2, kind2 = pty.openpty()
        os.write(moeder2, b"FA14425000000;\r\n")                  # geen NMEA (bijv. een set)
        self.assertFalse(baken.is_gps(os.ttyname(kind2), 1))


if __name__ == "__main__":
    unittest.main()
