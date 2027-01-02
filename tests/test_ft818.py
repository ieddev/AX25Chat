"""
FT-817/818 (via de SCU-17): de PKT-mode. Hamlib zet PKT met 'M PKTFM'; de set geeft vlak daarna nog even de oude mode
terug. AX25Chat mag dan niet concluderen dat PKT niet kan en de set op FM zetten (Gert, FT-818, 10-12-2026).

    python3 -m unittest tests.test_ft818
"""
import os
import sys
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))

import ax25chat_rig as rig  # noqa: E402


class TrageSet:
    """Nagebootste rigctld: na 'M x' geeft 'm' nog `traag` keer de oude mode."""

    def __init__(self, traag=2, kan_pkt=True):
        self.mode, self.oud, self.traag, self.kan_pkt, self.gezet = "FM", "FM", traag, kan_pkt, []

    def __call__(self, cmd, timeout=None):
        if cmd.startswith("M "):
            m = cmd.split()[1]
            if m == "PKTFM" and not self.kan_pkt:
                return False, ["RPRT -1"]
            self.oud, self.mode, self.wacht = self.mode, m, self.traag
            self.gezet.append(m)
            return True, ["RPRT 0"]
        if cmd == "m":
            if getattr(self, "wacht", 0):
                self.wacht -= 1
                return True, [f"Mode: {self.oud}", "Passband: 12000"]
            return True, [f"Mode: {self.mode}", "Passband: 12000"]
        if cmd == "t":
            return True, ["PTT: 0"]
        return True, ["RPRT 0"]


class TestFt818(unittest.TestCase):
    def setUp(self):
        rig._GEEN_DATAMODE.clear()

    def test_pkt_na_even_wachten(self):
        nep = TrageSet(traag=2)
        with mock.patch.object(rig, "opdracht", nep), mock.patch.object(rig.time, "sleep"):
            ok, nu, fout = rig.zet_mode({"cat_model": 1041}, "PKTFM")
        self.assertTrue(ok, (nu, fout))
        self.assertEqual(nu, "PKTFM")
        self.assertEqual(nep.gezet, ["PKTFM"])

    def test_geen_terugval_naar_fm(self):
        """Zelfs als PKT echt niet lukt: een FT-818 niet op FM zetten (daar werkt packet via de datapoort niet)."""
        nep = TrageSet(traag=0, kan_pkt=False)
        r = {"ptt_methode": "CAT", "cat_model": 1041, "cat_poort": "/dev/x"}
        with mock.patch.object(rig, "opdracht", nep), mock.patch.object(rig.time, "sleep"), \
                mock.patch.object(rig, "doelmode", return_value="PKTFM"):
            meld = rig.zet_set(r, freq=0)
        self.assertNotIn("FM", nep.gezet)
        self.assertNotIn(1041, rig._GEEN_DATAMODE)
        self.assertTrue(any("FM-D" in m for m in meld), meld)

    def test_andere_set_valt_wel_terug(self):
        nep = TrageSet(traag=0, kan_pkt=False)
        r = {"ptt_methode": "CAT", "cat_model": 9999, "cat_poort": "/dev/x"}
        with mock.patch.object(rig, "opdracht", nep), mock.patch.object(rig.time, "sleep"), \
                mock.patch.object(rig, "doelmode", return_value="PKTFM"):
            rig.zet_set(r, freq=0)
        self.assertEqual(nep.gezet, ["FM"])
        self.assertIn(9999, rig._GEEN_DATAMODE)

    def test_mode_uit_het_profiel(self):
        """cat_mode 'FM' (uit een setprofiel: set zonder datamode) telt op 2 m; anders automatisch FM-D / USB-D."""
        with mock.patch.object(rig, "instelling", return_value=None), mock.patch.object(rig, "_lees", return_value={}):
            self.assertEqual(rig.doelmode({"cat_mode": "FM"}, 144900000), "FM")
            self.assertEqual(rig.doelmode({"cat_mode": "FM"}, 10147600), "PKTUSB")
            self.assertEqual(rig.doelmode({"cat_mode": "PKTFM"}, 144900000), "PKTFM")


if __name__ == "__main__":
    unittest.main()
