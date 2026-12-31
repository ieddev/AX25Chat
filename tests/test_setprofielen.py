"""
Tests voor de setprofielen (ax25chat_setprofielen): de lijst lezen, profielen bij een USB-apparaat vinden,
ophalen met ETag, en dat Zoek mijn set de profielen als eerste probeert. Zonder internet en zonder hardware.

    python3 -m unittest tests.test_setprofielen
"""
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="ax25chat-sp-")
os.environ.setdefault("AX25CHAT_MAP", os.path.join(TMP, "map"))
os.environ.setdefault("AX25CHAT_SETPROFIELEN_URL", "http://127.0.0.1:9/alle")
os.makedirs(os.environ["AX25CHAT_MAP"], exist_ok=True)
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))

import ax25chat_rig as rig                  # noqa: E402
import ax25chat_setprofielen as sp          # noqa: E402

ICOM = "10c4:ea60 Silicon Labs CP2102N USB to UART Bridge Controller usb-Silicon_Labs_CP2102N_USB_to_UART_Bridge_Controller_IC-9700_12345678_A-if00-port0"
ICOM7300 = "10c4:ea60 Silicon Labs CP2102N usb-Silicon_Labs_CP2102N_IC-7300_03001234_A-if00-port0"
YAESU = "10c4:ea70 Silicon Labs CP2105 Dual USB to UART Bridge Controller usb-Silicon_Labs_CP2105_00A1B2C3-if00-port0"


def profiel(id_, platform, model, baud, ptt="CAT", letter="", status="goedgekeurd", **x):
    p = {"id": id_, "platform": platform, "cat_model": model, "cat_baud": baud, "cat_handshake": "",
         "ptt_methode": ptt, "ptt_letter": letter, "cat_mode": "", "modem": "", "txdelay_ms": 0, "geluid": "",
         "hamlib_min": "", "status": status, "werkt": 0, "mislukt": 0, "notitie": ""}
    p.update(x)
    return p


DATA = {"formaat": 1, "versie": 5, "bijgewerkt": "2099-01-01T00:00:00Z", "sets": [
    {"id": 1, "merk": "Icom", "model": "IC-9700", "hamlib_model": 3081, "yaesu_id": [], "alleen_hf": False,
     "geen_hf": True, "tips": "USB SEND: OFF\nDATA MOD: USB", "usb": [{"vid_pid": "10c4:ea60", "naam": "IC-9700"}],
     "profielen": [profiel(1, "alle", 3081, 115200, cat_mode="PKTFM", modem="1200"),
                   profiel(2, "windows", 3081, 115200, ptt="RTS", letter="B")]},
    {"id": 2, "merk": "Icom", "model": "IC-7300", "hamlib_model": 3073, "yaesu_id": [], "alleen_hf": True,
     "geen_hf": False, "tips": "", "usb": [{"vid_pid": "10c4:ea60", "naam": "IC-7300"}],
     "profielen": [profiel(3, "alle", 3073, 115200)]},
    {"id": 3, "merk": "Yaesu", "model": "FT-991 / FT-991A", "hamlib_model": 1035, "yaesu_id": ["0570", "0670"],
     "alleen_hf": False, "geen_hf": False, "tips": "031 CAT RATE", "usb": [{"vid_pid": "10c4:ea70", "naam": ""}],
     "profielen": [profiel(4, "windows", 1035, 38400), profiel(5, "linux", 1035, 4800, cat_handshake="geen"),
                   profiel(6, "alle", 1035, 9600, status="nieuw")]},
    {"id": 4, "merk": "Yaesu", "model": "FTX-1", "hamlib_model": 1051, "yaesu_id": ["0840"], "alleen_hf": False,
     "geen_hf": False, "tips": "CAT-1 RATE 38400", "usb": [{"vid_pid": "10c4:ea70", "naam": ""}],
     "profielen": [profiel(7, "alle", 1051, 38400, hamlib_min="4.7", status="bevestigd", werkt=3)]},
    {"id": 5, "merk": "Kenwood", "model": "TS-590SG", "hamlib_model": 2037, "yaesu_id": [], "alleen_hf": True,
     "geen_hf": False, "tips": "", "usb": [{"vid_pid": "0403:6001", "naam": "TS-590"}], "profielen": []},
]}


