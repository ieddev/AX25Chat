"""
rig_system.py - what differs per computer: finding helper programs, running them without a console window, and
seeing whether a serial port is in use by another program.

Part of the shared "find my transceiver" code of RigReady. Nothing in common/ contains texts for the user: functions
return codes with data (for example {"code": "port_busy", "port": "COM5", "programs": ["WSJT-X"]}) and the program
that uses them turns those into a sentence. Standard Python only.
"""

import glob
import os
import re
import subprocess
import sys
import threading

CODE = os.path.dirname(os.path.abspath(__file__))
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)      # Windows: no black console window per helper program


def program(name):
    """Path of rigctl. First RIGREADY_<NAME>, then next to the program (the Windows installer puts it in hamlib\\),
    otherwise just the name (it must then be on the PATH, as after apt install libhamlib-utils)."""
    env = os.environ.get("RIGREADY_" + name.upper())
    if env:
        return env
    file = name + (".exe" if sys.platform == "win32" else "")
    bases = [os.path.dirname(sys.executable)] if getattr(sys, "frozen", False) else []
    bases += [CODE, os.path.dirname(CODE)]
    for base in bases:
        for sub in ("", "hamlib", os.path.join("hamlib", "bin")):
            path = os.path.join(base, sub, file)
            if os.path.isfile(path):
                return path
    return name


