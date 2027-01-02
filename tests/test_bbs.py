"""
Tests voor connected mode (BBS): het AGW-protocol, de sessie en de eigen BBS-lijst. Zonder Direwolf.
Met twee echte Direwolfs en een nagebootste BBS: zie tests/nep_bbs.py en docs/TESTPLAN.md.

    python3 -m unittest discover -s tests
"""

import os
import sys
import tempfile
import threading
import time
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))
sys.path.insert(0, os.path.join(HIER, "..", "chat"))

import ax25chat_agw as agw      # noqa: E402
import ax25chat_bbs as bbs      # noqa: E402
import ax25chat_radio as radio  # noqa: E402
import ax25chat_rig as rig      # noqa: E402


class NepAgw:
    """Doet alsof het de AGW-poort van Direwolf is: onthoudt wat er gestuurd wordt."""

    def __init__(self):
        self.gestuurd = []
        self.verbonden = threading.Event()
        self.verbonden.set()

    def _s(self, *x):
        self.gestuurd.append(x)
        return True

    def aanmelden(self, mijn):
        return self._s("X", mijn)

    def afmelden(self, mijn):
        return self._s("x", mijn)

    def opnieuw(self):
        return self._s("opnieuw")

    def verbind(self, mijn, naar, via=()):
        return self._s("v", mijn, naar, tuple(via)) if via else self._s("C", mijn, naar)

    def tekst(self, mijn, naar, data):
        return self._s("D", mijn, naar, data)

    def verbreek(self, mijn, naar):
        return self._s("d", mijn, naar)



class TestSsidNul(unittest.TestCase):
    """PD3PAM-0 is op de lucht 'PD3PAM': met -0 herkende Direwolf de UA van de node niet (steeds opnieuw SABM)."""

    def test_schoon_call(self):
        for invoer, uit in (("pd3pam-0", "PD3PAM"), (" PD3PAM-7 ", "PD3PAM-7"), ("PD4R-10", "PD4R-10"), ("", "")):
            self.assertEqual(agw.schoon_call(invoer), uit)

    def test_agw_pakket_zonder_nul(self):
        p = agw.pakket("C", "PD3PAM-0", "PD4R-12")
        self.assertEqual(agw._call(p[8:18]), "PD3PAM")
        self.assertEqual(agw._call(p[18:28]), "PD4R-12")

class Basis(unittest.TestCase):
    def setUp(self):
        self.map = tempfile.mkdtemp()
        self.oud = (radio.STATION_FILE, rig.STATION_FILE, radio.RADIO_FILE)
        self.oude_logmap, bbs.LOGMAP = bbs.LOGMAP, os.path.join(self.map, "bbs-log")
        radio.STATION_FILE = rig.STATION_FILE = os.path.join(self.map, "station.json")
        radio.RADIO_FILE = os.path.join(self.map, "radio.json")
        radio.schrijf(radio.STATION_FILE, {"roepnaam": "PD3PAM-7", "frequentie": 144900000,
                                           "eigen": [{"hz": 144775000, "mode": "PKTUSB", "baud": "1200", "naam": "PD4R"}]})

    def tearDown(self):
        radio.STATION_FILE, rig.STATION_FILE, radio.RADIO_FILE = self.oud
        bbs.LOGMAP = self.oude_logmap


class TestAgw(unittest.TestCase):
    def test_pakket(self):
        p = agw.pakket("D", "pd3pam-7", "PD4R-1", "L\r", pid=0xF0)
        self.assertEqual(len(p), 36 + 2)
        poort, soort, pid, van, aan, n, _ = agw.KOP.unpack_from(p)
        self.assertEqual((poort, chr(soort), pid, agw._call(van), agw._call(aan), n), (0, "D", 0xF0, "PD3PAM-7", "PD4R-1", 2))

    def test_tekst_van(self):
        self.assertEqual(bbs.tekst_van(b"*** CONNECTED With Station PD4R-1\r\0"), "*** CONNECTED With Station PD4R-1\r")
        self.assertEqual(bbs.tekst_van("Café".encode("latin-1")), "Café")
        self.assertTrue(bbs.zelfde("PD4R-0", "pd4r"))