class TestZoekenInDeLijst(unittest.TestCase):
    def test_usb_past(self):
        self.assertEqual([s["model"] for s in sp.sets_voor(ICOM, DATA)], ["IC-9700"])
        self.assertEqual([s["model"] for s in sp.sets_voor(ICOM7300, DATA)], ["IC-7300"])
        self.assertEqual([s["model"] for s in sp.sets_voor(YAESU, DATA)], ["FT-991 / FT-991A", "FTX-1"])
        self.assertEqual(sp.sets_voor("0403:6001 FTDI FT232R", DATA), [])          # naam TS-590 staat er niet in
        self.assertEqual(sp.sets_voor("", DATA), [])

    def test_volgorde_en_platform(self):
        ids = lambda kenmerk, pf, hl="": [p["id"] for p, _ in sp.profielen_voor(kenmerk, hl, DATA, pf)]
        self.assertEqual(ids(ICOM, "windows"), [2, 1])                    # eigen platform eerst
        self.assertEqual(ids(ICOM, "pi"), [1])
        self.assertEqual(ids(YAESU, "windows", "4.7.2"), [4, 7])          # nieuw (6) niet; goedgekeurd voor bevestigd
        self.assertEqual(ids(YAESU, "pi", "4.5.5"), [5])                  # FTX-1 pas vanaf Hamlib 4.7; pi krijgt linux
        self.assertEqual(sp.rondes(ICOM, "", DATA), [(3081, 115200, "")])  # dubbel weg
        self.assertIn((1035, 4800, "geen"), sp.rondes(YAESU, "4.5", DATA) if sp.platform() != "windows" else
                      [(1035, 4800, "geen")])

    def test_beste_kiest_cat(self):
        with mock.patch.object(sp, "platform", return_value="windows"):
            p, s = sp.beste(ICOM, 3081, 115200, "", "", DATA)
        self.assertEqual((p["id"], p["ptt_methode"], s["model"]), (1, "CAT", "IC-9700"))
        p, s = sp.beste(YAESU, 1051, 4800, "", "4.7.2", DATA)                # andere snelheid: zelfde model telt
        self.assertEqual(p["id"], 7)
        with mock.patch.object(sp, "platform", return_value="linux"):
            p, s = sp.beste(ICOM7300, 3073, 19200, "", "", DATA)
        self.assertEqual(p["id"], 3)

    def test_tips_en_vul_rig(self):
        self.assertEqual(sp.tips_voor(ICOM, DATA), "USB SEND: OFF\nDATA MOD: USB")
        self.assertEqual(sp.tips_voor(YAESU, DATA), "")                    # twee sets: niet gokken
        self.assertNotIn(2037, rig.MODEL_NAAM)
        try:
            sp.vul_rig(rig, DATA)
            self.assertEqual(rig.MODEL_NAAM[2037], "Kenwood TS-590SG")
            self.assertIn(2037, rig.ALLEEN_HF)
            self.assertEqual(rig.MODEL_NAAM[3081], "Icom IC-9700")       # wat in de code staat gaat voor
        finally:
            rig.MODEL_NAAM.pop(2037, None)
            rig.ALLEEN_HF.discard(2037)

    def test_meegeleverde_momentopname(self):
        mee = sp._lees_json(sp.MOMENTOPNAME)
        self.assertIsNotNone(mee, "gemeenschappelijk/setprofielen.json ontbreekt of klopt niet")
        modellen = {s["model"] for s in mee["sets"]}
        self.assertTrue({"IC-9700", "IC-7300", "FT-991 / FT-991A", "FTX-1"} <= modellen)
        self.assertTrue(all(p["status"] in sp.ZICHTBAAR for s in mee["sets"] for p in s["profielen"]))


