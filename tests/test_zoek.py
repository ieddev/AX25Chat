"""Zoek mijn set met de zoekcode van RigReady (ax25chat_zoek.py). De oude zoekcode heeft zijn eigen tests."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
GEMEEN = os.path.join(HIER, "..", "gemeenschappelijk")
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path[:0] = [HIER, GEMEEN, os.path.join(HIER, "..", "chat")]

import ax25chat_radio as radio  # noqa: E402
import test_ax25chat  # noqa: E402
import test_windows  # noqa: E402
import ax25chat_zoek as zoek  # noqa: E402

rig, usb, systeem, cat = radio.rig, radio.usb, radio.systeem, zoek.cat
YAESU = "/dev/serial/by-id/usb-Silicon_Labs_CP2105_Dual_USB_to_UART_Bridge_Controller_00A1B2C3-if00-port0"
FTDI = "/dev/serial/by-id/usb-FTDI_FT232R_USB_UART_A50285BI-if00-port0"
TABELLEN = ("MODEL_NAAM", "ALLEEN_HF", "YAESU_NEWCAT", "ICOM_ADRES", "HANDSHAKE_HW", "VERVANGER", "MODELLEN", "YAESU_ID")


class TestKopie(unittest.TestCase):
    def test_ongewijzigd(self):
        """De zoekcode wijzigen we in RigReady, niet hier; overnemen met installatie/rigready_overnemen.py."""
        with open(os.path.join(GEMEEN, "rigready-kopie.json"), encoding="utf-8") as f:
            kopie = json.load(f)
        self.assertEqual(sorted(kopie["sha256"]), ["rig_cat.py", "rig_https.py", "rig_system.py", "rig_usb.py"])
        for naam, som in kopie["sha256"].items():
            with open(os.path.join(GEMEEN, naam), encoding="utf-8") as f:
                self.assertEqual(hashlib.sha256(f.read().encode()).hexdigest(), som, naam)

    def test_overal_tenzij_oud(self):
        for keuze, nieuw in (("", True), ("oud", False), ("Oud ", False), ("nieuw", True), ("onzin", True)):
            with mock.patch.dict(os.environ, AX25CHAT_ZOEKCODE=keuze):
                self.assertEqual(systeem._zoek_nieuw(), nieuw, keuze)


class MetNieuw(unittest.TestCase):
    """Zet de zoekcode van RigReady aan, en daarna alles terug voor de andere tests."""

    def setUp(self):
        for tabel in TABELLEN:
            self.patch(rig, tabel, type(getattr(rig, tabel))(getattr(rig, tabel)))
        self.patch(systeem, "ZOEK_NIEUW", True)
        self.patch(rig, "_setprofielen", lambda: (None, None))
        self.patch(cat.system, "port_busy", lambda poort: None)
        self.patch(cat, "hamlib_version", lambda: "4.5.5")
        self.patch(cat, "hamlib_knows", lambda model: model not in (1049, 1051))
        rig.breid_uit()
        self.opdrachten = []

    def patch(self, *a):
        p = mock.patch.object(*a)
        p.start()
        self.addCleanup(p.stop)

    def zoek(self, poorten, antwoord, **meer):
        """antwoord(model, baud, opdracht) geeft wat rigctl zegt, of None: geen antwoord."""
        def run(cmd, **_):
            self.opdrachten.append(cmd)
            uit = antwoord(int(cmd[cmd.index("-m") + 1]), int(cmd[cmd.index("-s") + 1]), " ".join(cmd))
            return subprocess.CompletedProcess(cmd, 0 if uit else 1, uit or "", "" if uit else "Communication timed out\n")
        self.proeven = []
        with mock.patch.object(cat.system, "run", run):
            return rig.zoek(poorten, proeven=self.proeven, **meer)

    def yaesu(self, yid, **meer):
        return self.zoek([(YAESU, "yaesu")], lambda m, b, c: f"14074000\nID{yid}\n" if (m, b) == (1040, 38400) else None, **meer)


class TestCat(MetNieuw):
    def test_yaesu_aan_id(self):
        for yid, model in (("0670", 1035), ("0462", 1037), ("0800", 1049), ("0681", 1040)):
            self.assertEqual(self.yaesu(yid), ([(YAESU, model, 38400, 14074000)], []))
            self.assertIn(f"ID{yid}", self.proeven[-1]["uitleg"])
            self.assertEqual(self.proeven[-1]["model"], model)

    def test_nooit_als_ft991_openen(self):
        """Hamlib schrijft als FT-991 in menu 032, ook bij een FTDX3000. Dus ook niet als een setprofiel 1035 zegt."""
        sp = mock.Mock()
        sp.rondes.return_value = [(1035, 38400, ""), (1037, 38400, "geen")]
        self.patch(rig, "_setprofielen", lambda: (sp, {"sets": []}))
        self.assertEqual(self.yaesu("0462")[0][0][1], 1037)
        self.assertIn("(uit setprofiel)", self.proeven[0]["uitleg"])
        self.zoek([(YAESU, "yaesu")], lambda *_: None)
        self.assertFalse({cmd[cmd.index("-m") + 1] for cmd in self.opdrachten} & {"1035", "1037", "1051"})

    def test_zonder_handshake(self):
        gevonden, _ = self.zoek([(YAESU, "yaesu")],
                                lambda m, b, c: "144800000\nID0670\n" if "serial_handshake=None" in c else None)
        self.assertEqual(gevonden[0][1:], (1035, cat.SPEEDS[1040][0], 144800000, "geen"))
        self.assertIn("zonder handshake", self.proeven[-1]["uitleg"])

    def test_ftx1_met_oude_hamlib(self):
        self.assertEqual(self.yaesu("0840")[0][0][1], 1051)
        self.assertEqual(rig.hamlib_model(1051), 1035)
        self.assertIn("kent die nog niet", self.proeven[-1]["uitleg"])

    def test_onbekende_yaesu_niet_als_ft991(self):
        gevonden, meld = self.yaesu("9999")
        self.assertEqual(gevonden, [])
        self.assertIn("nog niet kent (ID9999)", meld[0])

    def test_g90_nog_niet(self):
        gevonden, meld = self.zoek([(FTDI, "serieel")], lambda m, b, c: "14074000\n" if m == cat.G90 else None, los=[FTDI])
        self.assertEqual(gevonden, [])
        self.assertIn("Xiegu G90", meld[0])

    def test_losse_poort_overslaan(self):
        self.zoek([(FTDI, "serieel"), (YAESU, "yaesu")], lambda m, b, c: "14074000\nID0670\n", los=[FTDI])
        self.assertIn("er is al een set gevonden (Yaesu FT-991 / FT-991A)", self.proeven[-1]["uitleg"])

    def test_meldingen(self):
        with mock.patch.object(cat.system, "port_busy", lambda poort: ["WSJT-X"]):
            self.assertIn("WSJT-X", self.yaesu("0670")[1][0])
        self.assertIn("bezet (WSJT-X draait)", self.proeven[0]["uitleg"])
        for code in ("port_stuck", "time_up", "no_hamlib", "no_permission"):
            self.assertTrue(zoek._melding({"code": code, "port": YAESU}).endswith("."))

    def test_eigen_rigctld_is_niet_bezet(self):
        with mock.patch.object(systeem, "eigen_pids", return_value={123}):
            self.assertTrue(cat.system._own(123, YAESU))
            self.assertFalse(cat.system._own(124, YAESU))

    def test_luistertest_wacht_op_set_kiezen(self):
        """Gert, 28-12: luistertest tijdens het instellen van de FT-818 mat nog met de IC-9700."""
        stap, mag = [], threading.Event()

        def poorten(vers=False):
            stap.append("kiezen")
            mag.wait(5)
            return []

        with mock.patch.object(radio.usb, "seriele_poorten", poorten), \
                mock.patch.object(radio, "instellingen", lambda: stap.append("lezen") or {}):
            a = threading.Thread(target=radio.kies_voorstel, args=({"ptt_methode": "CAT", "cat_poort": "COM8",
                                                                    "cat_model": "1041"},))
            a.start()
            while "kiezen" not in stap:
                time.sleep(0.01)
            b = threading.Thread(target=radio.luistertest)
            b.start()
            time.sleep(0.2)
            self.assertEqual(stap, ["lezen", "kiezen"])
            mag.set()
            a.join(5)
            b.join(5)
        self.assertEqual(stap, ["lezen", "kiezen", "lezen"])

    def test_uitslag_noemt_set_en_kaart(self):
        h = radio.html_luister("", ("ok", "Goed.", None, None), {"set_naam": "Yaesu FT-818", "geluidskaart": "4- USB Audio CODEC"})
        self.assertIn("Gemeten met Yaesu FT-818, geluidskaart 4- USB Audio CODEC.", h)

    def _kaartnaam(self, groepen, bij_poort=True, kaart="USB Audio CODEC"):
        """herstel_kaart() met een IC-9700 op COM5; geeft (stand, instellingen, profiel, aantal keer direwolf.conf)."""
        r = dict(radio.STANDAARD, set_naam="Icom IC-9700", geluidskaart=kaart, ptt_methode="CAT", cat_model=3081,
                 cat_poort="COM5", kaart_bij_poort=bij_poort)
        with tempfile.TemporaryDirectory() as map_, \
                mock.patch.object(radio, "RADIO_FILE", os.path.join(map_, "r.json")), \
                mock.patch.object(radio, "PROFIEL_FILE", os.path.join(map_, "p.json")), \
                mock.patch.object(radio, "maak_direwolf") as conf, mock.patch.object(radio.rig, "log"), \
                mock.patch.object(radio.usb, "WINDOWS", True), mock.patch.object(radio, "groepen_nu", lambda: groepen):
            radio.schrijf(radio.RADIO_FILE, r)
            radio.bewaar_profiel("Icom IC-9700", r)
            stand = radio.herstel_kaart()
            return stand, radio.instellingen(), radio.profielen()["Icom IC-9700"], conf.call_count

    @staticmethod
    def _groep(kaart, poort, **meer):
        return dict({"kaart": kaart, "poorten": [(poort, "icom")]}, **meer)

    def test_kaart_met_andere_naam(self):
        """Gert, 28-12: na het omsteken van de kabels heette de kaart van de IC-9700 '2- USB Audio CODEC'."""
        g = self._groep
        for groepen in ([g("2- USB Audio CODEC", "COM5")],                                     # nieuw nummer
                        [g("USB Audio CODEC", "COM8"), g("2- USB Audio CODEC", "COM5")]):       # oude naam bij de andere set
            stand, r, p, conf = self._kaartnaam(groepen)
            self.assertEqual((stand, conf), ("hersteld", 1))
            self.assertEqual((r["geluidskaart"], r["kaart_was"]), ("2- USB Audio CODEC", "USB Audio CODEC"))
            self.assertEqual(p["geluidskaart"], "2- USB Audio CODEC")
            with mock.patch.object(radio.usb, "WINDOWS", True):
                self.assertIn("2- USB Audio CODEC</b> (eerst USB Audio CODEC)", radio.html_luister("", None, r))

    def test_kaartnaam_blijft_staan(self):
        g = self._groep
        # naam klopt: onthouden dat kaart en poort samen horen
        stand, r, p, conf = self._kaartnaam([g("USB Audio CODEC", "COM5")], bij_poort=False)
        self.assertEqual((stand, r["kaart_bij_poort"], p["kaart_bij_poort"], conf), ("goed", True, True, 0))
        # zelf een losse geluidskaart gekozen naast de USB van de set
        stand, r, _, conf = self._kaartnaam([g("DigiRig", "COM9"), g("USB Audio CODEC", "COM5")], False, "DigiRig")
        self.assertEqual((stand, r["geluidskaart"], r["kaart_bij_poort"], conf), ("goed", "DigiRig", False, 0))
        # alleen gegokt welke kaart erbij hoort, set niet aangesloten, of Zoek mijn set bezig
        self.assertEqual(self._kaartnaam([g("Headset", "COM5", gegokt=True)])[0], "weg")
        self.assertEqual(self._kaartnaam([])[0], "weg")
        radio._ZOEKT.set()
        try:
            self.assertEqual(self._kaartnaam([g("2- USB Audio CODEC", "COM5")])[0], "")
        finally:
            radio._ZOEKT.clear()

    def test_kaart_in_gebruik(self):
        """De lijst van Direwolf 1.8.1 op Windows (audio_win.c)."""
        log = ("[AX25Chat] gestart: direwolf\nAvailable audio input devices for receive (*=selected):\n"
               "     0: Microfoon (USB Audio CODEC )\n *   1: Microfoon (4- USB Audio CODEC )   (channel 0)\n"
               "Available audio output devices for transmit (*=selected):\n *   0: Luidsprekers (USB Audio CODEC )   (channel 0)\n")
        self.assertEqual(radio.kaart_in_gebruik(log), "Microfoon (4- USB Audio CODEC )")
        self.assertEqual(radio.kaart_in_gebruik(log.replace(" *   1", "     1")), "")

    def test_tips_bij_ft818(self):
        """Gert, 28-12: bij de FT-818 stonden menu's van de FT-991 en de geluidskaart van de IC-9700 als voorbeeld."""
        r = {"set_naam": "Yaesu FT-818", "cat_model": 1041, "geluidskaart": "4- USB Audio CODEC"}
        for windows in (True, False):
            with mock.patch.object(radio.usb, "WINDOWS", windows):
                tip = radio.tip_niveau(r, True)
                self.assertIn("SCU-17 de knop RX hoger", tip)
                self.assertEqual("nu 4- USB Audio CODEC" in tip, windows)
                hard = radio.advies_niveau(169, r, [169] * 3)[1]
                self.assertIn("knop RX een stukje terug en doe de luistertest opnieuw", hard)
                self.assertEqual("Zet eerst in Windows Audioverbeteringen uit" in hard, windows)
                self.assertNotIn("DATA OUT LEVEL", tip)
        with mock.patch.object(radio.usb, "WINDOWS", True):
            tekst = radio.advies_niveau(0, r, [0, 0, 0])[1]          # volume en Audioverbeteringen eerst
            self.assertLess(tekst.index("Audioverbeteringen uit"), tekst.index("squelch"))
            self.assertIn("<i>4- USB Audio CODEC</i>", radio.html_geluidsverbetering("4- USB Audio CODEC"))

    def test_kaart_niet_gevonden(self):
        fout = '"Microfoon (X)" doesn\'t match any of the input devices.'
        self.assertEqual(radio.kaart_niet_gevonden(fout), "Microfoon (X)")
        self.assertEqual(radio.kaart_niet_gevonden(fout + "\n[AX25Chat] gestart: direwolf\nReady"), "")

    def test_zoekstand(self):
        """De pagina laat tijdens het zoeken zien wat er geprobeerd wordt en wat er al gevonden is."""
        standen, echt = [], rig.zoekstand
        self.patch(rig, "zoekstand", lambda *a: (echt(*a), standen.append(dict(rig.ZOEKSTAND))))
        icom = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_IC-7300_03010017-if00-port0"
        self.zoek([(icom, "icom"), (YAESU, "yaesu")], lambda m, b, c: "14074000\n" if m in (3073, 1041) else None)
        self.assertRegex(standen[0]["tekst"], "IC-7300.*: Icom IC-7300 op 115200 baud proberen")
        self.assertEqual(standen[0]["gevonden"], [])
        self.assertIn("Yaesu FT-817, 818, 857 of 897 op", standen[-1]["tekst"])
        self.assertEqual(standen[-1]["gevonden"], ["Icom IC-7300"])
        self.assertIn("/zoekstand.json", radio.html_zoek(""))

    def test_zoeklog_noemt_de_zoekcode(self):
        gevonden, meld = self.yaesu("0670")
        with mock.patch.object(radio, "_versie_van", return_value="Hamlib 4.6"):
            log = radio.zoeklog_tekst([], self.proeven, gevonden, meld, [])
        self.assertIn("Zoekcode:     RigReady ", log)
        with mock.patch.object(systeem, "ZOEK_NIEUW", False):
            self.assertEqual(systeem.zoekcode_tekst(), "AX25Chat")