class TestAgwOpnieuw(unittest.TestCase):
    def test_opnieuw_verbindt_meteen(self):
        import socket
        srv = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(srv.close)
        srv.settimeout(2)
        link = agw.AgwLink(lambda *a: None, adres=srv.getsockname(), log=lambda t: None)
        self.addCleanup(link.close)
        een, _ = srv.accept()
        self.addCleanup(een.close)
        self.assertTrue(link.verbonden.wait(2))
        link.opnieuw()
        self.assertEqual(een.recv(10), b"")                              # Direwolf ziet de oude verbinding dichtgaan
        twee, _ = srv.accept()                                           # en krijgt zonder 3 s wachten een nieuwe
        twee.close()


class TestLijst(Basis):
    def test_toevoegen_en_weghalen(self):
        self.assertEqual(bbs.voeg_toe("pd4r-1", 144775000, "PD4R BBS")[0], [])
        self.assertEqual(bbs.voeg_toe("PD4R-2", 0, "")[0], [])
        self.assertTrue(bbs.voeg_toe("geen call!", 0, "")[0])
        self.assertTrue(bbs.voeg_toe("PD4R-3", 144812500, "")[0])       # niet in de frequentielijst
        lijst = bbs.lijst()
        self.assertEqual([x["call"] for x in lijst], ["PD4R-1", "PD4R-2"])
        self.assertEqual(lijst[0]["tekst"], "144,775 MHz · USB-D · 1200 baud")        # mode van Mijn frequenties
        self.assertEqual(lijst[1]["tekst"], "huidige frequentie")
        bbs.voeg_toe("PD4R-1", 144775000, "nieuwe naam")                              # zelfde call en frequentie: vervangen
        self.assertEqual(len(bbs.lijst()), 2)
        bbs.voeg_toe("PD4R-1", 144925000, "")                         # zelfde call, andere frequentie: erbij (bijv. 2 m en 70 cm)
        self.assertEqual([x["id"] for x in bbs.lijst()], ["PD4R-2@0", "PD4R-1@144775000", "PD4R-1@144925000"])
        bbs.haal_weg("PD4R-1", 144775000)
        self.assertEqual([x["id"] for x in bbs.lijst()], ["PD4R-2@0", "PD4R-1@144925000"])
        bbs.haal_weg("pd4r-2")
        self.assertEqual([x["call"] for x in bbs.lijst()], ["PD4R-1"])
        self.assertEqual(radio.station()["eigen"][0]["hz"], 144775000)                # Mijn frequenties blijft


