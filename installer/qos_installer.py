"""
007: Quantum of Solace (Xbox 360) - PC recompilation installer.

Builds the game on the player's own PC from their own disc image:
  1. reads the Xbox 360 ISO (XDVDFS) and extracts the game files, or copies them from a folder the player
     already extracted the disc into
  2. checks default.xex is the right game (title ID 415607FF)
  3. finds or installs Visual Studio Build Tools (C++, Clang, CMake); on Linux, checks for Clang, CMake, Ninja and
     the development libraries and says which packages to install
  4. downloads the ReXGlue SDK
  5. copies in the bundled project files and builds qos.exe
  6. creates a desktop shortcut

No game code or data ships with this installer.
Only the Python standard library is used, so it packages with PyInstaller.
"""

import ctypes
import hashlib
import json
import os
import queue
import re
import shutil
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import traceback
import urllib.request
import zipfile
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import font as tkfont

import editions
import launcher_ui as ui
from launcher_text import english, tr

APP_NAME = "007: Quantum of Solace"
TITLE_ID = 0x415607FF
SDK_VERSION = "0.10.1"
SDK_REPO = "rexglue/rexglue-sdk"
VS_BOOTSTRAPPER = "https://aka.ms/vs/17/release/vs_buildtools.exe"
IS_WINDOWS = os.name == "nt"
PRESET = "win-amd64-relwithdebinfo" if IS_WINDOWS else "linux-amd64-relwithdebinfo"
MIN_FREE_GB = 25
LAUNCHER_EXE_NAME = "QuantumOfSolace"
# Program names: qos.exe / qosmp.exe on Windows, qos / qosmp on Linux.
EXE_SUFFIX = ".exe" if IS_WINDOWS else ""


def data_home() -> Path:
    """Linux's per-user data folder (XDG_DATA_HOME, else ~/.local/share): where ReXGlue keeps a game's user data
    there (rex::filesystem::GetUserFolder), and where the launcher keeps its own."""
    xdg = os.environ.get("XDG_DATA_HOME")
    return Path(xdg) if xdg else Path.home() / ".local" / "share"


DEFAULT_DIR = (Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) if IS_WINDOWS else data_home()) / "QuantumOfSolacePC"


def exe_name(stem: str) -> str:
    return stem + EXE_SUFFIX


def plugin_glob(name: str) -> str:
    """A GPU plugin's file name pattern: rexgpu-<name>[rd].dll on Windows, librexgpu-<name>[rd].so on Linux."""
    return f"rexgpu-{name}*.dll" if IS_WINDOWS else f"librexgpu-{name}*.so"


def open_path(path) -> None:
    """Opens a folder or file in the desktop's file manager / default program. Raises OSError when it can't."""
    if IS_WINDOWS:
        os.startfile(str(path))
        return
    opener = shutil.which("xdg-open") or shutil.which("gio")
    if not opener:
        raise OSError("xdg-open not found")
    cmd = [opener, "open", str(path)] if opener.endswith("gio") else [opener, str(path)]
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True, env=clean_env())


def desktop_dir() -> Path:
    """The desktop folder: Windows' (OneDrive can move it), or Linux's XDG desktop (xdg-user-dir DESKTOP)."""
    if IS_WINDOWS:
        desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
        try:
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0 and Path(buf.value).is_dir():
                desktop = Path(buf.value)  # CSIDL_DESKTOPDIRECTORY
        except (AttributeError, OSError):
            pass
        return desktop
    try:
        out = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=5).stdout.strip()
        if out and Path(out).is_dir() and Path(out) != Path.home():
            return Path(out)
    except (OSError, subprocess.SubprocessError):
        pass
    return Path.home() / "Desktop"


def clean_env(extra=None) -> dict:
    """This process's environment without what a PyInstaller one-file program adds for itself, for programs it
    starts (the game, a file manager): on Linux its LD_LIBRARY_PATH points at the temporary _MEI folder, whose
    libraries (an older libstdc++, Tcl/Tk) the game and the desktop's tools must not load."""
    env = dict(os.environ)
    env.update(extra or {})
    mei = getattr(sys, "_MEIPASS", None)
    if mei:
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        for k in ("TCL_LIBRARY", "TK_LIBRARY", "_MEIPASS2", "_PYI_APPLICATION_HOME_DIR",
                  "_PYI_ARCHIVE_FILE", "_PYI_PARENT_PROCESS_LEVEL", "_PYI_SPLASH_IPC"):
            env.pop(k, None)
        env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep)
                                      if p and not p.lower().startswith(mei.lower()))
        if not IS_WINDOWS:
            for var in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
                orig = env.pop(var + "_ORIG", None)
                if orig is not None:
                    env[var] = orig
                else:
                    env.pop(var, None)
    return env

VS_COMPONENTS = [
    "Microsoft.VisualStudio.Workload.VCTools",
    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
    "Microsoft.VisualStudio.Component.VC.Llvm.Clang",
    "Microsoft.VisualStudio.Component.VC.Llvm.ClangToolset",
    "Microsoft.VisualStudio.Component.VC.CMake.Project",
]
# Required on an existing install for us to reuse it.
VS_REQUIRED = [
    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
    "Microsoft.VisualStudio.Component.VC.Llvm.Clang",
    "Microsoft.VisualStudio.Component.VC.CMake.Project",
]

NO_WINDOW = 0x08000000 if os.name == "nt" else 0


class InstallError(Exception):
    """An error with a message meant for the player."""


def shortcut_name() -> str:
    """APP_NAME as a file name: Windows doesn't allow : \\ / * ? " < > | in names."""
    name = APP_NAME.replace(": ", " - ")
    return "".join(c for c in name if c not in ':\\/*?"<>|').strip() or "Quantum of Solace"


def shortcut_paths() -> list:
    """Where the shortcut to the launcher goes: Windows' desktop; Linux's menu, and its desktop if there is one."""
    if IS_WINDOWS:
        return [desktop_dir() / f"{shortcut_name()}.lnk"]
    name = "quantum-of-solace-pc.desktop"
    desktop = desktop_dir()
    return [data_home() / "applications" / name] + ([desktop / name] if desktop.is_dir() else [])


def launcher_beside(root: Path) -> Path:
    """What a shortcut made after the install should start: the launcher beside the game, copied there from this one
    if it's gone; this program itself if it can't be; run from source, the script that starts the game."""
    launcher = root / exe_name(LAUNCHER_EXE_NAME)
    if launcher.is_file():
        return launcher
    if not getattr(sys, "frozen", False):
        return root / ("Play.bat" if IS_WINDOWS else "Play.sh")
    try:
        shutil.copy2(sys.executable, launcher)
        return launcher
    except OSError:
        return Path(sys.executable)


def _powershell(script):
    return subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                          errors="replace", timeout=30, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)


def shortcut_state() -> str:
    """"ok", "missing", "broken" (it starts a program that isn't there) or "unknown". A shortcut that starts any
    program that exists is left alone: the player may have pointed it somewhere else."""
    paths = [p for p in shortcut_paths() if p.is_file()]
    if not paths:
        return "missing"
    if not IS_WINDOWS:
        for p in paths:
            try:
                m = re.search(r'^Exec=(?:"([^"]+)"|(\S+))', p.read_text(encoding="utf-8", errors="replace"), re.M)
            except OSError:
                return "unknown"
            program = (m.group(1) or m.group(2)) if m else ""
            if not program or (program.startswith("/") and not Path(program).is_file()):
                return "broken"
        return "ok"
    # Windows' own answer, checked there too: its text output would lose letters outside the console's code page.
    lnk = str(paths[0]).replace("'", "''")
    try:
        out = _powershell(f"$t=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}').TargetPath;"
                          "if($t -and (Test-Path -LiteralPath $t -PathType Leaf)){'ok'}else{'broken'}").stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return out if out in ("ok", "broken") else "unknown"


def make_shortcut(root: Path, target: Path, args="", log=lambda _line: None) -> bool:
    """Makes the shortcut to the launcher (shortcut_paths), replacing one that's there. True if it was made."""
    return (_make_shortcut_windows if IS_WINDOWS else _make_shortcut_linux)(root, target, args, log)


def _make_shortcut_windows(root, target, args, log):
    # The desktop folder Windows actually uses (OneDrive can move it out of %USERPROFILE%\Desktop).
    lnk = shortcut_paths()[0]
    # No ':' in a file name: "007: Quantum of Solace.lnk" made an empty file "007" with the shortcut hidden in an
    # NTFS stream (0.2.0 and earlier: it wouldn't open and had no icon). Remove that leftover if it's ours.
    base, _, stream = APP_NAME.partition(":")
    old = lnk.parent / base
    try:
        if stream and old.is_file() and old.stat().st_size == 0 and os.path.exists(f"{old}:{stream}.lnk"):
            old.unlink()
            log(f"Removed the broken shortcut left by an earlier install: {old}")
    except OSError:
        pass
    icon = root / "icon.ico"
    q = lambda p: str(p).replace("'", "''")
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');"
          "$s.TargetPath='{exe}';$s.Arguments='{args}';"
          "$s.WorkingDirectory='{wd}';{icon}$s.Save()").format(
        lnk=q(lnk), exe=q(target), args=q(args), wd=q(target.parent),
        icon=f"$s.IconLocation='{q(icon)},0';" if icon.exists() else
             (f"$s.IconLocation='{q(target)},0';" if str(target).lower().endswith(".exe") else ""))
    try:
        made = _powershell(ps).returncode == 0 and lnk.is_file()
    except (OSError, subprocess.SubprocessError):
        made = False
    log(f"Desktop shortcut created: {lnk}" if made else f"Couldn't create the desktop shortcut ({lnk}).")
    return made


def _make_shortcut_linux(root, target, args, log):
    """freedesktop .desktop files: a menu entry, and a desktop icon where there's a desktop folder."""
    icon = root / "icon.png"
    entry = ("[Desktop Entry]\nType=Application\n"
             f"Name={APP_NAME}\nComment=Xbox 360 recompilation (PC port)\n"
             f'Exec="{target}"{" " + args if args else ""}\nPath={target.parent}\n'
             + (f"Icon={icon}\n" if icon.exists() else "") +
             "Terminal=false\nCategories=Game;\n")
    made = False
    apps = data_home() / "applications"
    for f in shortcut_paths():
        try:
            if f.parent == apps:
                apps.mkdir(parents=True, exist_ok=True)
            f.write_text(entry, encoding="utf-8")
            f.chmod(0o755)
            if f.parent != apps and shutil.which("gio"):
                # GNOME starts a desktop icon only once it's marked trusted.
                subprocess.run(["gio", "set", str(f), "metadata::trusted", "true"], capture_output=True)
            log(f"Shortcut created: {f}")
            made = True
        except OSError as e:
            log(f"Couldn't create the shortcut in {f.parent}: {english(e)}")
    return made


def resource_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def payload_dir() -> Path:
    return resource_dir() / "payload"


# --------------------------------------------------------------------------
# XDVDFS (Xbox disc filesystem) reader
# --------------------------------------------------------------------------

SECTOR = 2048
XDVDFS_MAGIC = b"MICROSOFT*XBOX*MEDIA"
# Where the game partition starts inside an ISO: plain/rebuilt, XGD2, XGD3, XGD1.
PARTITION_OFFSETS = [0, 0xFD90000, 0x2080000, 0x18300000]


