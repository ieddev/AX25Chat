"""
ax25chat_wingeluid.py - de geluidsinstellingen van Windows uitlezen voor de geluidskaart van de set (luistertest).

Alleen lezen, nooit wijzigen:
  - Audioverbeteringen (o.a. Voice Clarity) bij in- en uitvoer. Windows bewaart die per geluidskaart in het register
    (PKEY_AudioEndpoint_Disable_SysFx). Microsoft beschrijft die plek niet als officiële weg; lukt het lezen niet, dan
    is het antwoord None en vraagt AX25Chat de gebruiker om zelf te kijken.
  - het invoervolume, via Core Audio (IAudioEndpointVolume)
  - of bureaublad-apps de microfoon mogen gebruiken (Privacy en beveiliging)

Op andere systemen geeft alles None. Alleen standaard-Python (winreg, ctypes).
"""

import os
import re
import sys

MMDEVICES = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio"
PRIVACY = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
NAAM = "{b3f8fa53-0004-438e-9003-51a46e139bfc},6"            # bijv. '4- USB Audio CODEC'
SYSFX_UIT = "{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},5"       # 1 = Audioverbeteringen uit
# Waarden die een filter noemen: die van de driver (PKEY_FX_...; 0, 3 en 4 zijn alleen soort, instelscherm en naam) en
# Voice Clarity, dat sinds 24H2 bij Windows zelf hoort. Zonder zo'n waarde is er niets uit te zetten en toont Windows de
# keuze niet (Gert, 30-12: IC-7300 op 23H2). Zelfde regel als RigReady (common/rig_winsound.py).
FILTER = re.compile(r"\{d04e05a6-594b-4fb6-a80d-01af5eed7d1d\},(?![034]$)\d+$|\{9e6136e0-57ab-4949-b57a-3627be142855\},\d+$", re.I)
ACTIEF = 1                                                   # DEVICE_STATE_ACTIVE
RICHTING = {"invoer": ("Capture", "{0.0.1.00000000}."), "uitvoer": ("Render", "{0.0.0.00000000}.")}
# Schermen van Windows Instellingen die de webpagina mag openen
SCHERMEN = {"geluid": "ms-settings:sound", "microfoon": "ms-settings:privacy-microphone"}


def _wortel(naam):
    import winreg
    return {"HKLM": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER}[naam]