class TestGebeld(Basis):
    """Een ander station maakt verbinding met jou."""

    def sessie(self):
        self.link, self.gemeld = NepAgw(), []
        s = bbs.Sessie(radio.station, lambda soort, d: self.gemeld.append((soort, d)), link=self.link)
        s._bij_verbinding(True)
        return s

    def zet(self, **v):
        radio.schrijf(radio.STATION_FILE, dict(radio.station(), **v))

    def gebeld(self):
        return [d["call"] for soort, d in self.gemeld if soort == "gebeld"]

    def test_melding_welkom_en_verbreken(self):
        s = self.sessie()
        self.assertIn(("X", "PD3PAM-7"), self.link.gestuurd)
        s._pakket("C", "PD4JST", "PD3PAM-7", b"*** CONNECTED To Station PD4JST\r")
        self.assertEqual((s.stand, s.tegen, s.inkomend), ("verbonden", "PD4JST", True))
        self.assertEqual(self.link.gestuurd[-1], ("D", "PD3PAM-7", "PD4JST", "PD3PAM-7 - chat via AX25Chat\r"))
        s._pakket("C", "PA1ABC", "PD3PAM-7", b"")                        # tweede beller: meteen weg
        self.assertEqual(self.link.gestuurd[-1], ("d", "PD3PAM-7", "PA1ABC"))
        s._pakket("d", "PD4JST", "PD3PAM-7", b"*** DISCONNECTED From Station PD4JST\r")
        self.assertEqual((s.stand, s.inkomend, self.gebeld()), ("verbroken", False, ["PD4JST", ""]))

    def test_eigen_welkomsttekst(self):
        s = self.sessie()
        self.assertTrue(s.zet_gebeld(True, "Café"))
        self.assertTrue(s.zet_gebeld(True, "x" * 201))
        self.assertEqual(bbs.gebeld(), {"aan": True, "welkom": ""})
        self.assertEqual(s.zet_gebeld(True, " Welkom  bij Gert "), "")
        s._pakket("C", "PD4JST", "PD3PAM-7", b"")
        self.assertEqual(self.link.gestuurd[-1][3], "Welkom bij Gert\r")

    def test_niet_terugbellen(self):
        s = self.sessie()
        s._pakket("C", "PD4JST", "PD3PAM-7", b"")
        s._pakket("d", "PD4JST", "PD3PAM-7", b"*** DISCONNECTED RETRYOUT With PD4JST\r")
        self.assertEqual((s.stand, s.opnieuw_om), ("verbroken", 0))

    def test_uit(self):
        s = self.sessie()
        s.zet_gebeld(False, "")
        self.assertEqual(self.link.gestuurd[-1], ("opnieuw",))           # afgemeld: Direwolf antwoordt niet meer
        s.tegen = "PD4JST"                                               # ook wie eerder verbonden was niet aannemen
        s._pakket("C", "PD4JST", "PD3PAM-7", b"")
        self.assertEqual((s.stand, self.gebeld()), ("verbroken", []))
        self.assertEqual(self.link.gestuurd[-1], ("d", "PD3PAM-7", "PD4JST"))
        self.assertEqual(s.verbind("PD4R-1"), "")                        # zelf verbinden: wel weer aangemeld
        self.assertEqual(self.link.gestuurd[-2:], [("X", "PD3PAM-7"), ("C", "PD3PAM-7", "PD4R-1")])
        s._pakket("C", "PD4R-1", "PD3PAM-7", b"")
        self.assertEqual((s.stand, s.inkomend, self.gebeld()), ("verbonden", False, []))
        s._tik()
        self.assertEqual(s.aangemeld, "PD3PAM-7")
        s._pakket("d", "PD4R-1", "PD3PAM-7", b"")
        s._tik()
        self.assertEqual(s.aangemeld, "PD3PAM-7")                        # net verbroken: nog even wachten
        s.sinds -= bbs.NA_VERBREKEN + 1
        s._tik()
        self.assertEqual(s.aangemeld, "")

    def test_cb_nooit_antwoorden(self):
        s = self.sessie()
        self.zet(frequentie=27235000)
        s._tik()
        self.assertEqual(s.aangemeld, "")
        self.zet(frequentie=144900000)
        s._tik()
        self.assertEqual(s.aangemeld, "PD3PAM-7")


class TestVia(Basis):
    """Verbinden via een digipeater: PD4R-12 via PD0ABC."""

    def test_splits_doel(self):
        self.assertEqual(bbs.splits_doel("pd4r-12"), ("PD4R-12", [], ""))
        self.assertEqual(bbs.splits_doel(" pd4r-12  via pd0abc "), ("PD4R-12", ["PD0ABC"], ""))
        self.assertEqual(bbs.splits_doel("PD4R-12 v PD0ABC,PD1XYZ-2"), ("PD4R-12", ["PD0ABC", "PD1XYZ-2"], ""))
        self.assertEqual(bbs.splits_doel("PD4R-12 VIA PD0ABC-0")[1], ["PD0ABC"])
        self.assertTrue(bbs.splits_doel("PD4R-12 via A,B,C")[2])                      # meer dan twee
        self.assertTrue(bbs.splits_doel("PD4R-12 via geen call!")[2])

    def test_lijst_met_via(self):
        self.assertEqual(bbs.voeg_toe("PD4R-12", 0, "Node", via="pd0abc")[0], [])
        self.assertEqual(bbs.lijst()[0]["via"], ["PD0ABC"])
        self.assertEqual(radio.station()["bbs"][0]["via"], ["PD0ABC"])
        self.assertTrue(bbs.voeg_toe("PD4R-12", 0, "", via="PD4R-12")[0])             # niet de BBS zelf
        self.assertTrue(bbs.voeg_toe("PD4R-12", 0, "", via="A,B,C")[0])
        self.assertEqual(bbs.voeg_toe("PD4R-12", 0, "Node", via="")[0], [])          # weer rechtstreeks
        self.assertEqual(bbs.lijst()[0]["via"], [])
        s = radio.station()                                                           # oude station.json zonder via
        s["bbs"] = [{"call": "PD4R-1", "hz": 0, "naam": "", "na": "", "post": False}]
        radio.schrijf(radio.STATION_FILE, s)
        self.assertEqual(bbs.lijst()[0]["via"], [])

    def test_verbinden_via(self):
        link = NepAgw()
        s = bbs.Sessie(radio.station, lambda soort, d: None, wissel=lambda hz: ([], False), link=link, log=lambda t: None)
        s._bij_verbinding(True)
        self.assertTrue(s.verbind("PD4R-12", via=["PD3PAM-7"]))                     # eigen roepnaam
        self.assertTrue(s.verbind("PD4R-12", via=["PD4R-12"]))
        self.assertEqual(s.verbind("PD4R-12", via=["pd0abc"]), "")
        self.assertEqual(link.gestuurd[-1], ("v", "PD3PAM-7", "PD4R-12", ("PD0ABC",)))
        self.assertIn("via PD0ABC", s.regels[-1]["tekst"])

    def test_agw_pakket(self):
        verstuurd = []
        link = agw.AgwLink.__new__(agw.AgwLink)
        link.stuur = lambda soort, van, naar, data=b"", pid=0: verstuurd.append((soort, van, naar, data)) or True
        link.verbind("PD3PAM-7", "PD4R-12", ["PD0ABC"])
        self.assertEqual(verstuurd[0][0], "v")
        self.assertEqual(verstuurd[0][3], b"\x01PD0ABC\0\0\0\0")


