"""Klok van de Pi gelijkzetten met de telefoon (gemeenschappelijk/ax25chat_klok.py)."""
import os
import stat
import sys
import tempfile
import time
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path[:0] = [os.path.join(HIER, "..", "gemeenschappelijk"), os.path.join(HIER, "..", "chat")]
import ax25chat_klok as klok  # noqa: E402
import ax25chat_systeem as systeem  # noqa: E402


class TestKlok(unittest.TestCase):
    def setUp(self):
        self.map = tempfile.mkdtemp()
        self.log = os.path.join(self.map, "aanroep")
        self.script = os.path.join(self.map, "klok.sh")
        with open(self.script, "w") as f:
            f.write(f'#!/bin/sh\necho "$@" > {self.log}\necho gezet\n')
        os.chmod(self.script, stat.S_IRWXU)
        self.sudo = os.path.join(self.map, "sudo")
        with open(self.sudo, "w") as f:
            f.write('#!/bin/sh\n[ "$1" = -n ] && shift\nexec "$@"\n')
        os.chmod(self.sudo, stat.S_IRWXU)
        self.ntp = os.path.join(self.map, "timedatectl")
        self.zet_ntp("no")
        self.oud = (klok.SCRIPT, klok.TIMEDATECTL, systeem.SUDO, systeem.IS_PI)
        klok.SCRIPT, klok.TIMEDATECTL, systeem.SUDO, systeem.IS_PI = self.script, self.ntp, self.sudo, True
        klok._ntp.update(tijd=0, ja=False)
        klok.STAND.update(gezet=0, verschil=0, bron="", fout="")

    def tearDown(self):
        klok.SCRIPT, klok.TIMEDATECTL, systeem.SUDO, systeem.IS_PI = self.oud

    def zet_ntp(self, waarde):
        with open(self.ntp, "w") as f:
            f.write(f"#!/bin/sh\necho {waarde}\n")
        os.chmod(self.ntp, stat.S_IRWXU)
        klok._ntp.update(tijd=0, ja=False)

    def test_zet_bij_grote_afwijking(self):
        t = time.time() + 3 * 86400
        uit = klok.van_telefoon(t * 1000, "app")
        self.assertTrue(uit["gezet"])
        with open(self.log) as f:
            self.assertEqual(int(f.read().split()[-1]), int(round(t)))
        self.assertIn("gelijkgezet met de app", klok.beschrijving()[1])

    def test_kleine_afwijking_niets(self):
        uit = klok.van_telefoon((time.time() + 5) * 1000)
        self.assertEqual(uit["reden"], "klopt")
        self.assertFalse(os.path.exists(self.log))

    def test_ntp_gaat_voor(self):
        self.zet_ntp("yes")
        uit = klok.van_telefoon((time.time() + 86400) * 1000)
        self.assertEqual(uit["reden"], "ntp")
        self.assertFalse(os.path.exists(self.log))
        self.assertIn("internettijd", klok.beschrijving()[1])

    def test_ongeldig(self):
        for ms in (None, "abc", 1000, 5e12):
            self.assertEqual(klok.van_telefoon(ms)["reden"], "ongeldig")
        self.assertFalse(os.path.exists(self.log))

    def test_pc_raakt_klok_niet(self):
        systeem.IS_PI = False
        self.assertEqual(klok.van_telefoon((time.time() + 86400) * 1000)["reden"], "pc")
        self.assertFalse(os.path.exists(self.log))

    def test_script_fout(self):
        with open(self.script, "w") as f:
            f.write("#!/bin/sh\necho kapot >&2\nexit 1\n")
        uit = klok.van_telefoon((time.time() + 86400) * 1000)
        self.assertFalse(uit["gezet"])
        self.assertIn("kapot", uit["fout"])
        self.assertIn("mislukt", klok.beschrijving()[1])


class TestKlokScript(unittest.TestCase):
    SCRIPT = os.path.join(HIER, "..", "gemeenschappelijk", "diensten", "ax25chat-klok.sh")

    def run_script(self, arg):
        import subprocess
        return subprocess.run(["sh", self.SCRIPT, arg], capture_output=True, text=True)

    def test_weigert_rommel(self):
        for arg in ("", "12abc", "-5", "1700000000", "99999999999", "1; rm -rf /"):
            self.assertEqual(self.run_script(arg).returncode, 2, arg)


if __name__ == "__main__":
    unittest.main()
