"""
Tests voor AX25Chat op Windows, zonder Windows: Zoek mijn set met nagebootste PowerShell-uitvoer
(Get-PnpDevice) van Gerts sets: IC-9700, DigiRig en een Yaesu met SCU-17, plus een ingebouwde geluidskaart en COM1.

    python3 -m unittest discover -s tests
"""

import importlib
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))

R = "PCIROOT(0)#PCI(1400)#USBROOT(0)"
APPARATEN = [
    # IC-9700: hubje op USB(3) met twee CP2102N (poort A en B) en de USB Audio CODEC
    {"klasse": "Ports", "naam": "Silicon Labs CP210x USB to UART Bridge (COM5)",
     "id": "USB\\VID_10C4&PID_EA60\\IC-9700 12345678 A", "usb": "USB\\VID_10C4&PID_EA60\\IC-9700 12345678 A",
     "pad": R + "#USB(3)#USB(1)"},
    {"klasse": "Ports", "naam": "Silicon Labs CP210x USB to UART Bridge (COM6)",
     "id": "USB\\VID_10C4&PID_EA60\\IC-9700 12345678 B", "usb": "USB\\VID_10C4&PID_EA60\\IC-9700 12345678 B",
     "pad": R + "#USB(3)#USB(2)"},
    {"klasse": "AudioEndpoint", "naam": "Microfoon (USB Audio CODEC)", "id": "SWD\\MMDEVAPI\\{0.0.1.00000000}.{a1}",
     "usb": "USB\\VID_08BB&PID_2901\\5&1&0&4", "pad": R + "#USB(3)#USB(4)"},
    {"klasse": "AudioEndpoint", "naam": "Luidsprekers (USB Audio CODEC)", "id": "SWD\\MMDEVAPI\\{0.0.0.00000000}.{a2}",
     "usb": "USB\\VID_08BB&PID_2901\\5&1&0&4", "pad": R + "#USB(3)#USB(4)"},
    # DigiRig: hubje op USB(5) met CP2102 (PTT) en een C-Media-geluidskaart
    {"klasse": "Ports", "naam": "Silicon Labs CP210x USB to UART Bridge (COM11)",
     "id": "USB\\VID_10C4&PID_EA60\\b2c3d4e5", "usb": "USB\\VID_10C4&PID_EA60\\b2c3d4e5", "pad": R + "#USB(5)#USB(1)"},
    {"klasse": "AudioEndpoint", "naam": "Microfoon (2- USB PnP Sound Device)", "id": "SWD\\MMDEVAPI\\{0.0.1.00000000}.{b1}",
     "usb": "USB\\VID_0D8C&PID_0012\\6&2&0&2", "pad": R + "#USB(5)#USB(2)"},
    {"klasse": "AudioEndpoint", "naam": "Luidsprekers (2- USB PnP Sound Device)", "id": "SWD\\MMDEVAPI\\{0.0.0.00000000}.{b2}",
     "usb": "USB\\VID_0D8C&PID_0012\\6&2&0&2", "pad": R + "#USB(5)#USB(2)"},
    # SCU-17: hubje op USB(6) met CP2105 (if00 = CAT, if01 = PTT) en een USB Audio CODEC
    {"klasse": "Ports", "naam": "Silicon Labs Dual CP2105 USB to UART Bridge: Enhanced COM Port (COM7)",
     "id": "USB\\VID_10C4&PID_EA70&MI_00\\7&3&0&0000", "usb": "USB\\VID_10C4&PID_EA70\\00A1B2C3", "pad": R + "#USB(6)#USB(1)"},
    {"klasse": "Ports", "naam": "Silicon Labs Dual CP2105 USB to UART Bridge: Standard COM Port (COM8)",
     "id": "USB\\VID_10C4&PID_EA70&MI_01\\7&3&0&0001", "usb": "USB\\VID_10C4&PID_EA70\\00A1B2C3", "pad": R + "#USB(6)#USB(1)"},
    {"klasse": "AudioEndpoint", "naam": "Microfoon (3- USB Audio CODEC)", "id": "SWD\\MMDEVAPI\\{0.0.1.00000000}.{c1}",
     "usb": "USB\\VID_08BB&PID_2901\\6&3&0&2", "pad": R + "#USB(6)#USB(2)"},
    {"klasse": "AudioEndpoint", "naam": "Luidsprekers (3- USB Audio CODEC)", "id": "SWD\\MMDEVAPI\\{0.0.0.00000000}.{c2}",
     "usb": "USB\\VID_08BB&PID_2901\\6&3&0&2", "pad": R + "#USB(6)#USB(2)"},
    # Niet via USB: de ingebouwde geluidskaart en COM1
    {"klasse": "AudioEndpoint", "naam": "Luidsprekers (Realtek(R) Audio)", "id": "SWD\\MMDEVAPI\\{0.0.0.00000000}.{d}",
     "usb": "", "pad": ""},
    {"klasse": "Ports", "naam": "Communicatiepoort (COM1)", "id": "ACPI\\PNP0501\\0", "usb": "", "pad": ""},
]


