"""
rig_https.py - safe connections on Windows also when an expired certificate is left in the certificate store of Windows.

Python hands all certificates in that store to OpenSSL, the expired ones too. OpenSSL looks there before it looks at what the
server sent, so an expired intermediate certificate makes a good website fail with "certificate has expired". Windows itself
and browsers skip such a certificate. Here we leave the expired ones out; everything else is checked as always, including
the name of the website.

Part of the shared code of RigReady: no texts for the user. Standard Python only.
"""

import ssl
import sys
import time
import urllib.request

SERVER = "1.3.6.1.5.5.7.3.1"           # Windows trusts this certificate for websites


def expired(der, now=None):
    """Is this certificate over its date? False if we cannot tell."""
    try:
        one = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        one.load_verify_locations(cadata=der)
        found = one.get_ca_certs()
        return bool(found) and ssl.cert_time_to_seconds(found[0]["notAfter"]) < (time.time() if now is None else now)
    except (ssl.SSLError, ValueError, KeyError):
        return False


def readable(der):
    try:
        ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT).load_verify_locations(cadata=der)
        return True
    except (ssl.SSLError, ValueError):
        return False


def context():
    """Like ssl.create_default_context(), without the expired certificates of Windows."""
    good = [der for store in ("CA", "ROOT") for der, encoding, trust in ssl.enum_certificates(store)
            if encoding == "x509_asn" and (trust is True or SERVER in trust) and readable(der) and not expired(der)]
    return ssl.create_default_context(cadata=b"".join(good)) if good else ssl.create_default_context()


def install():
    """From now on urllib.request.urlopen uses it. Only on Windows; elsewhere nothing changes."""
    if sys.platform != "win32":
        return
    try:
        urllib.request.install_opener(urllib.request.build_opener(urllib.request.HTTPSHandler(context=context())))
    except Exception as error:                             # then the way Python does it
        print(f"certificates of Windows: {error}", file=sys.stderr, flush=True)


def is_certificate(error):
    """Did this fail on the certificate, and not on the connection?"""
    return isinstance(getattr(error, "reason", error), ssl.SSLCertVerificationError)
