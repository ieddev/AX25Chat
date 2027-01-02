"""
FT-991A (en andere Yaesu newcat) op HF: Hamlib zet de set met doorlaat 0 in DATA-USB op het smalle 500 Hz-filter
(NARROW). AX25Chat vraagt daar 3000 Hz; andere sets en FM houden doorlaat 0.
"""
import os
import sys
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))

import ax25chat_rig as rig  # noqa: E402


class Set:
    def __init__(self):
        self.mode, self.cmds = "FM", []

    def __call__(self, cmd, timeout=None):
        self.cmds.append(cmd)
        if cmd.startswith("M "):
            self.mode = cmd.split()[1]
            return True, ["RPRT 0"]
        if cmd == "m":
            return True, [f"Mode: {self.mode}", "Passband: 3000"]
        return True, ["RPRT 0"]


class TestDoorlaat(unittest.TestCase):
    def zet(self, model, mode):
        nep = Set()
        with mock.patch.object(rig, "opdracht", nep), mock.patch.object(rig.time, "sleep"):
            ok, nu, _ = rig.zet_mode({"cat_model": model}, mode)
        self.assertTrue(ok)
        return [c for c in nep.cmds if c.startswith("M ")]

    def test_ft991_hf_breed(self):
        self.assertEqual(self.zet(1035, "PKTUSB"), ["M PKTUSB 3000"])
        self.assertEqual(self.zet(1037, "PKTLSB"), ["M PKTLSB 3000"])

    def test_ft991_fm_ongewijzigd(self):
        self.assertEqual(self.zet(1035, "PKTFM"), ["M PKTFM 0"])

    def test_icom_ongewijzigd(self):
        self.assertEqual(self.zet(3073, "PKTUSB"), ["M PKTUSB 0"])


if __name__ == "__main__":
    unittest.main()
