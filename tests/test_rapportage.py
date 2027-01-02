"""Tests voor het melden van gehoorde stations aan PSKReporter (tabblad Rapportage)."""

import os
import sys
import tempfile
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))
sys.path.insert(0, os.path.join(HIER, "..", "chat"))
sys.path.insert(0, HIER)

import ax25chat_radio as radio            # noqa: E402
import ax25chat_rapportage as rp          # noqa: E402
import ax25chat_rig as rig                # noqa: E402
import ax25chat_systeem as systeem        # noqa: E402


class NepOpslag:
    def stations(self, sinds=0):
        return [{"call": "PD4R-12", "lat": 52.25, "lon": 6.16}]

    def locators(self, sinds=0):
        return [{"call": "PI1ABC-1", "locator": "JO22XX"}]


class NepChat:
    def __init__(self):
        self.opslag = NepOpslag()
        self.bij_gehoord = []

    def mijn_call(self):
        return "PD3PAM"

    def is_mij(self, call):
        return call.split("-")[0].upper() == "PD3PAM"


class TestIpfix(unittest.TestCase):
    def test_locator(self):
        self.assertEqual(rp.van_positie(52.25, 6.16), "JO32BG")
        self.assertEqual(rp.van_positie(-33.85, 151.2), "QF56OD")

    def test_basis(self):
        self.assertEqual(rp.basis("pd4r-12"), "PD4R")
        self.assertEqual(rp.basis("PI1APA*"), "PI1APA")
        for fout in ("WIDE2-1", "ID", "CQ", "BEACON", "APZAXC", "12345"):
            self.assertEqual(rp.basis(fout), "", fout)

    def test_pakket_terug_te_lezen(self):
        rx = rp.ontvanger("PD3PAM", "JO32BG", "AX25Chat 0.58", "X-50")
        recs = [rp.zender_record({"call": "PD4R", "hz": 144925000, "tijd": 1700000000, "locator": "JO32BG"}),
                rp.zender_record({"call": "PI1ABC", "hz": 144925000, "tijd": 1700000010, "locator": ""})]
        data = rp.pakket(7, 0x12345678, rx, recs, True, nu=1700000100)
        self.assertEqual(len(data) % 4, 0)
        p = rp.lees_pakket(data)
        self.assertEqual((p["versie"], p["lengte"], p["volg"], p["sessie"]), (10, len(data), 7, 0x12345678))
        self.assertEqual([s for s, _ in p["sets"]], [3, 2, 0x9992, 0x9993])
        self.assertEqual(dict(p["sets"])[3], 44)            # zoals WSJT-X/JS8Call met antenne-veld
        self.assertEqual(dict(p["sets"])[2], 52)
        self.assertEqual(p["ontvanger"], ["PD3PAM", "JO32BG", "AX25Chat 0.58", "X-50"])
        self.assertEqual(p["zenders"][0], {"call": "PD4R", "hz": 144925000, "modus": "PKT", "bron": 1,
                                           "locator": "JO32BG", "tijd": 1700000000})
        self.assertEqual(p["zenders"][1]["locator"], "")
        zonder = rp.lees_pakket(rp.pakket(8, 1, rx, recs, False))
        self.assertEqual([s for s, _ in zonder["sets"]], [0x9992, 0x9993])