class XisoReader:
    def __init__(self, path: Path):
        self.f = open(path, "rb")
        self.base = None
        for off in PARTITION_OFFSETS:
            self.f.seek(off + 32 * SECTOR)
            if self.f.read(20) == XDVDFS_MAGIC:
                self.base = off
                root_sector, root_size = struct.unpack("<II", self.f.read(8))
                self.root = (root_sector, root_size)
                break
        if self.base is None:
            self.f.close()
            raise InstallError(
                "This doesn't look like an Xbox 360 disc image.\n"
                "Choose the .iso file you made from your game disc.")

    def close(self):
        self.f.close()

    def _read(self, sector: int, size: int) -> bytes:
        self.f.seek(self.base + sector * SECTOR)
        return self.f.read(size)

    def walk(self, sector=None, size=None, prefix=""):
        """Yield (relative_path, is_dir, start_sector, file_size)."""
        if sector is None:
            sector, size = self.root
        if size == 0:
            return
        table = self._read(sector, size)
        seen = set()
        stack = [0]
        out = []
        while stack:
            off = stack.pop()
            if off in seen or off + 14 > len(table):
                continue
            seen.add(off)
            left, right, start, fsize, attr, nlen = struct.unpack_from("<HHIIBB", table, off)
            if left == 0xFFFF and right == 0xFFFF:
                continue  # padding
            name = table[off + 14: off + 14 + nlen].decode("latin-1")
            out.append((name, attr, start, fsize))
            if left:
                stack.append(left * 4)
            if right:
                stack.append(right * 4)
        for name, attr, start, fsize in sorted(out):
            rel = f"{prefix}{name}"
            if attr & 0x10:
                yield rel, True, start, fsize
                yield from self.walk(start, fsize, rel + "/")
            else:
                yield rel, False, start, fsize

    def read_file(self, name: str):
        """A file at the disc's root (name in any case), whole, or None."""
        for rel, is_dir, start, size in self.walk():
            if "/" in rel:
                continue
            if not is_dir and rel.lower() == name.lower():
                return self._read(start, size)
        return None

    def extract(self, dest: Path, progress, skip=("$SystemUpdate",), only=None):
        """Extract the disc (or, with `only`, just those relative paths) into dest."""
        entries = [e for e in self.walk() if e[0].split("/")[0] not in skip]
        if only is not None:
            entries = [e for e in entries if e[0] in only]
        total = sum(e[3] for e in entries if not e[1]) or 1
        done = 0
        for rel, is_dir, start, size in entries:
            target = dest / rel
            if is_dir:
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            self.f.seek(self.base + start * SECTOR)
            with open(target, "wb") as out:
                left = size
                while left:
                    chunk = self.f.read(min(left, 8 << 20))
                    if not chunk:
                        raise InstallError(tr("The disc image ends early while reading {file}.\n"
                                              "It may be incomplete or damaged.", file=rel))
                    out.write(chunk)
                    left -= len(chunk)
                    done += len(chunk)
                    progress(done / total, rel)
        return len(entries)


class FolderSource:
    """An already-extracted game folder (default.xex, default_mp.xex, english\\...), read like XisoReader: walk()
    lists it, extract() copies from it. For players who extracted their disc before. (From Bourne 0.3.8.)"""

    def __init__(self, path: Path):
        self.path = path

    def close(self):
        pass

    def walk(self):
        """Yield (relative_path, is_dir, None, file_size), parents before their contents."""
        for here, dirs, files in os.walk(self.path):
            dirs.sort()
            rel_dir = Path(here).relative_to(self.path).as_posix()
            prefix = "" if rel_dir == "." else rel_dir + "/"
            for d in dirs:
                yield prefix + d, True, None, 0
            for f in sorted(files):
                yield prefix + f, False, None, (Path(here) / f).stat().st_size

    def read_file(self, name: str):
        """A file at the folder's root (name in any case), whole, or None."""
        try:
            match = next((f for f in self.path.iterdir() if f.is_file() and f.name.lower() == name.lower()), None)
            return match.read_bytes() if match else None
        except OSError:
            return None

    def extract(self, dest: Path, progress, skip=("$SystemUpdate",), only=None):
        """Copy the folder (or, with `only`, just those relative paths) into dest."""
        entries = [e for e in self.walk() if e[0].split("/")[0] not in skip]
        if only is not None:
            entries = [e for e in entries if e[0] in only]
        total = sum(e[3] for e in entries if not e[1]) or 1
        done = 0
        for rel, is_dir, _start, size in entries:
            target = dest / rel
            if is_dir:
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path / rel, "rb") as src, open(target, "wb") as out:
                while True:
                    chunk = src.read(8 << 20)
                    if not chunk:
                        break
                    out.write(chunk)
                    done += len(chunk)
                    progress(done / total, rel)
            if target.stat().st_size != size:
                raise InstallError(tr("Couldn't copy {file} from the game folder.", file=rel))
        return len(entries)


def game_folder(path: Path):
    """The extracted game folder a chosen path means: the folder itself when it holds default.xex, the folder of a
    chosen default.xex, or the one subfolder holding default.xex (a folder the game was extracted into). None when
    there's none."""
    if path.is_file():
        return path.parent if path.name.lower() == "default.xex" else None
    if not path.is_dir():
        return None
    if (path / "default.xex").is_file():
        return path
    try:
        inner = [d for d in path.iterdir() if d.is_dir() and (d / "default.xex").is_file()]
    except OSError:
        return None
    return inner[0] if len(inner) == 1 else None


def open_source(path: Path):
    """The game's source: a disc image (XisoReader) or an extracted game folder (FolderSource)."""
    folder = game_folder(path)
    if folder is not None:
        return FolderSource(folder)
    return XisoReader(path)


def editions_dirs():
    """Where the supported discs are listed: the installer's payload, else (run from the repository) editions/."""
    return [payload_dir() / "project" / "editions", Path(__file__).resolve().parent.parent / "editions"]


def supported_editions():
    return editions.load(editions_dirs())


def read_disc(path: Path):
    """Which disc a chosen disc image or game folder is (editions.Disc), read from its default.xex and default_mp.xex
    without extracting anything. Raises InstallError when it isn't an Xbox 360 game at all."""
    reader = open_source(path)
    try:
        sp = reader.read_file("default.xex")
        if sp is None:
            raise InstallError(tr("This disc image has no default.xex. Is it an Xbox 360 game disc?"))
        if sp[:4] != b"XEX2":
            raise InstallError(tr("default.xex on this disc isn't a valid Xbox 360 executable."))
        tid = xex_title_id_bytes(sp)
        if tid != TITLE_ID:
            raise InstallError(tr("This disc image is a different game (title ID {id}).\nThis installer needs 007: "
                                  "Quantum of Solace (title ID 415607FF).", id=f"{tid:08X}"))
        return editions.identify(supported_editions(), sp, reader.read_file("default_mp.xex"))
    finally:
        reader.close()


def unsupported_message(disc) -> str:
    return tr("This disc isn't supported yet (media ID {id}). The port's fixes are made for each disc's exact game "
              "files, so it can't install this one. Send us its media ID and the names of its language folders so it "
              "can be added.", id=disc.media_id or "?")


def sdk_codegen(sdk: Path):
    """The SDK's code generator: bin\\rexglue(.exe) from a Release build (bundles up to qos14, the stock SDK), or
    bin\\rexgluerd(.exe) from the RelWithDebInfo-only builds (qos15 on; tools\\sdk-patches\\0035). None if neither."""
    ext = ".exe" if IS_WINDOWS else ""
    for name in ("rexglue", "rexgluerd"):
        exe = sdk / "bin" / (name + ext)
        if exe.is_file():
            return exe
    return None


def xex_title_id(path: Path) -> int:
    with open(path, "rb") as f:
        return xex_title_id_bytes(f.read(0x8000))


def xex_title_id_bytes(head: bytes) -> int:
    if head[:4] != b"XEX2":
        raise InstallError(tr("default.xex on this disc isn't a valid Xbox 360 executable."))
    count = struct.unpack(">I", head[0x14:0x18])[0]
    for i in range(count):
        key, val = struct.unpack(">II", head[24 + i * 8: 32 + i * 8])
        if key == 0x40006:
            return struct.unpack(">I", head[val + 12: val + 16])[0]
    raise InstallError(tr("Couldn't read the title ID from default.xex."))


# --------------------------------------------------------------------------
# Tools: Visual Studio Build Tools, ReXGlue SDK
# --------------------------------------------------------------------------

def vswhere() -> Path:
    return Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / \
        "Microsoft Visual Studio" / "Installer" / "vswhere.exe"


# Visual Studio 2022 (17) and newer: 2019's Clang is too old for the SDK.
VS_VERSIONS = "[17.0,"


def _vswhere_paths(*extra):
    exe = vswhere()
    if not exe.exists():
        return []
    args = [str(exe), "-products", "*", "-version", VS_VERSIONS, "-sort", "-property", "installationPath", *extra]
    try:
        out = subprocess.run(args, capture_output=True, text=True, creationflags=NO_WINDOW).stdout
    except OSError:
        return []
    return [Path(line.strip()) for line in out.splitlines() if line.strip()]


def find_vs():
    # Every instance with all the parts, newest first (-latest would only look at the newest one, and miss a
    # complete Build Tools next to a newer Visual Studio without Clang).
    for path in _vswhere_paths("-requires", *VS_REQUIRED):
        vcvars = path / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
        if vcvars.exists():
            return vcvars
    return None


def find_vs_incomplete():
    """A Visual Studio 2022+ install (Build Tools, Community, ...) that has the C++ build tools' basics but not
    every part we need: the parts are added to it (setup.exe modify) instead of installing Build Tools beside it.
    Running the Build Tools bootstrapper with --add where Build Tools is already installed doesn't change that
    install, which left people with "finished installing but couldn't be found"."""
    paths = _vswhere_paths()
    with_msvc = set(_vswhere_paths("-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64"))
    for path in paths:
        if path in with_msvc:
            return path
    return paths[0] if paths else None


def http_get(url: str, accept="application/octet-stream") -> urllib.request.addinfourl:
    req = urllib.request.Request(url, headers={"User-Agent": "qos-recomp-installer", "Accept": accept})
    return urllib.request.urlopen(req, timeout=60)


def download(url: str, dest: Path, progress):
    with http_get(url) as r:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        with open(dest, "wb") as f:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if total:
                    progress(done / total)


def find_sdk_asset():
    api = f"https://api.github.com/repos/{SDK_REPO}/releases"
    releases = []
    for tag in (f"v{SDK_VERSION}", SDK_VERSION):
        try:
            with http_get(f"{api}/tags/{tag}", "application/vnd.github+json") as r:
                releases = [json.load(r)]
                break
        except Exception:
            continue
    if not releases:
        with http_get(f"{api}?per_page=100", "application/vnd.github+json") as r:
            releases = [x for x in json.load(r) if SDK_VERSION in (x.get("tag_name", "") + x.get("name", ""))]
    for rel in releases:
        for a in rel.get("assets", []):
            n = a["name"].lower()
            if n.endswith(".zip") and "win" in n and ("amd64" in n or "x64" in n):
                return a["browser_download_url"], a["name"]
    raise InstallError(tr("Couldn't find the ReXGlue SDK {version} for Windows on GitHub.", version=SDK_VERSION))