def setUpModule():
    """Deze tests horen bij de oude zoekcode; die van RigReady heeft test_zoek.py."""
    import ax25chat_systeem
    ax25chat_systeem.ZOEK_NIEUW = False


class TestWindowsUsb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.json = os.path.join(tempfile.mkdtemp(prefix="ax25chat-win-"), "pnp.json")
        with open(cls.json, "w", encoding="utf-8") as f:
            json.dump(APPARATEN, f)
        os.environ["AX25CHAT_WIN_USB_JSON"] = cls.json
        import ax25chat_usb
        cls.usb = importlib.reload(ax25chat_usb)

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("AX25CHAT_WIN_USB_JSON", None)
        importlib.reload(cls.usb)

    def groep(self, soort):
        return next(g for g in self.usb.inventaris() if g["soort"] == soort)

    def test_drie_sets_gevonden(self):
        groepen = self.usb.inventaris()
        self.assertEqual(sorted(g["soort"] for g in groepen), ["digirig", "icom", "yaesu"])

    def test_ic9700(self):
        g = self.groep("icom")
        self.assertEqual(g["naam"], "Icom IC-9700")
        self.assertEqual(g["kaart"], "USB Audio CODEC")
        self.assertEqual([p for p, _ in g["poorten"]], ["COM5", "COM6"])
        self.assertEqual(self.usb.ptt_poort(g), "COM5")              # poort A
        self.assertIn("[poort B]", self.usb.korte_naam("COM6"))

    def test_digirig(self):
        g = self.groep("digirig")
        self.assertEqual(g["kaart"], "2- USB PnP Sound Device")
        self.assertEqual(self.usb.ptt_poort(g), "COM11")
        self.assertEqual(self.usb.cat_poorten(g), [])                # DigiRig: nooit CAT proberen

    def test_scu17(self):
        g = self.groep("yaesu")
        self.assertEqual(dict(g["poorten"]), {"COM7": "yaesu", "COM8": "ptt"})
        self.assertEqual(self.usb.ptt_poort(g), "COM8")
        self.assertEqual([p for p, _ in self.usb.cat_poorten(g)], ["COM7"])

    def test_zoeklog_windows(self):
        self.usb.inventaris()
        tekst = "\n".join(self.usb.zoeklog_regels())
        self.assertIn("USB\\VID_10C4&PID_EA70&MI_00", tekst)           # VID/PID van de CP2105 (SCU-17 / FT-991)
        self.assertIn("Enhanced COM Port (COM7)", tekst)
        self.assertIn("COM8 herkend als", tekst)
        self.assertIn("(niet via USB)", tekst)                           # COM1

    def test_adevice(self):
        self.usb.inventaris()
        self.assertEqual(self.usb.win_adevice("2- USB PnP Sound Device"),
                         'ADEVICE "Microfoon (2- USB PnP Sound Dev" "Luidsprekers (2- USB PnP Sound"')   # max. 31 tekens
        self.assertEqual(self.usb.win_adevice("USB Audio CODEC"),
                         'ADEVICE "Microfoon (USB Audio CODEC)" "Luidsprekers (USB Audio CODEC)"')

    def test_lijsten_voor_handmatig(self):
        self.assertEqual(self.usb.seriele_poorten(), ["COM5", "COM6", "COM7", "COM8", "COM11"])
        self.assertEqual([k for _, k, _ in self.usb.geluidskaarten()],
                         ["USB Audio CODEC", "2- USB PnP Sound Device", "3- USB Audio CODEC"])

    def test_icom_cat_zendt_via_rts_op_poort_b(self):
        import ax25chat_radio as radio
        v = radio.voorstellen(self.usb.inventaris(), [("COM5", 3081, 19200, 144900000)])
        icom = next(x for x in v if x["set_naam"].startswith("Icom"))
        self.assertEqual((icom["ptt_methode"], icom["cat_poort"], icom["ptt_poort"]), ("CAT", "COM5", "COM6"))
        conf = radio.direwolf_tekst("PD3PAM", icom)
        self.assertIn("PTT COM6 RTS", conf)
        self.assertNotIn("PTT RIG", conf)                         # Direwolf voor Windows heeft geen Hamlib

    def test_met_hamlib_zendt_via_cat(self):
        """Vanaf win-v0.9 heeft Direwolf Hamlib: zenden via CAT zoals op Linux. IC-7300 (één USB-poort) zendt dan."""
        import ax25chat_radio as radio
        os.environ["AX25CHAT_DW_HAMLIB"] = "1"
        try:
            g7300 = {"soort": "icom", "naam": "Icom IC-7300", "kaart": "USB Audio CODEC", "poorten": [("COM9", "icom")]}
            v = radio.voorstellen([g7300], [("COM9", 3073, 115200, 14102500)])[0]
            self.assertEqual((v["ptt_methode"], v["cat_poort"], v["ptt_poort"]), ("CAT", "COM9", ""))
            self.assertNotIn("VOX", v["_uitleg"])
            conf = radio.direwolf_tekst("PD3PAM", v)
            self.assertIn("\nPTT RIG 2 127.0.0.1:4532\n", conf)
            # IC-9700 die al op RTS via poort B stond (vóór win-v0.9): blijft zo
            oud = dict(v, cat_model=3081, cat_poort="COM5", ptt_poort="COM6")
            self.assertIn("PTT COM6 RTS", radio.direwolf_tekst("PD3PAM", oud))
        finally:
            os.environ.pop("AX25CHAT_DW_HAMLIB", None)
        self.assertFalse(radio.dw_heeft_hamlib())                   # zonder libhamlib naast direwolf.exe

    def test_hub(self):
        self.assertEqual(self.usb.win_hub(R + "#USB(3)#USB(2)"), R + "#USB(3)")
        self.assertEqual(self.usb.win_hub(R + "#USB(3)"), "")        # direct aan de PC: geen hubje


    def test_powershell_een_keer_per_pagina(self):
        """De Radio-pagina vraagt geluidskaarten en poorten apart op; PowerShell mag maar één keer draaien.
        Zoek mijn set (inventaris) vraagt wel altijd opnieuw."""
        tellen = []
        oud = self.usb._windows_ps
        self.usb._windows_ps = lambda: tellen.append(1) or oud()
        try:
            self.usb._WIN_LAATST[:] = [0.0, None]
            self.usb.geluidskaarten()
            self.usb.seriele_poorten()
            self.assertEqual(len(tellen), 1)
            self.usb.inventaris()
            self.assertEqual(len(tellen), 2)
        finally:
            self.usb._windows_ps = oud