class Server(http.server.BaseHTTPRequestHandler):
    keer = []
    koppen = []

    def do_GET(self):
        Server.keer.append(self.headers.get("If-None-Match"))
        Server.koppen.append(dict(self.headers))
        if self.headers.get("If-None-Match") == '"sp-5"':
            self.send_response(304)
            self.send_header("ETag", '"sp-5"')
            self.end_headers()
            return
        body = json.dumps(DATA).encode()
        self.send_response(200)
        self.send_header("ETag", '"sp-5"')
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class TestOphalen(unittest.TestCase):
    def setUp(self):
        self.map = tempfile.mkdtemp(prefix="sp-map-")
        self.oud = (sp.CACHE, sp.STATION_FILE, sp.URL)
        sp.CACHE = os.path.join(self.map, "setprofielen.json")
        self.oud_id, sp.ID_FILE = sp.ID_FILE, os.path.join(self.map, "setprofielen-id.txt")
        sp.STATION_FILE = os.path.join(self.map, "station.json")
        self.srv = http.server.HTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        sp.URL = f"http://127.0.0.1:{self.srv.server_port}/alle"
        Server.keer, Server.koppen = [], []

    def tearDown(self):
        self.srv.shutdown()
        sp.CACHE, sp.STATION_FILE, sp.URL = self.oud
        sp.ID_FILE = self.oud_id
        shutil.rmtree(self.map, ignore_errors=True)

    def test_ophalen_etag_en_cache(self):
        gelukt, tekst = sp.bijwerken()
        self.assertTrue(gelukt, tekst)
        data, bron = sp.lijst()
        self.assertEqual((bron, data["versie"]), ("opgehaald", 5))
        gelukt, tekst = sp.bijwerken()
        self.assertTrue(gelukt)
        self.assertIn("zijn bij", tekst)
        self.assertEqual(Server.keer, [None, '"sp-5"'])
        k = Server.koppen[0]
        self.assertTrue(k["X-Setprofielen-Programma"].startswith("AX25Chat"))
        self.assertIn(k["X-Setprofielen-Platform"], ("pi", "linux", "windows"))
        self.assertRegex(k["X-Setprofielen-Installatie"], r"^[0-9a-f]{32}$")
        self.assertEqual(Server.koppen[1]["X-Setprofielen-Installatie"], k["X-Setprofielen-Installatie"])   # blijft gelijk
        self.assertIn("opgehaald van ied.nl", sp.omschrijving())

    def test_ook_ophalen_zonder_cat(self):
        """Gert, 29-12: met alleen een DigiRig haalde Zoek mijn set geen nieuwe lijst op."""
        import ax25chat_radio as radio
        groep = {"hub": "1-1", "kaart": "Device", "kaart_tekst": "", "soort": "digirig", "poorten": [("/dev/x", "digirig")], "naam": "DigiRig"}
        with mock.patch.object(radio.usb, "inventaris", return_value=[groep]), mock.patch.object(radio, "schrijf_zoeklog"):
            vs, _ = radio.zoek_mijn_set("PD3PAM")
        self.assertEqual((vs[0]["set_naam"], len(Server.keer), sp.lijst()[1]), ("DigiRig", 1, "opgehaald"))

    def test_geen_internet(self):
        sp.URL = "http://127.0.0.1:9/alle"
        gelukt, tekst = sp.bijwerken(timeout=2)
        self.assertFalse(gelukt)
        self.assertIn("bewaarde lijst", tekst)
        data, bron = sp.lijst()
        self.assertEqual(bron, "meegeleverd")

    def test_oude_cache_niet_boven_nieuwere_momentopname(self):
        """Gert, 29-12: na bijwerken van de Pi werd de opgehaalde lijst niet meer gebruikt."""
        datum = sp._lees_json(sp.MOMENTOPNAME)["bijgewerkt"]
        for bijgewerkt, bron in (("2020-01-01T00:00:00Z", "meegeleverd"), ("", "meegeleverd"), (datum, "opgehaald"),
                                 ("2099-01-01T00:00:00Z", "opgehaald")):
            with open(sp.CACHE, "w") as f:
                json.dump(dict(DATA, bijgewerkt=bijgewerkt, _opgehaald=1), f)       # opgehaald vóór het installeren
            self.assertEqual(sp.lijst()[1], bron, bijgewerkt)

    def test_uit(self):
        sp.zet_aan(False)
        self.assertFalse(sp.aan())
        self.assertEqual(sp.lijst(), ({"formaat": 1, "versie": 0, "sets": []}, ""))
        self.assertFalse(sp.bijwerken()[0])
        self.assertEqual(Server.keer, [])                    # uit = niets ophalen
        sp.zet_aan(True)
        self.assertTrue(sp.aan())


class TestPagina(unittest.TestCase):
    def test_blok_en_aan_uit(self):
        import ax25chat_radio as radio
        map_ = tempfile.mkdtemp(prefix="sp-pag-")
        oud = sp.STATION_FILE
        sp.STATION_FILE = os.path.join(map_, "station.json")
        try:
            html = radio.html_setprofielen("")
            self.assertIn('id="setprofielen"', html)
            self.assertIn('name="aan" value="1" checked', html)
            gelukt, tekst = radio.verwerk_setprofielen({"actie": "opslaan"})          # vinkje uit
            self.assertIn("uit", tekst)
            self.assertNotIn("checked", radio.html_setprofielen(""))
            radio.verwerk_setprofielen({"actie": "opslaan", "aan": "1"})
            self.assertTrue(sp.aan())
        finally:
            sp.STATION_FILE = oud
            shutil.rmtree(map_, ignore_errors=True)