def bundled_sdk():
    """The SDK packed into this installer by build_installer.bat / build_installer.sh, if any: our own build with
    AMD FidelityFX (FSR/CAS) and Skullburglar's performance patches (tools/build_sdk.bat, tools/build_sdk.sh). A zip
    on Windows, a .tar.gz on Linux."""
    folder = payload_dir() / "sdk"
    zips = (sorted(folder.glob("*.zip")) + sorted(folder.glob("*.tar.gz"))) if folder.is_dir() else []
    return zips[0] if zips else None


# Linux: the player's own build tools. The installer can't install them (that needs root), so it checks what's there
# and names the packages for the distro's package manager.
LINUX_MIN_CLANG = 18
LINUX_MIN_CMAKE = (3, 25)
LINUX_PKG_MODULES = ["x11-xcb", "wayland-client"]  # what the SDK's rexui links (src/ui/CMakeLists.txt)
LINUX_PACKAGES = {
    "apt-get": "sudo apt install clang cmake ninja-build pkg-config libx11-xcb-dev libwayland-dev",
    "dnf": "sudo dnf install clang cmake ninja-build pkgconf-pkg-config libX11-devel libxcb-devel wayland-devel",
    "pacman": "sudo pacman -S --needed clang cmake ninja pkgconf libx11 libxcb wayland",
    "zypper": "sudo zypper install clang cmake ninja pkg-config libX11-devel libxcb-devel wayland-devel",
}


def _tool_version(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20, env=clean_env()).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", out)
    return tuple(int(x) for x in m.groups() if x is not None) if m else None


def find_linux_clang():
    """(clang, clang++, major version) of the newest Clang >= LINUX_MIN_CLANG on PATH, or None."""
    best = None
    for suffix in [f"-{v}" for v in range(24, LINUX_MIN_CLANG - 1, -1)] + [""]:
        cxx = shutil.which(f"clang++{suffix}")
        cc = shutil.which(f"clang{suffix}")
        if not cxx or not cc:
            continue
        v = _tool_version([cxx, "--version"])
        if v and v[0] >= LINUX_MIN_CLANG and (not best or v[0] > best[2]):
            best = (cc, cxx, v[0])
    return best


def linux_cxx23_ok(cxx) -> bool:
    """Whether this compiler and the system's C++ library build C++23 code with <format> (libstdc++ 13 or newer)."""
    src = "#include <format>\n#include <expected>\nint main() { return int(std::format(\"{}\", 7).size()) - 1; }\n"
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "t.cpp"
        f.write_text(src, encoding="utf-8")
        try:
            r = subprocess.run([cxx, "-std=c++23", str(f), "-o", str(Path(d) / "t")], capture_output=True, timeout=120,
                               env=clean_env())
        except (OSError, subprocess.SubprocessError):
            return False
        return r.returncode == 0


def linux_install_command() -> str:
    for manager, cmd in LINUX_PACKAGES.items():
        if shutil.which(manager):
            return cmd
    return LINUX_PACKAGES["apt-get"]


def find_sdk_root(folder: Path):
    for cfg in folder.rglob("rexglue-config.cmake"):
        # .../<root>/lib/cmake/rexglue/rexglue-config.cmake
        return cfg.parents[3]
    for cfg in folder.rglob("rexglueConfig.cmake"):
        return cfg.parents[3]
    return None


# --------------------------------------------------------------------------
# The install job (runs on a worker thread)
# --------------------------------------------------------------------------

def hardware_summary() -> str:
    """The CPU (name, cores, threads) and RAM, for install.log (the game logs the same at start): a report from a slow
    PC then answers that without asking (from Bourne 0.3.10)."""
    name, cores, ram = "unknown", 0, 0.0
    threads = os.cpu_count() or 0
    try:
        if IS_WINDOWS:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                name = str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
            size = ctypes.c_ulong(0)
            kernel32 = ctypes.windll.kernel32
            kernel32.GetLogicalProcessorInformationEx(0, None, ctypes.byref(size))  # 0: RelationProcessorCore
            buf = ctypes.create_string_buffer(size.value)
            if size.value and kernel32.GetLogicalProcessorInformationEx(0, buf, ctypes.byref(size)):
                offset = 0
                while offset + 8 <= size.value:
                    relationship, entry = struct.unpack_from("<II", buf.raw, offset)
                    if entry == 0:
                        break
                    cores += relationship == 0
                    offset += entry

            class MemoryStatus(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("avail", ctypes.c_ulonglong), ("page_total", ctypes.c_ulonglong),
                            ("page_avail", ctypes.c_ulonglong), ("virtual_total", ctypes.c_ulonglong),
                            ("virtual_avail", ctypes.c_ulonglong), ("extended", ctypes.c_ulonglong)]
            status = MemoryStatus()
            status.length = ctypes.sizeof(MemoryStatus)
            if kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                ram = status.total / 2 ** 30
        else:
            pairs, package = set(), ""
            for line in Path("/proc/cpuinfo").read_text(errors="replace").splitlines():
                key, _, value = (part.strip() for part in line.partition(":"))
                if key == "model name" and name == "unknown":
                    name = value
                elif key == "physical id":
                    package = value
                elif key == "core id":
                    pairs.add((package, value))
            cores = len(pairs)
            ram = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2 ** 30
    except Exception:  # only for the log: never stop an install over it
        pass
    return f"{name}, {cores or '?'} cores, {threads} threads; RAM {ram:.1f} GB"


# The deepest path the Windows build writes under the install location (an object file of multiplayer's recompiled
# code), beyond the location itself: CMake warns from 250 characters, and a longer path can fail the build (Bourne's
# GitHub issue 24: a location of 125 characters got to 240).
BUILD_PATH_EXTRA = len(r"\project\mp\out\build\win-amd64-relwithdebinfo\CMakeFiles\qosmp_recomp.dir\generated"
                       r"\default\qosmp_recomp.123.cpp.obj")
MAX_BUILD_PATH = 225  # with some margin


def enclosing_install(root: Path):
    """An earlier install or build folder that `root` would be inside (Bourne's GitHub issue 24: an install into
    another install's build folder put the new exe deep inside it, next to the old one), or None. `root` itself being
    an install is a reinstall: fine."""
    parts = [p.lower() for p in root.parts]
    for i in range(len(parts) - 1):
        if parts[i] == "out" and parts[i + 1] == "build":
            return Path(*root.parts[:i])
    for folder in root.parents:
        try:
            if (folder / exe_name("qos")).is_file() or ((folder / "install.log").is_file() and
                                                         (folder / "project").is_dir()):
                return folder
        except OSError:
            continue
    return None