def _waarde(wortel, pad, naam):
    """Eén waarde uit het register, of None als de sleutel of waarde er niet is."""
    import winreg
    try:
        with winreg.OpenKey(_wortel(wortel), pad, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            return winreg.QueryValueEx(k, naam)[0]
    except OSError:
        return None


def _waarden(wortel, pad):
    """Alle waarden van een sleutel: {naam: waarde}; leeg als de sleutel er niet is."""
    import winreg
    try:
        with winreg.OpenKey(_wortel(wortel), pad, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            return {n: x for n, x, _ in (winreg.EnumValue(k, i) for i in range(winreg.QueryInfoKey(k)[1]))}
    except OSError:
        return {}


def _ondersleutels(wortel, pad):
    import winreg
    try:
        with winreg.OpenKey(_wortel(wortel), pad, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            return [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
    except OSError:
        return []


def apparaat(kaart, richting):
    """De sleutel ({guid}) van de actieve geluidskaart met precies deze naam, of None."""
    pad = MMDEVICES + "\\" + RICHTING[richting][0]
    for sleutel in _ondersleutels("HKLM", pad):
        staat = _waarde("HKLM", f"{pad}\\{sleutel}", "DeviceState")
        if not isinstance(staat, int) or staat & 0xF != ACTIEF:
            continue                                         # oude namen van dezelfde kaart (andere USB-poort) overslaan
        if str(_waarde("HKLM", f"{pad}\\{sleutel}\\Properties", NAAM) or "").strip() == kaart.strip():
            return sleutel
    return None


def verbetering(sleutel, richting):
    """'uit', 'aan', 'standaard' (nooit gekozen: dan beslist Windows, en dat is meestal aan) of 'geen' (er staat geen
    filter op deze kaart, dus is er niets uit te zetten)."""
    x = _waarden("HKLM", f"{MMDEVICES}\\{RICHTING[richting][0]}\\{sleutel}\\FxProperties")
    if x.get(SYSFX_UIT) == 1:
        return "uit"
    if not any(FILTER.match(naam) and waarde for naam, waarde in x.items()):
        return "geen"
    return "standaard" if x.get(SYSFX_UIT) is None else "aan"


def microfoon_mag():
    """Mogen bureaublad-apps (Direwolf) de microfoon gebruiken? True, False of None (niet te lezen)."""
    x = [_waarde("HKLM", PRIVACY, "Value"), _waarde("HKCU", PRIVACY, "Value"), _waarde("HKCU", PRIVACY + r"\NonPackaged", "Value")]
    if "Deny" in x:
        return False
    return True if x[1] == x[2] == "Allow" else None


def volume(sleutel, richting):
    """Het volume (0-100) zoals Windows het bij Instellingen, Geluid laat zien, of None."""
    import ctypes
    import uuid
    from ctypes import wintypes
    ole = ctypes.WinDLL("ole32")

    def guid(tekst):
        return (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(tekst).bytes_le)

    def roep(obj, nr, soorten, *args):                       # methode nr uit de tabel van een COM-object
        tabel = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *soorten)(tabel[nr])(obj, *args)

    ptr = ctypes.c_void_p
    ole.CoInitializeEx.argtypes = [ptr, wintypes.DWORD]
    ole.CoCreateInstance.argtypes = [ptr, ptr, wintypes.DWORD, ptr, ptr]
    begonnen = ole.CoInitializeEx(None, 0) >= 0
    lijst, app, vol, uit = ptr(), ptr(), ptr(), ctypes.c_float()
    try:
        if ole.CoCreateInstance(guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 23,
                                guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), ctypes.byref(lijst)) < 0:
            return None
        if roep(lijst, 5, [ctypes.c_wchar_p, ptr], RICHTING[richting][1] + sleutel, ctypes.byref(app)) < 0:       # GetDevice
            return None
        if roep(app, 3, [ptr, wintypes.DWORD, ptr, ptr], guid("5CDF2C82-841E-4546-9722-0CF74078229A"), 23, None,
                ctypes.byref(vol)) < 0:                                                                          # Activate
            return None
        if roep(vol, 9, [ptr], ctypes.byref(uit)) < 0:                                       # GetMasterVolumeLevelScalar
            return None
        return round(uit.value * 100)
    finally:
        for obj in (vol, app, lijst):
            if obj:
                roep(obj, 2, [])                                                                                 # Release
        if begonnen:
            ole.CoUninitialize()


def lees(kaart):
    """{'invoer', 'uitvoer': Audioverbeteringen, 'volume': invoervolume, 'microfoon'}; None waar het niet te lezen is."""
    uit = {"invoer": None, "uitvoer": None, "volume": None, "microfoon": None}
    if sys.platform != "win32":
        return uit
    try:
        uit["microfoon"] = microfoon_mag()
        for richting in RICHTING:
            sleutel = apparaat(kaart, richting) if kaart else None
            if sleutel:
                uit[richting] = verbetering(sleutel, richting)
                if richting == "invoer":
                    uit["volume"] = volume(sleutel, richting)
    except Exception as fout:                                # een luistertest mag hier nooit op stuklopen
        print(f"Geluidsinstellingen van Windows lezen lukte niet: {type(fout).__name__}: {fout}", flush=True)
    return uit


def adres(welk, kaart=""):
    """Het ms-settings-adres van een scherm, of None. 'invoer' en 'uitvoer': het scherm van deze geluidskaart zelf (zo
    beschreven door Microsoft bij Launch Windows Settings); is die kaart er niet, dan het gewone scherm Geluid."""
    if welk in RICHTING:
        sleutel = apparaat(kaart, welk) if kaart else None
        return f"ms-settings:sound-properties?endpointId={RICHTING[welk][1]}{sleutel}" if sleutel else SCHERMEN["geluid"]
    return SCHERMEN.get(welk)


def open_scherm(welk, kaart=""):
    """Het scherm van Windows Instellingen openen op de PC waar AX25Chat draait."""
    if sys.platform != "win32" or not adres(welk, kaart):
        return False
    try:
        os.startfile(adres(welk, kaart))
        return True
    except OSError:
        return False
