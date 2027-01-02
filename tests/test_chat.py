"""
Tests voor de chat (stap 2): APRS-berichten, bevestigen, herhalen, CQ en de monitor. Zonder Direwolf.

    python3 -m unittest discover -s tests
"""

import os
import sys
import tempfile
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))
sys.path.insert(0, os.path.join(HIER, "..", "chat"))

import ax25chat_chat as chat  # noqa: E402


class NepLink:
    """Doet alsof het Direwolf is: onthoudt wat er verzonden wordt."""

    def __init__(self):
        self.mycall, self.verzonden, self.aan = "", [], True

    def send_info(self, info, dest=None, via=()):
        if self.aan:
            self.verzonden.append((self.mycall, dest, list(via), info))
        return self.aan


class TestFormaat(unittest.TestCase):
    def test_maken_en_lezen(self):
        info = chat.maak_bericht("pa1abc-9", "Hoi", "12")
        self.assertEqual(info, ":PA1ABC-9 :Hoi{12")
        self.assertEqual(chat.lees_bericht(info), {"aan": "PA1ABC-9", "tekst": "Hoi", "nummer": "12", "soort": "bericht"})
        self.assertEqual(chat.lees_bericht(chat.maak_ack("PD3PAM-7", "12"))["soort"], "ack")
        self.assertEqual(chat.lees_bericht(":PD3PAM-7 :ack12}AB")["nummer"], "12")       # reply-ack
        self.assertEqual(chat.lees_bericht(":CQ       :Hallo allemaal")["nummer"], None)
        self.assertIsNone(chat.lees_bericht("!5215.00N/00610.00E-PHG"))                  # positie, geen bericht

    def test_delen_en_schoon(self):
        lang = "woord " * 30
        stukken = chat.delen(lang)
        self.assertTrue(all(len(s) <= 67 for s in stukken))
        self.assertEqual(" ".join(stukken), lang.strip())
        self.assertEqual(chat.schoon("a{b|c~d"), "a(b/c-d")

    def test_zelfde_call(self):
        self.assertTrue(chat.zelfde_call("PD3PAM", "pd3pam-0"))
        self.assertFalse(chat.zelfde_call("PD3PAM", "PD3PAM-7"))


