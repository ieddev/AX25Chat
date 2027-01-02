"""
Tests voor de Pi-kant van AX25Chat, zonder echte hardware.

    python3 -m unittest discover -s tests

Er wordt een nep-/sys, /proc/asound/cards en /dev/serial/by-id gemaakt met de sets van Gert:
IC-9700, IC-7300, FT-818 met SCU-17 en twee DigiRigs (GM-340 en UV-5R).
"""

import array
import json
import os
import shutil
import sys
import tempfile
import subprocess
import time
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="ax25chat-test-")
for k, v in {"AX25CHAT_MAP": os.path.join(TMP, "map"), "AX25CHAT_SYS": os.path.join(TMP, "sys"),
             "AX25CHAT_ASOUND_CARDS": os.path.join(TMP, "cards"),
             "AX25CHAT_SERIAL_BY_ID": os.path.join(TMP, "by-id"),
             "AX25CHAT_SYSTEMCTL": "true", "AX25CHAT_SUDO": "true", "AX25CHAT_RIGCTL": "false",
             "AX25CHAT_SETPROFIELEN_URL": "http://127.0.0.1:9/alle"}.items():
    os.environ[k] = v
os.makedirs(os.environ["AX25CHAT_MAP"])
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))
sys.path.insert(0, os.path.join(HIER, "..", "chat"))

import ax25chat_ax25 as ax25    # noqa: E402
import ax25chat_radio as radio  # noqa: E402
import ax25chat_rig as rig      # noqa: E402
import ax25chat_systeem as systeem  # noqa: E402
import ax25chat_usb as usb      # noqa: E402

# (kaartnummer, id, beschrijving, tweede regel, usb-apparaat van de kaart, [(by-id-naam, tty, usb-apparaat)])
SETS = [
    (1, "CODEC", "USB-Audio - USB Audio CODEC", "Burr-Brown from TI USB Audio CODEC at usb-3f980000.usb-1.1.2",
     "1-1.1.4", [("usb-Silicon_Labs_CP2102N_USB_to_UART_Bridge_Controller_IC-9700_12345678_A-if00-port0", "ttyUSB0", "1-1.1.1"),
                 ("usb-Silicon_Labs_CP2102N_USB_to_UART_Bridge_Controller_IC-9700_12345678_B-if00-port0", "ttyUSB1", "1-1.1.2")]),
    (2, "CODEC_1", "USB-Audio - USB Audio CODEC", "Burr-Brown from TI USB Audio CODEC at usb-3f980000.usb-1.2.2",
     "1-1.2.2", [("usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_IC-7300_03001234-if00-port0", "ttyUSB2", "1-1.2.1")]),
    (3, "CODEC_2", "USB-Audio - USB Audio CODEC", "Burr-Brown from TI USB Audio CODEC at usb-3f980000.usb-1.3.2",
     "1-1.3.2", [("usb-Silicon_Labs_CP2105_Dual_USB_to_UART_Bridge_Controller_00A1B2C3-if00-port0", "ttyUSB3", "1-1.3.1"),
                 ("usb-Silicon_Labs_CP2105_Dual_USB_to_UART_Bridge_Controller_00A1B2C3-if01-port0", "ttyUSB4", "1-1.3.1")]),
    (4, "Device", "USB-Audio - USB Audio Device", "C-Media Electronics Inc. USB Audio Device at usb-3f980000.usb-1.4.1",
     "1-1.4.1", [("usb-Silicon_Labs_CP2102N_USB_to_UART_Bridge_Controller_9a8b7c6d5e4f-if00-port0", "ttyUSB5", "1-1.4.2")]),
]


def setUpModule():
    """Deze tests horen bij de oude zoekcode; die van RigReady heeft test_zoek.py."""
    import ax25chat_systeem
    ax25chat_systeem.ZOEK_NIEUW = False


def maak_hardware(sets):
    for d in ("sys", "by-id", "dev"):
        shutil.rmtree(os.path.join(TMP, d), ignore_errors=True)
    sysd = os.path.join(TMP, "sys")
    regels = [" 0 [vc4hdmi        ]: vc4-hdmi - vc4-hdmi", "                      vc4-hdmi"]
    os.makedirs(os.path.join(sysd, "class", "sound", "card0"))      # HDMI: geen USB
    for nr, kid, tekst, meer, kapp, poorten in sets:
        regels += [f" {nr} [{kid:<15}]: {tekst}", f"                      {meer}"]
        apparaten = os.path.join(sysd, "devices", "platform", "soc", "usb1")
        kpad = os.path.join(apparaten, *_keten(kapp), f"{kapp}:1.0", "sound", f"card{nr}")
        os.makedirs(kpad)
        os.makedirs(os.path.join(sysd, "class", "sound", f"card{nr}"), exist_ok=True)
        os.symlink(kpad, os.path.join(sysd, "class", "sound", f"card{nr}", "device"))
        for naam, tty, papp in poorten:
            ppad = os.path.join(apparaten, *_keten(papp), f"{papp}:1.{tty[-1]}", tty)
            os.makedirs(ppad)
            os.makedirs(os.path.join(sysd, "class", "tty", tty), exist_ok=True)
            os.symlink(ppad, os.path.join(sysd, "class", "tty", tty, "device"))
            os.makedirs(os.path.join(TMP, "dev"), exist_ok=True)
            open(os.path.join(TMP, "dev", tty), "w").close()
            os.makedirs(os.path.join(TMP, "by-id"), exist_ok=True)
            os.symlink(os.path.join(TMP, "dev", tty), os.path.join(TMP, "by-id", naam))
    with open(os.path.join(TMP, "cards"), "w") as f:
        f.write("\n".join(regels) + "\n")


def _keten(app):
    """'1-1.3.2' -> ['1-1', '1-1.3', '1-1.3.2'] (de mappen in /sys/devices)."""
    delen = app.split(".")
    return [".".join(delen[:i]) for i in range(1, len(delen) + 1)]


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


