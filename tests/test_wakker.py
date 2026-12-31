"""
Tests voor ax25chat_wakker.py: de PC (laptop) wakker houden zolang AX25Chat draait. Met een nep-systemd-inhibit.

    python3 -m unittest discover -s tests
"""

import importlib
import json
import os
import stat
import sys
import tempfile
import time
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("AX25CHAT_TAAL", "nl")
sys.path.insert(0, os.path.join(HIER, "..", "gemeenschappelijk"))

NEP = """#!/bin/sh
echo "$@" >> "{log}"
case "$1" in
  *handle-lid-switch*) if [ -n "$NEP_WEIGER_DEKLEP" ]; then echo "Failed to inhibit: Access denied" >&2; exit 1; fi;;
esac
if [ -n "$NEP_WEIGER_ALLES" ]; then echo "Failed to connect to bus: No such file or directory" >&2; exit 1; fi
exec cat
"""


@unittest.skipIf(sys.platform == "win32", "nep-systemd-inhibit is een shellscript")
class TestWakker(unittest.TestCase):
    def setUp(self):
        self.map = tempfile.mkdtemp(prefix="ax25chat-wakker-")
        self.log = os.path.join(self.map, "inhibit.log")
        nep = os.path.join(self.map, "systemd-inhibit")
        with open(nep, "w") as f:
            f.write(NEP.format(log=self.log))
        os.chmod(nep, os.stat(nep).st_mode | stat.S_IEXEC)
        self.env = {"AX25CHAT_MAP": self.map, "AX25CHAT_SOORT": "pc", "AX25CHAT_INHIBIT": nep, "AX25CHAT_WAKKER": "1"}
        self.oud = {k: os.environ.get(k) for k in list(self.env) + ["NEP_WEIGER_DEKLEP", "NEP_WEIGER_ALLES"]}
        os.environ.update(self.env)
        import ax25chat_systeem
        importlib.reload(ax25chat_systeem)
        import ax25chat_wakker
        self.w = importlib.reload(ax25chat_wakker)

    def tearDown(self):
        self.w.stop()
        for k, v in self.oud.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_standaard_aan_met_deklep(self):
        self.assertTrue(self.w.aan())                      # zonder wakker.json: aan
        s = self.w.start()
        self.assertEqual(s, {"actief": True, "deklep": True, "fout": ""})
        with open(self.log) as f:
            regel = f.read()
        self.assertIn("--what=sleep:handle-lid-switch", regel)
        self.assertIn("--mode=block", regel)
        self.assertNotIn("idle", regel)                    # scherm mag uit
        self.assertIn("dichtklappen mag", self.w.html_sectie(""))
        p = self.w._stand["proc"]
        self.w.stop()
        self.assertIsNotNone(p.poll())                     # blok weg
        self.assertFalse(self.w.stand()["actief"])

    def test_deklep_geweigerd_dan_alleen_sleep(self):
        os.environ["NEP_WEIGER_DEKLEP"] = "1"
        s = self.w.start()
        self.assertTrue(s["actief"])
        self.assertFalse(s["deklep"])
        self.assertIn("Access denied", s["fout"])
        html = self.w.html_sectie("")
        self.assertIn("alleen tegen slaapstand", html)
        self.assertIn("HandleLidSwitch=ignore", html)

    def test_lukt_niet(self):
        os.environ["NEP_WEIGER_ALLES"] = "1"
        s = self.w.start()
        self.assertFalse(s["actief"])
        self.assertIn("Failed to connect to bus", s["fout"])
        self.assertIn("Lukt niet", self.w.html_sectie(""))
        self.assertTrue(self.w.actie({"actie": "aan"}).startswith("fout:"))

    def test_uit_en_aan(self):
        self.w.start()
        self.assertTrue(self.w.actie({"actie": "uit"}).startswith("ok:Uit"))
        with open(os.path.join(self.map, "wakker.json")) as f:
            self.assertFalse(json.load(f)["aan"])
        self.assertFalse(self.w.stand()["actief"])
        self.assertFalse(self.w.start()["actief"])         # uit blijft uit na herstart
        self.assertIn("Wakker houden</button>", self.w.html_sectie(""))
        self.assertTrue(self.w.actie({"actie": "aan"}).startswith("ok:Aan"))
        self.assertTrue(self.w.stand()["actief"])

    def test_blok_weg_als_ax25chat_stopt(self):
        """Stopt AX25Chat zonder opruimen (crash), dan gaat de pijp dicht en stopt het blok vanzelf."""
        import subprocess
        code = ("import ax25chat_wakker as w, os; w.start(); print(w._stand['proc'].pid, flush=True); os._exit(0)")
        uit = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=20,
                             env=dict(os.environ, PYTHONPATH=os.path.join(HIER, "..", "gemeenschappelijk")))
        pid = int(uit.stdout.split()[0])
        eind = time.time() + 5
        while time.time() < eind:
            try:
                os.kill(pid, 0)
            except OSError:
                break
            time.sleep(0.1)
        else:
            self.fail("systemd-inhibit bleef draaien na het stoppen van AX25Chat")

    def test_pi_doet_niets(self):
        os.environ["AX25CHAT_SOORT"] = "pi"
        import ax25chat_systeem
        importlib.reload(ax25chat_systeem)
        w = importlib.reload(self.w)
        self.assertFalse(w.start()["actief"])
        self.assertFalse(os.path.exists(self.log))
        os.environ["AX25CHAT_SOORT"] = "pc"
        importlib.reload(ax25chat_systeem)
        self.w = importlib.reload(w)


if __name__ == "__main__":
    unittest.main()