class TestWindowsNiveau(unittest.TestCase):
    def test_niveau_uit_log(self):
        import ax25chat_radio as radio
        log = ("ADEVICE0: Sample rate approx. 44.1 k, 0 errors, receive audio level CH0 12\n"
               "ADEVICE0: Sample rate approx. 44.1 k, 0 errors, receive audio level CH0 48\n")
        self.assertEqual(radio.niveau_uit_log(log), 48)
        self.assertIsNone(radio.niveau_uit_log("niets"))
        self.assertEqual(radio.advies_niveau(48)[0], "ok")
        self.assertEqual(radio.advies_niveau(2)[0], "fout")
        self.assertEqual(radio.advies_niveau(7)[0], "let")
        self.assertEqual(radio.advies_niveau(26)[0], "ok")         # PA7HS: Windows 60, net als zijn andere software
        # grenzen van Direwolf: 30-150 goed (ook 100 en 140), daarboven hard/overstuurd
        self.assertEqual(radio.advies_niveau(140)[0], "ok")
        self.assertIn("harde kant", radio.advies_niveau(170)[1])
        self.assertIn("overstuurd", radio.advies_niveau(195)[1])

    def test_hf_lagere_grenzen(self):
        """PA7HS op 14,102: 5-9 bij zijn gewone standen; op HF is dat goed (geen squelch, alleen bandruis)."""
        import ax25chat_radio as radio
        from unittest import mock
        with mock.patch.object(radio.rig, "doelfrequentie", return_value=14102000):
            self.assertEqual(radio.advies_niveau(6)[0], "ok")
            self.assertEqual(radio.advies_niveau(3)[0], "let")
            self.assertEqual(radio.advies_niveau(1)[0], "fout")
        with mock.patch.object(radio.rig, "doelfrequentie", return_value=144800000):
            self.assertEqual(radio.advies_niveau(6)[0], "let")

    def test_midden_van_drie(self):
        """Een storingspiek (55) telt niet: het midden van 12, 55, 14 is 14."""
        import ax25chat_radio as radio
        from unittest import mock
        log = "".join(f"ADEVICE0: Sample rate approx. 44.1 k, 0 errors, receive audio level CH0 {n}\n"
                      for n in (12, 55, 14, 60))
        with mock.patch.object(radio, "dienst_status", return_value="active"), \
                mock.patch.object(radio.systeem, "logboek", return_value=log), \
                mock.patch.object(radio.time, "sleep"):
            soort, tekst, _, _ = radio.luistertest_direwolf(r={})
        self.assertEqual(soort, "ok")
        self.assertIn("Ontvangstniveau 14 (het midden van 3 metingen: 12, 55, 14)", tekst)
        self.assertEqual(radio.midden([12, 55]), 12)