class TestSessie(Basis):
    def maak(self, wissel=None):
        self.link, self.events = NepAgw(), []
        s = bbs.Sessie(radio.station, lambda soort, d: self.events.append(d), wissel=wissel or (lambda hz: ([], False)),
                       link=self.link, log=lambda t: None)
        s._bij_verbinding(True)
        return s

    def test_verbinden_lezen_verbreken(self):
        s = self.maak()
        self.assertEqual(self.link.gestuurd[0], ("X", "PD3PAM-7"))
        self.assertEqual(s.verbind("pd4r-1"), "")
        self.assertEqual(self.link.gestuurd[-1], ("C", "PD3PAM-7", "PD4R-1"))
        self.assertEqual(s.stand, "verbinden")
        self.assertTrue(s.verbind("PD4R-2"))                                       # al bezig
        self.assertTrue(s.stuur("L"))                                              # nog niet verbonden
        s._pakket("C", "PD4R-1", "PD3PAM-7", b"*** CONNECTED With Station PD4R-1\r\0")
        self.assertEqual(s.stand, "verbonden")
        s._pakket("D", "PD4R-1", "PD3PAM-7", b"Welkom\rPD4R BBS >\r")
        s._pakket("D", "PA1ABC", "PD3PAM-7", b"niet voor deze sessie")
        self.assertEqual(s.stuur("L"), "")
        self.assertEqual(self.link.gestuurd[-1], ("D", "PD3PAM-7", "PD4R-1", "L\r"))
        self.assertEqual([(r["soort"], r["tekst"]) for r in s.regels if r["soort"] != "info"],
                         [("in", "Welkom\rPD4R BBS >\r"), ("uit", "L")])
        s._pakket("C", "PA1ABC", "PD3PAM-7", b"*** CONNECTED With Station PA1ABC\r")    # tweede station: weigeren
        self.assertEqual(self.link.gestuurd[-1], ("d", "PD3PAM-7", "PA1ABC"))
        self.assertEqual(s.tegen, "PD4R-1")
        s.verbreek()
        self.assertEqual((s.stand, self.link.gestuurd[-1]), ("verbreken", ("d", "PD3PAM-7", "PD4R-1")))
        s._pakket("d", "PD4R-1", "PD3PAM-7", b"*** DISCONNECTED From Station PD4R-1\r")
        self.assertEqual(s.stand, "verbroken")
        self.assertEqual([e for e in self.events if "stand" in e][-1]["stand"], "verbroken")

    def test_geen_antwoord(self):
        s = self.maak()
        s.verbind("PD4R-1")
        s._pakket("d", "PD4R-1", "PD3PAM-7", b"*** DISCONNECTED RETRYOUT With PD4R-1\r")
        self.assertEqual(s.stand, "verbroken")
        self.assertIn("Geen antwoord", s.regels[-1]["tekst"])

    def test_direwolf_valt_weg(self):
        s = self.maak()
        s.verbind("PD4R-1")
        s._pakket("C", "PD4R-1", "PD3PAM-7", b"*** CONNECTED With Station PD4R-1\r")
        s._bij_verbinding(False)
        self.assertEqual(s.stand, "verbroken")
        self.link.verbonden.clear()
        self.assertEqual(s.verbind("PD4R-1"), "")
        self.assertEqual(s.stand, "verbroken")                                    # Direwolf niet bereikbaar
        self.assertIn("8000", s.regels[-1]["tekst"])

    def test_frequentie_wisselen(self):
        gewisseld = []

        def wissel(hz):                      # Direwolf herstart (andere snelheid): de AGW-verbinding valt even weg
            gewisseld.append(hz)
            radio.schrijf(radio.STATION_FILE, dict(radio.station(), frequentie=hz))
            s._bij_verbinding(False)
            s._bij_verbinding(True)
            return [], True
        s = self.maak(wissel)
        self.assertEqual(s.verbind("PD4R-1", 144775000), "")
        eind = time.time() + 5
        while time.time() < eind and self.link.gestuurd[-1][0] != "C":
            time.sleep(0.05)
        self.assertEqual(gewisseld, [144775000])
        self.assertEqual(self.link.gestuurd[-1], ("C", "PD3PAM-7", "PD4R-1"))
        self.assertEqual(s.stand, "verbinden")
        s._pakket("C", "PD4R-1", "PD3PAM-7", b"*** CONNECTED With Station PD4R-1\r")
        s._pakket("d", "PD4R-1", "PD3PAM-7", b"*** DISCONNECTED From Station PD4R-1\r")      # na verbreken: terug
        eind = time.time() + 5
        while time.time() < eind and len(gewisseld) < 2:
            time.sleep(0.05)
        self.assertEqual(gewisseld, [144775000, 144900000])
        self.assertIn("Set terug naar 144,900", s.regels[-1]["tekst"])

    def test_eigen_roepnaam_en_roepnaam_gewijzigd(self):
        s = self.maak()
        self.assertTrue(s.verbind("PD3PAM-7"))
        radio.schrijf(radio.STATION_FILE, dict(radio.station(), roepnaam="PD3PAM-9"))
        s.verbind("PD4R-1")
        self.assertIn(("x", "PD3PAM-7"), self.link.gestuurd)
        self.assertIn(("X", "PD3PAM-9"), self.link.gestuurd)
        self.assertEqual(self.link.gestuurd[-1], ("C", "PD3PAM-9", "PD4R-1"))