class TestChat(unittest.TestCase):
    def setUp(self):
        self.map = tempfile.mkdtemp()
        self.opslag = chat.Opslag(os.path.join(self.map, "berichten.db"))
        self.station = {"roepnaam": "PD3PAM-7", "pad": "WIDE1-1"}
        self.link = NepLink()
        self.chat = chat.Chat(self.opslag, lambda: self.station, link=self.link, log=lambda t: None)
        self.gemeld = []
        self.chat.luister(lambda soort, data: self.gemeld.append((soort, data)))

    def test_gewone_tekst_aan_cq(self):
        cq = lambda: [(b["van"], b["tekst"], b["via"]) for b in self.opslag.lijst() if b["aan"] == "CQ"]
        self.chat.ontvangen("PD4JST", "CQ", [], b"Hallo allemaal\r")
        self.chat.ontvangen("PD4JST", "CQ", ["PI1APA*"], b"Hallo allemaal\r")          # zelfde frame via een digipeater
        self.assertEqual(cq(), [("PD4JST", "Hallo allemaal", "gewone tekst")])
        self.assertEqual(self.link.verzonden, [])                                     # geen bevestiging
        self.chat.ontvangen("PA1ABC", "CQ", ["PI1APA*"], b"Ook hallo")
        self.assertEqual(cq()[-1], ("PA1ABC", "Ook hallo", "via PI1APA · gewone tekst"))
        for aan, info in (("ID", b"PD5A VAN UIT APELDOORN"), ("BEACON", b"Hallo"), ("CQ", b"\r\n"),
                          ("CQ", b"!5215.00N/00610.00E-PHG"), ("CQ", b":PA2XYZ   :Hoi{1")):
            self.chat.ontvangen("PA1ABC", aan, [], info)
        self.assertEqual(len(cq()), 2)

    def test_herhaalde_cq_vervangt_de_vorige(self):
        self.chat.ontvangen("PD4JST", "CQ", [], b"Baken van Jan")
        [oud] = self.opslag.lijst()
        self.opslag.werk_bij(oud["id"], tijd=oud["tijd"] - 600)
        self.chat.ontvangen("PD4JST", "CQ", [], b"Baken van Jan")
        [nieuw] = self.opslag.lijst()
        self.assertGreater(nieuw["tijd"], oud["tijd"] - 1)
        self.assertIn(("gewist", {"gesprek": "CQ", "ids": [oud["id"]]}), self.gemeld)

    def test_bericht_met_bevestiging(self):
        fouten, [b] = self.chat.verstuur("pa1abc-9", "Hoi, hoor je me?")
        self.assertEqual(fouten, [])
        self.chat.verwerk_wachtrij(nu=1000)
        call, dest, via, info = self.link.verzonden[-1]
        self.assertEqual((call, dest, via), ("PD3PAM-7", "APZAXC", ["WIDE1-1"]))
        self.assertEqual(info, f":PA1ABC-9 :Hoi, hoor je me?{{{b['nummer']}")
        self.assertEqual(self.opslag.bericht(b["id"])["status"], "verzonden")
        self.chat.verwerk_wachtrij(nu=1010)                       # nog niet herhalen
        self.assertEqual(len(self.link.verzonden), 1)
        self.chat.ontvangen("PA1ABC-9", "APDR16", [], f":PD3PAM-7 :ack{b['nummer']}".encode())
        self.assertEqual(self.opslag.bericht(b["id"])["status"], "bevestigd")
        self.chat.verwerk_wachtrij(nu=5000)
        self.assertEqual(len(self.link.verzonden), 1)             # bevestigd: niet meer herhalen

    def test_aprs_ssid(self):
        """Baken en APRS-berichten als PD3PAM-9; BBS blijft PD3PAM. Berichten aan beide komen binnen."""
        self.station = {"roepnaam": "PD3PAM", "pad": "", "baken": {"ssid": "9"}}
        self.assertEqual((self.chat.mijn_call(), self.chat.aprs_call()), ("PD3PAM", "PD3PAM-9"))
        _, [b] = self.chat.verstuur("PA1ABC", "Hoi")
        self.chat.verwerk_wachtrij(nu=1000)
        self.assertEqual(self.link.verzonden[-1][0], "PD3PAM-9")
        for aan in ("PD3PAM-9", "PD3PAM"):
            self.chat.ontvangen("PA1ABC", "APDR16", [], f":{aan:<9}:Hallo{{7{aan[-1]}".encode())
            self.assertEqual(self.link.verzonden[-1][0], aan)              # ack van de roepnaam waaraan het was
            self.assertEqual(self.link.verzonden[-1][3], f":PA1ABC   :ack7{aan[-1]}")
        self.assertEqual(len([x for x in self.gemeld if x[0] == "bericht" and x[1]["richting"] == "in"]), 2)
        eigen = []
        self.chat.eigen_gehoord.append(lambda *x: eigen.append(x))              # zo hoort het baken een digipeater
        self.chat.ontvangen("PD3PAM-9", "APZAXC", ["WIDE1-1*"], b":PA1ABC   :Hoi{1")   # eigen frame via digi
        self.assertEqual(len([x for x in self.gemeld if x[0] == "bericht" and x[1]["richting"] == "in"]), 2)
        self.assertEqual(eigen, [("PD3PAM-9", ["WIDE1-1*"], ":PA1ABC   :Hoi{1")])
        self.station["baken"]["ssid"] = ""
        self.assertEqual(self.chat.aprs_call(), "PD3PAM")

    def test_herhalen_en_mislukt(self):
        _, [b] = self.chat.verstuur("PA1ABC", "Iemand thuis?")
        nu = 1000
        for _ in range(len(chat.WACHTTIJDEN)):
            self.chat.verwerk_wachtrij(nu=nu)
            nu += 200
        self.assertEqual(len(self.link.verzonden), 5)
        self.chat.verwerk_wachtrij(nu=nu)
        self.assertEqual(self.opslag.bericht(b["id"])["status"], "mislukt")
        self.assertTrue(self.chat.opnieuw(b["id"]))
        self.chat.verwerk_wachtrij(nu=nu + 1)
        self.assertEqual(len(self.link.verzonden), 6)

    def test_stoppen(self):
        _, [b] = self.chat.verstuur("PD3F", "Test, hoor je me?")
        self.chat.verwerk_wachtrij(nu=1000)
        self.assertTrue(self.chat.stop(b["id"]))
        self.assertEqual(self.opslag.bericht(b["id"])["status"], "gestopt")
        self.chat.verwerk_wachtrij(nu=5000)
        self.assertEqual(len(self.link.verzonden), 1)             # niet meer herhaald
        self.assertFalse(self.chat.stop(b["id"]))                 # al gestopt
        self.chat.ontvangen("PD3F", "APDR16", [], f":PD3PAM-7 :ack{b['nummer']}".encode())
        self.assertEqual(self.opslag.bericht(b["id"])["status"], "bevestigd")   # late bevestiging telt
        self.assertFalse(self.chat.stop(b["id"]))

    def test_stoppen_en_opnieuw(self):
        _, [b] = self.chat.verstuur("PD3F", "Nog een keer")
        self.chat.stop(b["id"])
        self.chat.verwerk_wachtrij(nu=1000)
        self.assertEqual(self.link.verzonden, [])                 # gestopt voor de eerste uitzending
        self.assertTrue(self.chat.opnieuw(b["id"]))
        self.chat.verwerk_wachtrij(nu=1001)
        self.assertEqual(len(self.link.verzonden), 1)
        self.assertFalse(self.chat.stop(9999))

    def test_wissen(self):
        self.chat.ontvangen("PA1ABC-9", "APZAXC", [], b":CQ       :CQ de PA1ABC")
        self.chat.ontvangen("PA1ABC-9", "APDR16", [], b":PD3PAM-7 :Hallo{7")
        _, [klaar] = self.chat.verstuur("PA1ABC-9", "Hoi")
        self.chat.ontvangen("PA1ABC-9", "APDR16", [], f":PD3PAM-7 :ack{klaar['nummer']}".encode())
        _, [bezig] = self.chat.verstuur("PA1ABC-9", "Nog onderweg")
        _, [ander] = self.chat.verstuur("PD3F", "Ander gesprek")
        self.chat.stop(ander["id"])
        self.assertTrue(self.chat.wis("pa1abc-9"))
        over = {b["id"]: b for b in self.opslag.lijst()}
        self.assertIn(bezig["id"], over)                           # wordt nog verzonden: blijft
        self.assertIn(ander["id"], over)                           # ander gesprek
        self.assertEqual([b["aan"] for b in over.values() if b["richting"] == "in"], ["CQ"])   # CQ blijft
        self.assertEqual(self.gemeld[-1][0], "gewist")
        self.assertEqual(len(self.gemeld[-1][1]["ids"]), 2)        # Hallo en het bevestigde Hoi
        self.assertTrue(self.chat.wis("CQ"))
        self.assertFalse([b for b in self.opslag.lijst() if b["aan"] == "CQ"])
        self.assertTrue(self.opslag.monitor())
        self.assertTrue(self.chat.wis("MONITOR"))
        self.assertEqual(self.opslag.monitor(), [])
        self.assertFalse(self.chat.wis("'; DROP TABLE berichten; --"))

    def test_direwolf_weg(self):
        self.link.aan = False
        _, [b] = self.chat.verstuur("PA1ABC", "Test")
        self.chat.verwerk_wachtrij(nu=1000)
        self.assertEqual(self.opslag.bericht(b["id"])["pogingen"], 0)   # telt niet als poging
        self.link.aan = True
        self.chat.verwerk_wachtrij(nu=1011)
        self.assertEqual(self.opslag.bericht(b["id"])["status"], "verzonden")

    def test_cq(self):
        _, [b] = self.chat.verstuur("cq", "CQ CQ de PD3PAM")
        self.assertIsNone(b["nummer"])
        self.chat.verwerk_wachtrij(nu=1000)
        self.assertEqual(self.link.verzonden[-1][3], ":CQ       :CQ CQ de PD3PAM")
        self.assertEqual(self.opslag.bericht(b["id"])["status"], "cq")
        self.chat.verwerk_wachtrij(nu=2000)
        self.assertEqual(len(self.link.verzonden), 1)

    def test_ontvangen_met_ack_en_herhaling(self):
        self.chat.ontvangen("PA1ABC-9", "APDR16", ["WIDE1-1*"], b":PD3PAM-7 :Hallo Gert{7")
        self.assertEqual(self.link.verzonden[-1][3], ":PA1ABC-9 :ack7")
        self.chat.ontvangen("PA1ABC-9", "APDR16", [], b":PD3PAM-7 :Hallo Gert{7")      # herhaling
        self.assertEqual(len(self.link.verzonden), 2)                                # opnieuw bevestigd
        inkomend = [b for b in self.opslag.lijst() if b["richting"] == "in"]
        self.assertEqual([(b["van"], b["tekst"]) for b in inkomend], [("PA1ABC-9", "Hallo Gert")])
        self.assertEqual(len(self.opslag.monitor()), 2)

    def test_route(self):
        """Bij een ontvangen bericht staat hoe het binnenkwam: rechtstreeks, via een digipeater, of via een iGate."""
        self.chat.ontvangen("PA1ABC-9", "APDR16", ["PI1APA*", "WIDE1*", "WIDE2-1"], b":PD3PAM-7 :Via de digi{1")
        self.chat.ontvangen("PA1ABC-9", "APDR16", ["WIDE1-1"], b":PD3PAM-7 :Rechtstreeks{2")
        # iGate PD0XYZ-10 zet een bericht van internet op de lucht ('third party', begint met })
        self.chat.ontvangen("PD0XYZ-10", "APDW17", ["WIDE1*"],
                            b"}PA2INT-7>APDR16,TCPIP,PD0XYZ-10*::PD3PAM-7 :Van internet{3")
        inkomend = {b["tekst"]: b for b in self.opslag.lijst() if b["richting"] == "in"}
        self.assertEqual(inkomend["Via de digi"]["via"], "via PI1APA")
        self.assertEqual(inkomend["Rechtstreeks"]["via"], "")
        b = inkomend["Van internet"]
        self.assertEqual((b["van"], b["aan"], b["nummer"], b["via"]), ("PA2INT-7", "PD3PAM-7", "3",
                                                                       "via internet (iGate PD0XYZ-10)"))
        self.assertEqual(self.link.verzonden[-1][3], ":PA2INT-7 :ack3")             # ack aan de afzender zelf
        self.assertEqual(self.opslag.monitor()[-1]["van"], "PD0XYZ-10")             # Monitor: zoals gehoord
        self.assertIn("PD0XYZ-10", self.opslag.gehoord())                          # het iGate is gehoord ...
        self.assertNotIn("PA2INT-7", self.opslag.gehoord())                        # ... de afzender niet
        n = len(inkomend)                                                          # eigen bericht teruggezet
        self.chat.ontvangen("PD0XYZ-10", "APDW17", [], b"}PD3PAM-7>APZAXC,TCPIP,PD0XYZ-10*::PA2INT-7 :Hoi{9")
        self.assertEqual(len([b for b in self.opslag.lijst() if b["richting"] == "in"]), n)

    def test_oude_database_krijgt_via(self):
        import sqlite3
        pad = os.path.join(self.map, "oud.db")
        db = sqlite3.connect(pad)
        db.execute("CREATE TABLE berichten (id INTEGER PRIMARY KEY, tijd REAL, richting TEXT, van TEXT, aan TEXT, "
                   "tekst TEXT, nummer TEXT, status TEXT, pogingen INTEGER DEFAULT 0, volgende REAL DEFAULT 0, "
                   "gewijzigd REAL)")
        db.execute("INSERT INTO berichten (tijd, richting, van, aan, tekst, status, gewijzigd) "
                   "VALUES (1, 'in', 'PA1ABC', 'PD3PAM', 'oud', 'ontvangen', 1)")
        db.commit()
        db.close()
        o = chat.Opslag(pad)
        self.assertEqual(o.lijst()[0]["via"], "")
        o.voeg_toe(richting="in", van="PA1ABC", aan="PD3PAM", tekst="nieuw", status="ontvangen", via="via PI1APA")
        self.assertEqual(o.lijst()[-1]["via"], "via PI1APA")

    def test_cq_ontvangen_en_anderen(self):
        self.chat.ontvangen("PA1ABC-9", "APZAXC", [], b":CQ       :CQ de PA1ABC")
        self.chat.ontvangen("PA2XYZ", "APZAXC", [], b":PA1ABC-9 :Niet voor jou{3")     # tussen anderen
        self.chat.ontvangen("PA3QRP", "ID", [], b"PA3QRP/R BBS")                       # gewoon UI-frame
        inkomend = [b for b in self.opslag.lijst() if b["richting"] == "in"]
        self.assertEqual([(b["van"], b["aan"]) for b in inkomend], [("PA1ABC-9", "CQ")])
        self.assertEqual(self.link.verzonden, [])                                      # niets bevestigd
        self.assertEqual(len(self.opslag.monitor()), 3)

    def test_eigen_frame_via_digipeater(self):
        self.chat.ontvangen("PD3PAM-7", "APZAXC", ["WIDE1-1*"], b":CQ       :CQ")
        self.assertEqual(self.opslag.monitor(), [])

    def test_fouten(self):
        self.assertTrue(self.chat.verstuur("", "x")[0])
        self.assertTrue(self.chat.verstuur("PA1ABC", "   ")[0])
        self.station["roepnaam"] = "N0CALL"
        self.assertTrue(self.chat.verstuur("PA1ABC", "x")[0])

    def test_lang_bericht(self):
        _, delen = self.chat.verstuur("PA1ABC", "x" * 150)
        self.assertEqual(len(delen), 3)
        self.assertEqual(len({b["nummer"] for b in delen}), 3)


if __name__ == "__main__":
    unittest.main()


class TestRoepnamenOpDeLucht(unittest.TestCase):
    """Roepnaam PD3PAM-7 met baken-SSID 1 chat als PD3PAM-1 (PD3PAM, 19-12): laat dat zien en waarschuw."""

    def test_roepnamen(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gemeenschappelijk"))
        import ax25chat_radio as radio
        s = {"roepnaam": "PD3PAM-7", "baken": {"ssid": "1"}}
        self.assertEqual(radio.roepnamen_op_de_lucht(s), ("PD3PAM-7", "PD3PAM-1"))
        h = radio.html_roepnamen(s)
        self.assertIn("melding let", h)
        self.assertIn("PD3PAM-1", h)
        self.assertIn("overal <b>PD3PAM-7</b>", radio.html_roepnamen({"roepnaam": "PD3PAM-7", "baken": {"ssid": ""}}))
        h = radio.html_roepnamen({"roepnaam": "PD3PAM", "baken": {"ssid": "9"}})      # bewust zo (PR 30): geen oranje
        self.assertNotIn("melding let", h)
        self.assertIn("PD3PAM-9", h)