# Een FT-991A op Windows 11 (zoeklog 30-11): Windows gaf voor de CP2105-poorten en de microfoon geen USB-ouder.
FT991A = [
    {"klasse": "AudioEndpoint", "naam": "Luidsprekers (3- USB Audio CODEC )", "id": "SWD\\MMDEVAPI\\{0.0.0.00000000}.{BD}",
     "usb": "USB\\VID_08BB&PID_29B3\\7&2d2f6eb9&0&2", "pad": "PCIROOT(0)#PCI(1A00)#USBROOT(0)#USB(1)#USB(2)#USB(2)"},
    {"klasse": "Ports", "naam": "Silicon Labs Dual CP210x USB to UART Bridge: Enhanced COM Port (COM3)",
     "id": "USB\\VID_10C4&PID_EA70&MI_00\\8&38DE0271&0&0000", "usb": "", "pad": ""},
    {"klasse": "Ports", "naam": "Silicon Labs Dual CP210x USB to UART Bridge: Standard COM Port (COM4)",
     "id": "USB\\VID_10C4&PID_EA70&MI_01\\8&38DE0271&0&0001", "usb": "", "pad": ""},
    {"klasse": "Ports", "naam": "Communicatiepoort (COM1)", "id": "ACPI\\PNP0501\\1", "usb": "", "pad": ""},
    {"klasse": "AudioEndpoint", "naam": "Microfoon (3- USB Audio CODEC )", "id": "SWD\\MMDEVAPI\\{0.0.1.00000000}.{6A}",
     "usb": "", "pad": ""},
    {"klasse": "AudioEndpoint", "naam": "Digitale uitvoer (High Definition Audio Device)",
     "id": "SWD\\MMDEVAPI\\{0.0.0.00000000}.{96}", "usb": "", "pad": ""},
]