class TestSets(MetNieuw):
    def test_extra_sets_zijn_compleet(self):
        for model, merk, naam, _ in rig.MODELLEN_RIGREADY:
            self.assertEqual(cat.MODEL_NAME[model], f"{merk} {naam}")
            self.assertIn(model, rig.ALLEEN_HF)
            self.assertIn(model, rig.YAESU_NEWCAT if merk == "Yaesu" else rig.ICOM_ADRES)
        self.assertEqual(rig.HANDSHAKE_HW, cat.HANDSHAKE_HW)

    def test_welke_familie(self):
        groep = {"poorten": [(FTDI, "serieel")], "kaart": "CODEC", "naam": "Yaesu", "soort": "yaesu"}
        v = radio.voorstellen([groep], [(FTDI, 1041, 38400, 144800000)])[0]
        html = radio.html_voorstellen([v], [], "")
        self.assertIn("Welke set is het?", html)
        with mock.patch.object(radio, "_versie_van", return_value="Hamlib 4.6"):
            self.assertIn("welke set is het?", radio.zoeklog_tekst([], [], [], [], [v]))
        self.assertIn("<h3>Yaesu FT-817, 818, 857 of 897</h3>", html)
        self.assertRegex(html, "<select name='cat_model' required><option value=\"\">- kies je set -")
        self.assertNotIn("selected", html)                # niet stilzwijgend FT-818
        self.assertEqual(html.count("name='cat_model'"), 1)
        for naam in ("FT-817", "FT-818", "FT-857", "FT-897"):
            self.assertIn(naam, html)
        keuze = {k: str(v.get(k) or "") for k in radio.VOORSTEL_VELDEN}
        self.assertIn("Kies eerst", radio.kies_voorstel(dict(keuze, cat_model="", profiel=""))[0][0])
        with mock.patch.object(usb, "seriele_poorten", return_value=[FTDI]), mock.patch.object(radio, "bewaar_profiel") as bewaar, \
                mock.patch.object(usb, "geluidskaarten", return_value=[(1, "CODEC", "")]):
            bewaar.return_value = "stop hier"
            radio.kies_voorstel(dict(keuze, cat_model="1022", profiel=""))
        naam, r = bewaar.call_args[0]
        self.assertEqual((naam, r["cat_model"], r["set_naam"]), ("Yaesu FT-857", 1022, "Yaesu FT-857"))
        v = radio.voorstellen([dict(groep, poorten=[(YAESU, "yaesu")])], [(YAESU, 1035, 38400, 144800000)])[0]
        self.assertNotIn("Welke set is het?", radio.html_voorstellen([v], [], ""))