class TestHerverbinden(Basis):
    def maak(self):
        self.link, self.events = NepAgw(), []
        s = bbs.Sessie(radio.station, lambda soort, d: self.events.append((soort, d)), wissel=lambda hz: ([], False),
                       link=self.link, log=lambda t: None)
        s._bij_verbinding(True)
        s.verbind("PD4R-12")
        s._pakket("C", "PD4R-12", "PD3PAM-7", b"*** CONNECTED With Station PD4R-12\r")
        return s

    def weg(self, s):
        s._pakket("d", "PD4R-12", "PD3PAM-7", b"*** DISCONNECTED RETRYOUT With PD4R-12\r")

    def nu_proberen(self, s):
        s.opnieuw_om = time.time() - 1
        s._tik()

    def test_opnieuw_en_gelukt(self):
        s = self.maak()
        log = s.lognaam
        self.weg(s)
        self.assertEqual((s.stand, s.pogingen), ("verbinden", 1))
        self.assertIn("poging 1 van 3", s.regels[-1]["tekst"])
        n = len(self.link.gestuurd)
        s._tik()                                                    # nog niet de tijd
        self.assertEqual(len(self.link.gestuurd), n)
        self.nu_proberen(s)
        self.assertEqual(self.link.gestuurd[-1], ("C", "PD3PAM-7", "PD4R-12"))
        s._pakket("C", "PD4R-12", "PD3PAM-7", b"*** CONNECTED With Station PD4R-12\r")
        self.assertEqual((s.stand, s.pogingen, s.lognaam), ("verbonden", 0, log))      # zelfde sessielog

    def test_drie_keer_dan_stoppen(self):
        s = self.maak()
        self.weg(s)
        for i in range(2, 4):
            self.nu_proberen(s)
            self.weg(s)
            self.assertIn(f"poging {i} van 3", s.regels[-1]["tekst"])
        self.nu_proberen(s)
        self.weg(s)
        self.assertEqual(s.stand, "verbroken")
        self.assertIn("Ook na 3 keer", s.regels[-1]["tekst"])
        self.assertEqual(s.lognaam, "")

    def test_afbreken_tijdens_wachten(self):
        s = self.maak()
        self.weg(s)
        s.verbreek()
        self.assertEqual((s.stand, s.opnieuw_om), ("verbroken", 0))
        n = len(self.link.gestuurd)
        s._tik()
        self.assertEqual(len(self.link.gestuurd), n)

    def test_uit_of_netjes_verbroken(self):
        s = self.maak()
        s._pakket("d", "PD4R-12", "PD3PAM-7", b"*** DISCONNECTED From Station PD4R-12\r")     # BBS meldt af (B)
        self.assertEqual(s.stand, "verbroken")
        bbs.zet_herverbinden(False)
        self.assertFalse(bbs.herverbinden_aan())
        s = self.maak()
        self.weg(s)
        self.assertEqual(s.stand, "verbroken")

    def test_eerste_keer_geen_antwoord_niet_opnieuw(self):
        self.link, self.events = NepAgw(), []
        s = bbs.Sessie(radio.station, lambda soort, d: None, link=self.link, log=lambda t: None)
        s._bij_verbinding(True)
        s.verbind("PD4R-12")
        self.weg(s)
        self.assertEqual(s.stand, "verbroken")


