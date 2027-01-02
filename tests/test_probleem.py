"""
Tests voor ax25chat_probleem.py (Status → Probleem melden), met een nep-server in plaats van ied.nl.

    python3 -m unittest tests.test_probleem
"""

import json
import os
import sys
import tempfile
import threading
import unittest
from unittest import mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HIER = os.path.dirname(os.path.abspath(__file__))
MAP = tempfile.mkdtemp(prefix="ax25chat-probleem-")
ONTVANGEN = []


class NepServer(BaseHTTPRequestHandler):
    antwoord = (200, {"ok": True})

    def do_POST(self):
        ONTVANGEN.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        code, body = NepServer.antwoord
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


SERVER = ThreadingHTTPServer(("127.0.0.1", 0), NepServer)
threading.Thread(target=SERVER.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{SERVER.server_port}/probleem"
for k, v in {"AX25CHAT_MAP": MAP, "AX25CHAT_SOORT": "pc", "AX25CHAT_SETPROFIELEN_URL": "http://127.0.0.1:9/alle"}.items():
    os.environ.setdefault(k, v)        # samen met de andere tests: hun map houden
for deel in ("gemeenschappelijk", "chat"):
    os.environ.setdefault("AX25CHAT_TAAL", "nl")
    sys.path.insert(0, os.path.join(HIER, "..", deel))
import ax25chat_probleem as probleem  # noqa: E402


class TestProbleem(unittest.TestCase):
    def setUp(self):
        ONTVANGEN.clear()
        NepServer.antwoord = (200, {"ok": True})
        probleem.URL = URL                                # nooit naar ied.nl
        self.lang = ""                                    # extra tekst in het AX25Chat-logboek
        nep = mock.patch.object(probleem, "_logboek", side_effect=self.nep_logboek)
        nep.start()
        self.addCleanup(nep.stop)

    def nep_logboek(self, naam, n):
        if naam == "ax25chat-direwolf":
            return "\n".join(f"regel {i}" for i in range(500)[-n:])
        return self.lang if naam.startswith("ax25chat") and naam not in ("ax25chat-rigctld",) else ""

    def test_verzamel(self):
        t = probleem.verzamel("Hij zendt niet op 20 m")
        self.assertIn("AX25Chat probleemmelding", t)
        self.assertIn("Hij zendt niet op 20 m", t)
        self.assertIn("==== Logboek Direwolf (laatste 300 regels) ====", t)
        self.assertIn("regel 499", t)
        self.assertNotIn("regel 199\n", t)                # alleen de laatste 300
        self.assertIn("Roepnaam:", t)
        zonder = probleem.verzamel("x", met_logboek=False)
        self.assertNotIn("regel 499", zonder)

    def test_ingekort(self):
        self.lang = ("x" * 2000 + "\n") * 400
        t = probleem.verzamel("lang")
        self.assertLessEqual(len(t), probleem.MAX_BIJLAGE + 100)
        self.assertIn("[... ingekort ...]", t)
        self.assertIn("lang", t)                           # het begin (met de beschrijving) blijft

    def test_controle(self):
        self.assertTrue(probleem.controleer("", ""))
        self.assertTrue(probleem.controleer("Het werkt niet", "geen-adres"))
        self.assertEqual(probleem.controleer("Het werkt niet", ""), "")
        self.assertEqual(probleem.controleer("Het werkt niet", "pd3pam@voorbeeld.nl"), "")
        ok, tekst = probleem.stuur("", "")
        self.assertFalse(ok)
        self.assertEqual(ONTVANGEN, [])                   # niets verstuurd

    def test_stuur(self):
        ok, tekst = probleem.stuur("Na wisselen naar HF zendt hij niet", "iemand@voorbeeld.nl")
        self.assertTrue(ok, tekst)
        self.assertIn("iemand@voorbeeld.nl", tekst)
        b = ONTVANGEN[0]
        self.assertEqual(b["programma"], "AX25Chat")
        self.assertEqual(b["contact"], "iemand@voorbeeld.nl")
        self.assertIn("regel 499", b["bijlage"])
        self.assertRegex(b["installatie"], r"^[0-9a-f]{32}$")
        self.assertEqual(probleem.contact(), "iemand@voorbeeld.nl")   # onthouden voor de volgende keer

    def test_server_weigert(self):
        NepServer.antwoord = (429, {"ok": False, "fout": "Te veel meldingen vandaag."})
        ok, tekst = probleem.stuur("Het werkt niet", "")
        self.assertFalse(ok)
        self.assertIn("Te veel meldingen", tekst)
        self.assertIn("als bestand", tekst)
        self.assertNotIn(".)", tekst)

    def test_geen_internet(self):
        probleem.URL = "http://127.0.0.1:9/probleem"
        ok, tekst = probleem.stuur("Het werkt niet", "")
        self.assertFalse(ok)
        self.assertIn(probleem.EMAIL, tekst)

    def test_html(self):
        h = probleem.html_sectie("<input type=hidden name=csrf value=x>", omschrijving="<b>oeps</b>")
        self.assertIn('id="probleem"', h)
        self.assertIn('action="/probleem"', h)
        self.assertIn("&lt;b&gt;oeps&lt;/b&gt;", h)
        self.assertNotIn('href="/probleem.txt"', h)                  # noodweg alleen na een mislukte poging
        self.assertNotIn("Zelf mailen", h)
        h = probleem.html_sectie("", omschrijving="x", mislukt=True)
        self.assertIn('href="/probleem.txt"', h)
        self.assertIn("Zelf mailen", h)
        self.assertIn("Opnieuw versturen", h)

    def test_web_menu(self):
        import ax25chat_web as web
        import ax25chat_over as over
        self.assertIn("probleem", web.SEGMENTEN)
        self.assertIn('href="/status#probleem"', web.html_nav("chat"))
        self.assertIn('href="/status#probleem"', over.html_dialoog("1"))
        self.assertIn('id="probleem"', web.html_status())


if __name__ == "__main__":
    unittest.main()