@unittest.skipIf(sys.platform == "win32", "namaak-/sys met links")
class TestUsb(MetNieuw):
    def test_zelfde_als_de_oude_code(self):
        """Een DigiRig, een SCU-17/FT-991 en een ESP32: beide zoekcodes geven precies hetzelfde."""
        with tempfile.TemporaryDirectory() as d:
            kaarten, by_id = "", os.path.join(d, "by-id")
            os.makedirs(by_id)
            for nr, (hub, kid, namen) in enumerate((
                    ("1-1", "Device", ["usb-Silicon_Labs_CP2102N_USB_to_UART_Bridge_Controller_ab12-if00-port0"]),
                    ("1-2", "CODEC", [os.path.basename(YAESU), os.path.basename(YAESU).replace("if00", "if01")]),
                    ("1-3", "", ["usb-Espressif_USB_JTAG_serial_debug_unit_68:B6-if00"]))):
                if kid:
                    kaarten += f" {nr} [{kid:15}]: USB-Audio - USB {kid}\n                      C-Media at usb-0000:00:14.0-{hub}.1, full speed\n"
                    apparaat = os.path.join(d, "sys/devices/usb1", hub, hub + ".1", hub + ".1:1.0")
                    os.makedirs(apparaat)
                    os.makedirs(os.path.join(d, f"sys/class/sound/card{nr}"))
                    os.symlink(apparaat, os.path.join(d, f"sys/class/sound/card{nr}/device"))
                if hub == "1-3":                          # Espressif
                    os.makedirs(os.path.join(d, "sys/bus/usb/devices", hub + ".2"))
                    for bestand, tekst in (("idVendor", "303a"), ("idProduct", "1001")):
                        with open(os.path.join(d, "sys/bus/usb/devices", hub + ".2", bestand), "w") as f:
                            f.write(tekst)
                for i, naam in enumerate(namen):
                    tty = f"ttyUSB{nr}{i}"
                    apparaat = os.path.join(d, "sys/devices/usb1", hub, hub + ".2", f"{hub}.2:1.{i}")
                    os.makedirs(apparaat)
                    os.makedirs(os.path.join(d, "sys/class/tty", tty))
                    os.symlink(apparaat, os.path.join(d, "sys/class/tty", tty, "device"))
                    open(os.path.join(d, tty), "w").close()
                    os.symlink(os.path.join(d, tty), os.path.join(by_id, naam))
            with open(os.path.join(d, "cards"), "w") as f:
                f.write(kaarten)
            with mock.patch.multiple(usb, ASOUND_CARDS=os.path.join(d, "cards"), SERIAL_BY_ID=by_id, SYS=os.path.join(d, "sys")):
                nieuw = usb.inventaris(), usb.geluidskaarten(), usb.seriele_poorten()
                with mock.patch.object(systeem, "ZOEK_NIEUW", False):
                    oud = usb.inventaris(), usb.geluidskaarten(), usb.seriele_poorten()
        zonder = [[{k: v for k, v in g.items() if k != "hub"} for g in x[0]] for x in (nieuw, oud)]
        self.assertEqual(zonder[0], zonder[1])
        self.assertEqual(nieuw[1:], oud[1:])
        self.assertEqual([g["soort"] for g in nieuw[0]], ["digirig", "yaesu", "overig"])