class TestBerichtSchrijven(Basis):
    def maak(self):
        self.link, self.events = NepAgw(), []
        s = bbs.Sessie(radio.station, lambda soort, d: self.events.append((soort, d)), wissel=lambda hz: ([], False),
                       link=self.link, log=lambda t: None)
        s._bij_verbinding(True)
        s.verbind("PD4R-1")
        s._pakket("C", "PD4R-1", "PD3PAM-7", b"*** CONNECTED With Station PD4R-1\r")
        s._pakket("D", "PD4R-1", "PD3PAM-7", b"de PD4R>\r")
        return s

    def zenders(self):
        return [x[3] for x in self.link.gestuurd if x[0] == "D"]

    def wacht_tot(self, s, tekst, tijd=3):
        eind = time.time() + tijd
        while time.time() < eind and tekst not in self.zenders():
            time.sleep(0.02)
        self.assertIn(tekst, self.zenders())

    def bpq(self, s, tekst):
        s._pakket("D", "PD4R-1", "PD3PAM-7", tekst.encode())

    def uitkomsten(self):
        """De 'bbsbericht'-events. Het event van de laatste ontvangen regel mag ervoor of erna komen (andere draad)."""
        return [d for soort, d in self.events if soort == "bbsbericht"]

    def test_zoals_bpq(self):
        s = self.maak()
        self.assertEqual(s.schrijf_bericht("SP", "pd4r@pd4r", "Test vanuit AX25Chat", "Hallo Dennis,\n\nGroet, Gert\n/ex\n"), "")
        self.assertTrue(s.schrijf_bericht("SP", "PD4R", "nog een", "x"))                 # al bezig
        self.wacht_tot(s, "SP PD4R@PD4R\r")
        self.bpq(s, "Enter Title (only):\r")
        self.wacht_tot(s, "Test vanuit AX25Chat\r")
        self.bpq(s, "Enter Message Text (end with /ex or ctrl/z)\r")
        self.wacht_tot(s, "/EX\r")
        self.assertEqual(self.zenders()[-5:], ["Hallo Dennis,\r", "\r", "Groet, Gert\r", " /ex\r", "/EX\r"])
        self.bpq(s, "Message: 123 Bid:  123_PD4R Size: 30\r\rde PD4R>\r")
        eind = time.time() + 3
        while time.time() < eind and s.schrijft:
            time.sleep(0.02)
        self.assertEqual(s.schrijft, "")
        self.assertIn("verstuurd", s.regels[-1]["tekst"])
        self.assertEqual(self.uitkomsten(), [{"ok": True, "aan": "PD4R@PD4R"}])

    def test_bbs_weigert(self):
        s = self.maak()
        s.schrijf_bericht("SB", "ALL@NLD", "Bulletin", "tekst")
        self.wacht_tot(s, "SB ALL@NLD\r")
        self.bpq(s, "Error - Bulletins not allowed\rde PD4R>\r")
        eind = time.time() + 3
        while time.time() < eind and (s.schrijft or not self.uitkomsten()):
            time.sleep(0.02)                     # wachten tot ook de melding er is (anders soms te vroeg: racetje)
        self.assertIn("niet aan", s.regels[-1]["tekst"])
        self.assertEqual([d["ok"] for d in self.uitkomsten()], [False])

    def test_controles_en_regels(self):
        s = self.maak()
        self.assertTrue(s.schrijf_bericht("SP", "geen call!", "o", "t"))
        self.assertTrue(s.schrijf_bericht("SP", "PD4R", "", "t"))
        self.assertTrue(s.schrijf_bericht("SP", "PD4R", "o", "  \n"))
        regels = bbs.regels_van("woord " * 30)
        self.assertTrue(all(len(r) <= bbs.REGEL_BREED for r in regels))
        self.assertEqual(" ".join(regels).split(), ["woord"] * 30)

    def test_verbinding_weg(self):
        s = self.maak()
        s.schrijf_bericht("SP", "PD4R", "o", "t")
        self.wacht_tot(s, "SP PD4R\r")
        s._pakket("d", "PD4R-1", "PD3PAM-7", b"*** DISCONNECTED From Station PD4R-1\r")
        eind = time.time() + 3
        while time.time() < eind and s.schrijft:
            time.sleep(0.02)
        self.assertEqual(s.schrijft, "")
        self.assertEqual(self.uitkomsten(), [{"ok": False, "aan": "PD4R"}])


