#!/usr/bin/env python3
"""
De zoekcode van RigReady overnemen in AX25Chat (alleen voor de makers).

    python3 installatie/rigready_overnemen.py <map met de git-kopie van rigready>

Kopieert deze bestanden ongewijzigd naar gemeenschappelijk/ en schrijft in rigready-kopie.json welke versie het is.
tests/test_zoek.py controleert dat niemand de kopie los aanpast.
"""

import hashlib
import json
import os
import subprocess
import sys

BESTANDEN = ["rig_cat.py", "rig_https.py", "rig_system.py", "rig_usb.py"]
DOEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gemeenschappelijk")


def main(bron):
    git = lambda *a: subprocess.run(["git", "-C", bron, *a], capture_output=True, text=True, check=True).stdout.strip()
    if git("status", "--porcelain", "common"):
        return "RigReady heeft wijzigingen die nog niet vastgelegd zijn (git commit)."
    sommen = {}
    for naam in BESTANDEN:
        with open(os.path.join(bron, "common", naam), encoding="utf-8") as f:
            tekst = f.read()
        with open(os.path.join(DOEL, naam), "w", encoding="utf-8", newline="\n") as f:
            f.write(tekst)
        sommen[naam] = hashlib.sha256(tekst.encode()).hexdigest()
    with open(os.path.join(bron, "install", "version.txt"), encoding="utf-8") as f:
        versie = f.read().strip()
    with open(os.path.join(DOEL, "rigready-kopie.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"bron": "https://github.com/ieddev/rigready", "versie": versie, "commit": git("rev-parse", "--short=7", "HEAD"),
                   "sha256": sommen}, f, indent=2)
        f.write("\n")
    print(f"RigReady {versie} overgenomen.")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else __doc__)