@unittest.skipIf(sys.platform == "win32", "namaak-/sys met links")
class TestPi(MetNieuw):
    """Op de Pi met de sets van Gert (USB-paden zoals op een Pi), en met rigctld als dienst van systemd."""

    def test_zelfde_als_de_oude_code(self):
        t, uit = test_ax25chat, []
        t.maak_hardware(t.SETS)
        with mock.patch.multiple(usb, ASOUND_CARDS=os.path.join(t.TMP, "cards"), SERIAL_BY_ID=os.path.join(t.TMP, "by-id"),
                                 SYS=os.path.join(t.TMP, "sys")):
            for nieuw in (True, False):
                with mock.patch.object(systeem, "ZOEK_NIEUW", nieuw):
                    groepen = usb.inventaris()
                    uit.append(([{k: v for k, v in g.items() if k != "hub"} for g in groepen], [usb.cat_poorten(g) for g in groepen],
                                usb.geluidskaarten(), usb.seriele_poorten()))
        self.assertEqual([g["soort"] for g in uit[0][0]], ["icom", "icom", "yaesu", "digirig"])
        self.assertEqual(uit[0], uit[1])

    def test_eigen_rigctld_van_systemd(self):
        """Die staat niet in eigen_pids(); de rigctld van een ander programma houdt de poort wel bezet."""
        with tempfile.TemporaryDirectory() as map_:
            nep = os.path.join(map_, "rigctld")
            os.symlink("/bin/sh", nep)
            for extra, eigen in ((["-T", "127.0.0.1", "-t", "4532"], True), (["-t", "4532"], False)):
                p = subprocess.Popen([nep, "-c", "read x", *extra], stdin=subprocess.PIPE)
                try:
                    eind = time.time() + 5
                    while time.time() < eind and os.readlink(f"/proc/{p.pid}/exe") == os.path.realpath(sys.executable):
                        time.sleep(0.01)
                    self.assertEqual(systeem.eigen_rigctld(p.pid), eigen)
                    self.assertEqual(cat.system._own(p.pid, YAESU), eigen)
                finally:
                    p.communicate(b"\n")
        self.assertFalse(systeem.eigen_rigctld(os.getpid()))

    def test_geen_rechten(self):
        for pi, tekst in ((True, "Start de Pi één keer opnieuw"), (False, "Log één keer uit")):
            with mock.patch.object(systeem, "IS_PI", pi):
                self.assertIn(tekst, zoek._melding({"code": "no_permission", "port": YAESU}))