class TestUsb(unittest.TestCase):
    def setUp(self):
        maak_hardware(SETS)

    def test_groepen_per_hubje(self):
        g = {x["kaart"]: x for x in usb.inventaris()}
        self.assertNotIn("vc4hdmi", g)                                 # HDMI is geen USB-set
        self.assertEqual(g["CODEC"]["soort"], "icom")
        self.assertEqual(g["CODEC"]["naam"], "Icom IC-9700")
        self.assertEqual(len(g["CODEC"]["poorten"]), 2)
        self.assertEqual(g["CODEC_1"]["naam"], "Icom IC-7300")
        self.assertEqual(g["CODEC_2"]["soort"], "yaesu")
        self.assertEqual(g["Device"]["soort"], "digirig")

    def test_poorten_en_ptt(self):
        g = {x["kaart"]: x for x in usb.inventaris()}
        self.assertTrue(usb.ptt_poort(g["Device"]).endswith("9a8b7c6d5e4f-if00-port0"))
        self.assertTrue(usb.ptt_poort(g["CODEC_2"]).endswith("if01-port0"))         # SCU-17 poort B
        self.assertTrue(usb.ptt_poort(g["CODEC"]).endswith("_A-if00-port0"))        # IC-9700 poort A
        self.assertEqual(usb.cat_poorten(g["Device"]), [])                          # DigiRig: nooit CAT proberen
        self.assertEqual([s for _, s in usb.cat_poorten(g["CODEC_2"])], ["yaesu"])  # SCU-17 poort B niet

    def test_twee_digirigs(self):
        tweede = (5, "Device_1", "USB-Audio - USB Audio Device", "C-Media Electronics Inc. USB Audio Device",
                  "1-1.5.1", [("usb-Silicon_Labs_CP2102N_USB_to_UART_Bridge_Controller_0f1e2d3c4b5a-if00-port0", "ttyUSB6", "1-1.5.2")])
        maak_hardware(SETS + [tweede])
        g = {x["kaart"]: x for x in usb.inventaris()}
        self.assertTrue(usb.ptt_poort(g["Device"]).endswith("9a8b7c6d5e4f-if00-port0"))
        self.assertTrue(usb.ptt_poort(g["Device_1"]).endswith("0f1e2d3c4b5a-if00-port0"))

    def test_ic705_zonder_hubje(self):
        """IC-705: geluid en twee poorten in één USB-apparaat, direct aan de Pi; een GPS-muisje ernaast hoort er niet bij."""
        maak_hardware([(1, "IC705", "USB-Audio - IC-705", "Icom Inc. IC-705 at usb-3f980000.usb-1.3", "1-1.3",
                        [("usb-Icom_Inc._IC-705_12008004-if00", "ttyACM0", "1-1.3"),
                         ("usb-Icom_Inc._IC-705_12008004-if02", "ttyACM2", "1-1.3")]),
                       (2, "Device", "USB-Audio - USB PnP Sound Device", "C-Media", "1-1.5", [])])
        os.symlink(os.path.join(TMP, "dev", "ttyACM0"), os.path.join(TMP, "by-id", "usb-u-blox_AG_u-blox_7_GPS-if00"))
        os.makedirs(os.path.join(TMP, "sys", "devices", "platform", "soc", "usb1", "1-1", "1-1.4", "1-1.4:1.0", "ttyACM9"))
        os.makedirs(os.path.join(TMP, "sys", "class", "tty", "ttyACM9"))
        os.symlink(os.path.join(TMP, "sys", "devices", "platform", "soc", "usb1", "1-1", "1-1.4", "1-1.4:1.0", "ttyACM9"),
                   os.path.join(TMP, "sys", "class", "tty", "ttyACM9", "device"))
        open(os.path.join(TMP, "dev", "ttyACM9"), "w").close()
        os.remove(os.path.join(TMP, "by-id", "usb-u-blox_AG_u-blox_7_GPS-if00"))
        os.symlink(os.path.join(TMP, "dev", "ttyACM9"), os.path.join(TMP, "by-id", "usb-u-blox_AG_u-blox_7_GPS-if00"))
        g = {x["kaart"]: x for x in usb.inventaris()}
        self.assertEqual((g["IC705"]["soort"], g["IC705"]["naam"]), ("icom", "Icom IC-705"))
        self.assertEqual([usb.poortletter(usb.naam(p)) for p, _ in g["IC705"]["poorten"]], ["A", "B"])
        self.assertTrue(usb.ptt_poort(g["IC705"]).endswith("-if00"))
        self.assertEqual(rig.kandidaten("usb-Icom_Inc._IC-705_12008004-if00", "icom"), [3085])
        self.assertNotIn("IC-705", " ".join(p for p, _ in g["Device"]["poorten"]))
        self.assertNotIn("GPS", " ".join(p for p, _ in g["IC705"]["poorten"]))

    def test_alleen_geluidskaart(self):
        maak_hardware([(1, "Device", "USB-Audio - USB PnP Sound Device", "C-Media", "1-1.2", [])])
        g = usb.inventaris()
        self.assertEqual([(x["kaart"], x["soort"]) for x in g], [("Device", "geluid")])