class TestPostOphalen(Basis):
    def maak(self, na, post):
        self.link, self.events = NepAgw(), []
        s = bbs.Sessie(radio.station, lambda soort, d: self.events.append((soort, d)), wissel=lambda hz: ([], False),
                       link=self.link, log=lambda t: None)
        s._bij_verbinding(True)
        s.verbind("PD4R-12", na=na, post=post)
        s._pakket("C", "PD4R-12", "PD3PAM-7", b"*** CONNECTED With Station PD4R-12\r")
        return s

    def zenders(self):
        return [x[3] for x in self.link.gestuurd if x[0] == "D"]

    def wacht_tot(self, tekst, tijd=3):
        eind = time.time() + tijd
        while time.time() < eind and tekst not in self.zenders():
            time.sleep(0.02)
        self.assertIn(tekst, self.zenders())

    def node(self, s, tekst):
        s._pakket("D", "PD4R-12", "PD3PAM-7", tekst.encode())

    def klaar(self, s):
        eind = time.time() + 3
        while time.time() < eind and s.bezig:
            time.sleep(0.02)
        self.assertEqual(s.bezig, "")

    def test_via_node_naar_bbs_en_post(self):
        s = self.maak(["BBS"], True)
        self.assertEqual(s.bezig, "post ophalen")
        self.assertTrue(s.schrijf_bericht("SP", "PD4R", "o", "t"))                  # even wachten
        self.node(s, "Welkom op de node\rPD4R-12:PD4R} BBS CHAT CONNECT BYE\r")
        self.wacht_tot("BBS\r")
        self.node(s, "[BPQ-6.0.24]\rHallo PD3PAM\rde PD4R>\r")
        self.wacht_tot("LM\r")
        self.node(s, "12     01-Dec PN     412 PD3PAM PD4R   Test\r"
                     "9      28-Nov PY     100 PD3PAM PD4R   Oud\r"
                     "14     01-Dec PN      80 PD3PAM PA1ABC Hoi\rde PD4R>\r")
        self.wacht_tot("R 12\r")
        self.node(s, "From: PD4R To: PD3PAM\rTitle: Test\r\rHoi\r[End of Message #12 from PD4R]\rde PD4R>\r")
        self.wacht_tot("R 14\r")
        self.assertNotIn("R 9\r", self.zenders())                                   # al gelezen
        self.node(s, "From: PA1ABC\rTitle: Hoi\r\rtest\rde PD4R>\r")
        self.klaar(s)
        self.assertIn("Klaar met post ophalen", s.regels[-1]["tekst"])

    def test_geen_nieuwe_post(self):
        s = self.maak([], True)
        self.node(s, "Hallo\rde PD4R>\r")
        self.wacht_tot("LM\r")
        self.node(s, "No messages found\rde PD4R>\r")
        self.klaar(s)
        self.assertEqual(s.regels[-1]["tekst"], "Geen nieuwe post.")

    def test_node_zonder_bbs_commando(self):
        s = self.maak([], True)
        self.node(s, "PD4R-12:PD4R} BBS CHAT CONNECT BYE\r")
        self.klaar(s)
        self.assertNotIn("LM\r", self.zenders())
        self.assertIn("Commando's na verbinden", s.regels[-1]["tekst"])

    def test_lijst_met_na_en_post(self):
        self.assertEqual(bbs.voeg_toe("PD4R-12", 0, "Node", "bbs ;  ; l", True)[0], [])
        x = bbs.zoek("pd4r-12", 0)
        self.assertEqual((x["na"], x["post"]), ("BBS; L", True))
        self.assertEqual(bbs.na_commandos(x["na"]), ["BBS", "L"])
        bbs.voeg_toe("PD4R-1", 0, "")
        self.assertEqual(bbs.zoek("PD4R-12", 0)["na"], "BBS; L")                     # blijft bewaard