class Melder(http.server.BaseHTTPRequestHandler):
    ontvangen, code = [], 200

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if Melder.code != 200:
            self.send_response(Melder.code)
            self.end_headers()
            self.wfile.write(b'{"fout": "nee"}')
            return
        Melder.ontvangen.append((body, dict(self.headers)))
        antw = json.dumps({"ok": True, "profiel_id": 9, "status": "nieuw", "uitleg": "Dank je."}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(antw)

    def log_message(self, *a):
        pass


RADIO = {"set_naam": "IC-9700", "geluidskaart": "CODEC", "ptt_methode": "CAT", "ptt_poort": "", "cat_model": 3081,
         "cat_poort": "/dev/serial/by-id/x", "cat_baud": 115200, "cat_mode": "PKTFM", "cat_handshake": "",
         "modem": "1200", "txdelay_ms": 300}

DIGI_USB = "10c4:ea60 Silicon Labs CP2102 USB to UART Bridge Controller usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_D1G1R1G0-if00-port0"
DIGIRIG = {"set_naam": "DigiRig", "geluidskaart": "Device", "ptt_methode": "RTS", "ptt_poort": "/dev/serial/by-id/digirig",
           "cat_model": 0, "cat_poort": "", "cat_baud": 0, "cat_mode": "PKTFM", "cat_handshake": "", "modem": "1200",
           "txdelay_ms": 350, "aansluiting": "digirig", "set_id": 0, "set_type": ""}
DATA_ZONDER = json.loads(json.dumps(DATA))
DATA_ZONDER["sets"] += [
    {"id": 6, "merk": "Baofeng", "model": "UV-5R", "hamlib_model": 0, "yaesu_id": [], "alleen_hf": False, "geen_hf": True,
     "tips": "Squelch op 0", "usb": [], "profielen": [profiel(20, "alle", 0, 0, ptt="RTS", aansluiting="digirig",
                                                               modem="1200", txdelay_ms=350)]},
    {"id": 7, "merk": "", "model": "Zelfbouw", "hamlib_model": 0, "yaesu_id": [], "alleen_hf": False, "geen_hf": False,
     "tips": "", "usb": [], "profielen": []}]


class TestDelen(unittest.TestCase):
    def setUp(self):
        self.map = tempfile.mkdtemp(prefix="sp-delen-")
        self.oud = (sp.STATION_FILE, sp.GEDEELD_FILE, sp.MELDING_URL, sp.ID_FILE, sp.WACHT_FILE, sp.VERSTUURD_FILE)
        sp.VERSTUURD_FILE = os.path.join(self.map, "verstuurd.json")
        sp.WACHT_FILE = os.path.join(self.map, "wacht.json")
        sp.STATION_FILE = os.path.join(self.map, "station.json")
        sp.GEDEELD_FILE = os.path.join(self.map, "gedeeld.json")
        sp.ID_FILE = os.path.join(self.map, "id.txt")
        self.srv = http.server.HTTPServer(("127.0.0.1", 0), Melder)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        sp.MELDING_URL = f"http://127.0.0.1:{self.srv.server_port}/melding"
        Melder.ontvangen, Melder.code = [], 200

    def tearDown(self):
        self.srv.shutdown()
        sp.STATION_FILE, sp.GEDEELD_FILE, sp.MELDING_URL, sp.ID_FILE, sp.WACHT_FILE, sp.VERSTUURD_FILE = self.oud
        shutil.rmtree(self.map, ignore_errors=True)

    def test_serienummer_weg(self):
        self.assertNotIn("12345678", sp.schoon_usb(ICOM))
        self.assertIn("IC-9700_A-if00", sp.schoon_usb(ICOM))
        self.assertNotIn("00A1B2C3", sp.schoon_usb(YAESU))
        self.assertIn("CP2105", sp.schoon_usb(YAESU))
        self.assertIn("Bridge_Controller", sp.schoon_usb(ICOM))

    def test_melding_inhoud(self):
        m, reden = sp.melding(RADIO, ICOM, "", "4.7.2")
        self.assertEqual(reden, "")
        self.assertEqual(m["profiel"]["cat_model"], 3081)
        self.assertEqual(m["profiel"]["ptt_methode"], "CAT")
        self.assertEqual(m["hamlib"], "4.7.2")
        self.assertNotIn("12345678", json.dumps(m))
        self.assertNotIn("uitkomst", m)
        self.assertEqual(sp.melding(dict(RADIO, ptt_methode="VOX"))[0], None)       # zonder CAT niets te delen
        self.assertEqual(sp.melding(dict(RADIO, cat_baud=1234))[0], None)
        self.assertEqual(sp.melding(RADIO, ICOM, "B")[0]["profiel"]["ptt_methode"], "RTS")

    def test_vraag_standaard_aan_uit_blijft_uit(self):
        self.assertTrue(sp.delen())                    # vanaf win-v0.40: AX25Chat vraagt het (versturen pas na een klik)
        self.assertEqual(Melder.ontvangen, [])
        sp.zet_aan(True, False)
        self.assertFalse(sp.delen())                   # zelf uitgezet: blijft uit
        m, _ = sp.melding(RADIO, ICOM)
        gelukt, tekst = sp.stuur(m, "werkt")
        self.assertFalse(gelukt)
        self.assertEqual(Melder.ontvangen, [])

    def test_gedeeld_na_herstart(self):
        """Na een herstart is het USB-kenmerk op Windows eerst leeg en kan TXDELAY anders zijn: toch 'al gedeeld'."""
        sp.zet_aan(True, True)
        m, _ = sp.melding(RADIO, ICOM, "", "4.7.2")
        self.assertTrue(sp.stuur(m, "werkt")[0])
        m2, _ = sp.melding(dict(RADIO, txdelay_ms=400, geluidskaart="Ander"), "", "", "")
        self.assertEqual(sp.gedeeld(m2)["uitkomst"], "werkt")
        self.assertIsNone(sp.gedeeld(sp.melding(dict(RADIO, cat_baud=9600), ICOM)[0]))     # andere instellingen
        # Gedeeld met win-v0.40 (oude sleutel met USB erin) telt ook
        with open(sp.GEDEELD_FILE, "w") as f:
            json.dump({json.dumps(m["profiel"], sort_keys=True) + "|" + m["usb"]: {"uitkomst": "werkt", "tijd": 1}}, f)
        self.assertEqual(sp.gedeeld(m2)["uitkomst"], "werkt")
        z, _ = sp.melding(dict(DIGIRIG, set_type="Baofeng UV-5R"), DIGI_USB, "", "", "digirig")
        with open(sp.GEDEELD_FILE, "w") as f:
            json.dump({json.dumps(z["profiel"], sort_keys=True) + "|" + z["usb"] + "|Baofeng UV-5R": {"uitkomst": "werkt"}}, f)
        self.assertIsNotNone(sp.gedeeld(sp.melding(dict(DIGIRIG, set_type="baofeng uv-5r"), "", "", "", "digirig")[0]))
        self.assertIsNone(sp.gedeeld(sp.melding(dict(DIGIRIG, set_type="GM-340"), DIGI_USB, "", "", "digirig")[0]))

    def test_vragen_zonder_testuitzending(self):
        """Blok 'Werkt je set?' op Set en de strook op Chat (na 10 minuten), weg na delen of als delen uit staat."""
        import ax25chat_radio as radio
        radiojson = os.path.join(self.map, "radio.json")
        with open(radiojson, "w") as f:
            f.write("{}")
        with mock.patch.object(radio, "instellingen", return_value=dict(RADIO)), \
                mock.patch.object(radio, "RADIO_FILE", radiojson), \
                mock.patch.object(radio.usb, "usb_kenmerk", return_value=ICOM):
            blok = radio.html_deelvraag("", RADIO)
            self.assertIn("id='deelvraag'", blok)
            self.assertIn("roepnaam alleen als je die hieronder invult", blok)
            self.assertRegex(blok, r'<input type="text" name="call"(?![^>]*value=)')      # altijd leeg
            self.assertIn('name="plek" value="deelvraag"', blok)
            self.assertEqual(radio.html_deelstrook(), "")              # set pas net ingesteld
            os.utime(radiojson, (0, 0))
            self.assertIn("/set#deelvraag", radio.html_deelstrook())
            self.assertTrue(radio.verwerk_delen({"uitkomst": "werkt", "plek": "deelvraag"})[0])
            self.assertEqual(radio.html_deelstrook(), "")              # gedeeld: geen strook meer
            self.assertIn("Al gedeeld", radio.html_deelvraag("", RADIO))   # blok blijft nog even met de bevestiging
            with mock.patch.object(radio.time, "time", return_value=radio.time.time() + 3600):
                self.assertEqual(radio.html_deelvraag("", RADIO), "")
            sp.GEDEELD_FILE = os.path.join(self.map, "leeg.json")
            sp.zet_aan(True, False)
            self.assertEqual(radio.html_deelvraag("", RADIO), "")
            self.assertEqual(radio.html_deelstrook(), "")

    def test_zonder_internet_later_versturen(self):
        """Gert, 29-12: op de hotspot heeft de Pi geen internet. Het antwoord blijft bewaard tot dat er wel is."""
        import ax25chat_radio as radio
        url, m = sp.MELDING_URL, sp.melding(RADIO, ICOM)[0]
        radiojson = os.path.join(self.map, "radio.json")
        with open(radiojson, "w") as f:
            f.write("{}")
        os.utime(radiojson, (0, 0))
        with mock.patch.object(radio, "instellingen", return_value=dict(RADIO)), \
                mock.patch.object(radio, "RADIO_FILE", radiojson), mock.patch.object(radio.usb, "usb_kenmerk", return_value=ICOM):
            sp.MELDING_URL = "http://127.0.0.1:9/melding"
            for uitkomst in ("mislukt", "werkt"):                      # het laatste antwoord telt
                gelukt, tekst = radio.verwerk_delen({"uitkomst": uitkomst})
                self.assertTrue(gelukt)
                self.assertIn("geen internet", tekst)
            self.assertEqual((sp.wacht(m), sp.gedeeld(m), sp.verstuur_wachtend()), ("werkt", None, 0))
            self.assertIn("Toch niet versturen", radio.html_deelvraag("", RADIO))
            self.assertNotIn("Ja, het werkt", radio.html_werkte("", RADIO))
            self.assertEqual(radio.html_deelstrook(), "")
            sp.MELDING_URL = url
            Melder.code = 503                                          # storing: bewaren
            self.assertEqual((sp.verstuur_wachtend(), sp.wacht(m)), (0, "werkt"))
            Melder.code = 200
            self.assertEqual(sp.verstuur_wachtend(), 1)
            self.assertEqual([b["uitkomst"] for b, _ in Melder.ontvangen], ["werkt"])
            html = radio.html_later_verstuurd("")
            self.assertRegex(html, "melding ok.*<b>werkt</b> over de <b>Icom IC-9700</b> is op .* verstuurd")
            self.assertTrue(radio.verwerk_delen({"uitkomst": "gezien"})[0])
            self.assertEqual(radio.html_later_verstuurd(""), "")
            self.assertEqual((sp.wacht(m), sp.gedeeld(m)["uitkomst"], sp.verstuur_wachtend()), ("", "werkt", 0))
            sp.MELDING_URL = "http://127.0.0.1:9/melding"
            sp.stuur(m, "mislukt")                                     # al eerder gedeeld: toch te zien dat er iets wacht
            with mock.patch.object(radio.time, "time", return_value=radio.time.time() + 3600):
                self.assertIn("Delen wacht op internet", radio.html_deelvraag("", RADIO))
            self.assertTrue(radio.verwerk_delen({"uitkomst": "vergeet"})[0])
            self.assertEqual(sp.wacht(m), "")
        sp.stuur(m, "werkt")                                           # geweigerd door de server: vervalt
        sp.MELDING_URL, Melder.code = url, 400
        self.assertEqual((sp.verstuur_wachtend(), sp.wacht(m)), (0, ""))
        self.assertRegex(radio.html_later_verstuurd(""), "melding fout.*niet aangenomen door ied.nl.*400: nee")
        Melder.code = 200
        sp.stuur(m, "werkt")                                           # opnieuw gedeeld: de oude melding is weg
        self.assertEqual(radio.html_later_verstuurd(""), "")
        Melder.ontvangen.pop()
        sp.MELDING_URL = "http://127.0.0.1:9/melding"
        sp.stuur(m, "werkt")                                           # vinkje uitgezet: niet meer versturen
        sp.zet_aan(True, False)
        sp.MELDING_URL, Melder.code = url, 200
        self.assertEqual((sp.verstuur_wachtend(), sp.wacht(m), len(Melder.ontvangen)), (0, "", 1))

    def test_roepnaam_voor_de_deelnemerslijst(self):
        """Gert, 29-12: ook bij AX25Chat mag de roepnaam mee, alleen als de gebruiker die zelf invult."""
        import ax25chat_radio as radio
        for getypt, call in (("pd3pam", "PD3PAM"), (" PD3PAM-7 ", "PD3PAM"), ("pa7hs/p", "PA7HS"), ("NL13494", "NL13494"),
                             ("gert", ""), ("12345", ""), ("PD3PAM<b>", ""), ("", ""), (None, "")):
            self.assertEqual(sp.roepnaam(getypt), call, getypt)
        m, url = sp.melding(RADIO, ICOM)[0], sp.MELDING_URL
        with mock.patch.object(radio, "instellingen", return_value=dict(RADIO)), \
                mock.patch.object(radio.usb, "usb_kenmerk", return_value=ICOM):
            gelukt, tekst = radio.verwerk_delen({"uitkomst": "werkt", "call": "gert"})
            self.assertFalse(gelukt)
            self.assertIn("lijkt geen roepnaam", tekst)
            self.assertEqual(Melder.ontvangen, [])
            for f in ({"uitkomst": "werkt"}, {"uitkomst": "werkt", "call": " "}, {"uitkomst": "mislukt", "call": "pd3pam"},
                      {"uitkomst": "mislukt", "call": "gert"}, {"uitkomst": "werkt", "call": "pd3pam-7"}):
                self.assertTrue(radio.verwerk_delen(f)[0])
            self.assertEqual([b.get("roepnaam") for b, _ in Melder.ontvangen], [None, None, None, None, "PD3PAM"])
            with open(sp.GEDEELD_FILE) as f:
                self.assertNotIn("PD3PAM", f.read())
            sp.MELDING_URL = "http://127.0.0.1:9/melding"              # zonder internet: gaat later mee
            self.assertIn("met je roepnaam PD3PAM", radio.verwerk_delen({"uitkomst": "werkt", "call": "pd3pam"})[1])
            self.assertIn("met je roepnaam <b>PD3PAM</b>", radio.html_deelvraag("", RADIO))
            sp.MELDING_URL = url
            self.assertEqual((sp.verstuur_wachtend(), Melder.ontvangen[-1][0]["roepnaam"], sp.wacht_roepnaam(m)), (1, "PD3PAM", ""))

    def test_versturen_na_toestemming(self):
        sp.zet_aan(True, True)
        self.assertTrue(sp.delen() and sp.aan())
        m, _ = sp.melding(RADIO, ICOM, "", "4.7.2")
        self.assertIsNone(sp.gedeeld(m))
        gelukt, tekst = sp.stuur(m, "werkt")
        self.assertTrue(gelukt, tekst)
        body, kop = Melder.ontvangen[0]
        self.assertEqual(body["uitkomst"], "werkt")
        self.assertEqual(body["programma"], "AX25Chat")
        self.assertRegex(body["installatie"], r"^[0-9a-f]{32}$")
        self.assertEqual(sp.gedeeld(m)["uitkomst"], "werkt")
        self.assertFalse(sp.stuur(m, "misschien")[0])

    def test_pagina(self):
        import ax25chat_radio as radio
        with mock.patch.object(radio, "instellingen", return_value=dict(RADIO)), \
                mock.patch.object(radio.usb, "usb_kenmerk", return_value=ICOM):
            radio.verwerk_setprofielen({"actie": "opslaan", "aan": "1"})
            self.assertIn("uitgezet", radio.html_delen("", RADIO))
            radio.verwerk_setprofielen({"actie": "opslaan", "aan": "1", "delen": "1"})
            html = radio.html_delen("", RADIO)
            self.assertIn('value="werkt"', html)
            self.assertNotIn("12345678", html)
            gelukt, tekst = radio.verwerk_delen({"uitkomst": "werkt"})
            self.assertTrue(gelukt, tekst)
            self.assertIn("Al gedeeld", radio.html_delen("", RADIO))
            self.assertEqual(radio.html_delen("", dict(RADIO, ptt_methode="VOX", geluidskaart="")), "")
            self.assertIn("Welke set hangt eraan?", radio.html_delen("", dict(RADIO, ptt_methode="VOX")))

    def test_zonder_cat_melding(self):
        r = dict(DIGIRIG, set_type="Baofeng UV-5R")
        m, reden = sp.melding(r, DIGI_USB, "", "4.7.2", "digirig")
        self.assertEqual(reden, "")
        self.assertEqual(m["set_naam"], "Baofeng UV-5R")
        self.assertNotIn("set_id", m)
        self.assertEqual(m["profiel"]["cat_model"], 0)
        self.assertEqual(m["profiel"]["aansluiting"], "digirig")
        self.assertEqual(m["profiel"]["ptt_methode"], "RTS")
        self.assertEqual(m["profiel"]["txdelay_ms"], 350)
        self.assertIn("CP2102", m["usb"])
        self.assertNotIn("D1G1R1G0", json.dumps(m))                 # serienummer van de DigiRig niet mee
        m, _ = sp.melding(dict(DIGIRIG, set_type="  Baofeng   UV-82 "), DIGI_USB, "", "", "digirig")
        self.assertEqual(m["set_naam"], "Baofeng UV-82")
        m, _ = sp.melding(dict(DIGIRIG, ptt_methode="VOX", ptt_poort=""), "", "", "", "geluidskaart")
        self.assertEqual((m["usb"], m["profiel"]["ptt_methode"], m["profiel"]["aansluiting"]), ("", "VOX", "geluidskaart"))
        self.assertIsNone(sp.melding(DIGIRIG, DIGI_USB, "", "", "onzin")[0])
        sp.zet_aan(True, True)
        m, _ = sp.melding(DIGIRIG, DIGI_USB, "", "", "digirig")      # geen set gekozen: niet versturen
        gelukt, tekst = sp.stuur(m, "werkt")
        self.assertFalse(gelukt)
        self.assertIn("welke set", tekst)
        self.assertEqual(Melder.ontvangen, [])

    def test_zonder_cat_pagina(self):
        import ax25chat_radio as radio
        sp.zet_aan(True, True)
        bewaard = {}
        with mock.patch.object(radio, "instellingen", return_value=dict(radio.STANDAARD, **DIGIRIG)), \
                mock.patch.object(radio, "schrijf", side_effect=lambda pad, d: bewaard.update(d)), \
                mock.patch.object(radio.usb, "usb_kenmerk", return_value=DIGI_USB), \
                mock.patch.object(radio.usb, "geluidskaarten", return_value=[(1, "Device", "C-Media USB Audio Device")]), \
                mock.patch.object(sp, "lijst", return_value=(DATA_ZONDER, "opgehaald")):
            r = dict(radio.STANDAARD, **DIGIRIG)
            self.assertEqual(radio.aansluiting(r), "digirig")
            self.assertEqual(radio.aansluiting(dict(r, ptt_methode="VOX")), "geluidskaart")
            self.assertEqual(radio.aansluiting(dict(r, ptt_methode="CAT")), "")
            html = radio.html_delen("", r)
            self.assertIn("Welke set hangt eraan?", html)
            self.assertIn("Baofeng UV-5R", html)
            self.assertIn("Met werkende instellingen", html)
            gelukt, tekst = radio.verwerk_delen({"uitkomst": "werkt"})
            self.assertFalse(gelukt)                                  # eerst de set kiezen
            gelukt, tekst = radio.verwerk_delen({"uitkomst": "werkt", "set_kies": "Baofeng UV-5R"})
            self.assertTrue(gelukt, tekst)
            self.assertEqual(bewaard.get("set_type"), "Baofeng UV-5R")
            self.assertEqual(Melder.ontvangen[-1][0]["set_naam"], "Baofeng UV-5R")
            self.assertIn("value='Baofeng UV-5R' selected", radio.html_delen("", dict(r, set_type="Baofeng UV-5R")))
            gelukt, tekst = radio.verwerk_delen({"uitkomst": "werkt", "set_kies": "", "set_type": "Wouxun KG-UV9D"})
            self.assertTrue(gelukt, tekst)
            self.assertEqual(Melder.ontvangen[-1][0]["set_naam"], "Wouxun KG-UV9D")
            # In het voorstel na Zoek mijn set: de keuzelijst en de sets die bij anderen werken, met hun tips
            welke = radio.html_welke_set("digirig")
            self.assertIn("die bij anderen werken", welke)
            self.assertIn("TXDELAY 350 ms", welke)
            self.assertIn("Squelch op 0", welke)
            self.assertEqual(radio.html_welke_set(""), "")

    def test_zonder_cat_voorstel_kiezen(self):
        """Gebruiken na Zoek mijn set met 'Baofeng UV-5R' gekozen: TXDELAY en modem uit het profiel van een ander."""
        import ax25chat_radio as radio
        sp.zet_aan(True, False)
        toegepast = {}
        f = {k: str(DIGIRIG.get(k) or "") for k in radio.VOORSTEL_VELDEN}
        f.update(profiel="UV-5R", set_kies="Baofeng UV-5R", modem="auto")
        with mock.patch.object(radio, "instellingen", return_value=dict(radio.STANDAARD, txdelay_ms=300)), \
                mock.patch.object(radio.usb, "seriele_poorten", return_value=[DIGIRIG["ptt_poort"]]), \
                mock.patch.object(radio.usb, "geluidskaarten", return_value=[(1, "Device", "C-Media USB Audio Device")]), \
                mock.patch.object(radio, "bewaar_profiel", return_value=""), \
                mock.patch.object(radio, "pas_toe", side_effect=lambda r: toegepast.update(r) or []), \
                mock.patch.object(sp, "lijst", return_value=(DATA_ZONDER, "opgehaald")):
            fouten, _ = radio.kies_voorstel(f)
        self.assertEqual(fouten, [])
        self.assertEqual((toegepast["set_type"], toegepast["txdelay_ms"], toegepast["modem"], toegepast["aansluiting"]),
                         ("Baofeng UV-5R", 350, "1200", "digirig"))

    def test_zonder_cat_lijst(self):
        self.assertEqual(sp.sets_keuze(DATA_ZONDER)[:2], ["Baofeng UV-5R", "Icom IC-7300"])
        self.assertNotIn("Zelfbouw", sp.sets_keuze(DATA_ZONDER))         # zonder merk: nog niet
        self.assertEqual([p["id"] for p, _ in sp.zonder_cat("digirig", DATA_ZONDER, "linux")], [20])
        self.assertEqual(sp.zonder_cat("geluidskaart", DATA_ZONDER, "linux"), [])
        self.assertEqual(sp.profiel_zonder_cat("Baofeng UV-5R", "digirig", DATA_ZONDER)["txdelay_ms"], 350)
        self.assertEqual(sp.profiel_zonder_cat("uv-5r", "digirig", DATA_ZONDER)["id"], 20)
        self.assertIsNone(sp.profiel_zonder_cat("Icom IC-9700", "digirig", DATA_ZONDER))
        self.assertEqual(sp.profielen_voor(DIGI_USB, data=DATA_ZONDER), [])     # telt niet mee bij CAT zoeken


class TestZoekMijnSet(unittest.TestCase):
    def test_profiel_eerst(self):
        # De IC-9700 antwoordt alleen op 115200; zonder setprofielen staat 115200 ook vooraan, dus proef met een
        # profiel op 9600 (bijv. CI-V USB Baud Rate op 9600 gezet) en een rigctl die alleen daarop antwoordt.
        data = json.loads(json.dumps(DATA))
        data["sets"][0]["profielen"] = [profiel(1, "alle", 3081, 9600)]
        nep = os.path.join(TMP, "nep-rigctl")
        with open(nep, "w") as f:
            f.write("#!/bin/sh\ncase \"$*\" in *'-m 3081 '*'-s 9600 '*) echo 144900000; exit 0 ;; esac\n"
                    "echo 'rig_open: error = Communication timed out' >&2; exit 1\n")
        os.chmod(nep, 0o755)
        pad = "/dev/serial/by-id/usb-Silicon_Labs_CP2102N_USB_to_UART_Bridge_Controller_IC-9700_12345678_A-if00-port0"
        with mock.patch.object(rig, "RIGCTL", nep), mock.patch.object(rig, "_setprofielen", return_value=(sp, data)), \
                mock.patch.object(rig.usb, "usb_kenmerk", return_value=ICOM), \
                mock.patch.object(rig, "_bezet", return_value=None):
            proeven = []
            gevonden, _ = rig.zoek([(pad, "icom")], proeven=proeven)
        self.assertEqual(gevonden, [(pad, 3081, 9600, 144900000)])
        self.assertEqual(len(proeven), 1, [x["uitleg"] for x in proeven])     # meteen raak
        self.assertIn("uit setprofiel", proeven[0]["uitleg"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