class TestRig(unittest.TestCase):
    def test_frequenties(self):
        self.assertEqual(len(rig.FREQ_2M), 9)
        self.assertEqual(rig.FREQ_2M[0], 144850000)
        self.assertEqual(rig.FREQ_2M[-1], 144950000)
        self.assertIn(rig.STANDAARD_FREQ, rig.FREQ_2M)
        self.assertEqual(rig.mhz(144862500), "144,8625 MHz")
        self.assertEqual(rig.mhz(0), "zelf ingesteld")

    def test_kandidaten(self):
        self.assertEqual(rig.kandidaten("usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_IC-7300_03001234-if00-port0"), [3073])
        self.assertEqual(rig.kandidaten("usb-Silicon_Labs_CP2102N_..._IC-9700_1_A-if00-port0"), [3081])
        self.assertEqual(rig.kandidaten("usb-Silicon_Labs_CP2102N_x-if00-port0", "digirig"), [])
        self.assertEqual(rig.kandidaten("usb-Silicon_Labs_CP2105_Dual_x-if01-port0"), [])
        self.assertIn(1041, rig.kandidaten("usb-Silicon_Labs_CP2105_Dual_x-if00-port0"))

    @mock.patch.object(rig, "_setprofielen", lambda: (None, None))      # de volgorde zonder profielen van anderen
    def test_ft991_hardware_handshake(self):
        # Hamlib weigert rts_state=OFF bij sets met RTS/CTS-handshake (FT-991): daar mag het zoeken RTS niet zetten.
        nep = os.path.join(TMP, "nep-rigctl")
        with open(nep, "w") as f:
            f.write("#!/bin/sh\ncase \"$*\" in\n"
                    "  *rts_state*) [ \"$2\" = 1035 ] && { echo 'rig_open: error = Invalid configuration' >&2; exit 1; } ;;\n"
                    "esac\n"
                    "case \"$*\" in *'-m 1035 '*'-s 4800 '*) echo 14074000; exit 0 ;; esac\n"
                    "echo 'rig_open: error = Communication timed out' >&2; exit 1\n")
        os.chmod(nep, 0o755)
        oud, rig.RIGCTL = rig.RIGCTL, nep
        try:
            proeven = []
            pad = "/dev/serial/by-id/usb-Silicon_Labs_CP2105_Dual_USB_to_UART_Bridge_Controller_00A1B2C3-if00-port0"
            gevonden, _ = rig.zoek([(pad, "yaesu")], proeven=proeven)
            self.assertEqual(gevonden, [(pad, 1035, 4800, 14074000)])
            self.assertIn(1035, rig.HANDSHAKE_HW)
            self.assertEqual([x["model"] for x in proeven], [1035])          # FT-991A eerst (vóór FT-818 e.d.)
            self.assertIn(19200, dict((m, b) for m, _, _, b in rig.MODELLEN)[1035])
        finally:
            rig.RIGCTL = oud

    def _nep_rigctl(self, script):
        nep = os.path.join(TMP, "nep-rigctl")
        with open(nep, "w") as f:
            f.write("#!/bin/sh\n" + script)
        os.chmod(nep, 0o755)
        return nep

    @mock.patch.object(rig, "_setprofielen", lambda: (None, None))      # de volgorde zonder profielen van anderen
    def test_ft991_zonder_handshake(self):
        # Antwoordt de set alleen zonder RTS/CTS-handshake (met RTS aan), dan wordt dat gevonden en onthouden.
        nep = self._nep_rigctl("case \"$*\" in *'-m 1035 '*'-s 38400 '*serial_handshake=None,rts_state=ON*)"
                               " echo 144800000; echo ID0670; exit 0 ;; esac\n"
                               "echo 'rig_open: error = Communication timed out' >&2; exit 1\n")
        oud, rig.RIGCTL = rig.RIGCTL, nep
        try:
            proeven = []
            pad = "/dev/serial/by-id/usb-Silicon_Labs_CP2105_Dual_USB_to_UART_Bridge_Controller_00A1B2C3-if00-port0"
            gevonden, _ = rig.zoek([(pad, "yaesu")], proeven=proeven)
            self.assertEqual(gevonden, [(pad, 1035, 38400, 144800000, "geen")])
            self.assertEqual(len(proeven), 4 + 2)            # eerst alle snelheden met handshake, dan zonder
            v = radio.voorstellen([{"poorten": [(pad, "yaesu")], "kaart": "CODEC", "naam": "Yaesu", "soort": "yaesu"}],
                                  gevonden)[0]
            self.assertEqual(v["cat_handshake"], "geen")
            self.assertEqual(v["cat_mode"], "PKTFM")
            rig.schrijf_env(dict(v, ptt_methode="CAT"))
            with open(rig.ENV_FILE) as f:
                self.assertIn("CONF=serial_handshake=None,rts_state=ON", f.read())
            self.assertIn("-C", radio._pc_rigctld())
            rig.schrijf_env(dict(v, ptt_methode="CAT", cat_handshake=""))
            self.assertNotIn("-C", radio._pc_rigctld())
        finally:
            rig.RIGCTL = oud
            if os.path.exists(rig.ENV_FILE):
                os.remove(rig.ENV_FILE)

    def test_ftdx3000_aan_id(self):
        # Een FTDX3000 antwoordt op het FT-991-model; zijn ID (0462) maakt er een FTDX3000 van (alleen HF).
        nep = self._nep_rigctl("case \"$*\" in *'-m 1035 '*'-s 4800 '*) echo 14105000; echo ID0462; exit 0 ;; esac\n"
                               "exit 1\n")
        oud, rig.RIGCTL = rig.RIGCTL, nep
        try:
            pad = "/dev/serial/by-id/usb-Silicon_Labs_CP2105_Dual_USB_to_UART_Bridge_Controller_00A1B2C3-if00-port0"
            proeven = []
            gevonden, _ = rig.zoek([(pad, "yaesu")], proeven=proeven)
            self.assertEqual(gevonden, [(pad, 1037, 4800, 14105000)])
            self.assertIn("FTDX3000", proeven[-1]["uitleg"])
            self.assertIn(1037, rig.ALLEEN_HF)
            v = radio.voorstellen([{"poorten": [(pad, "yaesu")], "kaart": "", "naam": "Yaesu", "soort": "yaesu"}],
                                  gevonden)[0]
            self.assertEqual((v["set_naam"], v["cat_mode"], v["modem"]), ("Yaesu FTDX3000", "PKTUSB", "300"))
        finally:
            rig.RIGCTL = oud

    def test_ftx1_aan_id(self):
        # Een FTX-1 antwoordt op het FT-991-model (38400, zonder handshake); zijn ID (0840) maakt er een FTX-1 van.
        # Hamlib kent hem (4.7+): rigctld krijgt 1051, zonder 'geen'-handshake (de FTX-1 heeft geen RTS/CTS).
        nep = self._nep_rigctl("case \"$*\" in *'-m 1035 '*'-s 38400 '*serial_handshake=None*)"
                               " echo 144800000; echo ID0840; exit 0 ;; esac\n"
                               "echo 'rig_open: error = Communication timed out' >&2; exit 1\n")
        oud, rig.RIGCTL, rig._HAMLIB_MODELLEN = rig.RIGCTL, nep, {1035, 1037, 1051}
        pad = "/dev/serial/by-id/usb-Silicon_Labs_CP2105_Dual_USB_to_UART_Bridge_Controller_00A1B2C3-if00-port0"
        try:
            self.assertEqual(rig.kandidaten(usb.naam(pad), "yaesu")[:2], [1035, 1051])
            proeven = []
            gevonden, _ = rig.zoek([(pad, "yaesu")], proeven=proeven)
            self.assertEqual(gevonden, [(pad, 1051, 38400, 144800000)])
            self.assertIn("FTX-1", proeven[-1]["uitleg"])
            self.assertNotIn(1051, rig.ALLEEN_HF)
            v = radio.voorstellen([{"poorten": [(pad, "yaesu")], "kaart": "CODEC", "naam": "Yaesu", "soort": "yaesu"}],
                                  gevonden)[0]
            self.assertEqual((v["set_naam"], v["cat_mode"], v["cat_handshake"]), ("Yaesu FTX-1", "PKTFM", ""))
            rig.schrijf_env(dict(v, ptt_methode="CAT"))
            self.assertEqual(radio._pc_rigctld()[1:3], ["-m", "1051"])
            self.assertNotIn("-C", radio._pc_rigctld())
        finally:
            rig.RIGCTL, rig._HAMLIB_MODELLEN = oud, None
            if os.path.exists(rig.ENV_FILE):
                os.remove(rig.ENV_FILE)

    def test_ftx1_oude_hamlib(self):
        # Pi/Linux met Hamlib 4.5/4.6 (apt): kent de FTX-1 niet. Dan geen eigen FTX-1-proef, en rigctld draait als
        # FT-991 (1035), met de handshake waarmee het zoeken lukte.
        nep = self._nep_rigctl("case \"$*\" in *'-m 1035 '*'-s 38400 '*serial_handshake=None*)"
                               " echo 144800000; echo ID0840; exit 0 ;; esac\n"
                               "echo 'rig_open: error = Communication timed out' >&2; exit 1\n")
        oud, rig.RIGCTL, rig._HAMLIB_MODELLEN = rig.RIGCTL, nep, {1035, 1037, 1041}
        pad = "/dev/serial/by-id/usb-Silicon_Labs_CP2105_Dual_USB_to_UART_Bridge_Controller_00A1B2C3-if00-port0"
        try:
            self.assertNotIn(1051, rig.kandidaten(usb.naam(pad), "yaesu"))
            self.assertEqual(rig.hamlib_model(1051), 1035)
            self.assertEqual(rig.hamlib_model(1037), 1037)
            proeven = []
            gevonden, _ = rig.zoek([(pad, "yaesu")], proeven=proeven)
            self.assertEqual(gevonden, [(pad, 1051, 38400, 144800000, "geen")])
            self.assertIn("kent die nog niet", proeven[-1]["uitleg"])
            v = radio.voorstellen([{"poorten": [(pad, "yaesu")], "kaart": "CODEC", "naam": "Yaesu", "soort": "yaesu"}],
                                  gevonden)[0]
            rig.schrijf_env(dict(v, ptt_methode="CAT"))
            with open(rig.ENV_FILE) as f:
                tekst = f.read()
            self.assertIn("MODEL=1035", tekst)
            self.assertIn("CONF=serial_handshake=None,rts_state=ON", tekst)
        finally:
            rig.RIGCTL, rig._HAMLIB_MODELLEN = oud, None
            if os.path.exists(rig.ENV_FILE):
                os.remove(rig.ENV_FILE)

    def test_ftx1_eigen_proef(self):
        # Lukt het FT-991-model niet, dan nog één proef als FTX-1 op 38400 (Hamlib 4.7+).
        nep = self._nep_rigctl("case \"$*\" in *'-m 1051 '*'-s 38400 '*) echo 432500000; echo ID0840; exit 0 ;; esac\n"
                               "echo 'rig_open: error = Communication timed out' >&2; exit 1\n")
        oud, rig.RIGCTL, rig._HAMLIB_MODELLEN = rig.RIGCTL, nep, {1035, 1051}
        pad = "/dev/serial/by-id/usb-Silicon_Labs_CP2105_Dual_USB_to_UART_Bridge_Controller_00A1B2C3-if00-port0"
        try:
            proeven = []
            gevonden, _ = rig.zoek([(pad, "yaesu")], proeven=proeven)
            self.assertEqual(gevonden, [(pad, 1051, 38400, 432500000)])
            self.assertEqual([(x["model"], x["baud"]) for x in proeven][-1], (1051, 38400))
            self.assertEqual(len(proeven), 8 + 1)           # FT-991: 4 snelheden met en 4 zonder handshake
        finally:
            rig.RIGCTL, rig._HAMLIB_MODELLEN = oud, None

    def test_poort_bezet(self):
        # Heeft een ander programma (HRD, een andere rigctld ...) de CAT-poort open, dan niet proberen maar melden.
        pad = "/dev/serial/by-id/usb-Silicon_Labs_CP2105_Dual_USB_to_UART_Bridge_Controller_00A1B2C3-if00-port0"
        oud = systeem.poort_bezet
        systeem.poort_bezet = lambda p: ["Ham Radio Deluxe (HRD)"] if p == pad else None
        try:
            proeven = []
            gevonden, meld = rig.zoek([(pad, "yaesu")], proeven=proeven)
            self.assertEqual(gevonden, [])
            self.assertEqual(len(proeven), 1)
            self.assertIn("bezet", proeven[0]["uitleg"])
            self.assertIn("Ham Radio Deluxe", meld[0])
            v = radio.voorstellen([{"poorten": [(pad, "yaesu")], "kaart": "CODEC", "naam": "Yaesu", "soort": "yaesu"}],
                                  gevonden, meld)[0]
            self.assertIn("Ham Radio Deluxe", v["_uitleg"])
            r = {"ptt_methode": "CAT", "cat_model": 1035, "cat_poort": pad}
            self.assertIn("Ham Radio Deluxe", rig.bezet_uitleg(r))
            systeem.poort_bezet = lambda p: None
            self.assertEqual(rig.bezet_uitleg(r), "")
            self.assertIn("bezet", rig.bezet_uitleg(r, "serial_open: Unable to open COM5 - Permission denied"))
        finally:
            systeem.poort_bezet = oud

    def test_poort_bezet_linux(self):
        # Echt: een proces dat de poort openheeft, wordt met naam gevonden (via /proc).
        pad = os.path.join(TMP, "nep-poort")
        open(pad, "w").close()
        p = subprocess.Popen(["sh", "-c", f"exec 3<'{pad}'; exec sleep 30"])
        try:
            for _ in range(50):
                if systeem.poort_bezet(pad):
                    break
                time.sleep(0.05)
            self.assertTrue(any("sleep" in x for x in systeem.poort_bezet(pad)))
            self.assertIn("is bezet door", systeem.bezet_tekst("COM5", ["Ham Radio Deluxe (HRD)"]))
        finally:
            p.kill()
            p.wait()
        self.assertIsNone(systeem.poort_bezet(pad))

    def test_ic7300_niet_op_2m(self):
        meld = rig.zet_set({"cat_model": 3073, "ptt_methode": "CAT", "cat_poort": "x"}, 144900000)
        self.assertTrue(meld and "kan niet op" in meld[0])