class TestMelden(unittest.TestCase):
    def setUp(self):
        self.map = tempfile.mkdtemp()
        self.oud = (radio.STATION_FILE, rig.STATION_FILE, systeem.IS_PI, rig.TIJDELIJK)
        radio.STATION_FILE = rig.STATION_FILE = os.path.join(self.map, "station.json")
        systeem.IS_PI = False
        self.nu = 1700000000.0
        self.verstuurd = []
        self.chat = NepChat()
        self.r = rp.Rapportage(self.chat, mijn_positie=lambda: {"lat": 52.25, "lon": 6.16}, software="AX25Chat test",
                               log=lambda t: None, klok=lambda: self.nu, start=False,
                               stuur=lambda d, w: self.verstuurd.append((rp.lees_pakket(d), w)))
        self.zet()

    def tearDown(self):
        radio.STATION_FILE, rig.STATION_FILE, systeem.IS_PI, rig.TIJDELIJK = self.oud

    def zet(self, station=144925000, tekstbaken=None, **t):
        inst = dict(rp.STANDAARD, aan=True)
        inst.update(t)
        s = {"roepnaam": "PD3PAM", "frequentie": station, "rapportage": inst}
        if tekstbaken is not None:
            s["tekstbaken"] = {"aan": True, "frequentie": tekstbaken}
        radio.schrijf(radio.STATION_FILE, s)

    def hoor(self, van, pad=()):
        for f in self.chat.bij_gehoord:
            f(van, list(pad), "tekst")

    def test_meldt_gehoorde_stations_eens_per_5_minuten(self):
        self.hoor("PD4R-12")
        self.hoor("PA1XYZ-7", ["PI1APA*", "WIDE2-1"])        # via een digipeater: de digipeater melden
        self.hoor("PD3PAM-9")                                 # mijn eigen roepnaam: nooit
        self.assertEqual(self.r.stap(), 2)
        p, waar = self.verstuurd[0]
        self.assertEqual(waar, rp.ECHT)                       # meteen naar de echte server
        self.assertEqual(p["ontvanger"], ["PD3PAM", "JO32BG", "AX25Chat test", ""])
        self.assertEqual({z["call"]: z["locator"] for z in p["zenders"]}, {"PD4R": "JO32BG", "PI1APA": ""})
        self.assertTrue(all(z["hz"] == 144925000 and z["modus"] == "PKT" for z in p["zenders"]))
        self.nu += 10
        self.r.stap()
        self.assertIn("laatste melding om", self.r.stand)     # niet terug naar 'nog niemand gehoord'
        self.hoor("PA2AAA")
        self.nu += 60
        self.assertEqual(self.r.stap(), 0)                    # niet binnen 5 minuten
        self.nu += 300
        self.assertEqual(self.r.stap(), 1)
        self.hoor("PD4R")                                     # zelfde frequentie: pas na 25 minuten opnieuw
        self.nu += 400
        self.assertEqual(self.r.stap(), 0)
        self.nu += 1100                                       # ruim 25 minuten na de eerste melding
        self.hoor("PD4R")
        self.assertEqual(self.r.stap(), 1)

    def test_alleen_als_de_set_er_echt_staat(self):
        """PJ4NX, 30-12: Station op 144,390, maar een HF-set blijft op HF staan; HF-packet werd als 2 m gemeld."""
        self.zet(station=144390000)
        cat = {"ptt_methode": "CAT", "cat_model": 3073, "cat_poort": "/dev/x"}
        with mock.patch.object(rp.radio, "instellingen", return_value=cat):
            for echt, woord in ((14105000, "de set staat op 14,105 MHz"), (None, "niet uit te lezen")):
                with mock.patch.object(rig, "lees_frequentie", return_value=echt):
                    self.hoor("KB8UVN")
                self.assertIn(woord, self.r.laatst_gehoord[2])
                self.assertEqual(self.r.wacht, {})
            with mock.patch.object(rig, "lees_frequentie", return_value=144390000) as lees:
                self.hoor("KB8UVN")
                self.hoor("KB8UVN")
            self.assertEqual(lees.call_count, 1)              # staat al klaar: de set niet nog eens vragen
        self.assertEqual(self.r.wacht["KB8UVN"]["hz"], 144390000)

    def test_pakket_tijdens_het_wisselen(self):
        """Bij het wisselen staat Station al op de nieuwe frequentie terwijl Direwolf en de set nog op de oude staan."""
        import ax25chat_web as web
        self.zet(station=14105000)
        cat = {"ptt_methode": "CAT", "cat_model": 3068, "cat_poort": "/dev/x", "geluidskaart": "x"}
        set_hz = [14105000]

        def herstart(r, roepnaam, met_rig=True):              # Direwolf stopt pas hier: nog net een HF-pakket
            self.assertEqual(rig.doelfrequentie(), 144390000)
            self.hoor("KB8UVN")
            return []

        def zet_set(r):
            set_hz[0] = rig.doelfrequentie()
            return []
        with mock.patch.object(rp.radio, "instellingen", return_value=cat), \
                mock.patch.object(radio, "pas_toe", side_effect=herstart), \
                mock.patch.object(rig, "zet_set", side_effect=zet_set), \
                mock.patch.object(rig, "frequentie_keuzes", return_value=[144390000]), \
                mock.patch.object(rig, "lees_frequentie", side_effect=lambda *a: set_hz[0]):
            self.assertEqual(web.station_opslaan({"roepnaam": "PJ4NX", "frequentie": "144390000"}), ([], []))
            self.assertEqual(self.r.wacht, {})
            self.assertIn("de set staat op 14,105 MHz", self.r.laatst_gehoord[2])
            self.hoor("PJ4ABC")                               # na het wisselen gewoon weer melden
        self.assertEqual(list(self.r.wacht), ["PJ4ABC"])

    def test_zonder_cat_geldt_station(self):
        with mock.patch.object(rig, "lees_frequentie", side_effect=AssertionError("geen CAT")):
            self.hoor("PD4R")
        self.assertIn("PD4R", self.r.wacht)

    def test_set_weigert_frequentie(self):
        antwoord = {"t": (True, ["PTT: 0"]), "f": (True, ["Frequency: 14105000"])}
        with mock.patch.object(rig, "opdracht", side_effect=lambda c, *a: antwoord.get(c, (False, []))):
            meld = rig.zet_set({"cat_model": 1035}, 144390000)
        self.assertIn("weigert 144,390 MHz en staat nog op 14,105 MHz", meld[0])
        self.assertTrue(meld[0].startswith("Frequentie zetten lukte niet"))

    def test_aprs_wordt_nooit_gemeld(self):
        """Een FTM-200D zonder CAT met dual receive hoort ook 144,800: die APRS-pakketten niet als 144,925 melden."""
        for f in self.chat.bij_gehoord:
            f("DB0PBG-5", ["PD1RAC-10*", "WIDE2-1"], "!5212.34N/00612.34E#PHG", aan="APNU19")
            f("PA1ES-7", [], "`c_Vm6hk/`\"49}", aan="T2SP0W")                     # Mic-E
            f("PD2V-9", [], ":PD3PAM   :Hoi{1", aan="APDR16")                     # APRS-bericht van APRSdroid
        self.assertIn("APRS", self.r.laatst_gehoord[2])
        self.assertEqual(self.r.stap(), 0)
        for f in self.chat.bij_gehoord:
            f("PA1ABC-7", [], ":PD3PAM   :Hoi{1", aan="APZAXC")                   # chat van AX25Chat: wel
            f("PD4R-12", [], "PD4R-12 BPQ node", aan="ID")                       # node-baken: wel
        self.assertEqual(self.r.stap(), 2)

    def test_templates_eerste_drie_pakketten(self):
        soorten = []
        for i in range(5):
            self.hoor(f"PA{i}AAA")
            self.assertEqual(self.r.stap(), 1)
            soorten.append(3 in [s for s, _ in self.verstuurd[-1][0]["sets"]])
            self.nu += 400
        self.assertEqual(soorten, [True, True, True, False, False])
        self.nu += 3600
        self.hoor("PA9AAA")
        self.r.stap()
        self.assertIn(3, [s for s, _ in self.verstuurd[-1][0]["sets"]])

    def test_niet_op_aprs_cb_of_uit(self):
        self.zet(station=144800000)
        self.hoor("PD4R")
        self.assertEqual(self.r.stap(), 0)
        radio.schrijf(radio.STATION_FILE, dict(radio.station(), frequentie=144390000, aprs_freq=144390000))
        self.assertEqual(rp.frequenties(), {})                # zelf ingestelde APRS-frequentie: ook niet
        self.assertIn("APRS (144,390 MHz)", rp.html(""))
        self.zet(station=27235000)
        self.hoor("PD4R")
        self.assertEqual(self.r.stap(), 0)
        self.zet(aan=False)
        self.hoor("PD4R")
        self.assertEqual(self.r.stap(), 0)
        self.assertIn("uit", self.r.stand)
        self.zet()
        rig.TIJDELIJK = 144800000                            # set even op 144,800 voor het APRS-baken
        self.hoor("PD4R")
        self.assertEqual(self.r.wacht, {})
        self.assertEqual(self.verstuurd, [])

    def test_tekstbakenfrequentie(self):
        self.zet(station=144900000, tekstbaken=144925000, chat=False)
        self.hoor("PD4R")                                     # set staat op 144,900: niet melden
        self.assertEqual(self.r.wacht, {})
        rig.TIJDELIJK = 144925000                            # even op de tekstbakenfrequentie
        self.hoor("PD4R")
        self.assertEqual(self.r.stap(), 1)
        self.assertEqual(self.verstuurd[0][0]["zenders"][0]["hz"], 144925000)

    def test_echt_en_locator(self):
        self.zet(proef=True, locator="JO22AB")               # oude proefstand: toch de echte server
        self.hoor("PD4R")
        self.r.stap()
        p, waar = self.verstuurd[0]
        self.assertEqual(waar, rp.ECHT)
        self.assertEqual(p["ontvanger"][1], "JO22AB")
        self.r.mijn_positie = lambda: None
        self.zet(locator="")
        self.hoor("PA1AAA")
        self.nu += 400
        self.assertEqual(self.r.stap(), 0)
        self.assertIn("locator", self.r.stand)

    def test_niet_op_de_pi(self):
        systeem.IS_PI = True
        self.hoor("PD4R")
        self.assertEqual(self.r.stap(), 0)
        self.assertIn("Pi", rp.html("", self.r))

    def test_formulier(self):
        fouten, _ = rp.verwerk({"aan": "1", "locator": "XYZ"})
        self.assertTrue(fouten)
        fouten, melding = rp.verwerk({"aan": "1", "chat": "1", "locator": "jo32bg", "antenne": "X-50"})
        self.assertEqual(fouten, [])
        t = rp.instellingen()
        self.assertEqual((t["locator"], t["tekstbaken"]), ("JO32BG", False))
        self.assertNotIn("proef", t)
        self.assertNotIn("Echt melden", rp.html("", self.r))
        self.assertIn("PSKReporter", rp.html("", self.r))

    def test_hf_ssb_dial_plus_toon(self):
        self.zet(station=14102500)
        radio.schrijf(radio.STATION_FILE, dict(radio.station(), mode="PKTUSB"))
        self.hoor("IW2OHX-15")
        self.r.stap()
        self.assertEqual(self.verstuurd[0][0]["zenders"][0]["hz"], 14104200)
        self.zet(station=144925000)                             # FM: de frequentie zelf
        self.assertEqual(rp.rf_frequentie(144925000), 144925000)

    def test_laatst_gehoord_zegt_waarom(self):
        self.hoor("PD4R-12")
        self.assertIn("klaar om gemeld", self.r.laatst_gehoord[2])
        self.r.stap()
        self.nu += 400
        self.hoor("PD4R-12")
        self.assertIn("al gemeld", self.r.laatst_gehoord[2])
        self.zet(station=144800000)
        self.hoor("PA1AAA")
        self.assertIn("144,8", self.r.laatst_gehoord[2])
        self.assertIn("Laatst gehoord", rp.html("", self.r))

    def test_fout_bij_versturen_niet_stil(self):
        def kapot(d, w):
            raise TypeError("iets onverwachts")
        self.r._stuur = kapot
        self.hoor("PD4R")
        self.assertEqual(self.r.stap(), 0)
        self.assertIn("iets onverwachts", self.r.stand)
        self.assertIn("PD4R", self.r.wacht)                  # volgende keer opnieuw

    def test_tekstbakenzin_alleen_bij_andere_frequentie(self):
        zin = "daar luistert de set alleen even"
        self.zet(station=144925000, tekstbaken=144925000)
        self.assertNotIn(zin, rp.html("", self.r))
        self.zet(station=144900000, tekstbaken=144925000)
        self.assertIn(zin, rp.html("", self.r))