class TestSessielog(Basis):
    def maak(self):
        self.link, self.events = NepAgw(), []
        s = bbs.Sessie(radio.station, lambda soort, d: self.events.append((soort, d)), wissel=lambda hz: ([], False),
                       link=self.link, log=lambda t: None)
        s._bij_verbinding(True)
        return s

    def test_log_van_een_sessie(self):
        s = self.maak()
        self.assertEqual(bbs.logs(), [])
        s.verbind("PD4R-1")
        self.assertTrue(s.lognaam.endswith("_PD4R-1.txt"))
        s._pakket("C", "PD4R-1", "PD3PAM-7", b"*** CONNECTED With Station PD4R-1\r")
        s._pakket("D", "PD4R-1", "PD3PAM-7", b"Welkom\rPD4R BBS >\r")
        s.stuur("L")
        naam = s.lognaam
        self.assertEqual([x["naam"] for x in bbs.logs()], [naam])
        s._pakket("d", "PD4R-1", "PD3PAM-7", b"*** DISCONNECTED From Station PD4R-1\r")
        self.assertEqual(s.lognaam, "")
        with open(bbs.log_pad(naam), encoding="utf-8") as f:
            tekst = f.read()
        self.assertIn("sessie van PD3PAM-7 met PD4R-1", tekst)
        self.assertIn("Welkom\nPD4R BBS >\n> L\n", tekst)
        self.assertRegex(tekst, r"\[\d\d:\d\d:\d\d\] Verbinding met PD4R-1 verbroken\.")
        self.assertEqual(self.events[-1], ("bbslogs", {"logs": bbs.logs(), "nu": ""}))
        x = bbs.logs()[0]
        self.assertEqual((x["call"], x["grootte"] > 0), ("PD4R-1", True))

    def test_naam_controle_en_opruimen(self):
        self.assertIsNone(bbs.log_pad("../station.json"))
        self.assertIsNone(bbs.log_pad("2026-12-01_105300_PD4R-1.txt"))          # bestaat niet
        os.makedirs(bbs.LOGMAP)
        for i in range(bbs.MAX_LOGS + 3):
            open(os.path.join(bbs.LOGMAP, f"2026-12-01_{i:06d}_PD4R-1.txt"), "w").close()
        bbs._ruim_logs_op()
        namen = [x["naam"] for x in bbs.logs()]
        self.assertEqual(len(namen), bbs.MAX_LOGS)
        self.assertNotIn("2026-12-01_000000_PD4R-1.txt", namen)                  # de oudste zijn weg
        self.assertTrue(bbs.log_weg(namen[0]))
        self.assertEqual(len(bbs.logs()), bbs.MAX_LOGS - 1)


class TestWissel(Basis):
    def test_zelfde_snelheid_geen_herstart(self):
        radio.schrijf(radio.RADIO_FILE, {})
        self.assertEqual(bbs.wissel_frequentie(144925000), ([], False))
        self.assertEqual(radio.station()["frequentie"], 144925000)
        self.assertTrue(bbs.wissel_frequentie(144812500)[0])                     # niet in de lijst


if __name__ == "__main__":
    unittest.main()