class TestRadio(unittest.TestCase):
    def setUp(self):
        maak_hardware(SETS)
        for f in (radio.RADIO_FILE, radio.STATION_FILE, radio.PROFIEL_FILE):
            if os.path.exists(f):
                os.remove(f)

    def test_mixer_cm108_capture_op_dezelfde_regel(self):
        """DigiRig (CM108): 'Mic' heeft Playback en Capture op één regel; de schuif Ontvangstniveau moet er zijn."""
        tekst = ("Simple mixer control 'Speaker',0\n"
                 "  Capabilities: pvolume pswitch pswitch-joined\n"
                 "  Playback channels: Front Left - Front Right\n"
                 "  Limits: Playback 0 - 151\n"
                 "  Front Left: Playback 113 [75%] [-10.00dB] [on]\n"
                 "  Front Right: Playback 113 [75%] [-10.00dB] [on]\n"
                 "Simple mixer control 'Mic',0\n"
                 "  Capabilities: pvolume pvolume-joined cvolume cvolume-joined pswitch pswitch-joined cswitch cswitch-joined\n"
                 "  Playback channels: Mono\n"
                 "  Capture channels: Mono\n"
                 "  Limits: Playback 0 - 127 Capture 0 - 16\n"
                 "  Mono: Playback 0 [0%] [-23.00dB] [off] Capture 1 [6%] [-12.00dB] [on]\n"
                 "Simple mixer control 'Auto Gain Control',0\n"
                 "  Capabilities: pswitch pswitch-joined\n"
                 "  Mono: Playback [off]\n")
        with mock.patch.object(radio.systeem, "mixer_tekst", return_value=tekst):
            m = radio.mixer("Device")
        self.assertEqual(m["ontvang"], ("Mic", 6))
        self.assertEqual(m["zend"], ("Speaker", 75))

    def test_schuif_bij_luistertest(self):
        """De schuif Ontvangstniveau staat ook in het formulier van de luistertest (die slaat hem eerst op)."""
        with mock.patch.object(radio, "mixer", return_value={"ontvang": ("Mic", 6)}):
            h = radio.html_luister("", None, {"geluidskaart": "Device", "niveau_ontvang": 50})
        self.assertIn('name="niveau_ontvang"', h)
        self.assertIn('value="50"', h)
        with mock.patch.object(radio, "mixer", return_value={}):
            self.assertNotIn("niveau_ontvang", radio.html_luister("", None, {"geluidskaart": "Device"}))

    def test_geluidsverbetering_alleen_windows(self):
        """Windows: opvallende tip Audioverbeteringen uit bij Zoek mijn set en Luistertest; op Pi/Linux niet."""
        with mock.patch.object(radio, "mixer", return_value={}), \
                mock.patch.object(radio.setprofielen, "aan", return_value=True):
            for win in (True, False):
                with mock.patch.object(radio.usb, "WINDOWS", win):
                    for h in (radio.html_zoek(""), radio.html_luister("", None, {})):
                        self.assertEqual("id='geluidsverbetering'" in h, win)

    def test_direwolf_data_kopieren(self):
        bron, doel = tempfile.mkdtemp(), tempfile.mkdtemp()
        for naam in ("tocalls.yaml", "symbols-new.txt"):
            with open(os.path.join(bron, naam), "w") as f:
                f.write("x")
        radio.kopieer_direwolf_data(bron, doel)
        self.assertTrue(os.path.isfile(os.path.join(doel, "tocalls.yaml")))
        self.assertTrue(os.path.isfile(os.path.join(doel, "symbols-new.txt")))
        radio.kopieer_direwolf_data(os.path.join(bron, "bestaat-niet"), doel)      # geen bron: niets, geen fout

    def test_niveaus_per_set(self):
        r = dict(radio.STANDAARD, geluidskaart="Device", niveau_zend=40, niveau_ontvang=12)
        radio.bewaar_profiel("GM-340", r)
        self.assertEqual(radio.profielen()["GM-340"]["niveau_ontvang"], 12)
        radio.bewaar_niveaus_bij_set(dict(r, set_naam="GM-340", niveau_ontvang=6))
        self.assertEqual(radio.profielen()["GM-340"]["niveau_ontvang"], 6)
        radio.bewaar_niveaus_bij_set(dict(r, set_naam="Onbekend", niveau_ontvang=50))   # geen profiel: niets
        self.assertNotIn("Onbekend", radio.profielen())

    def test_direwolf_conf(self):
        t = radio.direwolf_tekst("PD3PAM-7", dict(radio.STANDAARD, geluidskaart="Device", ptt_methode="RTS",
                                                  ptt_poort="/dev/serial/by-id/x", txdelay_ms=400))
        self.assertIn("ADEVICE plughw:CARD=Device,DEV=0", t)
        self.assertIn("MYCALL PD3PAM-7", t)
        self.assertIn("PTT /dev/serial/by-id/x RTS", t)
        self.assertIn("TXDELAY 40", t)
        self.assertIn("MODEM 1200", t)
        self.assertIn("KISSPORT 8001", t)
        self.assertIn("MYCALL PD3PAM\n", radio.direwolf_tekst("pd3pam-0", dict(radio.STANDAARD)))   # -0 valt weg
        self.assertIn("\nMAXV22 0", t)                   # verbinden met AX.25 v2.0 (BPQ geeft FRMR op v2.2)
        cat = radio.direwolf_tekst("PD3PAM", dict(radio.STANDAARD, geluidskaart="CODEC_1", ptt_methode="CAT",
                                                  cat_model=3073, cat_poort="/dev/x", modem="auto"))
        self.assertIn("PTT RIG 2 localhost:4532", cat)
        self.assertIn("\nMODEM 300 1600:1800 9@30 A\n", cat)   # IC-7300: HF, 300 baud met 9 decoders (zonder +)
        self.assertIn("# geen PTT", radio.direwolf_tekst("PD3PAM", dict(radio.STANDAARD, ptt_methode="VOX")))

    def test_aioc(self):
        """Een portofoon aan een AIOC (All-In-One-Cable): geluid en poort in één USB-apparaat, PTT met DTR aan en RTS uit."""
        maak_hardware([(1, "AllInOneCable", "USB-Audio - All-In-One-Cable", "AIOC All-In-One-Cable at usb-3f980000.usb-1.2, full speed",
                        "1-1.2", [("usb-AIOC_All-In-One-Cable_1a2b3c4d-if04", "ttyACM0", "1-1.2")])])
        self.addCleanup(maak_hardware, SETS)
        for nieuw in (False, True):                                     # de Pi en de PC
            with mock.patch.object(systeem, "ZOEK_NIEUW", nieuw):
                groepen = usb.inventaris()
                self.assertEqual([(g["soort"], g["kaart"], usb.cat_poorten(g)) for g in groepen], [("aioc", "AllInOneCable", [])])
                self.assertEqual(rig.kandidaten(usb.naam(groepen[0]["poorten"][0][0]), "aioc"), [])
        v = radio.voorstellen(groepen, [])[0]
        self.assertEqual((v["set_naam"], v["ptt_methode"], v["aansluiting"], v["modem"]), ("AIOC", "AIOC", "anders", "1200"))
        html = radio.html_voorstellen([v], [], "")
        self.assertIn("Welke set hangt eraan?", html)
        self.assertIn("<option value='Quansheng UV-K5'>", html)
        self.assertIn("<option value='Quansheng UV-K1'>", html)
        self.assertIn("PTT DTR -RTS op", html)
        with mock.patch.object(radio, "bewaar_profiel", return_value="stop hier") as bewaar:
            fouten, _ = radio.kies_voorstel({**{k: str(v.get(k) or "") for k in radio.VOORSTEL_VELDEN}, "set_type": "Quansheng UV-K5"})
        self.assertEqual(fouten, ["stop hier"])
        r = bewaar.call_args[0][1]
        t = radio.direwolf_tekst("PD3PAM", r)
        self.assertIn(f"PTT {v['ptt_poort']} DTR -RTS\n", t)
        self.assertIn("\nARATE 48000\nACHANNELS 1\n", t)
        self.assertNotIn("ARATE", radio.direwolf_tekst("PD3PAM", dict(r, ptt_methode="RTS")))
        m, _ = radio.setprofielen.melding(r, "", "", "", radio.aansluiting(r))
        self.assertEqual((m["set_naam"], m["profiel"]["ptt_methode"], m["profiel"]["aansluiting"]), ("Quansheng UV-K5", "DTR", "anders"))
        fouten, r = radio.verwerk_handmatig({"geluidskaart": "AllInOneCable", "ptt_methode": "AIOC", "ptt_poort": ""})[:2]
        self.assertIn("Kies de PTT-poort, of kies VOX.", fouten)

    def test_voorstellen(self):
        groepen = usb.inventaris()
        pad9700 = [p for g in groepen for p, _ in g["poorten"] if "IC-9700" in p and "_A-" in p][0]
        vs = {v["geluidskaart"]: v for v in radio.voorstellen(groepen, [(pad9700, 3081, 115200, 144900000)])}
        self.assertEqual(vs["CODEC"]["ptt_methode"], "CAT")
        self.assertEqual(vs["CODEC"]["cat_mode"], "PKTFM")
        self.assertEqual(vs["CODEC_1"]["ptt_methode"], "RTS")         # IC-7300 antwoordde niet: RTS-voorstel
        self.assertEqual(vs["Device"]["ptt_methode"], "RTS")
        self.assertEqual(vs["Device"]["set_naam"], "DigiRig")

    def test_zoeklog(self):
        vs, meld = radio.zoek_mijn_set("PD3PAM", "abc1234 2026-11-29")
        tekst = radio.lees_zoeklog()
        self.assertIn("versie abc1234 2026-11-29", tekst)
        self.assertIn("== USB-apparaten ==", tekst)
        self.assertIn("IC-9700_12345678_A-if00-port0", tekst)
        self.assertIn("[CODEC_2]", tekst)
        self.assertIn("[poort B]\n           CAT proberen: nee", tekst)  # SCU-17 poort B wordt niet geopend
        self.assertIn("3081 Icom IC-9700 · 115200 baud", tekst)
        self.assertIn("Geen set antwoordde op CAT.", tekst)
        html = radio.html_zoeklog(True, "<input type=hidden name=csrf value=x>")
        self.assertNotIn("mailto:", html)                               # alleen Versturen; noodweg op Status
        self.assertIn('action="/probleem"', html)                       # Versturen gaat zoals Probleem melden
        self.assertIn('name="terug" value="set"', html)
        self.assertIn("name=csrf", html)
        self.assertIn("<details class=\"zoeklog\" open>", html)
        self.assertNotIn("zoeklog-kopieer", html)
        self.assertIn("vindt mijn set niet", radio.zoeklog_uitkomst("Geen set antwoordde op CAT.\n")[0])
        log = "== Uitkomst ==\nCAT gevonden: Yaesu FT-991 / FT-991A op COM3, 38400 baud, 144,8002 MHz\n"
        onderwerp, zin = radio.zoeklog_uitkomst(log)
        self.assertIn("gevonden (Yaesu FT-991 / FT-991A)", onderwerp)
        self.assertIn("via CAT: Yaesu FT-991 / FT-991A op COM3", zin)
        self.assertNotIn("niet", onderwerp)
        self.assertIn("bezet", radio.zoeklog_uitkomst("COM3 is bezet door Ham Radio Deluxe (HRD). Sluit\n")[1])
        self.assertIn("gevonden%20%28Yaesu", radio.zoeklog_mailto(log))
        kort = radio.zoeklog_mailto("kort log")
        self.assertIn("kort%20log", kort)
        self.assertLess(len(radio.zoeklog_mailto(tekst * 3)), 2000)

    def test_kies_en_profiel(self):
        groepen = usb.inventaris()
        v = [x for x in radio.voorstellen(groepen, []) if x["geluidskaart"] == "Device"][0]
        f = {k: str(v.get(k) or "") for k in radio.VOORSTEL_VELDEN}
        f["profiel"] = "UV-5R onderweg"
        fouten, _ = radio.kies_voorstel(f)
        self.assertEqual(fouten, [])
        self.assertIn("UV-5R onderweg", radio.profielen())
        self.assertEqual(radio.instellingen()["set_naam"], "UV-5R onderweg")
        with open(radio.DIREWOLF_CONF) as conf:
            self.assertIn("RTS", conf.read())
        fouten, let = radio.gebruik_profiel("UV-5R onderweg")
        self.assertEqual((fouten, let), ([], []))
        maak_hardware([])                                               # DigiRig losgehaald
        fouten, let = radio.gebruik_profiel("UV-5R onderweg")
        self.assertEqual(fouten, [])
        self.assertTrue(let)

    def test_station(self):
        fouten, _ = radio.verwerk_station({"roepnaam": "pd3pam-7", "frequentie": "144862500"})
        self.assertEqual(fouten, [])
        self.assertEqual(rig.doelfrequentie(), 144862500)
        fouten, _ = radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144800000"})   # APRS mag
        self.assertEqual(fouten, [])
        fouten, _ = radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144812500"})   # niet in de lijst
        self.assertTrue(fouten)
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "0"})
        self.assertIsNone(rig.doelfrequentie())
        fouten, _ = radio.verwerk_station({"roepnaam": "N0CALL", "frequentie": "0"})
        self.assertTrue(fouten)

    def test_mode(self):
        ic9700 = {"cat_model": 3081, "cat_mode": "PKTFM"}
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144925000", "mode": ""})
        self.assertEqual(rig.doelmode(ic9700), "PKTFM")                       # automatisch: 2 m = FM-D
        self.assertTrue(rig.mode_goed(ic9700, "PKTFM"))
        self.assertFalse(rig.mode_goed(ic9700, "PKTUSB"))                     # USB-D: bewaker zet terug
        fouten, _ = radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144925000", "mode": "pktusb"})
        self.assertEqual(fouten, [])
        self.assertEqual(rig.doelmode(ic9700), "PKTUSB")
        self.assertTrue(rig.mode_goed(ic9700, "PKTUSB"))
        self.assertFalse(rig.mode_goed(ic9700, "PKTFM"))
        fouten, _ = radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144925000", "mode": "AM"})
        self.assertTrue(fouten)
        self.assertIn('name="mode"', radio.html_station(""))
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "0"})       # zelf instellen: mode uit de set
        self.assertEqual(rig.doelmode({"cat_mode": "PKTUSB"}), "PKTUSB")

    def test_voorkeuzelijst(self):
        if os.path.exists(rig.VOORKEUZE_FILE):
            os.remove(rig.VOORKEUZE_FILE)
        hz = [x["hz"] for x in rig.voorkeuzes()]
        self.assertTrue(os.path.exists(rig.VOORKEUZE_FILE))                  # standaard neergezet om aan te passen
        for k in [rig.APRS_FREQ] + rig.FREQ_2M + [438175000, 14102500, 10147600, 7047600, 3610300]:
            self.assertIn(k, hz)
        self.assertEqual(rig.instelling(10147600), {"hz": 10147600, "mode": "PKTUSB", "baud": "300", "naam": "30 m HF-APRS"})
        self.assertIn('data-mode="USB-D"', rig.html_frequentie_keuze(0))
        r = {"cat_model": 3073, "modem": "auto"}
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "7047600", "mode": ""})
        self.assertEqual((rig.doelmode(r), radio.modem(r)), ("PKTUSB", 300))
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "438175000", "mode": ""})
        self.assertEqual(radio.modem({"cat_model": 3081, "modem": "auto"}), 9600)
        # zelf aanpassen via de webpagina: foute regel wordt gemeld, de rest geldt
        tekst = json.dumps({"groepen": [{"naam": "Mijn HF", "frequenties": [
            {"mhz": "14.105", "mode": "lsb-d", "baud": "300"}, {"mhz": "146,5"}]}]})
        fouten, _ = radio.verwerk_eigen({"actie": "voorkeuze", "tekst": tekst})
        self.assertIn("146,5", fouten[0])
        self.assertEqual([(x["hz"], x["mode"]) for x in rig.voorkeuzes()], [(14105000, "PKTLSB")])
        self.assertIn(rig.APRS_FREQ, rig.frequentie_keuzes())                 # 144,800 blijft (baken)
        self.assertIn('value="144800000"', rig.html_frequentie_keuze(0))
        self.assertTrue(radio.verwerk_eigen({"actie": "voorkeuze", "tekst": "{kapot"})[0])   # niet opgeslagen
        with open(rig.VOORKEUZE_FILE, "w") as f:
            f.write("{kapot")                                                # met de hand stukgemaakt
        self.assertIn(10147600, [x["hz"] for x in rig.voorkeuzes()])         # standaard geldt
        self.assertIn("geen geldige JSON", radio.html_eigen(""))
        self.assertEqual(radio.verwerk_eigen({"actie": "voorkeuze_standaard"})[0], [])
        self.assertEqual(json.load(open(rig.VOORKEUZE_FILE)), rig.STANDAARD_VOORKEUZE)
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144900000", "mode": ""})

    def test_cb_alleen_luisteren(self):
        if os.path.exists(rig.VOORKEUZE_FILE):
            os.remove(rig.VOORKEUZE_FILE)
        for hz in (27235000, 27245000, 27395000):                            # CB kanaal 24, 25, 39
            self.assertEqual(rig.instelling(hz)["mode"], "PKTFM")
            self.assertEqual(rig.instelling(hz)["baud"], "1200")
        self.assertFalse(rig.in_band(27235000))
        self.assertTrue(rig.mag_in_lijst(27235000))
        self.assertFalse(rig.is_cb(28120000))
        r = {"cat_model": 3073, "modem": "auto"}
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "27235000", "mode": ""})
        self.assertEqual(radio.modem(r), 1200)
        self.assertEqual(radio.stand(r)["kort"], "27,235 · FM-D · 1200 Bd · luisteren")
        self.assertIn("CB", rig.zend_verbod())
        verzonden = []
        link = ax25.KissLink.__new__(ax25.KissLink)                          # zonder thread/verbinding
        link.mycall, link.log, link.lock, link.sock = "PD3PAM", verzonden.append, __import__("threading").Lock(), None
        self.assertFalse(link.send_info("test"))
        self.assertIn("Niet gezonden", verzonden[0])                         # geweigerd vóór de socket
        self.assertFalse(radio.testuitzending("PD3PAM")[0])
        self.assertEqual(radio.verwerk_eigen({"mhz": "27,405", "mode": "", "baud": "auto"})[0], [])   # Mijn frequenties
        self.assertTrue(radio.verwerk_eigen({"mhz": "27,5", "mode": "", "baud": "auto"})[0])          # buiten CB
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144900000", "mode": ""})
        self.assertEqual(rig.zend_verbod(), "")

    def test_mijn_frequenties(self):
        self.assertEqual(rig.lees_mhz("144,775"), 144775000)
        self.assertEqual(rig.lees_mhz("7.0449 MHz"), 7044900)
        self.assertIsNone(rig.lees_mhz("abc"))
        for mhz, mode, baud, naam in [("144,775", "PKTUSB", "auto", "PD4R ssb"), ("14,105", "PKTUSB", "300", "PD4R"),
                                      ("438,175", "PKTFM", "9600", "PD4R 9k6")]:
            fouten, _ = radio.verwerk_eigen({"actie": "toe", "mhz": mhz, "mode": mode, "baud": baud, "naam": naam})
            self.assertEqual(fouten, [])
        self.assertTrue(radio.verwerk_eigen({"actie": "toe", "mhz": "146,5", "mode": "", "baud": "auto"})[0])  # geen band
        self.assertTrue(radio.verwerk_eigen({"actie": "toe", "mhz": "144,8", "mode": "AM", "baud": "auto"})[0])
        self.assertIn("PD4R 9k6", rig.html_frequentie_keuze(144900000))
        radio.verwerk_eigen({"actie": "toe", "mhz": "144,925", "mode": "PKTFM", "baud": "1200", "naam": "PD4R"})
        keuze = rig.html_frequentie_keuze(144925000)
        self.assertEqual(keuze.count('value="144925000"'), 1)                   # eigen gaat voor de standaard
        self.assertIn('value="144925000" data-mode="FM-D" selected>144,925 MHz · FM-D · 1200 baud · PD4R', keuze)
        radio.verwerk_eigen({"actie": "toe", "mhz": "432,6", "mode": "", "baud": "9600", "naam": ""})
        self.assertIn("auto (FM-D)", radio.html_eigen(""))
        r9 = {"cat_model": 3081, "modem": "auto"}
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "432600000", "mode": ""})
        self.assertEqual((rig.doelmode(r9), radio.modem(r9)), ("PKTFM", 9600))    # auto-mode + 9600 komt door
        radio.verwerk_eigen({"actie": "weg", "hz": "432600000"})
        radio.verwerk_eigen({"actie": "weg", "hz": "144925000"})
        fouten, _ = radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "438175000", "mode": ""})
        self.assertEqual(fouten, [])
        r = {"cat_model": 3081, "modem": "auto"}
        self.assertEqual((rig.doelmode(r), radio.modem(r)), ("PKTFM", 9600))       # van de eigen frequentie
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144775000", "mode": ""})
        self.assertEqual((rig.doelmode(r), radio.modem(r)), ("PKTUSB", 1200))
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144775000", "mode": "PKTFM"})
        self.assertEqual(rig.doelmode(r), "PKTUSB")             # de mode van de eigen frequentie wint
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144775000"})   # keuzelijst uitgeschakeld
        self.assertEqual(radio.station()["mode"], "PKTFM")      # vorige keuze blijft bewaard
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144900000"})
        self.assertEqual(rig.doelmode(r), "PKTFM")              # 144,900: weer de keuze bij Station
        self.assertIn("MODEM 9600", radio.direwolf_tekst("PD3PAM-7", dict(r, modem="9600")))
        radio.verwerk_eigen({"actie": "weg", "hz": "144775000"})
        self.assertEqual([x["hz"] for x in rig.eigen_frequenties()], [14105000, 438175000])
        self.assertIn("Mijn frequenties", radio.html_eigen(""))
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144900000", "mode": ""})

    def test_stand_in_de_balk(self):
        r = {"cat_model": 0, "modem": "auto"}
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144925000", "mode": ""})
        st = radio.stand(r)
        self.assertEqual((st["hz"], st["mode"], st["baud"], st["kort"]),
                         (144925000, "FM-D", 1200, "144,925 · FM-D · 1200 Bd"))
        self.assertIn("<b>144,925</b><span class=breed> MHz</span> · FM-D · 1200", radio.html_stand(st))
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "14102500", "mode": ""})
        self.assertEqual(radio.stand(r)["kort"], "14,1025 · USB-D · 300 Bd")              # HF: USB-D, 300 baud
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "438175000", "mode": ""})
        self.assertEqual(radio.stand(r)["kort"], "438,175 · FM-D · 9600 Bd")              # uit de voorkeuzelijst
        rig.TIJDELIJK = rig.APRS_FREQ                                                     # baken even op 144,800
        try:
            self.assertEqual(radio.stand(r)["hz"], 438175000)
        finally:
            rig.TIJDELIJK = None
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "0", "mode": ""})   # zelf ingesteld, geen CAT
        self.assertEqual(radio.stand(r)["kort"], "freq. op de set · 1200 Bd")
        radio.verwerk_station({"roepnaam": "PD3PAM-7", "frequentie": "144900000", "mode": ""})
        import ax25chat_web as web
        tekst = web.pagina("chat", "")
        self.assertIn('id="stand"', tekst)
        self.assertIn("144,900", tekst)
        self.assertEqual(web.frequenties()["kort"], "144,900 · FM-D · 1200 Bd")

    def test_meet_geluid(self):
        stil = array.array("h", [0] * 4800).tobytes()
        self.assertEqual(radio.advies_luister(*radio.meet_geluid(stil))[0], "fout")
        hard = array.array("h", [32767, -32768] * 2400).tobytes()
        self.assertEqual(radio.advies_luister(*radio.meet_geluid(hard))[0], "let")
        ruis = array.array("h", [(i * 7919) % 30000 - 15000 for i in range(4800)]).tobytes()
        self.assertEqual(radio.advies_luister(*radio.meet_geluid(ruis))[0], "ok")
        # piek 3,6% (UV-5R met DigiRig, volume te laag): te zacht, met tip over de volumeknop
        zacht = array.array("h", [(i * 7919) % 2400 - 1200 for i in range(4800)]).tobytes()
        soort, tekst = radio.advies_luister(*radio.meet_geluid(zacht), {"set_naam": "UV-5R"})
        self.assertEqual(soort, "let")
        self.assertIn("te zacht", tekst)
        self.assertIn("volumeknop", tekst)
        # Yaesu FTM via de DATA-aansluiting (gekozen bij 'Welke set hangt eraan?'): vast niveau, volumeknop doet niets
        soort, tekst = radio.advies_luister(3.6, -40.5, {"set_naam": "DigiRig", "set_type": "Yaesu FTM-200D"})
        self.assertIn("volumeknop doet niets", tekst)
        self.assertIn("DATA BAND", tekst)
        self.assertIn("pin 4", tekst)
        self.assertNotIn("Draai de volumeknop", tekst)
        # Onbekende set zonder CAT: luidsprekeruitgang (volumeknop) of data-aansluiting (vast niveau)
        tekst = radio.advies_luister(3.6, -40.5, {"set_naam": "DigiRig", "set_type": "Alinco DR-135"})[1]
        self.assertIn("volumeknop van de set iets open", tekst)
        self.assertIn("data-aansluiting", tekst)
        soort, tekst = radio.advies_luister(3.6, -40.5, {"set_naam": "Icom IC-7300", "cat_model": 3073})
        self.assertIn("AF Output Level", tekst)
        self.assertEqual(radio.advies_luister(90, -10)[0], "let")
        self.assertEqual(radio.advies_luister(55.3, -15.6)[0], "ok")

    def test_html_radio(self):
        tekst = radio.html_radio("<input type=hidden name=csrf value=x>")
        for woord in ("144,800 MHz · 1200 baud · APRS", "144,850 MHz", "Mijn frequenties"):
            self.assertIn(woord, tekst)
        self.assertNotIn("Zoek mijn set", tekst)          # de set staat op het tabblad Set
        tekst = radio.html_setpagina("<input type=hidden name=csrf value=x>")
        for woord in ("Zoek mijn set", "Mijn sets", "Luistertest", "Handmatig instellen", "Set instellen in 5 stappen"):
            self.assertIn(woord, tekst)


