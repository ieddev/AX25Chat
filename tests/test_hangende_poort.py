"""Een poort waarop rigctl blijft hangen mag Zoek mijn set niet ophouden."""

import os
import subprocess
import sys
import time
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))

import ax25chat_rig as rig  # noqa: E402

systeem = rig.systeem


class TestDraai(unittest.TestCase):
    def test_antwoord_invoer_en_tijd_op(self):
        r = systeem.draai([sys.executable, "-c", "import sys; print(input()); sys.exit(3)"], invoer="hallo\n")
        self.assertEqual((r.stdout.strip(), r.returncode), ("hallo", 3))
        with self.assertRaises(subprocess.TimeoutExpired) as gevangen:
            systeem.draai([sys.executable, "-c", "import time; time.sleep(30)"], timeout=.5)
        self.assertNotIsInstance(gevangen.exception, systeem.Hangt)
        self.assertRaises(OSError, systeem.draai, ["bestaat-echt-niet"])

    def test_niet_te_stoppen(self):
        proces = mock.Mock(pid=-5)
        proces.communicate.side_effect = subprocess.TimeoutExpired("rigctl", 1)
        proces.poll.return_value = None
        self.addCleanup(systeem._HANGEND.clear)
        with mock.patch.object(systeem.subprocess, "Popen", return_value=proces), self.assertRaises(systeem.Hangt):
            systeem.draai(["rigctl"], timeout=1)
        proces.kill.assert_called_once()
        self.assertIn(-5, systeem.eigen_pids())

    def test_poort_openen_blijft_hangen(self):
        begin = time.time()
        self.assertEqual(systeem._binnen_tijd(lambda: time.sleep(3), .1, "vrij"), "vrij")
        self.assertLess(time.time() - begin, 2)
        self.assertEqual(systeem._binnen_tijd(lambda: "bezet", 5, "vrij"), "bezet")


class TestZoek(unittest.TestCase):
    def zoek(self, antwoord):
        self.geprobeerd = []

        def draai(cmd, **_):
            self.geprobeerd.append(cmd[cmd.index("-r") + 1])
            return antwoord(self.geprobeerd[-1])
        namen = {"COM4": "usb-Iets-if00-port0", "COM6": "usb-Silicon_Labs_CP2105_X-if00-port0"}
        with mock.patch.object(rig.usb, "naam", lambda p: namen[p]), mock.patch.object(rig, "_bezet", return_value=None), \
                mock.patch.object(rig, "_setprofielen", return_value=(None, None)), \
                mock.patch.object(rig, "hamlib_kent", return_value=True), mock.patch.object(systeem, "draai", draai):
            return rig.zoek([("COM4", "serieel"), ("COM6", "yaesu")])

    SET = subprocess.CompletedProcess([], 0, "7074000\nID0462\n", "")

    def test_herkende_set_eerst(self):
        self.zoek(lambda poort: self.SET)
        self.assertEqual(self.geprobeerd[0], "COM6")

    def test_hangende_poort_overslaan(self):
        proces = mock.Mock()
        proces.poll.return_value = None
        self.addCleanup(rig._HANGT.clear)

        def antwoord(poort):
            if poort == "COM4":
                raise systeem.Hangt("rigctl", 4, proces)
            return self.SET
        for keer in (1, 0):                               # de tweede keer zoeken start er geen rigctl bij
            gevonden, meld = self.zoek(antwoord)
            self.assertEqual([g[:2] for g in gevonden], [("COM6", 1037)])
            self.assertEqual((len(meld), self.geprobeerd.count("COM4")), (1, keer))
            self.assertTrue(meld[0].startswith("COM4 reageert niet"))
        proces.poll.return_value = 1                      # losgetrokken: de driver liet los
        self.assertEqual(self.zoek(lambda poort: self.SET)[1], [])
        self.assertIn("COM4", self.geprobeerd)


if __name__ == "__main__":
    unittest.main()
