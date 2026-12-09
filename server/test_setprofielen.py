"""Test van de setprofielen-API tegen een draaiende WordPress met de plugin (vers geactiveerd, met de startvulling).

    python3 server/test_setprofielen.py http://127.0.0.1:8099/?rest_route=/setprofielen/v1

Niet voor de echte site: de test stuurt nepmeldingen (en loopt tegen de daglimiet aan).
"""
import json
import sys
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid

API = sys.argv.pop(1) if len(sys.argv) > 1 else ""


def url(pad, **params):
    sep = "&" if "?" in API else "?"
    return API + pad + (sep + urllib.parse.urlencode(params, doseq=True) if params else "")


def haal(pad, kop=None, **params):
    req = urllib.request.Request(url(pad, **params), headers=kop or {})
    try:
        with urllib.request.urlopen(req) as r:
            tekst = r.read().decode()
            return r.status, dict(r.headers), json.loads(tekst) if tekst else None
    except urllib.error.HTTPError as f:
        tekst = f.read().decode()
        return f.code, dict(f.headers), json.loads(tekst) if tekst else None


def meld(**velden):
    body = {"installatie": uuid.uuid4().hex, "programma": "AX25Chat", "versie": "win-v0.31", "platform": "windows",
            "hamlib": "4.7.2", "usb": "10c4:ea70 Silicon Labs CP2105 Dual USB to UART Bridge Controller",
            "yaesu_id": "0462", "uitkomst": "werkt",
            "profiel": {"cat_model": 1037, "cat_baud": 38400, "cat_handshake": "", "ptt_methode": "CAT",
                        "cat_mode": "PKTUSB", "modem": "300", "txdelay_ms": 300, "geluid": "USB Audio CODEC"}}
    body.update(velden)
    req = urllib.request.Request(url("/melding"), data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as f:
        return f.code, json.loads(f.read().decode())


@unittest.skipUnless(API, "geef het adres van de API mee")
class TestSetprofielen(unittest.TestCase):
    def test_1_alle_en_etag(self):
        st, kop, data = haal("/alle")
        self.assertEqual(st, 200)
        self.assertEqual(data["formaat"], 1)
        modellen = {s["model"]: s for s in data["sets"]}
        self.assertIn("IC-9700", modellen)
        self.assertEqual(len(modellen["IC-9700"]["profielen"]), 2)
        self.assertEqual(modellen["FT-991 / FT-991A"]["yaesu_id"], ["0570", "0670"])
        self.assertEqual(modellen["FTX-1"]["profielen"], [], "een nieuw profiel hoort niet in /alle")
        etag = kop.get("ETag") or kop.get("Etag")
        st, _, data = haal("/alle", {"If-None-Match": etag})
        self.assertEqual(st, 304)

    def test_2_profielen_icom(self):
        usb = "10c4:ea60 Silicon Labs CP2102N USB to UART Bridge Controller IC-9700 12001234 A"
        st, _, data = haal("/profielen", usb=usb, platform="pi")
        self.assertEqual(st, 200)
        self.assertEqual([p["set"]["model"] for p in data["profielen"]], ["IC-9700"])
        st, _, data = haal("/profielen", usb=usb, platform="windows")
        self.assertEqual([p["ptt_methode"] for p in data["profielen"]], ["RTS", "CAT"], "eigen platform eerst")
        # Een IC-7300 krijgt niet de IC-9700
        st, _, data = haal("/profielen", usb="10c4:ea60 IC-7300 03001234")
        self.assertEqual({p["set"]["model"] for p in data["profielen"]}, {"IC-7300"})

    def test_3_profielen_yaesu(self):
        cp = "10c4:ea70 Silicon Labs CP2105 Dual USB to UART Bridge Controller"
        st, _, data = haal("/profielen", usb=cp, platform="windows")
        self.assertEqual([p["set"]["model"] for p in data["profielen"]], ["FT-991 / FT-991A"])
        self.assertIn("FTDX3000", [s["model"] for s in data["sets_zonder_profiel"]])
        st, _, data = haal("/profielen", usb=cp, platform="windows", ook_nieuw=1, hamlib="4.7.2")
        self.assertIn("FTX-1", [p["set"]["model"] for p in data["profielen"]])
        st, _, data = haal("/profielen", usb=cp, platform="linux", ook_nieuw=1, hamlib="4.5.5")
        self.assertNotIn("FTX-1", [p["set"]["model"] for p in data["profielen"]], "Hamlib 4.5 kent de FTX-1 niet")
        st, _, data = haal("/profielen", usb=cp, yaesu_id="0462")
        self.assertEqual(data["profielen"], [])
        self.assertEqual([s["model"] for s in data["sets_zonder_profiel"]], ["FTDX3000"])
        st, _, data = haal("/profielen")
        self.assertEqual(st, 400)

    def test_4_sets(self):
        st, _, data = haal("/sets")
        self.assertGreaterEqual(len(data["sets"]), 20)

    def test_5_melding_wordt_bevestigd(self):
        inst = uuid.uuid4().hex
        st, a = meld(installatie=inst)
        self.assertEqual((st, a["status"]), (200, "nieuw"))
        st, b = meld(installatie=inst)                         # zelfde station: telt niet dubbel
        self.assertEqual((b["profiel_id"], b["status"]), (a["profiel_id"], "nieuw"))
        st, c = meld()                                         # tweede station
        self.assertEqual((c["profiel_id"], c["status"]), (a["profiel_id"], "bevestigd"))
        st, _, data = haal("/profielen", usb="10c4:ea70 CP2105", yaesu_id="0462", platform="windows")
        p = data["profielen"][0]
        self.assertEqual((p["set"]["model"], p["cat_baud"], p["werkt"]), ("FTDX3000", 38400, 2))
        st, d = meld(installatie=inst, uitkomst="mislukt")     # stem veranderd
        st, _, data = haal("/profielen", yaesu_id="0462", platform="windows")
        self.assertEqual((data["profielen"][0]["werkt"], data["profielen"][0]["mislukt"]), (1, 1))

    def test_6_onbekende_set(self):
        st, a = meld(yaesu_id="", usb="0403:6001 FTDI FT232R USB UART",
                     profiel={"cat_model": 2048, "cat_baud": 9600, "ptt_methode": "CAT"})
        self.assertEqual((st, a["status"]), (200, "nieuw"))
        st, _, data = haal("/sets")
        self.assertNotIn(2048, [s["hamlib_model"] for s in data["sets"]], "automatisch gemaakte set nog niet in /sets")

    def test_7_foute_meldingen(self):
        for velden, woord in [({"installatie": "x"}, "installatie"), ({"programma": "Spam"}, "programma"),
                              ({"uitkomst": "ja"}, "uitkomst"), ({"platform": "mac"}, "platform"),
                              ({"profiel": {"cat_model": 1037, "cat_baud": 1234}}, "cat_baud"),
                              ({"profiel": {"cat_model": 0, "cat_baud": 4800}}, "cat_model"),
                              ({"profiel": {"cat_model": 1037, "cat_baud": 4800, "ptt_methode": "X"}}, "ptt")]:
            st, a = meld(**velden)
            self.assertEqual(st, 400, velden)
            self.assertIn(woord, a["fout"])

    def test_8_daglimiet(self):
        st = 200
        for _ in range(30):
            st, a = meld()
            if st != 200:
                break
        self.assertEqual(st, 429)


if __name__ == "__main__":
    unittest.main(verbosity=2)