class TestWebpagina(unittest.TestCase):
    def test_menu_en_segmenten(self):
        import ax25chat_web as web
        import re
        v = "<input type=hidden name=csrf value=x>"
        tekst = radio.html_radio(v)
        for i, _, _ in web.MENU["radio"]:
            if i not in ("baken", "tekstbaken", "kaarten"):   # die voegt de webserver zelf toe
                self.assertIn(f'id="{i}"', tekst)
        setp = radio.html_setpagina(v).replace("id='set'", 'id="set"')
        for i, _, _ in web.MENU["set"]:
            self.assertIn(f'id="{i}"', setp)
        self.assertIn("data-deel='gehoord'", setp)
        self.assertIn('<option value="115200" >115200 baud</option>', setp)     # CAT-snelheid bij Handmatig instellen
        nav = web.html_nav("radio")
        self.assertIn('href="/radio#baken"', nav)
        self.assertIn('href="/set#zoek"', nav)
        self.assertIn('href="/status#bijwerken"', nav)
        self.assertNotIn('"lijst"', nav)            # de chatpagina gebruikt .lijst voor de berichten
        self.assertIn("zoek", web.NAAR_SET)          # oude links /radio#zoek gaan naar /set#zoek
        # Na het laden van een traag deel weer naar het gekozen onderdeel, zonder tijdslimiet (Handmatig en PTT testen
        # stonden pas bij de tweede klik goed als de geluidskaarten er langer dan 5 s over deden)
        na_laden = web.PAGINA_JS.split("el.innerHTML = t;", 1)[1].split("})", 1)[0]
        self.assertIn("houd();", na_laden)
        self.assertNotIn("Date.now() - begin", web.PAGINA_JS)
        # Elke plek waar een formulier zijn melding heen stuurt (bij=...), moet een segment zijn; anders staat de
        # melding bovenaan de pagina (zo stond 'Setprofielen staan aan' helemaal boven in beeld)
        bron = open(web.__file__, encoding="utf-8").read()
        for bij in set(re.findall(r'_terug\([^\n]*?,\s*"([a-z_]+)"\)\s*$', bron, re.M)):
            if bij not in ("telefoon", "wakker", "hotspot", "pi"):   # alleen op de PC of alleen op de Pi
                self.assertIn(bij, web.SEGMENTEN)

    def test_stappen_en_werkte_het(self):
        v = "<input type=hidden name=csrf value=x>"
        setp = radio.html_setpagina(v, stap="test")
        self.assertIn('class="stap nu"><b>4</b>', setp)
        self.assertIn('class="stap klaar"><b>1</b>', setp)
        uitslag = radio.html_test(v, dict(radio.STANDAARD, ptt_methode="VOX"), "ok" + radio.DELEN_PLEK)
        self.assertIn('id="werkte"', uitslag)
        self.assertIn("Werkte het niet?", uitslag)
        voorstel = radio.html_setpagina(v, voorstellen="<div class='voorstel'>X</div>")
        self.assertLess(voorstel.index('id="zoek"'), voorstel.index("class='voorstel'"))     # voorstellen in het blok
        self.assertLess(voorstel.index("class='voorstel'"), voorstel.index('id="setprofielen"'))

    def test_thema(self):
        import ax25chat_web as web
        self.assertEqual(web.thema_uit_cookie(None), "systeem")
        self.assertEqual(web.thema_uit_cookie("a=1; ax25chat-thema=donker"), "donker")
        try:
            web.VERZOEK.thema = "kwaad\"><script>"          # onbekende waarde: gewoon het systeem volgen
            tekst = web.pagina("chat", "")
            self.assertIn('<html lang="nl">', tekst)
            self.assertIn('content="light dark"', tekst)
            web.VERZOEK.thema = "donker"
            tekst = web.pagina("chat", "")
            self.assertIn('<html lang="nl" data-thema="donker">', tekst)
            self.assertIn('data-thema="donker" class=gekozen', tekst)
        finally:
            web.VERZOEK.thema = "systeem"
        self.assertIn(":root[data-thema=donker]", web.CSS)
        self.assertIn(":root:not([data-thema=licht])", web.CSS)

    def test_kleur(self):
        import ax25chat_web as web
        self.assertEqual(web.kleur_uit_cookie(None), "blauw")
        self.assertEqual(web.kleur_uit_cookie("ax25chat-thema=donker; ax25chat-kleur=paars"), "paars")
        try:
            web.VERZOEK.kleur = "kwaad\"><script>"          # onbekende waarde: gewoon blauw
            tekst = web.pagina("chat", "")
            self.assertIn('<html lang="nl">', tekst)
            self.assertIn('data-kleur="blauw" class=gekozen', tekst)
            web.VERZOEK.thema, web.VERZOEK.kleur = "donker", "oranje"
            tekst = web.pagina("chat", "")
            self.assertIn('<html lang="nl" data-thema="donker" data-kleur="oranje">', tekst)
            self.assertIn('data-kleur="oranje" class=gekozen', tekst)
        finally:
            web.VERZOEK.thema, web.VERZOEK.kleur = "systeem", "blauw"
        for k, _ in web.KLEUREN[1:]:                         # elke kleur heeft licht, donker en systeem-donker
            self.assertIn(f":root[data-kleur={k}]{{", web.CSS)
            self.assertIn(f":root[data-kleur={k}][data-thema=donker]", web.CSS)
            self.assertIn(f":root[data-kleur={k}]:not([data-thema=licht])", web.CSS)

    def test_inlog_onthouden(self):
        import ax25chat_web as web
        kop = "Basic " + "YmVoZWVyOmdlaGVpbQ=="
        self.assertFalse(web.inlog_bekend(kop))
        web.onthoud_inlog(kop)
        self.assertTrue(web.inlog_bekend(kop))
        self.assertFalse(web.inlog_bekend(kop + "x"))
        web._INLOGS.clear()