def run(cmd, timeout=10, **kwargs):
    """subprocess.run with text output and without a console window on Windows. It always comes back: subprocess.run itself
    waits forever for a program that does not stop when killed, because the driver of a serial port keeps hold of it."""
    text = kwargs.pop("input", None)
    p = subprocess.Popen(cmd, stdin=None if text is None else subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, creationflags=NO_WINDOW, **kwargs)
    try:
        out, err = p.communicate(text, timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        try:
            p.communicate(timeout=KILL_SECONDS)
        except subprocess.TimeoutExpired:
            OWN_PIDS.add(p.pid)                            # the user cannot close it, so do not ask for that
            raise Stuck(cmd, timeout, p) from None
        raise
    except BaseException:
        p.kill()
        raise
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


KILL_SECONDS = 2


class Stuck(subprocess.TimeoutExpired):
    """A helper program that did not answer and cannot be stopped either. process: it goes away once the driver lets go,
    usually when the USB device is unplugged."""

    def __init__(self, cmd, timeout, process):
        super().__init__(cmd, timeout)
        self.process = process


def in_wine():
    """Is this the Windows version running on Linux (or a Mac) through Wine? USB is not visible from there."""
    if sys.platform != "win32":
        return False
    import ctypes
    return hasattr(ctypes.WinDLL("ntdll"), "wine_get_version")      # only the ntdll of Wine has this function


def wine_folder():
    """Linux: the folder where Wine keeps its Windows (its 'prefix')."""
    return os.environ.get("WINEPREFIX") or os.path.expanduser("~/.wine")


def wine_ports(port):
    """Linux: what Wine calls this port now, for example ['COM33'] for /dev/ttyUSB0, or [] if Wine does not know it (yet).
    Wine numbers the ports when it starts: first the built-in ones (often 32), then USB. It makes the links of that moment anew,
    but leaves older ones of ports that got another number: so only the newest links count. Besides its number, a port may have
    one that the user fixed in the registry; both work. If that one goes to /dev/serial/by-id/..., it always is this port: then
    only that one."""
    links = [(os.lstat(link).st_mtime, link) for link in glob.glob(os.path.join(glob.escape(wine_folder()), "dosdevices", "com*"))
             if os.path.exists(link) and os.path.realpath(link) == os.path.realpath(port)]
    now = [link for made, link in links if made > max(links)[0] - 5]                # one start of Wine takes less than that
    now = [link for link in now if "/by-id/" in os.readlink(link)] or now
    return sorted((os.path.basename(link).upper() for link in now), key=lambda name: (len(name), name))


# ---------------------------------------------------------------------------
# Who is using a serial port? (Ham Radio Deluxe, WSJT-X, flrig ...)
# ---------------------------------------------------------------------------
#
# A COM port can be opened by one program at a time. With Ham Radio Deluxe (or another CAT program) running, the
# transceiver seems not to answer. So we look before searching whether the port is in use, and by whom.

# Known programs that keep a CAT or PTT port open: process name (lower case, without .exe) -> name.
CAT_PROGRAMS = {
    "hamradiodeluxe": "Ham Radio Deluxe", "hrdrigcontrol": "Ham Radio Deluxe",
    "rigctld": "rigctld (Hamlib)", "rigctl": "rigctl (Hamlib)", "ax25chat": "AX25Chat",
    "flrig": "flrig", "omnirig": "OmniRig", "wsjtx": "WSJT-X", "ws": "WS", "jtdx": "JTDX", "js8call": "JS8Call",
    "js8call-improved": "JS8Call",
    "fldigi": "Fldigi", "n1mmlogger.net": "N1MM Logger+", "l4ong": "Log4OM", "log4omcommunicator": "Log4OM",
    "commander": "DXLab Commander", "rms express": "Winlink Express", "vara": "VARA HF", "varafm": "VARA FM",
    "mixw": "MixW", "mixw4": "MixW", "logger32": "Logger32", "swisslog": "Swisslog", "mshv": "MSHV",
    "mshv_win64": "MSHV", "mshv_win32": "MSHV",
    "ft8call": "FT8Call", "sdrconsole": "SDR Console", "hdsdr": "HDSDR", "direwolf": "Direwolf",
    "mmsstv": "MMSSTV", "yoniq": "YONIQ", "qsstv": "QSSTV", "koggechat": "KOGGE Chat",
    "gridtracker2": "GridTracker2",                       # only opens the port if its Rig Control is on
    "ucxlog": "UcxLog", "dxlog": "DXLog", "wintelex": "Wintelex", "chirp": "CHIRP", "rt systems": "RT Systems",
}

def wsjtx_kind(path):
    """WSJT-X, or its fork WSJT-Z? Both are called wsjtx.exe; only the folder differs (C:\\WSJT\\wsjtz)."""
    return "WSJT-Z" if re.search(r"wsjt[-_ ]?z", path, re.I) else "WSJT-X"


def sstv_kind(path):
    """MMSSTV, or YONIQ that was made from it? YONIQ is usually installed over MMSSTV: same folder, same MMSSTV.exe. It then
    has a Config.cfg next to it with a line omnirig=."""
    folder, name = os.path.split(path)
    if re.search("yoniq", path, re.I):
        return "YONIQ"
    if name and not os.path.exists(os.path.join(folder, "YONIQ.exe")):
        try:
            with open(os.path.join(folder, "Config.cfg"), encoding="latin-1") as f:
                return "YONIQ" if re.search(r"^omnirig=", f.read(10000), re.M | re.I) else "MMSSTV"
        except OSError:
            pass
    return "MMSSTV"


OWN_PIDS = set()          # helper programs started by the caller itself; those do not count as "another program"
# For a program that keeps rigctld or Direwolf running itself (AX25Chat): functions (pid, port) that tell whether that is one of
# its own. Windows does not tell which process has a port open; there pid is 0 and the question is whether its own programs do.
OWN_CHECKS = []


def _own(pid, port=""):
    return pid == os.getpid() or pid in OWN_PIDS or any(check(pid, port) for check in OWN_CHECKS)


def _win_port_state(port):
    """Windows: 'free', 'busy' (access denied: another program has it open) or 'gone'."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k32.CreateFileW("\\\\.\\" + port, 0xC0000000, 0, None, 3, 0, None)    # GENERIC_READ|WRITE, OPEN_EXISTING
    if h in (None, wintypes.HANDLE(-1).value):
        error = ctypes.get_last_error()
        return "busy" if error == 5 else "gone" if error == 2 else "free"   # 5 = ACCESS_DENIED, 2 = not found
    k32.CloseHandle(h)
    return "free"


def _in_time(work, seconds, otherwise):
    """The result of work(), or otherwise if that takes too long: opening a port can hang in its driver."""
    answer = []
    thread = threading.Thread(target=lambda: answer.append(work()), daemon=True)
    thread.start()
    thread.join(seconds)
    return answer[0] if answer else otherwise


def _win_processes():
    """Running programs: [(pid, name without .exe)] from tasklist."""
    try:
        r = run(["tasklist", "/fo", "csv", "/nh"], timeout=15, errors="replace")
    except (OSError, subprocess.SubprocessError):
        return []
    out = []
    for line in (r.stdout or "").splitlines():
        parts = [x.strip('"') for x in line.split('","')]
        if len(parts) >= 2 and parts[1].isdigit():
            out.append((int(parts[1]), re.sub(r"\.exe$", "", parts[0], flags=re.I)))
    return out


def _win_process_path(pid):
    """Full path of a running program, or '' (gone, or no rights)."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k32.OpenProcess(0x1000, False, pid)                # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        size = wintypes.DWORD(1024)
        text = ctypes.create_unicode_buffer(size.value)
        return text.value if k32.QueryFullProcessImageNameW(h, 0, text, ctypes.byref(size)) else ""
    finally:
        k32.CloseHandle(h)


def _linux_processes():
    out = []
    for path in glob.glob("/proc/[0-9]*/comm"):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                out.append((int(path.split("/")[2]), f.read().strip()))
        except (OSError, ValueError):
            continue
    return out


def _is_ax25chat(pid):
    """Linux: AX25Chat runs as python3; only its command line tells."""
    try:
        with open(f"/proc/{pid}/cmdline", encoding="utf-8", errors="replace") as f:
            return bool(re.search(r"/ax25chat_(venster|pc)\.py\0", f.read(4000)))
    except OSError:
        return False


def _linux_known(pid, name):
    """The name of a known CAT program, or None. What AX25Chat started (Direwolf, rigctld) is called AX25Chat."""
    if name.lower().startswith("python") and _is_ax25chat(pid):
        return "AX25Chat"
    if name.lower() in ("direwolf", "rigctld"):
        try:
            with open(f"/proc/{pid}/status", encoding="utf-8", errors="replace") as f:
                parent = re.search(r"^PPid:\s*(\d+)", f.read(), re.M)
            if parent and _is_ax25chat(parent.group(1)):
                return "AX25Chat"
        except OSError:
            pass
    return CAT_PROGRAMS.get(re.sub(r"\.exe$", "", name.lower()))      # .exe: a Windows program in Wine


def _linux_users(port):
    """Linux: [(pid, name)] of processes that have this port open (via /proc/<pid>/fd)."""
    target = os.path.realpath(port)
    out = []
    for pid, name in _linux_processes():
        try:
            fds = os.listdir(f"/proc/{pid}/fd")
        except OSError:
            continue                                       # someone else's process (no rights) or already gone
        for fd in fds:
            try:
                file = os.readlink(f"/proc/{pid}/fd/{fd}")
            except OSError:
                continue                                   # closed meanwhile, or a protected program (password manager)
            if file == target:
                out.append((pid, name))
                break
    return out


def running_programs():
    """Names of the known CAT programs that are running now."""
    names = []
    for pid, name in (_win_processes() if sys.platform == "win32" else _linux_processes()):
        known = CAT_PROGRAMS.get(name.lower()) if sys.platform == "win32" else _linux_known(pid, name)
        if known == "WSJT-X" and sys.platform == "win32":
            known = wsjtx_kind(_win_process_path(pid))
        if known == "MMSSTV" and sys.platform == "win32":
            known = sstv_kind(_win_process_path(pid))
        if known and not _own(pid) and known not in names:
            names.append(known)
    if "AX25Chat" in names:                                # it starts these itself, and stops them when it is closed
        names = [n for n in names if n not in ("Direwolf", "rigctld (Hamlib)")]
    return names


def installed_programs():
    """Windows: an .exe of every installed program that tells one: the icon in the list of installed apps, or else its
    uninstaller (MSHV). The folder of that uninstaller is then the folder of the program."""
    if sys.platform != "win32":
        return []
    import winreg
    out = []
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                apps = winreg.OpenKey(root, r"Software\Microsoft\Windows\CurrentVersion\Uninstall", 0, winreg.KEY_READ | view)
            except OSError:
                continue
            with apps:
                for i in range(winreg.QueryInfoKey(apps)[0]):
                    for value in ("DisplayIcon", "UninstallString"):
                        try:
                            with winreg.OpenKey(apps, winreg.EnumKey(apps, i)) as app:
                                text = str(winreg.QueryValueEx(app, value)[0])
                        except OSError:                    # this one does not tell
                            continue
                        path = re.match(r'"?([^"]+?\.exe)', text, re.I)
                        if path:
                            if path.group(1) not in out:
                                out.append(path.group(1))
                            break
    return out


def shortcut_targets(name):
    """Windows: the .exe files that shortcuts on the desktop and in the Start menu point to, for shortcuts with this in
    their name (a regular expression). That finds a program in any folder."""
    places = [os.path.join(os.environ[v], "Microsoft", "Windows", "Start Menu", "Programs") for v in ("APPDATA", "ProgramData") if os.environ.get(v)]
    homes = [os.environ[v] for v in ("USERPROFILE", "PUBLIC", "OneDrive") if os.environ.get(v)]
    places += [p for home in homes for p in glob.glob(os.path.join(glob.escape(home), "[DB][eu]*"))         # Desktop, Bureaublad
               if os.path.basename(p) in ("Desktop", "Bureaublad")]
    out = []
    for place in places:
        for folder, _, files in os.walk(place):
            for file in files:
                if not (file.lower().endswith(".lnk") and re.search(name, file, re.I)):
                    continue
                try:
                    with open(os.path.join(folder, file), "rb") as f:
                        data = f.read(65536)
                except OSError:
                    continue
                # The path is in there as plain text (Windows' own code page), or as UTF-16 if it has other characters
                for text in (data.decode("cp1252", "replace"), data.decode("utf-16-le", "replace"), data[1:].decode("utf-16-le", "replace")):
                    out += [p for p in re.findall(r"[A-Za-z]:\\[^\x00-\x1f\"<>|*?:]+?\.exe", text, re.I) if p not in out]
    return out


def port_busy(port):
    """Is this serial port in use by another program? None = free (or impossible to tell), otherwise a list with the
    names of programs that may have it open (empty = in use, but unknown by whom)."""
    if not port:
        return None
    if sys.platform == "win32":
        if not re.fullmatch(r"COM\d+", port, re.I):
            return None
        if any(check(0, port) for check in OWN_CHECKS):
            return None
        try:
            state = _in_time(lambda: _win_port_state(port), 5, "free")      # if it hangs, rigctl finds out
        except (OSError, AttributeError, ValueError):
            return None
        if state != "busy":
            return None
        return running_programs()                          # Windows does not tell who: the known ones running now
    users = [(pid, name) for pid, name in _linux_users(port) if not _own(pid, port)]
    # Wine's own server holds the port together with the Windows program: name only the program.
    users = [user for user in users if not user[1].startswith("wineserver")] or users
    return list(dict.fromkeys(_linux_known(pid, name) or name for pid, name in users)) or None
