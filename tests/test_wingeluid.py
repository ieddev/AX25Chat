"""Windows-geluid uitlezen (Audioverbeteringen, invoervolume, microfoonprivacy) en de korte uitslag van de luistertest."""

import os
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("AX25CHAT_MAP", tempfile.mkdtemp(prefix="ax25chat-wingeluid-"))
HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))

import ax25chat_radio as radio  # noqa: E402
import ax25chat_wingeluid as wg  # noqa: E402

KAART = "4- USB Audio CODEC"
IN, UIT = wg.MMDEVICES + r"\Capture", wg.MMDEVICES + r"\Render"


CLARITY = {"{9e6136e0-57ab-4949-b57a-3627be142855},100": r"SWD\DRIVERENUM\{96bedf2c-18cb-4a15-b821-5e95ed0fea61}#VocaEffectPack&1&8e13a12&0"}


def register(verbetering=None, filters=CLARITY, **meer):
    """Nagemaakt register: een oude en een actieve kaart met dezelfde naam."""
    d = {}
    for pad, sleutel, staat in ((IN, "{oud}", 4), (IN, "{nu}", 1), (UIT, "{uit}", 1)):
        d["HKLM", f"{pad}\\{sleutel}", "DeviceState"] = staat
        d["HKLM", f"{pad}\\{sleutel}\\Properties", wg.NAAM] = KAART + " "
    d["HKLM", IN + r"\{oud}\FxProperties", wg.SYSFX_UIT] = 1
    if verbetering is not None:
        d["HKLM", IN + r"\{nu}\FxProperties", wg.SYSFX_UIT] = verbetering
    d["HKCU", wg.PRIVACY, "Value"] = d["HKCU", wg.PRIVACY + r"\NonPackaged", "Value"] = "Allow"
    for naam, waarde in filters.items():
        d["HKLM", IN + r"\{nu}\FxProperties", naam] = d["HKLM", UIT + r"\{uit}\FxProperties", naam] = waarde
    d.update(meer.get("extra", {}))
    return d


class TestLezen(unittest.TestCase):
    def lees(self, d, kaart=KAART):
        def onder(w, pad):
            return sorted({p[len(pad) + 1:].split("\\")[0] for x, p, _ in d if x == w and p.startswith(pad + "\\")}, reverse=True)
        with mock.patch.object(wg, "_waarde", lambda *a: d.get(a)), mock.patch.object(wg, "_ondersleutels", onder), \
                mock.patch.object(wg, "_waarden", lambda w, pad: {n: x for (v, p, n), x in d.items() if (v, p) == (w, pad)}), \
                mock.patch.object(wg.sys, "platform", "win32"), mock.patch.object(wg, "volume", lambda *a: 70):
            return wg.lees(kaart)

    def test_standen(self):
        for waarde, stand in ((1, "uit"), (0, "aan"), (None, "standaard")):
            x = self.lees(register(waarde))
            self.assertEqual((x["invoer"], x["uitvoer"], x["volume"], x["microfoon"]), (stand, "standaard", 70, True))

    def test_geen_filter(self):
        """Gert, 30-12: de microfoon van de IC-7300 op 23H2 heeft de keuze niet; afwezig is daar dus niet 'standaard'."""
        fx = "{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},"
        for filters in ({}, {fx + "0": "{x}", fx + "3": "{x}"}, {fx + "5": ""}):
            self.assertEqual(self.lees(register(filters=filters))["invoer"], "geen", filters)
        self.assertEqual(self.lees(register(filters={fx + "5": "{C9453E73-8C5C-4463-9984-AF8BAB2F5447}"}))["invoer"], "standaard")
        self.assertEqual(self.lees(register(1, filters={}))["invoer"], "uit")

    def test_andere_kaart(self):
        x = self.lees(register(1), "USB Audio CODEC")          # lijkt erop, maar is van de andere set
        self.assertEqual((x["invoer"], x["volume"]), (None, None))

    def test_microfoon_uit(self):
        for sleutel in (("HKLM", wg.PRIVACY, "Value"), ("HKCU", wg.PRIVACY + r"\NonPackaged", "Value")):
            self.assertIs(self.lees(register(1, extra={sleutel: "Deny"}))["microfoon"], False)

    def test_fout_breekt_niets(self):
        with mock.patch.object(wg, "apparaat", side_effect=ValueError("x")), mock.patch.object(wg.sys, "platform", "win32"), \
                mock.patch.object(wg, "microfoon_mag", lambda: True), mock.patch("builtins.print"):
            self.assertIsNone(wg.lees(KAART)["invoer"])

    def test_alleen_bekende_schermen(self):
        self.assertFalse(wg.open_scherm("calc.exe"))
        self.assertIsNone(wg.adres("calc.exe"))

    def test_scherm_van_de_kaart(self):
        with mock.patch.object(wg, "apparaat", lambda k, r: "{nu}" if k == KAART else None):
            self.assertEqual(wg.adres("invoer", KAART), "ms-settings:sound-properties?endpointId={0.0.1.00000000}.{nu}")
            self.assertEqual(wg.adres("uitvoer", KAART), "ms-settings:sound-properties?endpointId={0.0.0.00000000}.{nu}")
            self.assertEqual(wg.adres("invoer", "weg"), "ms-settings:sound")

    @unittest.skipUnless(sys.platform == "win32", "echt register en Core Audio")
    def test_echt_windows(self):
        import winreg
        basis = r"Software\AX25Chat-test"
        def zet(pad, naam, soort, waarde):
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, basis + pad) as k:
                winreg.SetValueEx(k, naam, 0, soort, waarde)
        zet(r"\Capture\{nu}", "DeviceState", winreg.REG_DWORD, 1)
        zet(r"\Capture\{nu}\Properties", wg.NAAM, winreg.REG_SZ, KAART)
        zet(r"\Capture\{nu}\FxProperties", wg.SYSFX_UIT, winreg.REG_DWORD, 1)
        with mock.patch.object(wg, "MMDEVICES", basis), mock.patch.object(wg, "_wortel", lambda n: winreg.HKEY_CURRENT_USER):
            self.assertEqual(wg.apparaat(KAART, "invoer"), "{nu}")
            self.assertEqual(wg.verbetering("{nu}", "invoer"), "uit")
            self.assertEqual(wg.verbetering("{weg}", "invoer"), "geen")
        self.assertIsNone(wg.volume("{00000000-0000-0000-0000-000000000000}", "invoer"))      # COM zelf werkt, kaart bestaat niet
        self.assertEqual(set(wg.lees("bestaat niet")), {"invoer", "uitvoer", "volume", "microfoon"})