class TestAx25(unittest.TestCase):
    def test_ui_frame_met_pad(self):
        f = ax25.ax25_ui("PD3PAM-7", "CQ", "Hallo allemaal", ["WIDE1-1"])
        self.assertEqual(ax25.ax25_parse(f), ("PD3PAM-7", "CQ", b"Hallo allemaal"))
        k = ax25.kiss_encode(f + bytes([0xC0, 0xDB]))
        self.assertEqual(ax25.KissDecoder().feed(k), [f + bytes([0xC0, 0xDB])])


class TestRigctldOpstart(unittest.TestCase):
    """rigctld luistert pas als de set geantwoord heeft: vlak na een herstart even wachten i.p.v. 'Connection refused'."""

    def setUp(self):
        self.oud = (radio.rig.status, radio.systeem.dienst_leeftijd, radio.time.sleep)
        radio.time.sleep = lambda s: None

    def tearDown(self):
        radio.rig.status, radio.systeem.dienst_leeftijd, radio.time.sleep = self.oud

    def test_wacht_na_herstart(self):
        antwoorden = [{"fout": "geen verbinding met rigctld: [Errno 111] Connection refused"}] * 3 + [{"frequentie": 144925000}]
        radio.rig.status = lambda: antwoorden.pop(0)
        radio.systeem.dienst_leeftijd = lambda naam: 2.0
        self.assertEqual(radio.set_status(), {"frequentie": 144925000})

    def test_niet_wachten_als_rigctld_al_lang_draait(self):
        teller = []
        radio.rig.status = lambda: teller.append(1) or {"fout": "x"}
        radio.systeem.dienst_leeftijd = lambda naam: 300.0
        self.assertIn("fout", radio.set_status())
        self.assertEqual(len(teller), 1)

    def test_uitleg_met_logregels(self):
        uit = radio.rigctld_uitleg("rig_open: error = Communication timed out")
        self.assertIn("Communication timed out", uit)
        self.assertIn("rigctld", uit)