class TestFT991AZonderOuder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.json = os.path.join(tempfile.mkdtemp(prefix="ax25chat-win-"), "pnp.json")
        with open(cls.json, "w", encoding="utf-8") as f:
            json.dump(FT991A, f)
        os.environ["AX25CHAT_WIN_USB_JSON"] = cls.json
        import ax25chat_usb
        cls.usb = importlib.reload(ax25chat_usb)

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("AX25CHAT_WIN_USB_JSON", None)
        importlib.reload(cls.usb)

    def test_een_yaesu_met_geluid(self):
        groepen = self.usb.inventaris()
        self.assertEqual(len(groepen), 1)
        g = groepen[0]
        self.assertEqual(g["soort"], "yaesu")
        self.assertEqual(dict(g["poorten"]), {"COM3": "yaesu", "COM4": "ptt"})   # COM1 (ACPI) niet
        self.assertEqual(g["kaart"], "3- USB Audio CODEC")
        self.assertTrue(g.get("gegokt"))

    def test_cat_op_enhanced_ptt_op_standard(self):
        g = self.usb.inventaris()[0]
        self.assertEqual([p for p, _ in self.usb.cat_poorten(g)], ["COM3"])
        self.assertEqual(self.usb.ptt_poort(g), "COM4")
        import ax25chat_rig as rig
        self.assertIn(1035, rig.kandidaten(self.usb.naam("COM3"), "yaesu"))       # FT-991/991A wordt geprobeerd
        self.assertEqual(rig.kandidaten(self.usb.naam("COM4"), "ptt"), [])

    def test_microfoon_toch_gevonden(self):
        self.usb.inventaris()
        self.assertEqual(self.usb.win_adevice("3- USB Audio CODEC"),
                         'ADEVICE "Microfoon (3- USB Audio CODEC )" "Luidsprekers (3- USB Audio CODE"')   # max. 31 tekens

    def test_voorstel_met_cat(self):
        import ax25chat_radio as radio
        os.environ["AX25CHAT_DW_HAMLIB"] = "1"
        try:
            v = radio.voorstellen(self.usb.inventaris(), [("COM3", 1035, 4800, 144800000)])
        finally:
            os.environ.pop("AX25CHAT_DW_HAMLIB", None)
        self.assertEqual(len(v), 1)
        self.assertEqual((v[0]["cat_poort"], v[0]["ptt_methode"], v[0]["geluidskaart"]), ("COM3", "CAT", "3- USB Audio CODEC"))
        self.assertIn("enige USB-geluidskaart", v[0]["_uitleg"])

if __name__ == "__main__":
    unittest.main()


# Gerts nieuwe PC (zoeklog 9-12-2026, win-v0.37): DigiRig + UV-5R, een webcam C170 en een ESP32-bordje (LoRa) op COM4.
# Zoek mijn set probeerde 100 s lang alle modellen op het ESP32-bordje en zette de webcam vóór de DigiRig.
H = "PCIROOT(0)#PCI(1A00)#USBROOT(0)#USB(1)#USB(3)"
W = "PCIROOT(0)#PCI(1C06)#PCI(0000)#USBROOT(0)#USB(2)"
PC_GERT = [
    {"klasse": "AudioEndpoint", "naam": "Microfoon (2- Webcam C170)", "id": "SWD\\MMDEVAPI\\{0.0.1.00000000}.{FB}",
     "usb": "USB\\VID_046D&PID_082B\\8&1823ca98&0&1", "pad": W + "#USB(1)#USB(1)"},
    {"klasse": "Ports", "naam": "Silicon Labs CP210x USB to UART Bridge (COM5)",
     "id": "USB\\VID_10C4&PID_EA60\\9855535359C6EF1191E86D527A5E3BAA",
     "usb": "USB\\VID_10C4&PID_EA60\\9855535359C6EF1191E86D527A5E3BAA", "pad": H + "#USB(1)"},
    {"klasse": "AudioEndpoint", "naam": "Luidsprekers (USB Audio Device)", "id": "SWD\\MMDEVAPI\\{0.0.0.00000000}.{B1}",
     "usb": "USB\\VID_0D8C&PID_0012\\7&38e31f41&0&2", "pad": H + "#USB(2)"},
    {"klasse": "AudioEndpoint", "naam": "Microfoon (USB Audio Device)", "id": "SWD\\MMDEVAPI\\{0.0.1.00000000}.{44}",
     "usb": "USB\\VID_0D8C&PID_0012\\7&38e31f41&0&2", "pad": H + "#USB(2)"},
    {"klasse": "Ports", "naam": "Serieel USB-apparaat (COM4)", "id": "USB\\VID_303A&PID_0002&MI_00\\8&18AE7B8E&6&0000",
     "usb": "USB\\VID_303A&PID_0002\\F09E9E3B1BCC", "pad": W + "#USB(2)"},
    {"klasse": "Ports", "naam": "Communicatiepoort (COM1)", "id": "ACPI\\PNP0501\\1", "usb": "", "pad": ""},
]