class NepSock:
    def __init__(self, familie, *a):
        self.familie, self.verstuurd = familie, []

    def bind(self, a):
        pass

    def sendto(self, data, adres):
        if self.familie == NepSock.kapot:
            raise OSError("Network is unreachable")
        self.verstuurd.append(adres)


class TestUdp(unittest.TestCase):
    def setUp(self):
        import socket
        self.socket, self.oud = socket, socket.socket
        socket.socket = NepSock
        self.r = rp.Rapportage(NepChat(), start=False, log=lambda t: None)
        self.adressen = [(socket.AF_INET6, socket.SOCK_DGRAM, 17, "", ("2001:db8::1", 4739, 0, 0)),
                         (socket.AF_INET, socket.SOCK_DGRAM, 17, "", ("192.0.2.1", 4739))]

    def tearDown(self):
        self.socket.socket = self.oud

    def test_ipv6_eerst_en_terugval(self):
        NepSock.kapot = None
        self.r._udp(b"x", rp.ECHT, opzoeken=lambda *a: self.adressen)
        self.assertEqual(self.r.via, "IPv6")
        sock6 = self.r.socks[self.socket.AF_INET6]
        self.r._udp(b"x", rp.ECHT, opzoeken=lambda *a: self.adressen)
        self.assertIs(self.r.socks[self.socket.AF_INET6], sock6)      # zelfde socket, dus zelfde bronpoort
        NepSock.kapot = self.socket.AF_INET6                            # geen IPv6-route
        self.r._udp(b"x", rp.ECHT, opzoeken=lambda *a: self.adressen)
        self.assertEqual(self.r.via, "IPv4")
        NepSock.kapot = None
        with self.assertRaises(OSError):
            self.r._udp(b"x", rp.ECHT, opzoeken=lambda *a: [])


if __name__ == "__main__":
    unittest.main()