class TestUitslag(unittest.TestCase):
    R = {"set_naam": "DigiRig", "set_type": "Baofeng UV-5R", "geluidskaart": KAART}

    def html(self, niveau, r=None, **win):
        r, w = r or self.R, dict({"invoer": "uit", "uitvoer": "uit", "volume": 70, "microfoon": True}, **win)
        with mock.patch.object(radio.usb, "WINDOWS", True), mock.patch.object(radio, "mixer", return_value={}), \
                mock.patch.object(radio, "_op_hf", return_value=False), mock.patch.object(wg, "lees", return_value=w):
            s, t = radio.advies_niveau(niveau, r, [niveau] * 3)
            s, t = radio.vat_samen(s, t, r, niveau, 10, 150, 190, w)
            return s, t, radio.html_luister("", (s, t, None, None), r)

    def test_verbetering_aan_dan_geen_volumeadvies(self):
        """Gert, 30-12, DigiRig: met Voice Clarity aan niveau 0, met uit overstuurd."""
        for stand in ("aan", "standaard"):
            for niveau in (0, 170):
                soort, t, h = self.html(niveau, invoer=stand)
                self.assertNotEqual(soort, "ok")
                self.assertIn("Zet eerst Audioverbeteringen uit", t.kop)
                self.assertNotRegex(" ".join(t.stappen), "volume|squelch")
                self.assertNotIn("id='geluidsverbetering'", h)            # niet twee keer
                self.assertIn("data-windows='invoer'", h)

    def test_goed_niveau_mag_door(self):
        soort, t, h = self.html(62, invoer="standaard")
        self.assertEqual((soort, t.kop), ("ok", "Goed: 62"))
        self.assertIn("standaard van Windows", h)                          # het blok erover blijft wel staan

    def test_te_hard_en_te_zacht(self):
        soort, t, h = self.html(170)
        self.assertEqual((soort, t.kop, t.bereik), ("let", "Te hard: 170", "goed is 10 tot 150"))
        self.assertRegex(" ".join(t.stappen), "volumeknop van de set iets terug.*invoervolume in Windows lager.*<b>70</b>")
        self.assertIn("<details><summary>Meer uitleg</summary>", h)
        self.assertIn("invoervolume 70", h)
        soort, t, _ = self.html(2, microfoon=False, volume=100)
        self.assertEqual((soort, t.kop), ("fout", "Bijna geen geluid: 2"))
        self.assertIn("microfoon", t.stappen[0])
        self.assertNotIn("invoervolume", " ".join(t.stappen))              # staat al op 100

    def test_geen_filter_geen_melding(self):
        soort, t, h = self.html(62, invoer="geen", uitvoer="geen")
        self.assertEqual(soort, "ok")
        self.assertNotIn("zet Audioverbeteringen uit", h)
        _, t, h = self.html(170, invoer="geen", uitvoer="geen")
        self.assertEqual(t.kop, "Te hard: 170")
        self.assertRegex(" ".join(t.stappen), "invoervolume in Windows lager.*Zie je in Windows")
        self.assertNotIn("melding let' id='geluidsverbetering'", h)

    def test_niet_te_lezen(self):
        _, t, _ = self.html(170, invoer=None, uitvoer=None, volume=None, microfoon=None)
        self.assertIn("moeten uit staan", t.stappen[0])
        self.assertNotIn("Dat staat nu op", " ".join(t.stappen))

    def test_uitvoer_nog_aan(self):
        self.assertIn("bij <b>Uitvoer</b> staan Audioverbeteringen nog niet uit", self.html(62, uitvoer="aan")[2])

    def zoek(self, standen, kaarten):
        with mock.patch.object(radio.usb, "WINDOWS", True), \
                mock.patch.object(wg, "lees", side_effect=lambda k: dict({"invoer": None, "uitvoer": None, "volume": None, "microfoon": None},
                                                                          **standen.get(k, {}))):
            return radio.html_verbetering(kaarten)

    def test_zoek_mijn_set_volgt_de_stand(self):
        """Gert, 31-12: bij Zoek mijn set bleef de waarschuwing staan, ook met Voice Clarity uit."""
        uit, aan = {"invoer": "uit", "uitvoer": "uit"}, {"invoer": "standaard", "uitvoer": "standaard"}
        waarschuwing = "zet Audioverbeteringen uit"
        self.assertNotIn(waarschuwing, self.zoek({"A": uit}, ["A"]))
        self.assertIn("Audioverbeteringen uit ✓", self.zoek({"A": uit}, ["A"]))
        self.assertIn("standaard van Windows", self.zoek({"A": aan}, ["A"]))
        self.assertIn("<i>B</i>", self.zoek({"A": uit, "B": aan}, ["A", "B"]))       # de set waar het nog aan staat
        twee = self.zoek({"A": uit, "B": uit}, ["A", "B", "A", ""])
        self.assertEqual(twee.count("Audioverbeteringen uit ✓"), 2)
        self.assertIn("<i>A</i>", twee)
        self.assertIn(waarschuwing, self.zoek({}, []))                               # nog niets bekend: algemeen
        self.assertIn(waarschuwing, self.zoek({}, ["A"]))                            # niet te lezen

    def test_setpagina_windows_geen_nederlands(self):
        """De Windows-teksten en het voorstel uit een setprofiel zijn ook vertaald."""
        v = {"set_naam": "Icom IC-9700", "geluidskaart": "A", "ptt_methode": "CAT", "cat_poort": "COM3", "cat_model": 3081,
             "cat_baud": 115200, "modem": "auto", "ptt_poort": "", "_uitleg": ""}
        p = {"status": "goedgekeurd", "werkt": 3, "id": 1}
        for t in ("en", "de"):
            with mock.patch.object(radio.usb, "WINDOWS", True), mock.patch.object(radio, "mixer", return_value={}), \
                    mock.patch("ax25chat_taal.NU", t), mock.patch.object(radio, "lees_zoeklog", return_value=""), \
                    mock.patch.object(radio.setprofielen, "beste", return_value=(p, None)):
                w = dict(v)
                radio._pas_setprofiel_toe(w, {"poorten": []}, "COM3", 3081, 115200, "")
                h = radio.html_setpagina("", voorstellen=radio.html_voorstellen([w], [], ""), kaarten=["A"])
            for nl in ("goedgekeurd", "bevestigd", "openen", "Audioverbeteringen", "geluidskaart ", "Andere sets", "je set"):
                self.assertNotIn(nl, h, h[max(0, h.find(nl) - 150):][:250])

    def test_linux(self):
        with mock.patch.object(radio.usb, "WINDOWS", False), \
                mock.patch.object(radio, "mixer", return_value={"ontvang": ("Mic", 90)}), mock.patch.object(radio, "_op_hf", return_value=False):
            s, t = radio.vat_samen(*radio.advies_luister(100, 0, self.R), self.R, 100, 20, 80, 99)
            h = radio.html_luister("", (s, t, 100, 0), self.R)
        self.assertEqual((s, t.kop, t.bereik), ("let", "Overstuurd: 100%", "goed is 20 tot 80%"))
        self.assertIn("schuif Ontvangstniveau hieronder lager", h)
        self.assertNotIn("Windows", " ".join(t.stappen))
        self.assertNotIn("data-windows", h)

    def test_niets_gemeten(self):
        s, t = radio.vat_samen("fout", "Direwolf draait niet.", {}, None, 10, 150, 190, {})
        self.assertEqual((s, t.kop, str(t)), ("fout", "", "Direwolf draait niet."))

    def test_vinkje_blijft_na_gelukte_ptt_test(self):
        for uitslag, blijft in ((None, False), ((False, "x"), False), ((True, "x"), True)):
            self.assertEqual("required checked>" in radio.html_ptt("", {}, uitslag), blijft)


if __name__ == "__main__":
    unittest.main()