# AIOC (portofoon) zoals Windows hem noemt, uit de probleemmelding van een tester (29-12-2026); serienummer verzonnen
A = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(9)#USB(2)"
AIOC_PC = [
    {"klasse": "AudioEndpoint", "naam": "Microfoon (AIOC Audio)", "id": "SWD\\MMDEVAPI\\{0.0.1.00000000}.{A1}",
     "usb": "USB\\VID_1209&PID_7388\\1a2b3c4d", "pad": A},
    {"klasse": "AudioEndpoint", "naam": "Luidsprekers (AIOC Audio)", "id": "SWD\\MMDEVAPI\\{0.0.0.00000000}.{A2}",
     "usb": "USB\\VID_1209&PID_7388\\1a2b3c4d", "pad": A},
    {"klasse": "Ports", "naam": "Serieel USB-apparaat (COM6)", "id": "USB\\VID_1209&PID_7388&MI_04\\7&1&4&0004",
     "usb": "USB\\VID_1209&PID_7388\\1a2b3c4d", "pad": A},
    {"klasse": "AudioEndpoint", "naam": "CABLE Output (VB-Audio Virtual Cable)", "id": "SWD\\MMDEVAPI\\{0.0.1.00000000}.{A3}",
     "usb": "", "pad": ""},
]


# HRI-200 (WIRES-X), naam uit Apparaatbeheer van een tester; de nummers zijn verzonnen, dus alleen de naam verraadt hem
HRI200 = [
    {"klasse": "Ports", "naam": "HRI-200 Communication device A (COM4)", "id": "USB\\VID_FFFF&PID_0001&MI_00\\7&2&0&0000",
     "usb": "USB\\VID_FFFF&PID_0001\\7&2", "pad": W + "#USB(3)#USB(1)"},
    {"klasse": "AudioEndpoint", "naam": "Microfoon (3- USB Audio Device)", "id": "SWD\\MMDEVAPI\\{0.0.1.00000000}.{45}",
     "usb": "USB\\VID_0D8C&PID_0001\\6&4&0&2", "pad": W + "#USB(3)#USB(2)"},
]


class TestHri200(unittest.TestCase):
    def inventaris(self, apparaten):
        pad = os.path.join(tempfile.mkdtemp(prefix="ax25chat-win-"), "pnp.json")
        with open(pad, "w", encoding="utf-8") as f:
            json.dump(apparaten, f)
        os.environ["AX25CHAT_WIN_USB_JSON"] = pad
        import ax25chat_usb
        self.addCleanup(importlib.reload, ax25chat_usb)
        self.addCleanup(os.environ.pop, "AX25CHAT_WIN_USB_JSON", None)
        usb = importlib.reload(ax25chat_usb)
        return usb, usb.inventaris()

    def test_nooit_openen_en_geen_voorstel(self):
        """Hij bedient een andere set, en met de HRI-200 aan USB bleef het zoeken hangen."""
        bekende_chip = [dict(HRI200[0], id="USB\\VID_10C4&PID_EA60\\1", usb="USB\\VID_10C4&PID_EA60\\1")]
        import ax25chat_radio as radio
        for hri in (HRI200, HRI200[:1], bekende_chip):
            usb, groepen = self.inventaris(hri)
            self.assertEqual([(g["soort"], g["poorten"]) for g in groepen], [("overig", [("COM4", "overig")])])
            self.assertIn("HRI-200", usb.geen_radio("COM4"))
            self.assertEqual(usb.cat_poorten(groepen[0]), [])
            self.assertEqual(radio.voorstellen(groepen, []), [], "een voorstel met RTS zou de andere set laten zenden")