if __name__ == "__main__":
    unittest.main()


class TestZoekSneller(unittest.TestCase):
    def test_handshake_alleen_op_herkende_yaesu(self):
        # Op een onbekend serieel apparaat geen tweede ronde zonder handshake: die kostte bij Gert 16 s extra.
        geprobeerd = []

        def nep(model, pad, baud, handshake=""):
            geprobeerd.append((model, baud, handshake))
            return None, "geen antwoord binnen 4 s", model
        with mock.patch.object(rig, "probeer_model", nep), mock.patch.object(rig, "_bezet", lambda p: None), \
                mock.patch.object(rig, "_setprofielen", lambda: (None, None)), \
                mock.patch.object(rig, "kandidaten", lambda n, s="": [1035, 3081]):
            rig.zoek([("/dev/x", "serieel")], max_seconden=999)
            self.assertFalse([x for x in geprobeerd if x[2]])
            geprobeerd.clear()
            rig.zoek([("/dev/x", "yaesu")], max_seconden=999)
            self.assertTrue([x for x in geprobeerd if x[2] == "geen"])

    def test_losse_poort_overslaan(self):
        """Losse seriële poort (geen geluidskaart, geen herkende set) als laatste en overgeslagen na een vondst."""
        geprobeerd = []

        def nep(model, pad, baud, handshake=""):
            geprobeerd.append(pad)
            return (144925000, "gevonden", model) if pad == "/dev/a" else (None, "geen antwoord binnen 4 s", model)
        with mock.patch.object(rig, "probeer_model", nep), mock.patch.object(rig, "_bezet", lambda p: None), \
                mock.patch.object(rig, "_setprofielen", lambda: (None, None)), \
                mock.patch.object(rig, "kandidaten", lambda n, s="": [3081, 3073]):
            proeven = []
            gevonden, _ = rig.zoek([("/dev/los", "serieel"), ("/dev/a", "icom")], max_seconden=999,
                                   proeven=proeven, los=["/dev/los"])
            self.assertEqual([g[0] for g in gevonden], ["/dev/a"])
            self.assertNotIn("/dev/los", geprobeerd)
            self.assertIn("overgeslagen: losse seriële poort", proeven[-1]["uitleg"])
            geprobeerd.clear()                                  # niets gevonden: de losse poort wel proberen
            rig.zoek([("/dev/los", "serieel")], max_seconden=999, los=["/dev/los"])
            self.assertIn("/dev/los", geprobeerd)

    def test_voorstellen_beste_eerst(self):
        groepen = [{"kaart": "Webcam", "poorten": [], "soort": "geluid", "naam": "USB-geluidskaart"},
                   {"kaart": "Device", "poorten": [("/dev/dr", "digirig")], "soort": "digirig", "naam": "DigiRig"}]
        with mock.patch.object(radio.usb, "ptt_poort", lambda g: "/dev/dr"):
            v = radio.voorstellen(groepen, [])
        self.assertEqual([x["set_naam"] for x in v], ["DigiRig", "USB-geluidskaart"])
