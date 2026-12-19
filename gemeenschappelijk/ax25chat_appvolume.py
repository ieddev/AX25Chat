"""
ax25chat_appvolume.py - de schuif van Direwolf in de Windows-Volumemixer (alleen Windows).

Windows geeft elk programma dat geluid afspeelt een eigen schuif (Instellingen > Systeem > Geluid > Volumemixer,
onder Apps). Direwolf speelt geluid af als hij zendt: de packettonen naar de set. Die schuif bepaalt dus mee hoe
hard AX25Chat zendt (de zwaai), bovenop het uitvoerniveau van de geluidskaart. Ontvangen gaat er niet door: dat
loopt via Invoer. Gezien bij PD3PAM (12-2026): de schuif stond op 80, en Windows onthoudt hem per programma.

We lezen (en zetten) hem met de Core Audio-API van Windows, via een klein stukje C# in PowerShell: alle actieve
afspeelapparaten, daarvan alle sessies, en de sessies van het proces 'direwolf'. Verlopen sessies (AudioSessionState
Expired) slaan we over: die toont de Volumemixer grijs, vaak op 1, en met de hand niet te verschuiven. Bij PD3PAM
(19-12) stond WSJT-X er net zo bij, dus dat is Windows en geen fout van het programma.
"""
import subprocess

_CS = r"""
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class AxMMDeviceEnumerator {}

[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAxMMDeviceEnumerator {
    [PreserveSig] int EnumAudioEndpoints(int dataFlow, int stateMask, out IAxMMDeviceCollection devices);
}

[Guid("0BD7A1BE-7A1A-44DB-8397-CC5392387B5E"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAxMMDeviceCollection {
    [PreserveSig] int GetCount(out int count);
    [PreserveSig] int Item(int index, out IAxMMDevice device);
}

[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAxMMDevice {
    [PreserveSig] int Activate(ref Guid iid, int clsCtx, IntPtr activationParams,
                               [MarshalAs(UnmanagedType.IUnknown)] out object iface);
}

[Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAxAudioSessionManager2 {
    [PreserveSig] int GetAudioSessionControl(IntPtr a, int b, out IntPtr c);
    [PreserveSig] int GetSimpleAudioVolume(IntPtr a, int b, out IntPtr c);
    [PreserveSig] int GetSessionEnumerator(out IAxAudioSessionEnumerator sessions);
}

[Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAxAudioSessionEnumerator {
    [PreserveSig] int GetCount(out int count);
    [PreserveSig] int GetSession(int index, out IAxAudioSessionControl2 session);
}

[Guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAxAudioSessionControl2 {
    [PreserveSig] int GetState(out int state);
    [PreserveSig] int GetDisplayName(out IntPtr name);
    [PreserveSig] int SetDisplayName(IntPtr name, IntPtr ctx);
    [PreserveSig] int GetIconPath(out IntPtr path);
    [PreserveSig] int SetIconPath(IntPtr path, IntPtr ctx);
    [PreserveSig] int GetGroupingParam(out Guid g);
    [PreserveSig] int SetGroupingParam(IntPtr g, IntPtr ctx);
    [PreserveSig] int RegisterAudioSessionNotification(IntPtr n);
    [PreserveSig] int UnregisterAudioSessionNotification(IntPtr n);
    [PreserveSig] int GetSessionIdentifier(out IntPtr id);
    [PreserveSig] int GetSessionInstanceIdentifier(out IntPtr id);
    [PreserveSig] int GetProcessId(out uint pid);
}

[Guid("87CE5498-68D6-44E5-9215-6DA47EF883D8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAxSimpleAudioVolume {
    [PreserveSig] int SetMasterVolume(float level, ref Guid ctx);
    [PreserveSig] int GetMasterVolume(out float level);
    [PreserveSig] int SetMute([MarshalAs(UnmanagedType.Bool)] bool mute, ref Guid ctx);
    [PreserveSig] int GetMute([MarshalAs(UnmanagedType.Bool)] out bool mute);
}

public static class AxAppVolume {
    // zet < 0: alleen lezen; anders de stand zetten en het dempen uitzetten. Geeft per sessie van het proces
    // 'stand' (0-100), met '!' erachter als hij gedempt is, gescheiden door komma's.
    public static string Doe(string proces, float zet) {
        var uit = new List<string>();
        var en = (IAxMMDeviceEnumerator)new AxMMDeviceEnumerator();
        IAxMMDeviceCollection lijst;
        if (en.EnumAudioEndpoints(0, 1, out lijst) != 0) return "";     // eRender, DEVICE_STATE_ACTIVE
        int n; lijst.GetCount(out n);
        for (int i = 0; i < n; i++) {
            IAxMMDevice dev; if (lijst.Item(i, out dev) != 0) continue;
            Guid iid = typeof(IAxAudioSessionManager2).GUID; object o;
            if (dev.Activate(ref iid, 23, IntPtr.Zero, out o) != 0) continue;   // CLSCTX_ALL
            IAxAudioSessionEnumerator se;
            if (((IAxAudioSessionManager2)o).GetSessionEnumerator(out se) != 0) continue;
            int m; se.GetCount(out m);
            for (int j = 0; j < m; j++) {
                IAxAudioSessionControl2 c; if (se.GetSession(j, out c) != 0) continue;
                int stand; if (c.GetState(out stand) == 0 && stand == 2) continue;   // verlopen sessie: Windows toont die grijs
                uint pid; if (c.GetProcessId(out pid) != 0 || pid == 0) continue;
                string naam = "";
                try { naam = Process.GetProcessById((int)pid).ProcessName; } catch { }
                if (!string.Equals(naam, proces, StringComparison.OrdinalIgnoreCase)) continue;
                var v = (IAxSimpleAudioVolume)c;
                if (zet >= 0) {
                    Guid g = Guid.Empty; v.SetMasterVolume(zet, ref g);
                    Guid g2 = Guid.Empty; v.SetMute(false, ref g2);
                }
                float f; v.GetMasterVolume(out f);
                bool stil; v.GetMute(out stil);
                uit.Add(((int)Math.Round(f * 100)).ToString() + (stil ? "!" : ""));
            }
        }
        return string.Join(",", uit);
    }
}
"""


def _script(proces, zet):
    return ("$ErrorActionPreference='Stop'\nAdd-Type -TypeDefinition @'\n" + _CS + "\n'@\n"
            f"[AxAppVolume]::Doe('{proces}', [single]{float(zet)!r})")


def standen(uit):
    """'80,100!' -> [80, 0]: een gedempte sessie telt als 0 (dan zendt Direwolf geen geluid). Rommel wordt
    overgeslagen."""
    st = []
    for x in (uit or "").strip().split(","):
        x = x.strip()
        if x.rstrip("!").isdigit():
            st.append(0 if x.endswith("!") else int(x))
    return st


def direwolf(zet=None, timeout=30):
    """Stand(en) van de Direwolf-schuif in de Volumemixer, als lijst (leeg: Direwolf heeft nu geen afspeelsessie).
    zet = 0-100 zet hem eerst. None als het opvragen niet lukte (geen Windows, PowerShell faalde)."""
    zet = -1.0 if zet is None else max(0, min(100, int(zet))) / 100
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _script("direwolf", zet)],
                           capture_output=True, text=True, timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        print(f"Volumemixer van Direwolf opvragen lukte niet: {(r.stderr or '').strip()[:300]}", flush=True)
        return None
    print(f"Volumemixer direwolf{'' if zet < 0 else f' (zet {zet:g})'}: {(r.stdout or '').strip() or 'geen sessie'}",
          flush=True)
    return standen(r.stdout)
