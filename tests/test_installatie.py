"""De installatiescripts in drie talen, met nagemaakte sudo, apt en git (er wordt niets echt geïnstalleerd).
python3 -m unittest tests.test_installatie"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

WORTEL = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
LINUX = os.path.join(WORTEL, "installatie", "linux", "installeer.sh")
PI = os.path.join(WORTEL, "installeer.sh")
ISS = os.path.join(WORTEL, "installatie", "windows", "ax25chat.iss")
NEDERLANDS = re.compile(r"\b(het|een|voor|naar|niet|bijwerken|ophalen|wachtwoord|geluidskaart|Klaar|Diensten|roepnaam|versie)\b")


@unittest.skipIf(sys.platform == "win32" or not shutil.which("bash"), "alleen Linux")
class TestScripts(unittest.TestCase):
    def setUp(self):
        self.map = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.map, True)
        self.bin, self.thuis = os.path.join(self.map, "bin"), os.path.join(self.map, "thuis")
        os.makedirs(self.bin)
        os.makedirs(self.thuis)
        # id -u: geen root; id -nG: geen groepen, zodat ook die melding komt. tee vangt sudo's invoer op.
        for naam, inhoud in {"sudo": 'case "$*" in *webkit*) exit 1;; *tee*) cat >/dev/null;; esac; exit 0',
                             "id": 'case "$1" in -u) echo 1000;; -un) echo tester;; *) echo tester;; esac',
                             "git": 'case "$*" in *log*) echo "abc1234 2026-12-31";; *clone*) mkdir -p "${@: -1}";; esac',
                             "apt-get": "exit 0", "clear": "exit 0", "nmcli": "exit 0", "systemctl": "exit 1"}.items():
            pad = os.path.join(self.bin, naam)
            with open(pad, "w") as f:
                f.write(f"#!/bin/bash\n{inhoud}\n")
            os.chmod(pad, 0o755)

    def draai(self, script, invoer="", **omgeving):
        env = {"PATH": self.bin + ":" + os.environ["PATH"], "HOME": self.thuis, "USER": "tester", **omgeving}
        r = subprocess.run(["bash", script], input=invoer, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def test_linux(self):
        for lang, moet in (("nl_NL.UTF-8", "is geïnstalleerd"), ("de_DE.UTF-8", "ist installiert"),
                           ("en_GB.UTF-8", "has been installed"), ("fr_FR.UTF-8", "has been installed")):
            uit = self.draai(LINUX, LANG=lang)
            self.assertIn(moet, uit)
            if not lang.startswith("nl"):
                self.assertIsNone(NEDERLANDS.search(uit), uit)

    def test_linux_gekozen_taal_wint(self):
        d = os.path.join(self.thuis, ".local/share/ax25chat")
        os.makedirs(d)
        with open(os.path.join(d, "station.json"), "w") as f:
            f.write("{}")
        self.assertIn("is geïnstalleerd", self.draai(LINUX, LANG="en_GB.UTF-8"))      # gebruikte AX25Chat al
        with open(os.path.join(d, "taal.json"), "w") as f:
            json.dump({"taal": "de"}, f)
        self.assertIn("ist installiert", self.draai(LINUX, LANG="en_GB.UTF-8"))

    def test_pi(self):
        doel = os.path.join(self.thuis, "ax25chat")
        bron = os.path.join(self.thuis, "ax25chat-bron")
        negeer = shutil.ignore_patterns("*.json.tmp", "__pycache__", "logboek", "tegels", "station.json", "direwolf.conf",
                                        "web_wachtwoord.json", "taal.json")
        for d in ("gemeenschappelijk", "chat"):
            shutil.copytree(os.path.join(WORTEL, d), os.path.join(bron, d), ignore=negeer)
        for keus, taal, moet in (("2", "en", "Now restart the Pi"), ("3", "de", "Starte den Pi jetzt neu"),
                                 ("", "nl", "Herstart nu de Pi")):
            shutil.rmtree(doel, True)
            os.makedirs(doel)
            with open(os.path.join(doel, "web_wachtwoord.json"), "w") as f:
                f.write("{}")
            uit = self.draai(PI, f"{keus}\npd3pam-7\ngeheim-genoeg\n", AX25CHAT_UIT_BRON="1", LANG="en_GB.UTF-8")
            self.assertIn(moet, uit)
            with open(os.path.join(doel, "taal.json")) as f:
                self.assertEqual(json.load(f), {"taal": taal})
            if taal != "nl":
                self.assertIsNone(NEDERLANDS.search(uit.replace("ax25chat-bijwerken", "")), uit)
            # Bijwerken: geen vragen, zelfde taal
            uit = self.draai(PI, AX25CHAT_UIT_BRON="1", LANG="en_GB.UTF-8")
            self.assertIn({"en": "Updated to", "de": "Aktualisiert auf", "nl": "Bijgewerkt naar"}[taal], uit)


class TestWindows(unittest.TestCase):
    def test_teksten_in_elke_taal(self):
        """Pictogrammen, vinkje en startknop: elke {cm:...} bestaat in elke taal, en de code is zuiver ASCII."""
        with open(ISS, "rb") as f:
            s = f.read().decode("ascii")
        talen = re.findall(r'^Name: "(\w+)"; MessagesFile', s, re.M)
        self.assertEqual(sorted(talen), ["de", "en", "nl"])
        for sleutel in set(re.findall(r"\{cm:(\w+)\}", s)):
            for t in talen:
                self.assertRegex(s, rf"(?m)^{t}\.{sleutel}=\S")
        for sleutel in ("InBrowser", "Verwijderen"):            # snelkoppelingen in een andere taal opruimen
            for naam in re.findall(rf"(?m)^\w+\.{sleutel}=(.+?)\r?$", s):
                self.assertIn(f'Type: files; Name: "{{group}}\\{naam}.lnk"', s)


if __name__ == "__main__":
    unittest.main()