class TestAioc(TestHri200):
    test_nooit_openen_en_geen_voorstel = None

    def test_voorstel(self):
        import ax25chat_radio as radio
        usb, groepen = self.inventaris(AIOC_PC)
        g = next(g for g in groepen if g["soort"] == "aioc")
        self.assertEqual((g["kaart"], usb.cat_poorten(g)), ("AIOC Audio", []))
        v = radio.voorstellen(groepen, [])[0]
        self.assertEqual((v["set_naam"], v["ptt_methode"], v["ptt_poort"]), ("AIOC", "AIOC", "COM6"))

    def test_met_de_hand_op_dtr(self):
        """Zo stond hij bij de tester: Direwolf moet RTS dan toch uitzetten."""
        import ax25chat_radio as radio
        r = dict(radio.STANDAARD, geluidskaart="AIOC Audio", ptt_methode="DTR", ptt_poort="COM6")
        t = radio.direwolf_tekst("PD3PAM", r)
        self.assertIn("PTT COM6 DTR -RTS\n", t)
        self.assertIn("ARATE 48000\n", t)
        self.assertIn("PTT COM6 DTR\n", radio.direwolf_tekst("PD3PAM", dict(r, geluidskaart="USB Audio Device")))
        conf = os.path.join(tempfile.mkdtemp(prefix="ax25chat-win-"), "direwolf.conf")
        with mock.patch.object(radio, "DIREWOLF_CONF", conf):
            for tekst, oud in (("PTT COM6 DTR\n", True), (t, False)):
                with open(conf, "w", encoding="utf-8") as f:
                    f.write(tekst)
                self.assertEqual(radio.aioc_op_dtr(r), oud)
            self.assertFalse(radio.aioc_op_dtr(dict(r, ptt_methode="RTS")))


class TestDigirigMetEsp32EnWebcam(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.json = os.path.join(tempfile.mkdtemp(prefix="ax25chat-win-"), "pnp.json")
        with open(cls.json, "w", encoding="utf-8") as f:
            json.dump(PC_GERT, f)
        os.environ["AX25CHAT_WIN_USB_JSON"] = cls.json
        import ax25chat_usb
        cls.usb = importlib.reload(ax25chat_usb)

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("AX25CHAT_WIN_USB_JSON", None)
        importlib.reload(cls.usb)

    def test_geen_cat_proeven_op_esp32(self):
        groepen = self.usb.inventaris()
        self.assertEqual(sorted(g["soort"] for g in groepen), ["digirig", "overig"])     # de webcam doet niet mee
        self.assertEqual([x for g in groepen for x in self.usb.cat_poorten(g)], [])     # dus ook niets te proberen
        self.assertIn("ESP32", self.usb.geen_radio("COM4"))
        import ax25chat_rig as rig
        proeven = []
        gevonden, meld = rig.zoek([("COM4", "overig")], proeven=proeven)
        self.assertEqual(gevonden, [])
        self.assertEqual(len(proeven), 1)
        self.assertIn("geen radio", proeven[0]["uitleg"])

    def test_alleen_het_digirig_voorstel(self):
        import ax25chat_radio as radio
        v = radio.voorstellen(self.usb.inventaris(), [])
        self.assertEqual([x["set_naam"] for x in v], ["DigiRig"])
        self.assertEqual(v[0]["geluidskaart"], "USB Audio Device")


# Icom IC-705 direct aan de PC (geen hubje in de set): één USB-apparaat VID 0C26 PID 0036 met twee seriële poorten
# (MI_00 = poort A, CI-V; MI_02 = poort B) en de USB Audio CODEC. Plus het geluid van een DisplayLink-dock.
# Aanleiding: profiel 10-12-2026 'IC-705, geen CAT: geluidskaart, 2- DisplayLink Audio'.
P705 = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)"
U705 = "USB\\VID_0C26&PID_0036\\12008004"
IC705 = [
    {"klasse": "Ports", "naam": "IC-705 Serial Port A (CI-V) (COM5)", "id": "USB\\VID_0C26&PID_0036&MI_00\\7&1a2b3c&0&0000",
     "usb": U705, "pad": P705},
    {"klasse": "Ports", "naam": "IC-705 Serial Port B (COM6)", "id": "USB\\VID_0C26&PID_0036&MI_02\\7&1a2b3c&0&0002",
     "usb": U705, "pad": P705},
    {"klasse": "AudioEndpoint", "naam": "Microfoon (USB Audio CODEC )", "id": "SWD\\MMDEVAPI\\{0.0.1.00000000}.{71}",
     "usb": U705, "pad": P705},
    {"klasse": "AudioEndpoint", "naam": "Luidsprekers (USB Audio CODEC )", "id": "SWD\\MMDEVAPI\\{0.0.0.00000000}.{72}",
     "usb": U705, "pad": P705},
    {"klasse": "AudioEndpoint", "naam": "Luidsprekers (2- DisplayLink Audio)", "id": "SWD\\MMDEVAPI\\{0.0.0.00000000}.{81}",
     "usb": "USB\\VID_17E9&PID_6000\\0123", "pad": "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(4)"},
    {"klasse": "AudioEndpoint", "naam": "Microfoon (2- DisplayLink Audio)", "id": "SWD\\MMDEVAPI\\{0.0.1.00000000}.{82}",
     "usb": "USB\\VID_17E9&PID_6000\\0123", "pad": "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(4)"},
]