class Installer:
    def __init__(self, iso: Path, root: Path, ui, game_language=None):
        # Missing components (Visual Studio Build Tools, the SDK when it isn't bundled) are always
        # downloaded and installed: the install screen says so before Install is clicked, and
        # Windows asks for administrator permission for the Build Tools itself.
        self.iso, self.root, self.ui = iso, root, ui
        self.game_language = game_language  # the game's language chosen in the installer (English/French disc)
        self.disc = None  # editions.Disc, read in extract_game
        self.build_mp = True
        self.game = root / "game"
        self.project = root / "project"
        self.sdk_dir = root / "rexglue-sdk"
        self.log_path = root / "install.log"
        self.exe = self.project / "out" / "build" / PRESET / exe_name("qos")
        # Multiplayer (default_mp.xex), its own project in project\mp.
        self.mp_project = self.project / "mp"
        self.mp_exe = self.mp_project / "out" / "build" / PRESET / exe_name("qosmp")

    # helpers ------------------------------------------------------------
    def log(self, msg):
        line = time.strftime("[%H:%M:%S] ") + msg
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        self.ui.put(("log", line))

    def status(self, msg, frac=None):
        self.ui.put(("status", msg, frac))

    def stage(self, start, end):
        return lambda f, *a: self.ui.put(("progress", start + (end - start) * max(0.0, min(1.0, f))))

    def run_logged(self, cmd, progress=None, cwd=None):
        self.log("> " + cmd)
        # Linux: without the launcher's own library folder, or the system's CMake loads the launcher's older OpenSSL
        # and stops at once (SteamOS, 29 Dec: "CMake 3.25 or newer" missing with 4.4 installed).
        env = dict(os.environ) if IS_WINDOWS else clean_env()
        env.pop("REXSDK_DIR", None)
        # Tool folders go first on PATH here, in the environment the command starts with, never as
        # `set "PATH=...;%PATH%"` in the command: cmd expands %PATH% when it reads the whole line,
        # before vcvars64.bat has run, so a second such `set` in the line threw the first away
        # (which is how CMake went missing). vcvars64.bat then adds its own in front.
        if getattr(self, "path_first", None):
            env["PATH"] = os.pathsep.join(self.path_first + [env.get("PATH", "")])
        p = subprocess.Popen(cmd, shell=True, cwd=cwd, env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, errors="replace",
                             creationflags=NO_WINDOW)
        tail = []
        for line in p.stdout:
            line = line.rstrip()
            if not line:
                continue
            self.log(line)
            tail = (tail + [line])[-25:]
            m = re.match(r"\[(\d+)/(\d+)\]", line)
            if m and progress:
                progress(int(m.group(1)) / int(m.group(2)))
        if p.wait() != 0:
            raise InstallError(tr("A build step failed. Click \"Open log\" for details.\n\nLast output:\n{output}",
                                  output="\n".join(tail[-8:])))

    # steps --------------------------------------------------------------
    def check_space(self):
        self.root.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(self.root).free / 1e9
        self.log(f"Free space at install location: {free:.1f} GB")
        if free < MIN_FREE_GB:
            raise InstallError(tr("Not enough free space. The install needs about {needed} GB, and the chosen drive "
                                  "has {free} GB free.", needed=MIN_FREE_GB, free=f"{free:.0f}"))

    # Files the launcher edits (settings live in the packed engine config, and the table of
    # contents records its size and MD5): checked for presence only, never restored from the disc.
    EDITED_FILES = set()  # the launcher edits none of the game's files

    def verify_game(self, reader):
        """Check the extracted game against the disc: every folder present (empty ones too: a
        missing game\\Engine crashed the game at startup with "Failed to enumerate directory"),
        every file present at the disc's size. Missing folders are created and missing or
        wrong-sized files extracted again; anything still wrong stops the install."""
        self.status(tr("Checking game files..."))
        entries = [e for e in reader.walk() if e[0].split("/")[0] != "$SystemUpdate"]
        bad, made = [], 0
        for rel, is_dir, _start, size in entries:
            target = self.game / rel
            if is_dir:
                if not target.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    made += 1
                    self.log(f"Created missing folder {rel}")
                continue
            if not target.is_file():
                bad.append(rel)
            elif rel.lower() not in self.EDITED_FILES and target.stat().st_size != size:
                bad.append(rel)
        if bad:
            self.log(f"{len(bad)} game file(s) missing or the wrong size, extracting them again: "
                     + ", ".join(bad[:10]) + (" ..." if len(bad) > 10 else ""))
            reader.extract(self.game, lambda frac, name: None, only=set(bad))
            still = [r for r in bad if not (self.game / r).is_file()]
            if still:
                raise InstallError(tr("Some game files couldn't be extracted from the disc image:\n{files}\nThe image "
                                      "may be incomplete or damaged.", files="\n".join(still[:10])))
        files = sum(1 for e in entries if not e[1])
        self.log(f"Game files checked: {files} files, {len(entries) - files} folders"
                 f" ({made} folder(s) created, {len(bad)} file(s) restored)")

    def source_is_install(self) -> bool:
        """Whether the chosen source is the install's own game folder (or inside it): then it must never be deleted
        and extracted again over itself."""
        folder = game_folder(self.iso)
        if folder is None:
            return False
        try:
            folder, game = folder.resolve(), self.game.resolve()
        except OSError:
            return False
        return folder == game or game in folder.parents

    def check_disc(self):
        """The chosen disc must be a supported one: a listed media ID with that disc's exact default.xex
        (editions.py). Its default_mp.xex must be the same disc's too, or multiplayer isn't built."""
        self.disc = read_disc(self.iso)
        if self.disc.edition is None:
            self.log(f"Disc not supported: media ID {self.disc.media_id}")
            raise InstallError(unsupported_message(self.disc))
        e = self.disc.edition
        self.log(f"Disc: {e.name} (media ID {e.media_id}), edition {e.id}, languages {', '.join(e.languages)}")
        if self.disc.mp is None:
            self.log("The disc has no default_mp.xex: multiplayer won't be built.")
            self.build_mp = False
        elif not self.disc.mp:
            self.log("default_mp.xex isn't this disc's own (another edition or a changed file): multiplayer won't "
                     "be built.")
            self.build_mp = False

    def installed_xex_matches(self) -> bool:
        """Whether the install's game folder already holds this disc's default.xex (same edition, unchanged)."""
        xex = self.game / "default.xex"
        try:
            return editions.sha256(xex.read_bytes()) == self.disc.edition.hashes.get("default.xex")
        except OSError:
            return False

    def extract_game(self):
        xex = self.game / "default.xex"
        self.check_disc()
        if xex.exists():
            if self.installed_xex_matches():
                self.log("Game files already extracted, skipping.")
                if self.source_is_install():
                    return  # the install's own game folder chosen as the source: nothing to compare it with
                reader = open_source(self.iso)
                try:
                    self.verify_game(reader)
                finally:
                    reader.close()
                return
            if not self.source_is_install():
                self.log("The install's game files are from another disc (or changed): extracting this disc again.")
        if self.source_is_install():
            raise InstallError(tr("The chosen game folder is the install's own game folder, and it's incomplete. "
                                  "Choose your disc image or another copy of the game."))
        self.status(tr("Reading your disc image..."))
        reader = open_source(self.iso)
        folder = isinstance(reader, FolderSource)
        try:
            names = {e[0].lower() for e in reader.walk() if "/" not in e[0]}
            if "default.xex" not in names:
                raise InstallError(tr("This disc image has no default.xex. Is it an Xbox 360 game disc?"))
            if folder:
                # Check before copying gigabytes. Multiplayer (default_mp.xex) is optional: built when it's there.
                tid = xex_title_id(reader.path / "default.xex")
                if tid != TITLE_ID:
                    raise InstallError(tr("This disc image is a different game (title ID {id}).\nThis installer "
                                          "needs 007: Quantum of Solace (title ID 415607FF).", id=f"{tid:08X}"))
                if "default_mp.xex" not in names:
                    self.log("The game folder has no default_mp.xex: multiplayer won't be built.")
            if self.game.exists():
                shutil.rmtree(self.game)
            self.status(tr("Copying game files...") if folder else tr("Extracting game files..."))
            prog = self.stage(0.02, 0.30)
            last = [0.0]

            def p(frac, name):
                if frac - last[0] > 0.002:
                    last[0] = frac
                    prog(frac)
                    self.status(tr("Copying game files... {percent}%", percent=f"{frac * 100:.0f}") if folder else
                                tr("Extracting game files... {percent}%", percent=f"{frac * 100:.0f}"))
            n = reader.extract(self.game, p)
            self.log(f"Extracted {n} entries to {self.game}")
            self.verify_game(reader)
        finally:
            reader.close()
        tid = xex_title_id(xex)
        if tid != TITLE_ID:
            raise InstallError(tr("This disc image is a different game (title ID {id}).\nThis installer needs 007: "
                                  "Quantum of Solace (title ID 415607FF).", id=f"{tid:08X}"))
        self.log("Title ID OK: 415607FF")

    def ensure_linux_tools(self):
        """Linux: Clang, CMake, Ninja, pkg-config and the libraries the build links. Returns the compilers."""
        self.status(tr("Looking for C++ build tools..."))
        missing = []
        clang = find_linux_clang()
        if clang:
            self.log(f"Using Clang {clang[2]}: {clang[1]}")
            if not linux_cxx23_ok(clang[1]):
                missing.append(tr("a C++ library with C++23 <format> (libstdc++ 13 or newer: e.g. the g++-13 or "
                                  "libstdc++-13-dev package)"))
        else:
            missing.append(tr("Clang {version} or newer", version=LINUX_MIN_CLANG))
        cmake_v = _tool_version(["cmake", "--version"]) if shutil.which("cmake") else None
        if not cmake_v or cmake_v[:2] < LINUX_MIN_CMAKE:
            missing.append(tr("CMake {version} or newer", version=".".join(map(str, LINUX_MIN_CMAKE))))
        else:
            self.log(f"Using CMake {'.'.join(map(str, cmake_v))}: {shutil.which('cmake')}")
        if not shutil.which("ninja"):
            missing.append("Ninja")
        if not shutil.which("pkg-config"):
            missing.append("pkg-config")
        else:
            for mod in LINUX_PKG_MODULES:
                if subprocess.run(["pkg-config", "--exists", mod], env=clean_env()).returncode != 0:
                    missing.append(tr("the {module} development files", module=mod))
        if missing:
            raise InstallError(tr("Some build tools are missing: {missing}.\n\nInstall them, for example with:\n"
                                  "{command}\n\nthen click Install again.", missing=", ".join(missing),
                                  command=linux_install_command()))
        return {"cc": clang[0], "cxx": clang[1]}

    def ensure_vs(self):
        self.status(tr("Looking for C++ build tools..."))
        vcvars = find_vs()
        if vcvars:
            self.log(f"Using build tools: {vcvars}")
            return vcvars
        existing = find_vs_incomplete()
        if existing:
            vcvars = self.complete_vs(existing)
            if vcvars:
                return vcvars
        self.status(tr("Downloading Visual Studio Build Tools installer..."))
        boot = self.root / "vs_buildtools.exe"
        download(VS_BOOTSTRAPPER, boot, self.stage(0.30, 0.31))
        self.status(tr("Installing Visual Studio Build Tools (several GB, this can take 10-30 minutes)..."))
        self.log("Windows will ask for administrator permission.")
        args = ["--quiet", "--wait", "--norestart", "--nocache", "--includeRecommended"]
        for c in VS_COMPONENTS:
            args += ["--add", c]
        ps = ("$p = Start-Process -FilePath '{}' -ArgumentList '{}' -Verb RunAs -Wait -PassThru; exit $p.ExitCode"
              .format(str(boot).replace("'", "''"), " ".join(args)))
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=NO_WINDOW)
        self.log(f"Build Tools installer exit code: {r.returncode}")
        if r.returncode not in (0, 3010):
            raise InstallError(tr("Installing Visual Studio Build Tools failed or was cancelled (code {code}).",
                                  code=r.returncode))
        vcvars = find_vs()
        if not vcvars:
            raise InstallError(tr("Build Tools finished installing but couldn't be found. Restart your PC and run "
                                  "the installer again."))
        return vcvars

    def complete_vs(self, path: Path):
        """Adds the missing parts to the Visual Studio install at `path`. None if that didn't work out (the caller
        then installs Build Tools on its own)."""
        setup = vswhere().parent / "setup.exe"
        self.log(f"Visual Studio at {path} is missing parts we need (C++ build tools, Clang, CMake).")
        if not setup.exists():
            self.log("Visual Studio Installer (setup.exe) not found; installing Build Tools instead.")
            return None
        self.status(tr("Adding the missing C++ parts to your Visual Studio (this can take 10-30 minutes)..."))
        self.log("Windows will ask for administrator permission.")
        args = ["modify", "--installPath", f'"{path}"', "--quiet", "--norestart", "--includeRecommended"]
        for c in VS_COMPONENTS:
            args += ["--add", c]
        ps = ("$p = Start-Process -FilePath '{}' -ArgumentList '{}' -Verb RunAs -Wait -PassThru; exit $p.ExitCode"
              .format(str(setup).replace("'", "''"), " ".join(args).replace("'", "''")))
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=NO_WINDOW)
        self.log(f"Visual Studio Installer (modify) exit code: {r.returncode}")
        vcvars = find_vs()
        if vcvars:
            self.log(f"Using build tools: {vcvars}")
            return vcvars
        if r.returncode in (0, 3010):
            self.log("The parts were added but the build tools still weren't found; installing Build Tools instead.")
        return None

    def ensure_sdk(self):
        root = find_sdk_root(self.sdk_dir) if self.sdk_dir.exists() else None
        bundled = bundled_sdk()
        if bundled:
            # Use the SDK packed into this installer. An install made with a different SDK
            # (the stock download, or an older bundle) is replaced; the marker file says which.
            marker = self.sdk_dir / ".qos-sdk"
            current = marker.read_text(encoding="utf-8").strip() if marker.exists() else ""
            # Also unpacked again when its code generator is missing (an interrupted unpack).
            if root and current == bundled.name and sdk_codegen(root):
                self.log(f"ReXGlue SDK already present: {root} ({bundled.name})")
                return root
            self.status(tr("Unpacking the ReXGlue SDK..."))
            self.log(f"Unpacking bundled SDK {bundled.name}")
            if self.sdk_dir.exists():
                shutil.rmtree(self.sdk_dir)
            self.sdk_dir.mkdir(parents=True)
            if bundled.name.endswith((".tar.gz", ".tgz", ".tar.xz")):
                # Linux bundles are tar files: a zip keeps neither the programs' execute bits nor symbolic links.
                with tarfile.open(bundled) as tf:
                    try:
                        tf.extractall(self.sdk_dir, filter="data")
                    except TypeError:  # Python before 3.12 has no extraction filters
                        tf.extractall(self.sdk_dir)
            else:
                with zipfile.ZipFile(bundled) as zf:
                    zf.extractall(self.sdk_dir)
            marker.write_text(bundled.name, encoding="utf-8")
            root = find_sdk_root(self.sdk_dir)
            if not root:
                raise InstallError(tr("The bundled ReXGlue SDK doesn't have the expected layout."))
            self.log(f"ReXGlue SDK: {root}")
            return root
        if root:
            self.log(f"ReXGlue SDK already present: {root}")
            return root
        self.status(tr("Downloading ReXGlue SDK {version}...", version=SDK_VERSION))
        url, name = find_sdk_asset()
        self.log(f"SDK download: {url}")
        z = self.root / name
        download(url, z, self.stage(0.40, 0.45))
        with zipfile.ZipFile(z) as zf:
            zf.extractall(self.sdk_dir)
        z.unlink(missing_ok=True)
        root = find_sdk_root(self.sdk_dir)
        if not root:
            raise InstallError(tr("The downloaded ReXGlue SDK doesn't have the expected layout."))
        self.log(f"ReXGlue SDK: {root}")
        return root

    def setup_project(self):
        self.status(tr("Preparing project files..."))
        src = payload_dir() / "project"
        if not src.exists():
            raise InstallError(tr("Installer is missing its project files (payload). Re-download the installer."))
        self.project.mkdir(parents=True, exist_ok=True)
        for item in src.rglob("*"):
            if item.is_file():
                dst = self.project / item.relative_to(src)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, dst)
        # Point the manifest at the extracted game.
        man = self.project / "qos_manifest.toml"
        text = man.read_text(encoding="utf-8")
        text = re.sub(r'(?m)^game_root\s*=.*$', 'game_root = "../game"', text)
        text = re.sub(r'(?m)^file_path\s*=.*$', 'file_path = "../game/default.xex"', text)
        # LF, as rexglue writes it back when it stamps sdk_version after codegen: with CRLF (write_text's default on
        # Windows) the manifest changed between the installer's codegen and the build's, so the build's run saw a
        # different input fingerprint and generated everything again (found in the Bourne port, GitHub issue 24).
        man.write_text(text, encoding="utf-8", newline="\n")
        mp_man = self.mp_project / "qosmp_manifest.toml"
        if mp_man.is_file():
            text = mp_man.read_text(encoding="utf-8")
            text = re.sub(r'(?m)^game_root\s*=.*$', 'game_root = "../../game"', text)
            text = re.sub(r'(?m)^file_path\s*=.*$', 'file_path = "../../game/default_mp.xex"', text)
            mp_man.write_text(text, encoding="utf-8", newline="\n")
        self.log("Project files copied; manifests point at the extracted game")

    @staticmethod
    def sources_digest(project: Path):
        """A project's generated source list (generated/default/sources.cmake), or None before its first code
        generation."""
        try:
            return hashlib.sha256((project / "generated" / "default" / "sources.cmake").read_bytes()).hexdigest()
        except OSError:
            return None

    def fresh_flag(self, project: Path, cxx) -> str:
        """--fresh only when a project's build folder was configured with another compiler: its cache would keep that
        one. Otherwise the build is incremental, so an update recompiles only what it changed (until 0.2.6 every
        update rebuilt everything; from Bourne 0.3.10)."""
        try:
            text = (project / "out" / "build" / PRESET / "CMakeCache.txt").read_text(errors="replace")
        except OSError:
            return ""
        m = re.search(r"(?m)^CMAKE_CXX_COMPILER:[A-Z]*=(.*)$", text)
        cached = m.group(1).strip() if m else None
        if cached and cxx and os.path.normcase(os.path.normpath(cached)) != os.path.normcase(os.path.normpath(cxx)):
            self.log(f"The build folder was set up with another compiler ({cached}): configuring it from scratch.")
            return "--fresh "
        return ""

    def codegen_first(self, project: Path, configure, command: str):
        """The code generation, needed here only for a project's first build: CMake adds the generated sources to the
        build only if generated/default/sources.cmake exists. It runs as the build's own *_codegen target, after a
        first configure: that configure picks the game's edition (cmake/edition.cmake) and the manifest codegen
        runs on (for another edition a copy with its addresses). After that the build runs it itself when its inputs
        changed: running it here too did it twice. Returns the source list's digest from before the build."""
        # Another disc's code in the project (a reinstall from another edition into the same folder): the build's
        # own code generation would rewrite qos_pch.h while the build already counts its precompiled header as
        # current ("qos_pch.h has been modified since the precompiled header", user 6 Dec: English, then Spanish).
        # So the old code goes, and it's generated again here, before the build starts.
        marker = project / "out" / "edition.txt"
        edition = self.disc.edition.id if self.disc and self.disc.edition else ""
        try:
            last = marker.read_text(encoding="utf-8").strip()
        except OSError:
            last = None
        # No marker (built before 0.3.0): taken as the same disc, so an ordinary update doesn't rebuild everything.
        if edition and last and last != edition and (project / "generated" / "default").is_dir():
            self.log(f"The project was built for another disc ({last or 'unknown'}): generating its code again.")
            shutil.rmtree(project / "generated" / "default", ignore_errors=True)
        if edition:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(edition, encoding="utf-8")
        before = self.sources_digest(project)
        if before is None:
            configure()
            self.run_logged(command)
            if self.sources_digest(project) is None:
                raise InstallError(tr("Code generation finished but produced no sources. Click \"Open log\" for "
                                      "details."))
        else:
            self.log(f"Generated code already present in {project.name}: the build updates it if needed.")
        return before

    @staticmethod
    def drop_stale_pch(project: Path) -> bool:
        """Deletes the precompiled headers older than the generated *_pch.h they were built from (user 6 Dec, a
        Spanish install into a folder that had the English disc's code: its multiplayer build stopped on it).
        Returns whether there was one."""
        headers = list((project / "generated" / "default").glob("*_pch.h"))
        if not headers:
            return False
        newest = max(h.stat().st_mtime for h in headers)
        dropped = False
        for pch in (project / "out" / "build" / PRESET / "CMakeFiles").glob("*/cmake_pch*.pch"):
            try:
                if pch.stat().st_mtime < newest:
                    pch.unlink()
                    dropped = True
            except OSError:
                pass
        return dropped

    def build_and_retry(self, project: Path, before, configure, build):
        """Build; if the build's own code generation changed the list of generated files (an update can), configure
        again so CMake sees the new list, and build again."""
        try:
            build()
        except InstallError:
            if self.drop_stale_pch(project):
                # The build's own code generation rewrote the precompiled header's source after the header was
                # built (it runs alongside, not before): "*_pch.h has been modified since the precompiled header".
                self.log("The generated code changed during the build: building its precompiled header again.")
                if before is not None and self.sources_digest(project) != before:
                    configure()
                build()
                return
            if before is None or self.sources_digest(project) == before:
                raise
            self.log("The generated file list changed during the build: configuring again.")
            configure()
            build()
            return
        if before is not None and self.sources_digest(project) != before:
            self.log("The generated file list changed during the build: configuring again.")
            configure()
            build()

    def build(self, vcvars, sdk: Path):
        if not IS_WINDOWS:
            return self.build_linux(vcvars, sdk)
        prefix = str(sdk).replace("\\", "/")
        # Visual Studio's own Clang (the "C++ Clang tools" component the installer requires),
        # named explicitly: the preset says just "clang", and another Clang earlier on PATH (one
        # seen: a clang 22 from another recompilation tool) fails on the SDK's headers with VS's
        # library ("explicit specialization of undeclared template struct
        # 'clock_time_conversion'"). Its folder goes first on PATH for the linker too.
        llvm = vcvars.parents[2] / "Tools" / "Llvm" / "x64" / "bin"
        compilers = ""
        cxx = None
        path_first = []
        if (llvm / "clang++.exe").exists():
            fwd = str(llvm).replace("\\", "/")
            compilers = f'-DCMAKE_C_COMPILER="{fwd}/clang.exe" -DCMAKE_CXX_COMPILER="{fwd}/clang++.exe" '
            cxx = f"{fwd}/clang++.exe"
            path_first = [str(llvm)]
            self.log(f"Using Clang: {llvm}")
        # CMake and Ninja, found here: Visual Studio's "C++ CMake tools" first, then a CMake on PATH
        # or installed on its own. The build used to find cmake only through a PATH that the
        # Clang `set "PATH=...;%PATH%"` had reset to the one from before vcvars64.bat ran, so it
        # worked only while a CMake was on the system PATH anyway (run_logged now sets PATH).
        vs = vcvars.parents[3]
        cmake_dirs = [vs / "Common7" / "IDE" / "CommonExtensions" / "Microsoft" / "CMake" / "CMake" / "bin"]
        on_path = shutil.which("cmake")
        if on_path:
            cmake_dirs.append(Path(on_path).parent)
        cmake_dirs.append(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "CMake" / "bin")
        cmake_dir = next((d for d in cmake_dirs if (d / "cmake.exe").exists()), None)
        if not cmake_dir:
            raise InstallError(tr("CMake wasn't found. Open the Visual Studio Installer, click Modify on your Visual "
                                  "Studio, tick \"C++ CMake tools for Windows\" and install, then try again."))
        self.log(f"Using CMake: {cmake_dir}")
        tool_dirs = [str(cmake_dir)]
        ninja_dir = vs / "Common7" / "IDE" / "CommonExtensions" / "Microsoft" / "CMake" / "Ninja"
        if (ninja_dir / "ninja.exe").exists():
            tool_dirs.append(str(ninja_dir))
            self.log(f"Using Ninja: {ninja_dir}")
        self.path_first = path_first + tool_dirs  # Clang first, then CMake and Ninja (run_logged)
        base = f'call "{vcvars}" >nul && cd /d "{self.project}" && '
        rexglue = sdk_codegen(sdk)
        if not rexglue:
            raise InstallError(tr("The ReXGlue SDK is missing bin\\rexglue.exe."))
        self.status(tr("Recompiling the game code (a few minutes, the bar won't move much)..."))
        self.ui.put(("progress", 0.49))
        self.build_project(self.project, base, "qos_codegen", compilers, cxx, prefix,
                           f'out\\build\\{PRESET}', 0.56, 0.80, "Building the game... {percent}%")
        if not self.exe.exists():
            raise InstallError(tr("The build finished but qos.exe wasn't produced. Click \"Open log\" for details."))
        self.build_multiplayer(base, rexglue, compilers, prefix, cxx)
        # Graphics plugins: Skullburglar's native Vulkan renderer (the default) and ReXGlue's
        # Xenos. The game's build copies them from the SDK; this catches a build that didn't.
        for exe in (self.exe, self.mp_exe):
            if not exe.exists():
                continue
            for name in ("rexgpu-nativerd.dll", "rexgpu-xenosrd.dll"):
                plugin = exe.parent / name
                if not plugin.exists():
                    for cand in sdk.rglob(name):
                        shutil.copy2(cand, plugin)
                        self.log(f"Copied graphics plugin from {cand}")
                        break
        if default_plugin(self.exe) != "native":
            self.log("The native renderer isn't in this SDK; choose Xenos in the launcher.")
        # Third-party licences (Skullburglar's for the native renderer, among others).
        lic = payload_dir() / "licenses"
        if lic.is_dir():
            dest = self.root / "licenses"
            dest.mkdir(parents=True, exist_ok=True)
            for f in lic.glob("*.txt"):
                shutil.copy2(f, dest / f.name)

    def build_project(self, project, base, codegen_target, compilers, cxx, prefix, build_dir, start, end,
                      progress_text):
        """One project's code generation (first build only), configure and build, the build retried once if its own
        code generation changed the list of generated files."""
        fresh = self.fresh_flag(project, cxx)

        def configure():
            nonlocal fresh
            # Always (re)configure, so a build configured before codegen picks up the sources. rexglue_DIR too: a
            # build folder configured earlier keeps its SDK location in its cache, which wins over
            # CMAKE_PREFIX_PATH, so a changed SDK would otherwise be ignored.
            self.status(tr("Configuring the build..."))
            self.run_logged(base + f'cmake {fresh}--preset {PRESET} {compilers}-DCMAKE_PREFIX_PATH="{prefix}" '
                                   f'-Drexglue_DIR="{prefix}/lib/cmake/rexglue"')
            fresh = ""  # later configures (after codegen, build_and_retry) keep the cache

        def build():
            prog = self.stage(start, end)

            def p(frac):
                prog(frac)
                self.status(tr(progress_text, percent=f"{frac * 100:.0f}"))
            self.status(tr(progress_text, percent="0"))
            self.run_logged(base + f'cmake --build {build_dir}', p)
        before = self.codegen_first(project, configure, base + f'cmake --build {build_dir} --target {codegen_target}')
        self.ui.put(("progress", start - 0.01))
        configure()
        self.build_and_retry(project, before, configure, build)

    def build_linux(self, tools, sdk: Path):
        """Linux: the same steps as build() with the player's Clang, CMake and Ninja from PATH."""
        prefix = str(sdk)
        compilers = f'-DCMAKE_C_COMPILER="{tools["cc"]}" -DCMAKE_CXX_COMPILER="{tools["cxx"]}" '
        rexglue = sdk_codegen(sdk)
        if not rexglue:
            raise InstallError(tr("The ReXGlue SDK is missing bin/rexglue."))
        rexglue.chmod(rexglue.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        base = f'cd "{self.project}" && '
        self.status(tr("Recompiling the game code (a few minutes, the bar won't move much)..."))
        self.ui.put(("progress", 0.49))
        self.build_project(self.project, base, "qos_codegen", compilers, tools["cxx"],
                           prefix, f'out/build/{PRESET}', 0.56, 0.80, "Building the game... {percent}%")
        if not self.exe.exists():
            raise InstallError(tr("The build finished but the game program (qos) wasn't produced. Click \"Open "
                                  "log\" for details."))
        self.build_multiplayer(base, rexglue, compilers, prefix, tools["cxx"])
        # The graphics plugins and the SDK's shared libraries beside the programs (the game's build copies them;
        # this catches a build that didn't).
        for exe in (self.exe, self.mp_exe):
            if not exe.exists():
                continue
            for pattern in (plugin_glob("native"), plugin_glob("xenos"), "librexruntime*.so", "libTracyClient*.so"):
                if any(exe.parent.glob(pattern)):
                    continue
                for cand in (sdk / "lib").glob(pattern):
                    shutil.copy2(cand, exe.parent / cand.name)
                    self.log(f"Copied {cand.name} from the SDK")
        if default_plugin(self.exe) != "native":
            self.log("The native renderer isn't in this SDK; choose Xenos in the launcher.")
        lic = payload_dir() / "licenses"
        if lic.is_dir():
            dest = self.root / "licenses"
            dest.mkdir(parents=True, exist_ok=True)
            for f in lic.glob("*.txt"):
                shutil.copy2(f, dest / f.name)

    def build_multiplayer(self, base, rexglue, compilers, prefix, cxx=None):
        """Multiplayer (qosmp.exe) after single player. A failure here doesn't stop the install: single player
        works without it, and the launcher's Play multiplayer says it isn't installed."""
        if not (self.mp_project / "qosmp_manifest.toml").is_file():
            self.log("No multiplayer project in this installer; skipping qosmp.exe.")
            return
        if not (self.game / "default_mp.xex").is_file() or not self.build_mp:
            self.log("Skipping multiplayer (no default_mp.xex from this disc).")
            return
        mp_base = (base.replace(f'cd /d "{self.project}"', f'cd /d "{self.mp_project}"')
                   .replace(f'cd "{self.project}"', f'cd "{self.mp_project}"'))
        try:
            self.status(tr("Recompiling the multiplayer code..."))
            self.ui.put(("progress", 0.80))
            self.build_project(self.mp_project, mp_base, "qosmp_codegen", compilers, cxx,
                               prefix, f'out{os.sep}build{os.sep}{PRESET}', 0.82, 0.98,
                               "Building multiplayer... {percent}%")
        except InstallError as e:
            self.log(f"Multiplayer build failed (single player is fine): {english(e)}")
            return
        if self.mp_exe.exists():
            self.log(f"Multiplayer built: {self.mp_exe}")
        else:
            self.log("The multiplayer build finished but qosmp.exe wasn't produced.")

    def make_launchers(self):
        if not IS_WINDOWS:
            return self.make_launchers_linux()
        bat = self.root / "Play.bat"
        bat.write_text(
            "@echo off\r\n"
            f'start "" /d "{self.exe.parent}" "{self.exe}" --game_data_root "{self.game}" '
            f'--gpu_plugin {default_plugin(self.exe)} --log_file "{self.root / "game.log"}"\r\n', encoding="utf-8")
        icon = self.root / "icon.ico"
        src_icon = resource_dir() / "icon.ico"
        if src_icon.exists():
            shutil.copy2(src_icon, icon)
        # Remember the install so the launcher can find it.
        info = {"root": str(self.root), "exe": str(self.exe), "game": str(self.game)}
        if self.mp_exe.exists():
            info["mp_exe"] = str(self.mp_exe)
        LAUNCHER_HOME.mkdir(parents=True, exist_ok=True)
        (LAUNCHER_HOME / "launcher.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
        # When running as the packaged launcher, keep a copy next to the game and point the shortcut at it,
        # so settings are applied every time. Otherwise the shortcut starts the game directly.
        target, args = self.exe, f'--game_data_root "{self.game}" --gpu_plugin {default_plugin(self.exe)}'
        if getattr(sys, "frozen", False):
            launcher = self.root / f"{LAUNCHER_EXE_NAME}.exe"
            try:
                if Path(sys.executable).resolve() != launcher.resolve():
                    shutil.copy2(sys.executable, launcher)
                target, args = launcher, ""
            except OSError as e:
                self.log(f"Couldn't copy the launcher next to the game: {english(e)}")
        make_shortcut(self.root, target, args, self.log)

    def make_launchers_linux(self):
        """Linux: Play.sh, launcher.json, the launcher beside the game, and a menu entry plus a desktop icon
        (freedesktop .desktop files) that start the launcher."""
        sh = self.root / "Play.sh"
        sh.write_text("#!/bin/sh\n"
                      f'cd "{self.exe.parent}" && exec "{self.exe}" --game_data_root "{self.game}" '
                      f'--gpu_plugin {default_plugin(self.exe)} --log_file "{self.root / "game.log"}" "$@"\n',
                      encoding="utf-8")
        sh.chmod(0o755)
        icon = self.root / "icon.png"
        src_icon = resource_dir() / "icon.png"
        if src_icon.exists():
            shutil.copy2(src_icon, icon)
        info = {"root": str(self.root), "exe": str(self.exe), "game": str(self.game)}
        if self.mp_exe.exists():
            info["mp_exe"] = str(self.mp_exe)
        LAUNCHER_HOME.mkdir(parents=True, exist_ok=True)
        (LAUNCHER_HOME / "launcher.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
        target = sh
        if getattr(sys, "frozen", False):
            launcher = self.root / LAUNCHER_EXE_NAME
            try:
                if Path(sys.executable).resolve() != launcher.resolve():
                    shutil.copy2(sys.executable, launcher)
                launcher.chmod(0o755)
                target = launcher
            except OSError as e:
                self.log(f"Couldn't copy the launcher next to the game: {english(e)}")
        make_shortcut(self.root, target, log=self.log)

    def run(self):
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            kind = "Game folder" if game_folder(self.iso) is not None else "ISO"
            self.log(f"--- Install started. {kind}: {self.iso}  Location: {self.root}")
            self.log(f"PC: {hardware_summary()}")
            self.check_space()
            self.extract_game()
            vcvars = self.ensure_vs() if IS_WINDOWS else self.ensure_linux_tools()
            self.ui.put(("progress", 0.40))
            sdk = self.ensure_sdk()
            self.setup_project()
            self.ui.put(("progress", 0.48))
            self.build(vcvars, sdk)
            self.make_launchers()
            self.ui.put(("progress", 1.0))
            self.log("--- Install finished.")
            self.ui.put(("done", str(self.exe), str(self.game), self.disc.edition.id, self.game_language))
        except InstallError as e:
            self.log("ERROR: " + english(e))
            self.ui.put(("error", str(e)))
        except Exception as e:  # unexpected: keep the traceback in the log
            self.log("UNEXPECTED ERROR:\n" + traceback.format_exc())
            self.ui.put(("error", tr("Something unexpected went wrong: {error}\nClick \"Open log\" for details.",
                                     error=e)))


# --------------------------------------------------------------------------
# UI
# --------------------------------------------------------------------------

def language_word(name):
    """A language's name inside a sentence in the installer's language (lower case where that language writes it
    so: "solo in italiano", "uniquement en français")."""
    import launcher_text
    word = tr(name)
    return word.lower() if launcher_text.language() in ("fr", "es", "it") else word


LAUNCHER_HOME = DEFAULT_DIR.parent / "QuantumOfSolacePC"


def start_game(args, cwd, extra_env=None):
    """Start the game fully separate from this (PyInstaller one-file) program.

    A one-file exe unpacks itself into a temporary _MEI folder and points the Windows DLL
    search path and a few environment variables at it. Child processes inherit those, so
    the game could load DLLs from that folder and keep it locked; when the launcher then
    closed, Windows showed "Failed to remove temporary directory". Clear all of that first.
    """
    env = clean_env(extra_env)
    flags = 0
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetDllDirectoryW(None)
        except Exception:
            pass
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    return subprocess.Popen(args, cwd=str(cwd), env=env, creationflags=flags, close_fds=True,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=not IS_WINDOWS)


def default_plugin(exe) -> str:
    """The native renderer when its plugin is next to qos.exe, else ReXGlue's Xenos."""
    return "native" if any(Path(exe).parent.glob(plugin_glob("native"))) else "xenos"


def install_info_path() -> Path:
    """Where the launcher remembers the install (always in %LOCALAPPDATA%)."""
    return LAUNCHER_HOME / "launcher.json"


class InstallView(ui.Shell):
    """The install screen, in the launcher's layout (user, 24 Dec; mock-up: the design canvas "007 launcher: tabs across
    the top"): the disc, the game's language when the disc has several, and the folder on one page, their checks in the
    cards at the right; Install starts it, and the page becomes its progress and log. on_installed(exe, game, root,
    edition, game_language) is called after a successful install; on_locate (first start only) finds an install that's
    already there."""

    def __init__(self, master, on_installed=None, on_back=None, default_dir=None, language_choice="en", iso="",
                 game_language=None, on_locate=None):
        """The installer is in Windows' language (language_choice: if a supported disc has it, else English) and stays
        in it; the page picks the game's language from the disc's (user, 6 Dec), and with it the launcher's after the
        install."""
        super().__init__(master)
        self.on_installed, self.on_back = on_installed, on_back
        self.language, self.game_language = language_choice, game_language
        self.q = queue.Queue()
        self.worker = None
        self.exe = self.game = None
        self.disc = None
        self.disc_problem = ""
        self._check_after = self._dir_after = None
        self.installing = False
        self.location_problems = []
        self.iso_var = tk.StringVar(value=iso)
        self.dir_var = tk.StringVar(value=str(default_dir or DEFAULT_DIR))
        self.mode = tk.IntVar(value=1 if iso and Path(iso.strip('" ')).is_dir() else 0)  # 0 an image, 1 a folder

        self._build_rows()
        self._build_progress()
        self.disc_card = ui.Card(self.aside, tr("Your disc"))
        self.dir_card = ui.Card(self.aside, tr("Your folder"))
        self.about_card = ui.Card(self.aside, tr("What the installer does"))
        self.about_card.paragraph(
            tr("The installer reads your ISO and builds the game on this PC. If this PC doesn't "
               "have Microsoft's C++ build tools yet, it downloads and installs them first "
               "(Visual Studio Build Tools, several GB; Windows asks for administrator "
               "permission), so the first install can take a while.") if IS_WINDOWS else
            tr("The installer reads your ISO and builds the game on this PC. It needs Clang, CMake, Ninja and a "
               "few development libraries: if any are missing, it tells you which packages to install."))
        for card in (self.disc_card, self.dir_card, self.about_card):
            card.pack(anchor="w", pady=ui.px((0, 12)))

        self.go_btn = ui.Button(self.footer, tr("Install"), self.start, style="accent", font=ui.condensed(26),
                                height=56, padx=38)
        self.go_btn.pack(side="right", pady=ui.px(13))
        big = dict(font=ui.text(15, True), height=56, padx=20)
        self.locate_btn = None
        if on_locate:
            self.locate_btn = ui.Button(self.footer, tr("Locate install"), on_locate, **big)
            self.locate_btn.pack(side="right", padx=ui.px((0, 12)))
        ui.Button(self.footer, tr("Open log"), self.open_log, **big).pack(side="right", padx=ui.px((0, 12)))
        self.back_btn = None
        if on_back:
            self.back_btn = ui.Button(self.footer, tr("Back"), on_back, **big)
            self.back_btn.pack(side="left", padx=ui.px((0, 22)))
        self.foot_middle = tk.Frame(self.footer, bg=ui.BG)
        self.foot_middle.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(self.foot_middle, bg=ui.BG)
        inner.place(relx=0, rely=0.5, anchor="w", relwidth=1)
        self.status_var = tk.StringVar()
        self.status_label = ui.wrapped(inner, "", ui.text(15, True), ui.FG, ui.BG, ui.px(400))
        self.status_label.configure(textvariable=self.status_var)
        self.status_label.pack(fill="x")
        self.sub_label = ui.wrapped(inner, "", ui.text(13), ui.DIM, ui.BG, ui.px(400))
        self.sub_label.pack(fill="x", pady=ui.px((1, 0)))

        self.iso_var.trace_add("write", lambda *_: self._disc_changed())
        self.mode.trace_add("write", lambda *_: self._mode_picked())
        self.dir_var.trace_add("write", lambda *_: self._dir_changed())
        self.show_list()
        self.check_location()
        self.after(100, self.poll)
        if self.iso_var.get():
            self.after(50, self.read_disc)

    # the page -------------------------------------------------------------
    def _build_rows(self):
        self.list = ui.Column(self)
        inner = self.list.inner
        self.rows = []
        self._next = 0

        def put(widget, top=0, bottom=0):
            widget.grid(row=self._next, column=0, sticky="ew", pady=ui.px((top, bottom)))
            self._next += 1

        def row(name, hint=""):
            r = ui.Row(inner, name, hint)
            put(r.frame)
            self.rows.append(r)
            return r

        put(ui.heading(inner, tr("Game disc")), 4, 2)
        r = row(tr("Source"), tr("An image of the disc, or a folder you extracted it into."))
        ui.Selector(r.ctl, [tr("Disc image (.iso)"), tr("Extracted folder")], self.mode.get, self.mode.set,
                    self.mode).pack()
        self.source_row = row("", " ")
        self.source_btn = ui.Button(self.source_row.ctl, "", self.pick_source)
        self.source_btn.pack()
        self.lang_row = row(tr("Language"), tr("The language of the game's speech, menus and subtitles, and of the "
                                               "launcher."))
        self.lang_row.frame.grid_remove()
        put(ui.heading(inner, tr("Install location")), 14, 2)
        # The path can be typed (user, 4 Dec: 0.2.9), or picked with Change; checked as it's typed (check_location).
        frame = tk.Frame(inner, bg=ui.BG)
        put(frame, 6)
        ui.Button(frame, tr("Change"), self.pick_dir).pack(side="right", padx=ui.px((12, 0)))
        self.dir_field = ui.Field(frame, self.dir_var, height=44, width=0)
        self.dir_field.pack(side="left", fill="x", expand=True)
        self._draw_source()

    def _build_progress(self):
        """The install's own page: the bar, what it's doing, and the build's log."""
        self.work = ui.Column(self)
        inner = self.work.inner
        self.bar_view = ui.Progress(inner)
        self.bar_view.grid(row=0, column=0, sticky="ew", pady=ui.px((10, 0)))
        line = tk.Frame(inner, bg=ui.BG)
        line.grid(row=1, column=0, sticky="ew", pady=ui.px((8, 0)))
        self.percent = tk.Label(line, font=ui.text(14), fg=ui.DIM, bg=ui.BG)
        self.percent.pack(side="right")
        self.doing = ui.wrapped(line, "", ui.text(15, True), ui.FG, ui.BG, ui.px(700))
        self.doing.pack(side="left")
        box = tk.Frame(inner, bg=ui.FIELD, highlightthickness=1, highlightbackground=ui.EDGE, padx=ui.px(12), pady=ui.px(10))
        box.grid(row=2, column=0, sticky="nsew", pady=ui.px((14, 0)))
        self.log_box = box
        self.details = tk.Text(box, bg=ui.FIELD, fg=ui.DIM, font=("Consolas", -ui.px(13)), bd=0, wrap="none",
                               state="disabled", highlightthickness=0, width=10, height=5)
        self.details.pack(fill="both", expand=True)
        box.pack_propagate(False)

    def show_list(self):
        self.title.configure(text=tr("Install the game"))
        self.show_column(self.list)
        self.update_state()

    def show_work(self, title):
        self.title.configure(text=title)
        self.show_column(self.work)
        self.sized()

    def sized(self):
        for r in self.rows:
            r.fit(self.list_width)
        self.doing.configure(wraplength=max(ui.px(200), self.list_width - ui.px(90)))
        self.log_box.configure(height=max(ui.px(160), self.list_area.winfo_height() - ui.px(90)))
        room = max(ui.px(200), self.foot_middle.winfo_width() - ui.px(24))
        for label in (self.status_label, self.sub_label):
            label.configure(wraplength=room)
        self._draw_source()
        self.update_state()

    def update_state(self):
        """The cards, the footer and what can be pressed, from the disc and the folder."""
        disc_ok = bool(self.disc and self.disc.edition)
        e = self.disc.edition if disc_ok else None
        self.disc_card.clear()
        if disc_ok:
            self.disc_card.paragraph("✓ " + tr("Disc: {edition} (media ID {id})", edition=tr(e.name), id=e.media_id))
            if len(e.languages) == 1:
                self.disc_card.paragraph(tr("Your disc has the game in {language} only.",
                                            language=language_word(e.languages[0])))
        elif self.disc_problem:
            self.disc_card.paragraph("✗ " + self.disc_problem, ui.WARN)
        else:
            self.disc_card.paragraph(tr("No disc chosen yet"))
        ready = disc_ok and not self.location_problems and not self.installing
        if not self.exe:
            self.go_btn.enable(ready)
            if not self.installing and not self.stopped:
                self.status_var.set(tr("Ready to install") if ready else tr("Choose your game disc image or folder")
                                    if not disc_ok else tr("Choose another install location"))
                self.sub_label.configure(text=tr("The game is built on this PC from your own disc."))
        self.dir_field.entry.configure(state="disabled" if self.installing else "normal")
        for button in (self.back_btn, self.locate_btn):
            if button:
                button.enable(not self.installing)

    stopped = False  # the last install stopped: the footer keeps saying so until something changes

    # the disc -------------------------------------------------------------
    def _draw_source(self):
        folder = self.mode.get() == 1
        self.source_row.name.configure(text=tr("Extracted folder location") if folder else tr("Disc image location"))
        self.source_btn.set_text(tr("Choose folder") if folder else tr("Choose ISO"))
        path = self.iso_var.get().strip('" ')
        room = max(ui.px(200), self.list_width - ui.px(self.source_btn.w + 40))
        self.source_row.set_hint(ui.shorten(path, tkfont.Font(self, font=ui.text(13)), room) if path else
                                 tr("No disc chosen yet"))

    def _mode_picked(self):
        path = Path(self.iso_var.get().strip('" ')) if self.iso_var.get() else None
        if path and path.exists() and path.is_dir() != (self.mode.get() == 1):
            self.iso_var.set("")  # a path of the other kind is cleared
        self._draw_source()

    def _draw_languages(self):
        """The game's language, when the disc has a choice of them."""
        for child in self.lang_row.ctl.winfo_children():
            child.destroy()
        langs = list(self.disc.edition.languages) if self.disc and self.disc.edition else []
        if len(langs) < 2:
            self.lang_row.frame.grid_remove()
            return
        ui.Selector(self.lang_row.ctl, [tr(name) for name in langs],
                    lambda: langs.index(self.game_language) if self.game_language in langs else 0,
                    lambda i: setattr(self, "game_language", langs[i])).pack()
        self.lang_row.fit(self.list_width)
        self.lang_row.frame.grid()

    def pick_source(self):
        if self.installing:
            return
        if self.mode.get() == 0:
            p = filedialog.askopenfilename(title=tr("Choose your game disc image"),
                                           filetypes=[(tr("Disc images"), "*.iso"), (tr("All files"), "*.*")])
        else:
            p = filedialog.askdirectory(title=tr("Choose the folder you extracted the game into (it has default.xex)"))
        if p:
            self.iso_var.set(str(Path(p)))

    def _disc_changed(self):
        self.disc, self.disc_problem, self.stopped = None, "", False
        self._draw_source()
        self._draw_languages()
        self.update_state()
        if self._check_after:
            self.after_cancel(self._check_after)
        self._check_after = self.after(400, self.read_disc)

    def read_disc(self):
        """Reads the chosen disc's default.xex: shows which disc it is, blocks one that isn't supported. An unexpected
        error is shown on the disc's card (and printed), not lost in Tk's callback handler."""
        self._check_after = None
        try:
            self.disc, self.disc_problem = self._read_disc()
        except (InstallError, OSError) as e:
            self.disc_problem = str(e)
        except Exception as e:  # noqa: BLE001 - shown to the user instead of vanishing
            traceback.print_exc()
            self.disc_problem = f"{type(e).__name__}: {e}"
        self._draw_languages()
        self.update_state()

    def _read_disc(self):
        """(the supported disc or None, what's wrong with it)"""
        words = self.iso_var.get().strip('" ')
        path = Path(words)
        if not words or not path.exists():
            return None, ""
        if path.is_dir() and game_folder(path) is None:
            return None, tr("This folder has no default.xex. Choose the folder you extracted "
                            "the game disc into (it has default.xex), or your .iso file.")
        disc = read_disc(path)
        if disc.edition is None:
            return None, unsupported_message(disc)
        # The installer stays in Windows' language; the language picked here is the game's and the launcher's (user,
        # 6 Dec). At first: the installer's language if the disc has it (French on the English/French disc on French
        # Windows), else the disc's first.
        e = disc.edition
        self.game_language = e.languages[e.codes.index(self.language)] if self.language in e.codes else e.languages[0]
        return disc, ""

    # the location ---------------------------------------------------------
    def _dir_changed(self):
        """The path changed (typed or picked): checked once typing pauses, so every key doesn't probe the drive."""
        self.stopped = False
        if self._dir_after:
            self.after_cancel(self._dir_after)
        self._dir_after = self.after(300, self.check_location)

    def check_location(self):
        """The install location's checks, on its card: the characters the build tools can't take and too little free
        space stop the install; inside another install and a long path are warnings (asked again at Install)."""
        self._dir_after = None
        text_path = self.dir_var.get().strip('" ')
        root = Path(text_path)
        lines, problems = [], []
        if not text_path or not root.is_absolute():
            # A typed path that isn't a full one (empty, or no drive): nothing else can be checked yet.
            text = tr("Type a full path, for example {example}", example=str(DEFAULT_DIR))
            problems.append(text)
            lines.append("✗ " + text)
        else:
            bad = sorted(set(str(root)) & set("[]*?;#$%!&^`~'"))
            if bad or not str(root).isascii():
                text = tr("The path has characters the build tools can't handle: {characters}",
                          characters=" ".join(bad) if bad else tr("non-English letters"))
                problems.append(text)
                lines.append("✗ " + text)
            else:
                lines.append("✓ " + tr("No special characters in the path"))
            outer = enclosing_install(root)
            lines.append("! " + tr("Inside another install or build folder: {outer}", outer=outer) if outer else
                         "✓ " + tr("Not inside another install or build folder"))
            long_path = IS_WINDOWS and len(str(root)) + BUILD_PATH_EXTRA > MAX_BUILD_PATH
            lines.append("! " + tr("The path is long ({length} characters): the build may fail", length=len(str(root)))
                         if long_path else "✓ " + tr("Path short enough for the build"))
            probe = root
            while not probe.exists() and probe != probe.parent:
                probe = probe.parent
            try:
                free = shutil.disk_usage(probe).free / 1e9
            except OSError:
                free = None
            if free is not None and free < MIN_FREE_GB:
                text = tr("Not enough free space: about {needed} GB needed, {free} GB free", needed=MIN_FREE_GB,
                          free=f"{free:.0f}")
                problems.append(text)
                lines.append("✗ " + text)
            elif free is not None:
                lines.append("✓ " + tr("Enough free space: about {needed} GB needed, {free} GB free", needed=MIN_FREE_GB,
                                        free=f"{free:.0f}"))
        self.location_problems = problems
        self.dir_card.clear()
        for line in lines:
            self.dir_card.paragraph(line, None if line.startswith("✓") else ui.WARN)
        self.update_state()

    def pick_dir(self):
        if self.installing:
            return
        p = filedialog.askdirectory(title=tr("Choose install location"))
        if p:
            self.dir_var.set(str(Path(p) / "QuantumOfSolacePC"))

    # install --------------------------------------------------------------
    def busy(self):
        return bool(self.worker and self.worker.is_alive())

    def open_log(self):
        log = Path(self.dir_var.get()) / "install.log"
        if log.exists():
            try:
                open_path(log)
            except OSError as e:
                messagebox.showerror(tr("Log"), str(e))
        else:
            messagebox.showinfo(tr("Log"), tr("There's no install log yet."))

    def start(self):
        if self.exe:
            if self.on_installed:
                return self.on_installed(self.exe, self.game, self.root_dir, self.edition_id, self.installed_language)
            return start_game([self.exe, "--game_data_root", self.game, "--gpu_plugin", default_plugin(self.exe)],
                              Path(self.exe).parent)
        self.stopped = False
        if self._dir_after:  # a path typed just now: check it before installing there
            self.after_cancel(self._dir_after)
            self.check_location()
        if not (self.disc and self.disc.edition) or self.location_problems or self.busy():
            return
        iso = Path(self.iso_var.get().strip('" '))
        root = Path(self.dir_var.get().strip('" '))
        outer = enclosing_install(root)
        if outer is not None and not messagebox.askyesno(
                tr("Install location"),
                tr("This location is inside another install or build folder:\n{outer}\n\nThe game would be built "
                   "in a folder deep inside it, easy to mix up with the one already there. Install into a new, empty "
                   "folder instead, for example {folder}.\n\nInstall here anyway?", outer=outer, folder=DEFAULT_DIR)):
            return
        if IS_WINDOWS and len(str(root)) + BUILD_PATH_EXTRA > MAX_BUILD_PATH and not messagebox.askyesno(
                tr("Install location"),
                tr("This location's path is long ({length} characters). The build makes folders deep inside it, and "
                   "paths that long can make it fail. A shorter location is safer, for example {folder}.\n\nInstall "
                   "here anyway?", length=len(str(root)), folder=DEFAULT_DIR)):
            return
        self.root_dir = root
        self.installing = True
        self.show_work(tr("Installing"))
        self.bar_view.set(0)
        self.percent.configure(text="0%")
        self.status_var.set(tr("Installing..."))
        self.sub_label.configure(text=tr("Keep this window open. You can use your PC meanwhile."))
        self.update_state()
        game_language = self.game_language if self.game_language in self.disc.edition.languages \
            else self.disc.edition.languages[0]
        self.worker = threading.Thread(target=Installer(iso, root, self.q, game_language).run, daemon=True)
        self.worker.start()

    def _finished(self):
        self.installing = False
        self.update_state()

    def poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "log":
                    self.details.config(state="normal")
                    self.details.insert("end", msg[1] + "\n")
                    lines = int(self.details.index("end-1c").split(".")[0])
                    if lines > 3000:
                        self.details.delete("1.0", f"{lines - 3000}.0")
                    self.details.see("end")
                    self.details.config(state="disabled")
                elif kind == "status":
                    self.doing.configure(text=msg[1])
                elif kind == "progress":
                    self.bar_view.set(msg[1])
                    self.percent.configure(text=f"{int(msg[1] * 100)}%")
                elif kind == "done":
                    self.exe, self.game = msg[1], msg[2]
                    self.edition_id, self.installed_language = msg[3], msg[4]
                    self.title.configure(text=tr("Installed"))
                    self.doing.configure(text="")
                    self.status_var.set(tr("Installed! A desktop shortcut was created."))
                    self.sub_label.configure(text="")
                    self.go_btn.set_text(tr("Continue") if self.on_installed else tr("Play"))
                    self.go_btn.enable(True)
                    self._finished()
                elif kind == "error":
                    self.stopped = True
                    self.status_var.set(tr("Install stopped. See the message, or click \"Open log\"."))
                    self.sub_label.configure(text="")
                    self._finished()
                    self.show_list()
                    messagebox.showerror(tr("Install stopped"), msg[1])
        except queue.Empty:
            pass
        self.after(100, self.poll)


def hide_title_bar_text(hwnd):
    """Windows: the title bar without its icon and name (user, 23 Dec), the buttons kept. The window still has both, so
    the taskbar and Alt+Tab show them: SetWindowThemeAttribute only stops the title bar drawing them."""
    # WTA_NONCLIENT (1) takes WTA_OPTIONS {flags, mask}: WTNCA_NODRAWCAPTION 1, WTNCA_NODRAWICON 2, and
    # WTNCA_NOSYSMENU 4, so the hidden icon's spot doesn't open its menu.
    options = (ctypes.c_uint32 * 2)(7, 7)
    ctypes.windll.uxtheme.SetWindowThemeAttribute(ctypes.c_void_p(hwnd), 1, ctypes.byref(options),
                                                  ctypes.sizeof(options))
    # Redraw the frame: SWP_NOSIZE 1, NOMOVE 2, NOZORDER 4, NOACTIVATE 0x10, FRAMECHANGED 0x20.
    ctypes.windll.user32.SetWindowPos(ctypes.c_void_p(hwnd), None, 0, 0, 0, 0, 0x37)


def style_title_bar(window, hide_text=False):
    """Windows 11: the title bar in the theme's colours (user, 4 Dec): parchment caption, charcoal title, border,
    through DwmSetWindowAttribute (DWMWA_BORDER_COLOR 34, DWMWA_CAPTION_COLOR 35, DWMWA_TEXT_COLOR 36). Windows 10
    has no such attributes and ignores them; elsewhere the desktop draws the title bar.
    Tk makes a window's frame (which owns the title bar) only when the window is first shown, so this waits for that
    (<Map>); wm_frame() then gives the frame's handle."""
    if not IS_WINDOWS:
        return

    def apply(_event=None):
        try:
            hwnd = int(window.wm_frame(), 16)
            if not hwnd:
                return
            dark = ctypes.c_int(1 if ui.DARK_MODE else 0)  # Windows 10's title bar has no colours, only dark or light
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), 20, ctypes.byref(dark),
                                                       ctypes.sizeof(dark))
            for attribute, colour in ((34, ui.EDGE), (35, ui.BG), (36, ui.FG)):
                rgb = int(colour[1:], 16)
                colorref = ctypes.c_uint32(((rgb & 0xFF) << 16) | (rgb & 0xFF00) | (rgb >> 16))  # 0x00BBGGRR
                ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attribute, ctypes.byref(colorref),
                                                           ctypes.sizeof(colorref))
            if hide_text:
                hide_title_bar_text(hwnd)
        except (AttributeError, OSError, ValueError, tk.TclError):
            pass

    if window.winfo_ismapped():
        apply()
    else:
        # Once: <Map> also fires for every child widget shown later, so keep only the window's own first one.
        def first_map(event):
            if event.widget is window:
                window.unbind("<Map>", binding)
                apply()
        binding = window.bind("<Map>", first_map, add="+")


def make_root(title, hide_title_text=False):
    ui.follow_screen()
    root = tk.Tk()
    root.title(title)
    root.configure(bg=ui.BG)
    style_title_bar(root, hide_title_text)
    icon = resource_dir() / "icon.ico"
    png = resource_dir() / "icon.png"  # Linux: Tk takes window icons as pictures, not .ico files
    try:
        if IS_WINDOWS and icon.exists():
            root.iconbitmap(default=str(icon))
        elif png.exists():
            root.iconphoto(True, tk.PhotoImage(file=str(png)))
    except tk.TclError:
        pass
    return root


if __name__ == "__main__":
    r = make_root(f"{APP_NAME} - Install & Play")
    r.geometry("{}x{}".format(*ui.px(ui.WINDOW)))
    import launcher_text

    start = launcher_text.system_language()  # Windows' language if a supported disc has it, else English
    launcher_text.set_language(start if start in editions.installer_codes(supported_editions()) else "en")
    InstallView(r, language_choice=launcher_text.language()).pack(fill="both", expand=True)
    r.mainloop()