class NieuwOpWindows(MetNieuw):
    """Dezelfde nagebootste Windows-opstellingen als bij de oude zoekcode (test_windows.py), nu met die van RigReady."""

    VERTAAL = {"klasse": "class", "naam": "name", "id": "id", "usb": "usb", "pad": "path"}

    def setUp(self):
        super().setUp()
        self.gevraagd = 0
        self.patch(zoek.rig_usb, "WINDOWS", True)
        self.patch(zoek.rig_usb, "_ask_windows", self.vraag)
        self.patch(zoek.rig_usb, "_WIN_LAST", {})

    def vraag(self):
        self.gevraagd += 1
        with open(os.environ["AX25CHAT_WIN_USB_JSON"], encoding="utf-8") as f:
            return [{self.VERTAAL[k]: v for k, v in x.items()} for x in json.load(f)]


class TestWindowsUsb(NieuwOpWindows, test_windows.TestWindowsUsb):
    def test_powershell_een_keer_per_pagina(self):
        self.usb.win_adevice("USB Audio CODEC")
        self.usb.geluidskaarten()
        self.usb.seriele_poorten()
        self.usb.zoeklog_regels()
        self.assertEqual(self.gevraagd, 1)
        self.usb.inventaris()                             # Zoek mijn set vraagt altijd opnieuw
        self.assertEqual(self.gevraagd, 2)

    def test_losgetrokken_poort_verdwijnt(self):
        self.usb.inventaris()
        self.assertIn("COM11", self.usb._NAMEN)
        with mock.patch.object(zoek.rig_usb, "_ask_windows", lambda: []):
            self.usb.inventaris()
        self.assertEqual((self.usb._NAMEN, self.usb._WIN_KAARTEN), ({}, {}))


class TestFT991AZonderOuder(NieuwOpWindows, test_windows.TestFT991AZonderOuder):
    def test_cat_op_enhanced_ptt_op_standard(self):
        g = self.usb.inventaris()[0]
        self.assertEqual([p for p, _ in self.usb.cat_poorten(g)], ["COM3"])
        self.assertEqual(self.usb.ptt_poort(g), "COM4")
        self.assertIn(1040, rig.kandidaten(self.usb.naam("COM3"), "yaesu"))


class TestHri200(NieuwOpWindows, test_windows.TestHri200):
    pass


class TestDigirigMetEsp32EnWebcam(NieuwOpWindows, test_windows.TestDigirigMetEsp32EnWebcam):
    pass


class TestIC705(NieuwOpWindows, test_windows.TestIC705):
    def test_alleen_ic705_proberen_en_poort_b_overslaan(self):
        groep = self.usb.inventaris()[0]
        gevonden, _ = self.zoek(self.usb.cat_poorten(groep), lambda m, b, c: "145000000\n" if "COM5" in c else None)
        self.assertEqual(gevonden, [("COM5", 3085, 115200, 145000000)])
        self.assertEqual({p["pad"] for p in self.proeven}, {"COM5"})


if __name__ == "__main__":
    unittest.main()