class TestIC705(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.json = os.path.join(tempfile.mkdtemp(prefix="ax25chat-win-"), "pnp.json")
        with open(cls.json, "w", encoding="utf-8") as f:
            json.dump(IC705, f)
        os.environ["AX25CHAT_WIN_USB_JSON"] = cls.json
        import ax25chat_usb
        cls.usb = importlib.reload(ax25chat_usb)

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("AX25CHAT_WIN_USB_JSON", None)
        importlib.reload(cls.usb)

    def test_een_icom_met_geluid(self):
        groepen = self.usb.inventaris()
        self.assertEqual(len(groepen), 1)                                   # DisplayLink is geen set
        g = groepen[0]
        self.assertEqual((g["soort"], g["naam"], g["kaart"]), ("icom", "Icom IC-705", "USB Audio CODEC"))
        self.assertEqual(dict(g["poorten"]), {"COM5": "icom", "COM6": "icom"})
        self.assertEqual(self.usb.naam("COM5"), "usb-Icom_Inc._IC-705_12008004-if00-port0")
        self.assertEqual((self.usb.poortletter(self.usb.naam("COM5")), self.usb.poortletter(self.usb.naam("COM6"))),
                         ("A", "B"))
        self.assertTrue(self.usb.usb_kenmerk("COM5").startswith("0c26:0036 "))

    def test_alleen_ic705_proberen_en_poort_b_overslaan(self):
        import ax25chat_rig as rig
        groep = self.usb.inventaris()[0]
        self.assertEqual(rig.kandidaten(self.usb.naam("COM5"), "icom"), [3085])
        oud = rig.probeer_model
        rig.probeer_model = lambda m, pad, baud, handshake="": ((145000000, "ok", m) if pad == "COM5" else (None, "x", m))
        try:
            proeven = []
            gevonden, _ = rig.zoek(self.usb.cat_poorten(groep), proeven=proeven)
        finally:
            rig.probeer_model = oud
        self.assertEqual(gevonden, [("COM5", 3085, 115200, 145000000)])
        self.assertEqual({p["pad"] for p in proeven}, {"COM5"})              # poort B niet meer geprobeerd

    def test_voorstel_cat(self):
        import ax25chat_radio as radio
        os.environ["AX25CHAT_DW_HAMLIB"] = "1"
        try:
            v = radio.voorstellen(self.usb.inventaris(), [("COM5", 3085, 115200, 145000000)])
        finally:
            os.environ.pop("AX25CHAT_DW_HAMLIB", None)
        self.assertEqual((v[0]["cat_poort"], v[0]["ptt_methode"], v[0]["geluidskaart"], v[0]["cat_model"]),
                         ("COM5", "CAT", "USB Audio CODEC", 3085))

