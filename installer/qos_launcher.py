"""
007: Quantum of Solace - PC launcher.

Shows the installer if the game isn't installed yet; otherwise a settings screen and a Play button.
On Play it starts qos.exe with the matching ReXGlue command-line settings and the native
renderer's environment settings. None of the game's files are changed.

Settings are saved in %LOCALAPPDATA%\\QuantumOfSolacePC\\settings.json.
Adapted from the Eat Lead port's launcher (thegh0sts/EAT-LEAD-X360-PORT), itself from the Bourne
Conspiracy port's (thegh0sts/bourne-conspiracy-x360-recomp). Look: the design canvas "007 Quantum of
Solace launcher mockup".
"""

import json
import mmap
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

import editions
import launcher_text
import xex_achievements
from launcher_text import tr, tr_label
from qos_installer import (ACCENT, ACCENT_HOVER, APP_NAME, BG, EDGE, EDGE_HOVER, KNOB, PANEL, GROUND_TOP, ON_GROUND, ON_GROUND_DIM,
                           TAB_OFF, TAB_OFF_HOVER, TROUGH, WARN, GroundBar, PosterHeader, TRACK_OFF, UNLIT, UNLIT_HOVER, IS_WINDOWS, SlimScrollbar, clean_env, data_home, desktop_dir, dropdown, DIM,
                           exe_name, FG, GAME_TITLE, LAUNCHER_HOME, ON_ACCENT, open_path, plugin_glob, TITLE_FONT, TITLE_TEXT,
                           InstallView, install_info_path, make_root, start_game, supported_editions, ODD_ROW,
                           setup_style, style_title_bar, use_theme)
import qos_installer


def use_launcher_theme(dark):
    """Light or dark (user, 6 Dec): qos_installer's colours, and this module's copies of them (imported above by
    name), so everything drawn from here on takes them."""
    use_theme(dark)
    g = globals()
    for key in qos_installer.THEME_KEYS:
        if key in g:
            g[key] = getattr(qos_installer, key)

VERSION = "0.4.0"
# The last launcher version that changed the game itself: installs built before it are asked to rebuild.
GAME_VERSION = "0.4.0"
RELEASES_API = "https://api.github.com/repos/thegh0sts/007-QOS-X360-PORT/releases/latest"
RELEASES_URL = "https://github.com/thegh0sts/007-QOS-X360-PORT/releases/latest"
# The release file "Download and update" fetches: the Windows launcher, or the Linux one (the GitHub workflow's
# QuantumOfSolace-linux-x86_64, one program like the .exe).
UPDATE_ASSET = "QuantumOfSolace.exe" if IS_WINDOWS else "QuantumOfSolace-linux-x86_64"
SETTINGS_PATH = LAUNCHER_HOME / "settings.json"

TABS = ("Game Setup", "Display", "Graphics", "Audio", "Controls", "Cheats", "Multiplayer", "Saves", "Achievements", "Credits")
# The Credits tab: (name, what it gave the port, website or None). Names aren't translated; the texts are.
CREDITS = [
    ("ReXGlue SDK", "The recompiler and runtime that turn the Xbox 360 game into a PC program, built from the Xenia "
                    "emulator.", "https://github.com/rexglue/rexglue-sdk"),
    ("Skullburglar", "The native Vulkan renderer and SDK performance patches. BSD 3-Clause licence.",
     "https://github.com/nlwstein/skullburglar"),
    ("Xenia", "The Xbox 360 emulator the SDK's runtime comes from. Xenia Canary's game patch notes (by Sowa_95) "
              "pointed to the frame limiter.", "https://xenia.jp"),
    ("AMD FidelityFX", "FSR 1 upscaling and CAS sharpening.", "https://gpuopen.com"),
    ("miniz", "Decompression for the game's files. MIT licence.", "https://github.com/richgel999/miniz"),
    ("Marcellus", "The typeface of the launcher's title, by Brian J. Bonislawsky. SIL Open Font License.",
     "https://fonts.google.com/specimen/Marcellus"),
    ("Launcher", "Adapted from this author's Eat Lead and The Bourne Conspiracy ports.", None),
]
# The game's languages (english\, french\ on the disc) -> XLanguage ids (--user_language).
LANGUAGES = {name: lang[2] for name, lang in editions.LANGUAGES.items()}  # game language -> XLanguage id

RESOLUTIONS = ["Original (720p)", "1080p", "1440p", "4K"]
# Display mode, one selector (user, 7 Dec; a Fullscreen switch before, as in Wanted's launcher): Fullscreen switches
# the display itself to the output resolution (the SDK's fullscreen_exclusive, at the screen's best refresh rate for
# it); Borderless covers the screen with a window at the desktop's own display mode (fast Alt+Tab, overlays work, the
# output resolution scaled to the screen; what "Fullscreen" was until 7 Dec); Windowed is a window sized to the output
# resolution (shrunk to fit the screen).
DISPLAY_MODES = ["Fullscreen", "Borderless", "Windowed"]
RES_FLAG = {"1080p": "1080p", "1440p": "1440p", "4K": "4k"}
RES_SIZE = {"Original (720p)": (1280, 720), "1080p": (1920, 1080), "1440p": (2560, 1440), "4K": (3840, 2160)}
# Render resolution: the size the native renderer draws at (BOTS_GFX_RENDER_SCALE); the game itself draws 1280x720.
# 1.5x (1920x1080) checked in this game on 2026-11-29: no problems (in Eat Lead, where this launcher came from, effects
# that work from exact pixel positions broke at 1.5x; 007's don't).
SCALES = ["1280×720 (original)", "1920×1080", "2560×1440", "3840×2160 (demanding)"]
SCALE_FACTOR = {SCALES[0]: 1, SCALES[1]: 1.5, SCALES[2]: 2, SCALES[3]: 3}
# SMAA 1x (native 0121, BOTS_GFX_SMAA): smoother edges than no AA without FXAA's blur (A/B 29 Nov).
AA = ["Off", "SMAA", "FXAA"]  # "FXAA (strong)" dropped in 0.2.5 (saved choice becomes FXAA)
# How the picture is scaled to the window (the runtime presenter's --present_effect, Vulkan and D3D12 alike): AMD
# FidelityFX FSR 1 (EASU upscaling + RCAS sharpening) or CAS (sharpening). Spatial only: FSR 2/3 need motion vectors,
# which the native renderer doesn't make.
UPSCALING = ["Bilinear (original)", "AMD FSR 1", "AMD CAS (sharpen only)"]
UPSCALING_EFFECT = {UPSCALING[1]: "fsr", UPSCALING[2]: "cas"}
FXAA_MODE = {"FXAA": "1"}
TEXTURE_FILTERING = ["Game's own", "Anisotropic 4x", "Anisotropic 8x", "Anisotropic 16x"]
ANISOTROPY = {TEXTURE_FILTERING[1]: 4, TEXTURE_FILTERING[2]: 8, TEXTURE_FILTERING[3]: 16}
# --frame_rate (src/fps_unlock.cpp: com_maxfps): the engine times its frames in real milliseconds, so any rate runs at
# normal speed. Above 30 some scripted moments may misbehave (Xenia Canary's notes for its 60 FPS patch). 120 (user,
# 27 Nov): no refresh waits (fps_unlock.cpp) and balance beams scaled (balance_fix.cpp); busy scenes may drop below
# it. Multiplayer has its own since 0.3.0 (mp_fps, --mp_frame_rate in mp/src/frame_rate_fov.cpp; was held at 60).
FPS = ["30 (original)", "40", "50", "60", "90", "120"]
FPS_RATE = {FPS[0]: 30, FPS[1]: 40, FPS[2]: 50, FPS[3]: 60, FPS[4]: 90, FPS[5]: 120}
FPS_COUNTER = ["Off", "FPS", "Detailed (frame times, GPU, CPU, memory)"]
# Input device (Controls tab). Auto: controllers only, with Xbox or PlayStation prompts to match the one connected
# (keyboard and mouse off, user 24 Nov). The others pick one device and fix the prompts to it
# (src/pad_prompts.cpp --pad_prompts); keyboard and mouse is on only for "Keyboard and mouse".
INPUT_DEVICES = ["Auto", "Keyboard and mouse", "Xbox controller", "PlayStation controller"]
INPUT_PROMPTS = {"Auto": "auto", "Keyboard and mouse": "keyboard", "Xbox controller": "xbox",
                 "PlayStation controller": "playstation"}
# The control maps shown in Controls: the game's default pad layout (buttons_default.cfg in english/code_post_gfx.ff)
# and 007's keyboard binds (src/kbm_binds.cpp, as the PC game's manual). Pad rows: (Xbox name, PlayStation name, what
# it does).
PAD_MAP = [
    ("Left stick", "Left stick", "Move"),
    ("Right stick", "Right stick", "Look"),
    ("RT", "R2", "Fire"),
    ("LT", "L2", "Aim"),
    ("RB", "R1", "Throw grenade"),
    ("LB", "L1", "Switch weapon"),
    ("A", "Cross", "Take cover"),
    ("B", "Circle", "Crouch / stand"),
    ("X", "Square", "Reload / use"),
    ("Y", "Triangle", "Jump / climb"),
    ("Left stick click", "L3", "Sprint"),
    ("Right stick click", "R3", "Take down"),
    ("D-pad up", "D-pad up", "Fire mode"),
    ("D-pad down", "D-pad down", "Silencer"),
    ("D-pad left / right", "D-pad left / right", "Grenade type"),
    ("Back", "Touch pad", "Phone"),
    ("Start", "Options", "Pause"),
]
KBM_MAP = [
    ("W A S D", "Move / Takedowns / Lockpicking"),
    ("Mouse", "Look"),
    ("Left click", "Fire"),
    ("Right click", "Aim"),
    ("G", "Throw grenade"),
    ("1 / 2", "Switch weapon"),
    ("E", "Take cover"),
    ("C", "Crouch / stand"),
    ("R", "Reload"),
    ("F", "Use"),
    ("Space", "Jump / climb"),
    ("Shift", "Sprint"),
    ("Ctrl", "Walk"),
    ("Q", "Take down"),
    ("X", "Fire mode"),
    ("4", "Silencer"),
    ("3", "Grenade type"),
    ("Tab", "Phone"),
    ("Esc", "Pause / back"),
    ("A / D", "Balancing"),
]
# Settings from before the input device choice (launcher 0.1.1: "pad_prompts").
# Render threads (Graphics tab): 1 = the renderer alone (original), 2 = plus the draw-recording thread (native patch
# 0093, BOTS_GFX_RECORD_THREAD), 3 = plus the texture worker (native patch 0099, BOTS_GFX_WORKER), 4 = plus the upload
# worker (native patch 0103, BOTS_GFX_UPLOAD_WORKER). Each includes the ones before it. Auto (default, user 27 Nov)
# picks by the PC's logical processors: the game itself keeps several busy too.
RENDER_THREADS = ["Auto", "1 (original)", "2", "3", "4"]
# Audio buffer: how many of the game's audio frames (256 samples, 5.3 ms) the runtime queues ahead of the sound
# device (audio_maxqframes, 4-64; the runtime's default 8). More rides out CPU hitches that otherwise run the queue
# dry (crackling, gaps: "SDLCallback: no frames queued" in the log), at the cost of a little delay. (From Bourne.)
AUDIO_BUFFER = ["Normal", "Large", "Largest"]
AUDIO_FRAMES = {"Normal": 8, "Large": 16, "Largest": 32}
# Speaker setup (0.3.0, src/audio_options.cpp, --speakers): Auto as Windows' speaker setup (5.1 on a surround
# device, else stereo), or the stereo fold whatever the device: Headphones with the rear channels quieter.
SPEAKERS = ["Auto", "Stereo", "Headphones"]
SPEAKERS_CVAR = {"Auto": "auto", "Stereo": "stereo", "Headphones": "headphones"}


def auto_render_threads():
    n = os.cpu_count() or 4
    return 4 if n >= 12 else 3 if n >= 8 else 2 if n >= 4 else 1


def render_thread_count(value):
    if value == "Auto" or value not in RENDER_THREADS:
        return auto_render_threads()
    return 1 if value == RENDER_THREADS[1] else int(value)
# Detail distance (src/lod.cpp: r_lodScale): how far away models keep their detailed versions.
DETAIL_DISTANCE = ["Original", "Far (2x)", "Very far (4x)", "Maximum (always detailed)"]
LOD_SCALE = {DETAIL_DISTANCE[0]: 1.0, DETAIL_DISTANCE[1]: 0.5, DETAIL_DISTANCE[2]: 0.25, DETAIL_DISTANCE[3]: 0.0}
# Sun shadow range (src/shadows.cpp: a multiplier on the levels' sm_sunSampleSizeNear).
SHADOW_RANGE = ["Original", "Longer (2x)", "Longest (4x)"]
SHADOW_RANGE_SCALE = {SHADOW_RANGE[0]: 1.0, SHADOW_RANGE[1]: 2.0, SHADOW_RANGE[2]: 4.0}
# Motion blur (src/motion_blur.cpp: r_motionblur_enable): the game's (takedowns), never or always.
MOTION_BLUR = ["Original", "Off", "On"]
# Slow motion cheat (src/cheats.cpp): Off, or the game speed its hotkey switches to (--cheat_slow_motion and
# --cheat_slow_motion_speed). One choice since 30 Nov (user); was a switch plus a speed.
SLOW_MOTION = ["Off", "Quarter speed", "Half speed"]
SLOW_MOTION_SPEED = {SLOW_MOTION[1]: 0.25, SLOW_MOTION[2]: 0.5}
OLD_PAD_PROMPTS = {"Keyboard only": "Keyboard and mouse", "Xbox only": "Xbox controller",
                   "PlayStation only": "PlayStation controller"}

DEFAULTS = {
    "display_mode": "Borderless",
    "resolution": "1080p",
    # The original picture by default: render scales, FXAA and forced anisotropy aren't tested in this game yet.
    "render_scale": SCALES[0],
    "aa": "Off",
    "upscaling": UPSCALING[0],
    "texture_filtering": "Game's own",
    # Draw recording, texture and upload workers (native 0093, 0099, 0103), as many as the PC has room for.
    "render_threads": "Auto",
    "audio_buffer": "Normal",
    "speakers": "Auto",
    "dialogue_boost": False,
    "background_mute": True,
    "brightness": 100,
    "fps": "60",
    "mp_fps": "60",
    "vsync": False,  # off: smoother at 60 FPS in heavy scenes (user, 24 Nov)
    "fov": 65,
    "mp_fov": 65,
    "fps_counter": "Off",
    "hide_achievements": False,
    "language": "English",
    "deadzone": 0,
    "vibration": True,
    "input_device": "Auto",
    # Keyboard and mouse (the SDK's keyboard/mouse pad; 007's binds in src/kbm_binds.cpp, mouse look in
    # src/mouse_look.cpp). Sensitivity in % of CoD4 PC's default (0.11 degrees a mouse count).
    "mouse_sensitivity": 100,
    "mouse_invert": False,
    "close_on_play": True,
    # The launcher in dark colours (user, 6 Dec: light by default; the switch on the Last save line).
    "dark_mode": False,
    # The graphics card, by name (vulkan_gpus()), or Auto: the SDK's pick, a dedicated card first (user, 7 Dec).
    "gpu": "Auto",
    # The screen the game opens on (the SDK's monitor, as text: a choice's value): "0" the main screen, "2" the second...
    # (user, 13 Dec, from Wanted: Weapons of Fate).
    "monitor": "0",
    # Renderer status lines every 10 s instead of every minute (BOTS_GFX_STATS_FRAMES, native 0122).
    "detailed_logs": False,
    # The launcher's own language (launcher_text.py): the game's (launcher_language(); English was a backup choice
    # until 6 Dec). A stored "en" for a game in another language now falls back to the game's.
    "launcher_language": "",
    # Multiplayer (qosmp.exe, mp/): the profile's name in System Link games (the SDK's --user_gamertag, 15
    # characters at most) and its XUID, made once per install (load_settings): every player in a game needs their own.
    "gamertag": "Player",
    "xuid": "",
    # A folder with the game's DLC (STFS packages, e.g. the map pack): multiplayer installs what's new in it at its
    # start (mp/src/dlc_folder.cpp, --dlc_folder). Empty: none.
    "dlc_folder": "",
    # DLC packages (their file names) the player removed with the Multiplayer tab's Remove: multiplayer skips them and
    # deletes their installed copy at its next start (--dlc_removed). Add back takes a name off the list.
    "dlc_removed": [],
    # Multiplayer: hosts System Link also sends its game broadcasts to, for networks that drop them (a VPN such as
    # Tailscale, guest Wi-Fi): --netplay_peers, comma-separated. Empty: broadcasts only.
    "host_addresses": "",
    "live_server": "",
    # In-game cutscenes' black bars (src/letterbox.cpp): off keeps the view full screen.
    "cutscene_letterbox": False,
    # Aim assist (src/aim_assist.cpp), the game's Options switches set from here: with a controller Target Follow
    # (lock-on), Target Stick (slowdown) and Target Snap (auto-aim); with keyboard and mouse only Target Snap.
    "aim_follow": False,
    "aim_stick": True,
    "aim_snap": True,
    "kbm_aim_snap": True,
    # Gyro aiming with a controller that has a gyro (src/gyro_aim.cpp; user, 13 Dec): on = --gyro_aim 1, plus only
    # while aiming down the sights (L2) = --gyro_aim 2. Sensitivity in % (100 turns the view as far as the pad).
    "gyro_enabled": False,
    "gyro_ads": False,
    "gyro_sensitivity": 100,
    "gyro_invert": False,
    # Skip the start-up logo videos; the legal screen stays (src/skip_intro.cpp, --skip_intro).
    "skip_intro": False,
    # Cheats (src/cheats.cpp): the engine's own no death / god mode / infinite ammo / notarget, held while on;
    # achievements aren't awarded while any is on.
    "cheat_no_death": False,
    "cheat_god_mode": False,
    "cheat_infinite_ammo": False,
    "cheat_notarget": False,
    # Hotkey cheats (src/cheats.cpp): the switch makes the hotkey work, the hotkey turns it on and off in game.
    "cheat_noclip": False,
    "slow_motion": "Off",
    # Depth of field blur (src/dof.cpp: r_dof_enable), in single player and multiplayer.
    "depth_of_field": True,
    "motion_blur": "Original",
    # Damage blur when hurt (src/effects.cpp: cg_showHurtBlur, cg_showVeryHurtBlur), single player only.
    "damage_blur": True,
    # Bloom (src/effects.cpp + glow_hook.cpp: the glow settings' bloom intensity), both programs.
    "bloom": True,
    # The hit marker when a shot lands (src/hit_markers.cpp, mp/src/hit_markers.cpp).
    "hit_markers": True,
    "detail_distance": "Original",
    "shadow_range": "Original",
}


# --------------------------------------------------------------------------
# Settings and the install
# --------------------------------------------------------------------------

def version_key(tag):
    """'v0.1.0-1' -> (0, 1, 0, 1): numbers to compare; anything else in the tag counts as 0."""
    tag = tag.strip().lstrip("vV")
    main, _, build = tag.partition("-")
    nums = []
    for part in main.split("."):
        digits = "".join(c for c in part if c.isdigit())
        nums.append(int(digits) if digits else 0)
    nums += [0] * (3 - len(nums))
    digits = "".join(c for c in build if c.isdigit())
    return tuple(nums[:3]) + (int(digits) if digits else 0,)


def latest_release(timeout=5):
    """(tag, page URL, QuantumOfSolace.exe download URL or None) of the newest GitHub release, or None."""
    req = urllib.request.Request(RELEASES_API, headers={"Accept": "application/vnd.github+json",
                                                        "User-Agent": f"QuantumOfSolacePC-launcher/{VERSION}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        exe = next((a.get("browser_download_url") for a in data.get("assets", [])
                    if a.get("name", "").lower() == UPDATE_ASSET.lower()), None)
        return data["tag_name"], data.get("html_url") or RELEASES_URL, exe
    except Exception:  # offline, rate-limited, no release yet: no update notice, nothing else
        return None


def download_file(url, dest, progress, timeout=30):
    """Downloads url to dest (via a .part file), calling progress(fraction or None)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": f"QuantumOfSolacePC-launcher/{VERSION}"})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            progress(done / total if total else None)
    part.replace(dest)


def load_settings():
    s = dict(DEFAULTS)
    stored = {}
    try:
        stored = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        s.update(stored)
    except (OSError, ValueError, TypeError):
        pass
    if "render_threads" not in s and "render_thread" in s:  # launcher 0.1.1: a "Second render thread" checkbox
        s["render_threads"] = "2" if s.get("render_thread") else RENDER_THREADS[1]
    if s.get("render_threads_auto") != 1:  # 27 Nov: "2" was the default before Auto, so it moves to Auto once
        if s.get("render_threads") == "2":
            s["render_threads"] = "Auto"
        s["render_threads_auto"] = 1
    if "input_device" not in s or s.get("input_device") not in INPUT_DEVICES:
        s["input_device"] = OLD_PAD_PROMPTS.get(s.get("pad_prompts"), "Auto")
    if "cheat_slow_motion" in s:  # before 30 Nov: a switch plus a speed
        if s.pop("cheat_slow_motion") and s.get("slow_motion", "Off") == "Off":
            s["slow_motion"] = s.get("slow_motion_speed", "Half speed")
        s.pop("slow_motion_speed", None)
    if s.get("aa") == "FXAA (strong)":
        s["aa"] = "FXAA"
    gyro_aim = s.pop("gyro_aim", None)  # 13 Dec, briefly: one Off / Always / While aiming choice
    if gyro_aim in ("Always", "While aiming") and not (isinstance(stored, dict) and "gyro_enabled" in stored):
        s["gyro_enabled"], s["gyro_ads"] = True, gyro_aim == "While aiming"
    if not isinstance(stored, dict) or "display_mode" not in stored:  # before 7 Dec: a Fullscreen switch
        s["display_mode"] = "Windowed" if isinstance(stored, dict) and stored.get("fullscreen") is False \
            else "Borderless"
    s.pop("fullscreen", None)
    for key, values in (("resolution", RESOLUTIONS), ("render_scale", SCALES), ("aa", AA), ("upscaling", UPSCALING),
                        ("texture_filtering", TEXTURE_FILTERING), ("fps", FPS), ("fps_counter", FPS_COUNTER),
                        ("input_device", INPUT_DEVICES), ("render_threads", RENDER_THREADS), ("mp_fps", FPS),
                        ("slow_motion", SLOW_MOTION),
                        ("audio_buffer", AUDIO_BUFFER), ("speakers", SPEAKERS), ("display_mode", DISPLAY_MODES)):
        if s.get(key) not in values:
            s[key] = DEFAULTS[key]
    if not isinstance(stored, dict) or "mp_fov" not in stored:  # 0.3.0: multiplayer's own, from the shared one
        s["mp_fov"] = s.get("fov", 65)
    for key, lo, hi in (("brightness", 50, 200), ("deadzone", 0, 40), ("fov", 65, 110), ("mp_fov", 65, 110),
                        ("monitor", 0, 16), ("gyro_sensitivity", 50, 300)):
        try:
            s[key] = min(hi, max(lo, int(s[key])))
        except (TypeError, ValueError):
            s[key] = DEFAULTS[key]
    s["monitor"] = str(s["monitor"])  # a choice: compared as text
    if not isinstance(s.get("dlc_removed"), list):
        s["dlc_removed"] = []
    s["dlc_removed"] = sorted({str(n) for n in s["dlc_removed"] if re.fullmatch(r"[0-9A-Za-z_.\-]{1,42}", str(n))})
    s["gamertag"] = clean_gamertag(s.get("gamertag"))
    if not re.fullmatch(r"E[0-9A-F]{15}", str(s.get("xuid", ""))):
        # An offline profile's XUID (E000...), random so two PCs don't share one. Saved at once, so it stays the
        # same even if the launcher is closed without saving.
        s["xuid"] = "E000" + os.urandom(6).hex().upper()
        try:
            stored = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            stored = {}
        stored["xuid"] = s["xuid"]
        try:
            LAUNCHER_HOME.mkdir(parents=True, exist_ok=True)
            SETTINGS_PATH.write_text(json.dumps(stored, indent=2), encoding="utf-8")
        except OSError:
            pass
    return s


def clean_gamertag(name):
    """A gamertag the game can show: letters, digits and spaces, 15 characters at most."""
    name = re.sub(r"[^A-Za-z0-9 ]", "", str(name or "")).strip()[:15].strip()
    return name or DEFAULTS["gamertag"]


def clean_host_addresses(text):
    """Host addresses as --netplay_peers takes them: IP addresses or host names, comma-separated, no spaces."""
    items = re.split(r"[,;\s]+", str(text or ""))
    return ",".join(x for x in (re.sub(r"[^A-Za-z0-9.:\-]", "", i) for i in items) if x)


def clean_live_server(text):
    """The Xenia Web Services address as --live_server takes it: no spaces; http:// added when no scheme is given."""
    text = re.sub(r"\s+", "", str(text or ""))
    if text and "://" not in text:
        text = "http://" + text
    return text


# Runtime settings only multiplayer gets (kept out of qos.toml): single player stays as it was.
MP_ONLY_CVARS = ("live_server",)


def toml_cvars(cvars, toml):
    """The settings for one of the game's toml files: qos.toml leaves out the multiplayer-only ones."""
    if toml.name == "qosmp.toml":
        return cvars
    return {k: v for k, v in cvars.items() if k not in MP_ONLY_CVARS}


def save_settings(s):
    LAUNCHER_HOME.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(s, indent=2), encoding="utf-8")


def load_install():
    try:
        info = json.loads(install_info_path().read_text(encoding="utf-8"))
        if Path(info["exe"]).is_file() and (Path(info["game"]) / "default.xex").is_file():
            return info
    except (OSError, ValueError, KeyError):
        pass
    return None


def save_install(exe, game, root=None, edition_id=None):
    """Remembers the install, its disc ("edition", editions/) and that this launcher's version built it ("version")."""
    LAUNCHER_HOME.mkdir(parents=True, exist_ok=True)
    info = {"exe": str(exe), "game": str(game), "root": str(root or Path(exe).parent), "version": VERSION}
    if edition_id:
        info["edition"] = edition_id
    install_info_path().write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info


def built_version(info):
    return (info or {}).get("version") or "0.0.0"


def installer_start_language(s, info):
    """The installer's language: Windows', if the installer offers it (the supported discs' languages), else English;
    for a first install and a reinstall alike (user, 5 Dec: Windows decides the installer's language, the disc the
    game's and the launcher's)."""
    codes = editions.installer_codes(supported_editions())
    code = launcher_text.system_language()
    return code if code in codes and code in launcher_text.LANGUAGE_CODES else "en"


def install_edition(info):
    """The installed game's disc (editions.Edition): saved by the installer, else read from its default.xex. None
    for a game folder that isn't a supported disc (an install from before the disc check)."""
    eds = supported_editions()
    if info and info.get("edition"):
        found = next((e for e in eds if e.id == info["edition"]), None)
        if found:
            return found
    try:
        xex = (Path(info["game"]) / "default.xex").read_bytes() if info else None
    except (OSError, KeyError):
        xex = None
    return editions.identify(eds, xex).edition if xex else None


def game_languages(info):
    """The installed game's languages (English and French for an older install of an unknown disc)."""
    e = install_edition(info)
    return e.languages if e else ["English", "French"]


def game_language(s, info):
    """The game's language: the one chosen at install when the disc has several, else the disc's only one."""
    langs = game_languages(info)
    return s.get("language") if s.get("language") in langs else langs[0]


def launcher_choices(s, info):
    """The launcher's languages: the game's alone (user, 6 Dec: no English backup any more, so no language buttons in
    the header); English for a game in a language the launcher has no text for."""
    code = editions.language_code(game_language(s, info))
    return [code] if code in launcher_text.LANGUAGE_CODES else ["en"]


def launcher_language(s, info):
    """The launcher's language: the one picked in the header if the game's languages allow it, else the game's."""
    choices = launcher_choices(s, info)
    pick = s.get("launcher_language")
    return pick if pick in choices else choices[0]


# --------------------------------------------------------------------------
# The game's user data: saves, achievements, logs
# --------------------------------------------------------------------------

def documents_dir():
    """Where ReXGlue keeps a game's user data folder: Windows' Documents (FOLDERID_Documents), Linux's
    XDG_DATA_HOME / ~/.local/share (rex::filesystem::GetUserFolder). None if it can't be found."""
    if not IS_WINDOWS:
        return data_home()
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

    docs = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
    out = ctypes.c_wchar_p()
    try:
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(docs), 0, None, ctypes.byref(out)) != 0:
            return None
        return Path(out.value)
    except (OSError, AttributeError):
        return None
    finally:
        if out:
            ctypes.windll.ole32.CoTaskMemFree(out)


def logs_dir(info) -> Path:
    return Path(info.get("root") or Path(info["exe"]).parent)


def user_data_dir(info) -> Path:
    """Where the game keeps its saves and achievements: a user_data_root set in qos.toml, else the
    runtime's default, Documents\\qos (Linux: ~/.local/share/qos)."""
    exe = Path(info["exe"])
    try:
        m = re.search(r'^\s*user_data_root\s*=\s*["\']([^"\']+)["\']', (exe.parent / "qos.toml").read_text(
            encoding="utf-8", errors="replace"), re.M)
        if m:
            return Path(m.group(1))
    except OSError:
        pass
    docs = documents_dir() or Path.home() / "Documents"
    return docs / "qos"


def install_summary(s, info) -> str:
    """The Game Setup tab's line under the install's folder: which disc it was installed from and the game's language
    (user, 4 Dec: helps with bug reports now that there are several discs). Empty for an unknown disc."""
    edition = install_edition(info)
    if not edition:
        return ""
    return "\n" + tr("Disc: {edition} (media ID {id})", edition=tr(edition.name), id=edition.media_id) + "\n" + \
        tr("Game language: {language}", language=tr(game_language(s, info)))


# Folders in the user data that aren't saves: a backup leaves them out and a restore leaves them alone.
NOT_SAVES = ("cache", "backups")


def backup_saves(info, suffix="") -> Path:
    """Zips the game's user data, leaving out caches and older backups, to <user data>\\backups."""
    root = user_data_dir(info)
    if not root.is_dir():
        raise OSError(f"{root} doesn't exist yet: start the game once first")
    out = root / "backups" / time.strftime(f"saves-%Y%m%d-%H%M%S{suffix}.zip")
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in root.rglob("*"):
            rel = path.relative_to(root)
            if rel.parts and rel.parts[0] in NOT_SAVES:
                continue
            if path.is_file():
                z.write(path, rel)
    return out


# Automatic backups (user, 6 Dec): on the first Play after a new build of the game (a reinstall or an update rebuilds
# qos.exe), the saves are zipped first, as Back up saves does, before the new build first reads them. The last
# AUTO_BACKUPS are kept; backups made with the button are never removed.
AUTO_SUFFIX = "_new-build"
AUTO_BACKUPS = 3


def build_stamp(exe: Path) -> str:
    """Which build qos.exe is: its size and time, which a rebuild changes."""
    st = exe.stat()
    return f"{st.st_size}:{int(st.st_mtime)}"


def has_saves(info) -> bool:
    """The user data holds something to back up (anything but cache/ and backups/)."""
    root = user_data_dir(info)
    return root.is_dir() and any(child.name not in NOT_SAVES for child in root.iterdir())


def auto_backup_saves(info) -> Path:
    """An automatic backup (..._new-build.zip); the older automatic ones beyond AUTO_BACKUPS are removed."""
    out = backup_saves(info, AUTO_SUFFIX)
    autos = sorted(out.parent.glob(f"saves-*{AUTO_SUFFIX}.zip"))
    for old in autos[:-AUTO_BACKUPS]:
        try:
            old.unlink()
        except OSError:
            pass
    return out


def saves_backup_entries(path: Path):
    """A backup's files, checked before anything is replaced: relative paths only, none under cache/ or backups/.
    Raises ValueError for a zip that isn't a saves backup."""
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
    if not names:
        raise ValueError("empty")
    for n in names:
        parts = Path(n.replace("\\", "/")).parts
        if n.startswith(("/", "\\")) or ":" in n or ".." in parts or (parts and parts[0] in NOT_SAVES):
            raise ValueError(n)
    return names


def restore_saves(info, backup: Path) -> Path:
    """Puts a backup made by backup_saves back: the current saves are backed up first (..._before-restore.zip, the
    returned path), then everything in the user data but cache/ and backups/ is replaced by the backup's files."""
    root = user_data_dir(info)
    saves_backup_entries(backup)
    before = backup_saves(info, "_before-restore") if root.is_dir() else None
    for child in list(root.iterdir()) if root.is_dir() else []:
        if child.name in NOT_SAVES:
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()
    with zipfile.ZipFile(backup) as z:
        z.extractall(root)
    return before


def game_running(info) -> bool:
    """qos.exe or qosmp.exe of any install is running (a restore under a running game would be overwritten by it)."""
    names = ("qos.exe", "qosmp.exe") if IS_WINDOWS else ("qos", "qosmp")
    try:
        if IS_WINDOWS:
            out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, errors="replace",
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=10).stdout.lower()
            return any(f'"{n}"' in out for n in names)
        out = subprocess.run(["ps", "-eo", "comm="], capture_output=True, text=True, timeout=10).stdout.split()
        return any(n in out for n in names)
    except (OSError, subprocess.SubprocessError):
        return False


def save_display_name(header: Path):
    """A save's name: XCONTENT_DATA's display name (UTF-16BE, at offset 8) in the runtime's <name>.header."""
    try:
        data = header.read_bytes()[8:8 + 256]
        name = data.decode("utf-16-be", errors="ignore").split("\0", 1)[0].strip()
        return name or None
    except OSError:
        return None


# The single-player levels by the map name a save's header keeps, with their titles: the game's own (its Live
# presence strings, translated in launcher_text.py; "Siena Rooftops" from its own string).
MISSIONS = {
    "whites_estate": "White's Estate", "siena": "Siena", "siena_rooftops": "Siena Rooftops",
    "operahouse": "Opera House", "sink_hole": "Sink Hole", "shantytown": "Shanty Town",
    "constructionsite": "Construction Site", "sciencecenter_a": "Science Center Exterior",
    "sciencecenter_b": "Science Center Interior", "airport": "Airport", "montenegrotrain": "Montenegro Train",
    "casino": "Casino Royale", "casino_poison": "Casino Poison", "barge": "Barge", "gettler": "Venice",
    "eco_hotel": "Eco Hotel", "haines_estate": "Haines Estate",
}
# g_gameskill 0-3, the names the achievements use.
DIFFICULTIES = ["New Recruit", "Field Operative", "Agent", "007"]


def read_save_header(folder: Path):
    """The level and difficulty of a saved game: the engine's SaveHeader at the start of the save file
    (big-endian; map name at 0x20, 256 bytes; skill at 0x424). None for a file that isn't one."""
    files = [folder / folder.name] + sorted(f for f in folder.iterdir() if f.is_file()) if folder.is_dir() else []
    for f in files:
        try:
            with open(f, "rb") as fh:
                data = fh.read(0x428)
        except OSError:
            continue
        if len(data) < 0x428:
            continue
        mapname = data[0x20:0x120].split(b"\0", 1)[0].decode("ascii", errors="ignore")
        if not mapname:
            continue
        skill = int.from_bytes(data[0x424:0x428], "big")
        return {"map": mapname, "mission": MISSIONS.get(mapname.lower()),
                "difficulty": DIFFICULTIES[skill] if 0 <= skill < len(DIFFICULTIES) else None}
    return None


def list_saves(root: Path):
    """The game's saved games: <user data>\\<profile>\\<title id>\\00000001\\<file name>\\, newest first."""
    saves = []
    if not root.is_dir():
        return saves
    for folder in root.glob("*/*/00000001/*"):
        if not folder.is_dir():
            continue
        files = [f for f in folder.rglob("*") if f.is_file()]
        modified = max([f.stat().st_mtime for f in files] or [folder.stat().st_mtime])
        header = folder.parent.parent / "Headers" / "00000001" / (folder.name + ".header")
        saves.append({"path": folder, "name": save_display_name(header) or folder.name, "modified": modified,
                      "size": sum(f.stat().st_size for f in files), "header": read_save_header(folder)})
    return sorted(saves, key=lambda s: s["modified"], reverse=True)


def load_achievements(info, language=1):
    """The game's achievements (src/achievement_list.cpp writes the list on every start, xex_achievements.py on
    the launcher's first opening) with their unlock times, or None before either."""
    folder = user_data_dir(info) / "achievements"
    lists = sorted(folder.glob("*-list.json")) if folder.is_dir() else []
    if not lists:
        return None
    data = json.loads(lists[0].read_text(encoding="utf-8"))
    unlocked = {}
    try:
        text = (folder / f"{data.get('title_id', '')}.toml").read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"\[unlocked\.(\d+)\]\s*filetime\s*=\s*(\d+)", text):
            unlocked[int(m.group(1))] = int(m.group(2))
    except OSError:
        pass
    for a in data.get("achievements", []):
        ft = unlocked.get(int(a["id"]))
        a["unlocked"] = None if ft is None else time.localtime(max(0, (ft - 116444736000000000) // 10_000_000))
        a["icon_path"] = folder / a["icon"] if a.get("icon") else None
        for key, plural in (("name", "names"), ("description", "descriptions"),
                            ("locked_description", "locked_descriptions")):
            texts = a.get(plural) or {}
            a[key] = texts.get(str(language)) or texts.get("1") or a.get(key, "")
    return data["achievements"]


def rotate_game_log(log: Path):
    """Start each game session with a fresh log: the runtime appends to its log file, so it grew with every session.
    The last session's is kept as <name>.previous.log (game.previous.log, game_mp.previous.log). (From Bourne 0.3.8.)
    A switch between single player and multiplayer within a session appends to the other program's log, as before."""
    try:
        if log.is_file():
            os.replace(log, log.with_name(log.stem + ".previous.log"))
    except OSError:
        pass  # in use or read-only: the game appends to it as before


def save_crash_report(info) -> Path:
    """Zip the game logs (this session's and the last), the newest crash files, the game's settings files (qos.toml,
    qosmp.toml) and the launcher settings onto the desktop."""
    root = logs_dir(info)
    exe_logs = Path(info["exe"]).parent / "logs"
    logs = [root / f"{name}{suffix}" for name in ("game", "game_mp") for suffix in (".log", ".previous.log")]
    files = [p for p in logs + game_tomls(info) + [root / "install.log", SETTINGS_PATH, install_info_path()]
             if p.is_file()]
    crash = sorted(exe_logs.glob("crash-*.*"), key=lambda p: p.stat().st_mtime, reverse=True) if exe_logs.is_dir() else []
    if crash:
        stem = crash[0].stem  # crash-<pid>: the newest crash's .txt and .dmp
        files += [p for p in crash if p.stem == stem]
    desktop = desktop_dir()
    if not desktop.is_dir():
        desktop = Path.home()
    out = desktop / f"QuantumOfSolace-report-{time.strftime('%Y%m%d-%H%M%S')}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.name)
    return out


# --------------------------------------------------------------------------
# Starting the game
# --------------------------------------------------------------------------

def window_size(s, screen):
    """Window size for windowed mode: the output size, shrunk (keeping its shape) to fit 85% of the screen."""
    w, h = RES_SIZE.get(s["resolution"], (1280, 720))
    if screen:
        sw, sh = int(screen[0] * 0.85), int(screen[1] * 0.85)
        k = min(1.0, sw / w, sh / h)
        if k < 1.0:
            w, h = int(w * k) // 2 * 2, int(h * k) // 2 * 2
    return w, h


def game_args(s, screen=None):
    """The command-line flags the launcher passes to both programs: the renderer, the cheats, the DLC folder. Every
    other setting the launcher owns goes into qos.toml / qosmp.toml instead (game_cvars, sync_game_toml): the command
    line outranks the toml in the runtime, so until 0.2.5 hand edits of the toml looked ignored. The cheats stay
    here so they hold only for a launcher start (the game started on its own has none), and the DLC settings because
    the two programs pass them on to each other (src/title_switch.h copies the command line)."""
    args = ["--gpu_plugin", "native"]
    for cheat in ("cheat_no_death", "cheat_god_mode", "cheat_infinite_ammo", "cheat_notarget", "cheat_noclip"):
        if s.get(cheat):
            args.append(f"--{cheat}=true")
    speed = SLOW_MOTION_SPEED.get(s.get("slow_motion"))
    if speed:
        args += ["--cheat_slow_motion=true", f"--cheat_slow_motion_speed={speed}"]
    # DLC folder: on single player's command line too, so its MULTIPLAYER item passes it on to qosmp.exe (single
    # player ignores it). No trailing backslash: before the closing quote it would escape it.
    dlc = str(s.get("dlc_folder") or "").rstrip("\\/")
    if dlc:
        args.append(f"--dlc_folder={dlc}")
    removed = s.get("dlc_removed") or []
    if removed:
        args.append(f"--dlc_removed={','.join(removed)}")
    return args


def monitor_count():
    """How many screens Windows has (SM_CMONITORS); 1 elsewhere or if it can't tell. (From Wanted: Weapons of Fate.)"""
    try:
        import ctypes
        return max(1, int(ctypes.windll.user32.GetSystemMetrics(80)))
    except (AttributeError, OSError, ValueError):
        return 1


_GPUS = None


def vulkan_gpus():
    """The graphics cards' names in Vulkan's order: the SDK's vulkan_device index is a position in this list. Asked
    of the Vulkan loader (vulkan-1.dll / libvulkan.so.1) through ctypes, once; [] if there's no Vulkan. (From Wanted:
    Weapons of Fate's launcher, 7 Dec.)"""
    global _GPUS
    if _GPUS is not None:
        return _GPUS
    _GPUS = []
    try:
        import ctypes

        class InstanceInfo(ctypes.Structure):  # VkInstanceCreateInfo
            _fields_ = [("sType", ctypes.c_int), ("pNext", ctypes.c_void_p), ("flags", ctypes.c_uint32),
                        ("pApplicationInfo", ctypes.c_void_p), ("enabledLayerCount", ctypes.c_uint32),
                        ("ppEnabledLayerNames", ctypes.c_void_p), ("enabledExtensionCount", ctypes.c_uint32),
                        ("ppEnabledExtensionNames", ctypes.c_void_p)]
        vk = ctypes.WinDLL("vulkan-1.dll") if IS_WINDOWS else ctypes.CDLL("libvulkan.so.1")
        vk.vkCreateInstance.restype = ctypes.c_int
        vk.vkCreateInstance.argtypes = [ctypes.POINTER(InstanceInfo), ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
        vk.vkEnumeratePhysicalDevices.restype = ctypes.c_int
        vk.vkEnumeratePhysicalDevices.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
        vk.vkGetPhysicalDeviceProperties.restype = None
        vk.vkGetPhysicalDeviceProperties.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        vk.vkDestroyInstance.restype = None
        vk.vkDestroyInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        info = InstanceInfo(sType=1)  # VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, no application info or extensions
        instance = ctypes.c_void_p()
        if vk.vkCreateInstance(ctypes.byref(info), None, ctypes.byref(instance)) != 0:
            return _GPUS
        try:
            count = ctypes.c_uint32(0)
            vk.vkEnumeratePhysicalDevices(instance, ctypes.byref(count), None)
            devices = (ctypes.c_void_p * count.value)()
            vk.vkEnumeratePhysicalDevices(instance, ctypes.byref(count), devices)
            for i in range(count.value):
                props = ctypes.create_string_buffer(4096)  # VkPhysicalDeviceProperties is 824 bytes
                vk.vkGetPhysicalDeviceProperties(devices[i], props)
                # deviceName: char[256] after apiVersion, driverVersion, vendorID, deviceID, deviceType.
                _GPUS.append(props.raw[20:276].split(b"\0", 1)[0].decode("utf-8", "replace").strip())
        finally:
            vk.vkDestroyInstance(instance, None)
    except (OSError, AttributeError, ValueError, TypeError):
        pass
    return _GPUS


def gpu_index(name):
    """The vulkan_device for a card saved by name (names survive a card being added or removed; indices don't):
    -1 (the SDK's pick: a dedicated card first) for Auto or a card that isn't there now."""
    gpus = vulkan_gpus() if name and name != "Auto" else []
    return gpus.index(name) if name in gpus else -1


def game_cvars(s, screen=None) -> dict:
    """The runtime settings (cvars) the launcher owns, with explicit values, defaults included, so a setting turned
    back to its default here also replaces an older value in the toml. Written into both programs' tomls: each
    ignores the ones it doesn't have."""
    c = {}
    # Always explicit: the runtime's own default is fullscreen. --resolution (a preset) also sizes the window, so
    # it's used full screen only; windowed, the game's output size and the window size are set separately.
    full = s.get("display_mode") != "Windowed"
    c["vulkan_device"] = gpu_index(s.get("gpu"))  # the graphics card (user, 7 Dec)
    c["monitor"] = int(s.get("monitor", 0))  # the screen the game opens on (user, 13 Dec)
    c["fullscreen"] = full
    c["fullscreen_exclusive"] = s.get("display_mode") == "Fullscreen"
    c["resolution"] = RES_FLAG[s["resolution"]] if full and s["resolution"] in RES_FLAG else ""
    if not full and s["resolution"] in RES_FLAG:
        c["video_mode_width"], c["video_mode_height"] = RES_SIZE[s["resolution"]]
    else:
        c["video_mode_width"], c["video_mode_height"] = 1280, 720  # the runtime's defaults
    c["window_width"], c["window_height"] = (0, 0) if full else window_size(s, screen)
    # Frame rate (src/fps_unlock.cpp: com_maxfps), V-sync (the runtime's: off lets a frame that misses the refresh
    # show at once instead of waiting for the next one) and the field of view (src/fov.cpp: cg_fov).
    c["frame_rate"] = FPS_RATE[s["fps"]]
    c["mp_frame_rate"] = FPS_RATE.get(s.get("mp_fps"), 60)  # multiplayer's own (mp/src/frame_rate_fov.cpp)
    c["vsync"] = bool(s.get("vsync", True))
    c["fov"] = float(int(s.get("fov", 65)))
    c["mp_fov"] = float(int(s.get("mp_fov", 65)))  # multiplayer's own (mp/src/frame_rate_fov.cpp)
    counter = s.get("fps_counter", "Off")
    c["show_fps"] = counter != "Off"
    c["show_fps_detail"] = counter.startswith("Detailed")
    c["achievement_popups"] = not s.get("hide_achievements")
    c["cutscene_letterbox"] = bool(s.get("cutscene_letterbox"))
    c["skip_intro"] = bool(s.get("skip_intro"))
    c["depth_of_field"] = bool(s.get("depth_of_field", True))
    motion_blur = s.get("motion_blur", "Original")
    c["motion_blur"] = motion_blur.lower() if motion_blur in ("Off", "On") else "original"
    c["damage_blur"] = bool(s.get("damage_blur", True))
    c["bloom"] = bool(s.get("bloom", True))
    c["hit_markers"] = bool(s.get("hit_markers", True))
    c["lod_scale"] = float(LOD_SCALE.get(s.get("detail_distance"), 1.0))
    c["sun_shadow_range"] = float(SHADOW_RANGE_SCALE.get(s.get("shadow_range"), 1.0))
    c["brightness"] = int(s.get("brightness", 100)) / 100  # the native renderer's last pass
    # FSR / CAS need FidelityFX, which only the Windows SDK has (tools/build_sdk.sh leaves it out on Linux).
    c["present_effect"] = UPSCALING_EFFECT.get(s.get("upscaling"), "bilinear") if IS_WINDOWS else "bilinear"
    c["user_language"] = LANGUAGES.get(game_language(s, load_install()), 1)  # the disc's / the one chosen at install
    c["audio_maxqframes"] = AUDIO_FRAMES.get(s.get("audio_buffer"), 8)
    c["speakers"] = SPEAKERS_CVAR.get(s.get("speakers"), "auto")
    c["dialogue_boost"] = bool(s.get("dialogue_boost"))
    c["background_mute"] = bool(s.get("background_mute", True))
    # Host addresses (Multiplayer tab).
    c["netplay_peers"] = clean_host_addresses(s.get("host_addresses")) or ""
    c["live_server"] = clean_live_server(s.get("live_server"))
    # Controls: an extra dead zone on both sticks (the SDK's, as a fraction; 0 leaves the game's own), rumble (the
    # runtime's switch), and the input device: keyboard and mouse on or off, and the button prompts
    # (src/pad_prompts.cpp).
    deadzone = int(s.get("deadzone", 0)) / 100
    c["left_stick_deadzone_percentage"] = deadzone
    c["right_stick_deadzone_percentage"] = deadzone
    c["vibration"] = bool(s.get("vibration", True))
    device = s.get("input_device", "Auto")
    kbm = device == "Keyboard and mouse"
    c["pad_prompts"] = INPUT_PROMPTS.get(device, "auto")
    # Aim assist: controller all three, keyboard and mouse Target Snap only (the game holds Follow and Stick off).
    if kbm:
        c["aim_target_follow"], c["aim_target_stick"] = -1, -1
        c["aim_target_snap"] = 1 if s.get("kbm_aim_snap", True) else 0
    else:
        c["aim_target_follow"] = 1 if s.get("aim_follow") else 0
        c["aim_target_stick"] = 1 if s.get("aim_stick", True) else 0
        c["aim_target_snap"] = 1 if s.get("aim_snap", True) else 0
    # Gyro aiming: the SDK turns the controllers' gyro on (pad_gyro) and the game adds its turning as mouse movement.
    # Off with keyboard and mouse or an Xbox controller picked (no gyro there; the section is hidden).
    gyro = 0
    if s.get("gyro_enabled") and device in ("Auto", "PlayStation controller"):
        gyro = 2 if s.get("gyro_ads") else 1
    c["pad_gyro"] = gyro != 0
    c["gyro_aim"] = gyro
    c["gyro_sensitivity"] = int(s.get("gyro_sensitivity", 100)) / 100
    c["gyro_invert"] = bool(s.get("gyro_invert", False))
    # input_backend none (SDK patch 0026): no controller driver, so a connected pad does nothing.
    c["mnk_mode"] = kbm
    c["mnk_mouse"] = kbm
    c["input_backend"] = "none" if kbm else "sdl"
    c["mouse_sensitivity"] = int(s.get("mouse_sensitivity", 100)) / 100 if kbm else 1.0
    c["mouse_invert"] = bool(s.get("mouse_invert")) and kbm
    return c


def toml_literal(value) -> str:
    """A value as the runtime's toml writes it: true/false, whole numbers, decimals with a point, quoted strings."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        text = f"{value:.6g}"
        return text if any(ch in text for ch in ".en") else text + ".0"
    return json.dumps(str(value))


_TOML_LINE = re.compile(r'^\s*([A-Za-z0-9_]+)\s*=\s*(.*?)\s*$')


def _toml_value(text: str):
    """The value of a top-level `name = value` line (what the runtime's settings save writes), or None."""
    text = text.strip()
    if text.startswith('"'):
        try:
            return json.JSONDecoder().raw_decode(text)[0]
        except ValueError:
            return None
    if text.startswith("'"):
        end = text.find("'", 1)
        return text[1:end] if end > 0 else None
    text = text.split("#", 1)[0].strip()
    if text in ("true", "false"):
        return text == "true"
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return None


# A TOML basic string's escapes, matched in order: group 1 is a backslash starting none of them (\T in D:\The_...).
_TOML_ESCAPE = re.compile(r'\\(?:[btnfr"\\]|u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8})|(\\)')


def repair_toml_line(line: str):
    """A `name = "..."` line with invalid escapes, rewritten with the string escaped, or None if the line is fine.
    Up to 0.2.5 the game's debug menu saved Windows paths unescaped (log_file = "D:\\Games\\...", SDK patch 0036
    fixes that), so the whole qos.toml / qosmp.toml failed to parse and the game ignored every setting in it (found
    in the Bourne port: its GitHub issue 24)."""
    line_match = _TOML_LINE.match(line)
    if not line_match or line.lstrip().startswith("#"):
        return None
    text = line_match.group(2)
    if len(text) < 2 or not text.startswith('"') or text.startswith('"""'):
        return None
    end = text.rfind('"')
    if end <= 0 or not any(m.group(1) for m in _TOML_ESCAPE.finditer(text[1:end])):
        return None
    return f"{line_match.group(1)} = {toml_literal(text[1:end])}" + (" " + text[end + 1:].strip() if text[end + 1:].strip() else "")


# The release qos.exe was built as: src/version_log.cpp keeps "QOS_EXE_VERSION=<release>" in the exe (from 0.2.7).
# Used to warn when qos.exe isn't the build this install made (from Bourne 0.3.10, GitHub issue 24 there: an old
# tbc.exe copied from another install into the folder the new launcher started).
EXE_VERSION_MARKER = b"QOS_EXE_VERSION="
FIRST_MARKED_VERSION = "0.2.7"


def exe_version(exe: Path):
    """The release in qos.exe's version marker, or None (no marker: built before 0.2.7, or unreadable)."""
    try:
        with open(exe, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            at = m.find(EXE_VERSION_MARKER)
            if at < 0:
                return None
            start = at + len(EXE_VERSION_MARKER)
            end = m.find(b"\0", start, start + 32)
            text = m[start:end if end > 0 else start + 32].decode("ascii", "replace")
            return text if text and all(c.isalnum() or c in ".-" for c in text) else None
    except (OSError, ValueError):
        return None


def exe_mismatch(info):
    """(found, expected) when qos.exe isn't the build this install recorded: its marker names another release, or it
    has none though the install was built with a launcher whose builds have one. None when it matches or can't be
    told."""
    expected = built_version(info)
    exe = Path((info or {}).get("exe", ""))
    if not exe.is_file():
        return None
    found = exe_version(exe)
    if found is None:  # no marker: only a mismatch if this install's build should have one
        return (None, expected) if version_key(expected) >= version_key(FIRST_MARKED_VERSION) else None
    return None if version_key(found)[:3] == version_key(expected)[:3] else (found, expected)


# Which runtime settings (qos.toml / qosmp.toml) each launcher setting sets: a launcher setting touched since the last
# Play (TOUCHED) has its runtime settings written at Play, even if it was set back to the same value (clicking a
# setting is the way to make the game use it again after the debug menu changed it), and a runtime setting kept from
# the toml is shown under the launcher setting it belongs to. (From Bourne 0.3.10.)
_DISPLAY_CVARS = ("fullscreen", "resolution", "video_mode_width", "video_mode_height", "window_width", "window_height",
                  "fullscreen_exclusive")
_AIM_CVARS = ("aim_target_follow", "aim_target_stick", "aim_target_snap")
_INPUT_CVARS = ("pad_prompts", "mnk_mode", "mnk_mouse", "input_backend", "mouse_sensitivity", "mouse_invert") + _AIM_CVARS
LAUNCHER_CVARS = {
    "monitor": ("monitor",),
    "gpu": ("vulkan_device",),
    "display_mode": _DISPLAY_CVARS,
    "resolution": _DISPLAY_CVARS,
    "fps": ("frame_rate",),
    "mp_fps": ("mp_frame_rate",),
    "mp_fov": ("mp_fov",),
    "vsync": ("vsync",),
    "fov": ("fov",),
    "fps_counter": ("show_fps", "show_fps_detail"),
    "hide_achievements": ("achievement_popups",),
    "cutscene_letterbox": ("cutscene_letterbox",),
    "skip_intro": ("skip_intro",),
    "depth_of_field": ("depth_of_field",),
    "motion_blur": ("motion_blur",),
    "damage_blur": ("damage_blur",),
    "bloom": ("bloom",),
    "hit_markers": ("hit_markers",),
    "detail_distance": ("lod_scale",),
    "shadow_range": ("sun_shadow_range",),
    "brightness": ("brightness",),
    "upscaling": ("present_effect",),
    "language": ("user_language",),
    "audio_buffer": ("audio_maxqframes",),
    "speakers": ("speakers",),
    "dialogue_boost": ("dialogue_boost",),
    "background_mute": ("background_mute",),
    "host_addresses": ("netplay_peers",),
    "live_server": ("live_server",),
    "deadzone": ("left_stick_deadzone_percentage", "right_stick_deadzone_percentage"),
    "vibration": ("vibration",),
    "input_device": _INPUT_CVARS,
    "aim_follow": _AIM_CVARS,
    "aim_stick": _AIM_CVARS,
    "aim_snap": _AIM_CVARS,
    "kbm_aim_snap": _AIM_CVARS,
    "gyro_enabled": ("pad_gyro", "gyro_aim"),
    "gyro_ads": ("gyro_aim",),
    "gyro_sensitivity": ("gyro_sensitivity",),
    "gyro_invert": ("gyro_invert",),
    "mouse_sensitivity": ("mouse_sensitivity",),
    "mouse_invert": ("mouse_invert",),
}
# Launcher settings touched since the last Play (module level: kept when the window is drawn again in another
# language), and whether "Use the launcher's settings" asked for all of them to be written at the next Play.
TOUCHED = set()
FORCE_ALL = {"on": False}


def touched_cvars(keys) -> set:
    return {name for key in keys for name in LAUNCHER_CVARS.get(key, ())}


# Runtime settings set together by one launcher setting: a change to any of them counts as a change to all (so
# switching the FPS counter from Detailed to FPS also writes show_fps, which a debug-menu save may have left out).
CVAR_GROUPS = [
    ("show_fps", "show_fps_detail"),
    ("left_stick_deadzone_percentage", "right_stick_deadzone_percentage"),
    _DISPLAY_CVARS,
    _INPUT_CVARS,
]


def sync_game_toml(path: Path, wanted: dict, state: dict, force=(), write=True):
    """Put the launcher's settings into a program's toml (qos.toml beside qos.exe, qosmp.toml beside qosmp.exe),
    which the runtime reads at start and its debug menu saves to. The most recent change wins:
    - a setting changed in the toml since the last sync (by hand, or from the debug menu) is kept, and stays kept at
      later syncs, until the launcher's own setting for it is changed;
    - a setting changed in the launcher since the last sync is written, with the others in its CVAR_GROUPS group,
      and so are the settings in `force` (touched in the launcher, or all with "Use the launcher's settings");
    - a setting missing from the file is written if the launcher's setting changed since the last sync, or the
      file is new; otherwise it was removed from the file since the last sync, and stays out (the debug menu's
      save leaves out settings at their defaults, so a setting changed back to its default there is missing:
      re-adding it would undo that change).
    Everything else in the file is kept as it is. (From Bourne 0.3.8 and 0.3.10.)

    `state` (settings key "toml_written", one entry per toml) is the last sync's {"launcher": what the launcher
    wanted, "file": what the file then held}, as toml literals (a setting left out of the file has no "file" entry).
    Returns (new state, kept, defaulted): `kept` names the settings whose value in the toml isn't the launcher's,
    `defaulted` the ones left out of it (the game's default; mostly settings at their default anyway, as the debug
    menu leaves out every one: the launcher shows only how many). With write=False the file isn't changed (what Play
    would do, for the settings tabs' notes)."""
    last_launcher, last_file = (state or {}).get("launcher", {}), (state or {}).get("file", {})
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        existed = True
    except FileNotFoundError:
        lines, existed = [], False
    table = next((i for i, line in enumerate(lines) if line.lstrip().startswith("[")), len(lines))
    for i in range(len(lines)):  # tables too: one bad line anywhere fails the whole file
        fixed = repair_toml_line(lines[i])
        if fixed is not None:
            lines[i] = fixed
    found = {}
    for i in range(table):
        m = _TOML_LINE.match(lines[i])
        if m and not lines[i].lstrip().startswith("#"):
            found[m.group(1)] = (i, _toml_value(m.group(2)))
    new_launcher, new_file, kept, added, defaulted = {}, {}, [], [], []
    changed = {name for name, value in wanted.items()
               if name not in last_launcher or toml_literal(value) != last_launcher[name]} | set(force)
    for group in CVAR_GROUPS:
        if changed & set(group):
            changed |= set(group)
    for name, value in wanted.items():
        want = toml_literal(value)
        new_launcher[name] = want
        launcher_changed = name in changed
        if name not in found and existed and not launcher_changed:
            defaulted.append(name)  # removed from the toml since the last sync (at its default in the debug menu)
            continue
        if name not in found or found[name][1] is None:
            if name in found:
                lines[found[name][0]] = f"{name} = {want}"
            else:
                added.append(f"{name} = {want}")
            new_file[name] = want
            continue
        index, current = found[name]
        have = toml_literal(current)
        if launcher_changed or have == want:
            if have != want:
                lines[index] = f"{name} = {want}"
            new_file[name] = want
        else:
            new_file[name] = have  # changed in the toml (now or before), not in the launcher since: keep it
            kept.append(name)
    if added:
        head = lines[:table]
        if not head:
            head = ["# Runtime settings. The launcher writes its own settings here; a setting changed here (or from",
                    "# the game's debug menu) is kept until it's changed again in the launcher."]
        lines = head + added + lines[table:]
    if write:
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"launcher": new_launcher, "file": new_file}, kept, defaulted


def dlc_package_files(folder, depth=0):
    """The game's DLC packages in a folder (searched 5 deep, as mp/src/dlc_folder.cpp): (file name, name) pairs, the
    name from each Xbox 360 package header (CON/LIVE/PIRS; content type at 0x344, title ID at 0x360, English display
    name at 0x411). The file name is what the game installs it under (and what Remove passes on)."""
    found = []
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return found
    for e in entries:
        try:
            if e.is_dir():
                if depth < 5:
                    found += dlc_package_files(e.path, depth + 1)
                continue
            if not e.is_file() or e.stat().st_size < 0xA000:
                continue
            with open(e.path, "rb") as f:
                head = f.read(0x491)
        except OSError:
            continue
        if head[:4] not in (b"CON ", b"LIVE", b"PIRS") or len(head) < 0x491:
            continue
        if int.from_bytes(head[0x344:0x348], "big") != 2 or int.from_bytes(head[0x360:0x364], "big") != 0x415607FF:
            continue
        name = head[0x411:0x491].decode("utf-16-be", "ignore").split("\0")[0].strip()
        found.append((e.name, name or e.name))
    return found


def dlc_packages(folder):
    """The names of the game's DLC packages in a folder."""
    return [name for _, name in dlc_package_files(folder)]


def mp_profile_args(s):
    """The multiplayer profile: gamertag (letters, digits, spaces) and XUID."""
    return [f"--user_gamertag={clean_gamertag(s.get('gamertag'))}", f"--user_xuid={s['xuid']}"]


def mp_extra_arg(s):
    """--mp_extra_args for qos.exe: what its MULTIPLAYER item adds when it starts qosmp.exe (src/title_switch.h).
    Single player doesn't take the profile itself: the SDK names the profile folder after the gamertag."""
    gamertag, xuid = mp_profile_args(s)
    return f'--mp_extra_args="{gamertag}" {xuid}'


def mp_args(s, screen=None):
    """qosmp.exe's command line: single player's settings (each program ignores the ones it doesn't have), the
    profile, and --mp_extra_args so multiplayer's way back to single player can pass the profile on again."""
    return game_args(s, screen) + mp_profile_args(s) + [mp_extra_arg(s)]


def game_tomls(info, mp_exe=None):
    """The runtime settings files the launcher writes: qos.toml beside qos.exe, and qosmp.toml beside qosmp.exe when
    multiplayer is installed (where the installer builds it, launcher.json "mp_exe", else beside qos.exe)."""
    exe = Path(info["exe"])
    tomls = [exe.parent / "qos.toml"]
    if mp_exe is None:
        candidates = [Path(info["mp_exe"])] if info.get("mp_exe") else []
        if len(exe.parents) > 3:
            candidates.append(exe.parents[3] / "mp" / "out" / "build" / exe.parent.name / exe_name("qosmp"))
        candidates.append(exe.with_name(exe_name("qosmp")))
        mp_exe = next((c for c in candidates if c.is_file()), None)
    if mp_exe is not None and Path(mp_exe).is_file():
        tomls.append(Path(mp_exe).parent / "qosmp.toml")
    return tomls


def game_env(s):
    """The native renderer's settings, read from the environment: render resolution, FXAA, texture filtering.
    (qos.exe sets BOTS_GFX_NESTED_DRAWS itself, src/qos_app.h; it's here too for builds from before that.)"""
    env = {"BOTS_GFX_NESTED_DRAWS": "1"}
    k = SCALE_FACTOR.get(s.get("render_scale"), 1)
    env["BOTS_GFX_RENDER_SCALE"] = f"{k:g}"
    if s.get("aa") in FXAA_MODE:
        env["BOTS_GFX_FXAA"] = FXAA_MODE[s["aa"]]
    env["BOTS_GFX_SMAA"] = "1" if s.get("aa") == "SMAA" else "0"
    # The renderer's status lines (native-plugin/patches/0122): every 600 frames (10 s at 60 FPS) with Detailed logs,
    # else every 3600 (a minute). They were most of a long session's log.
    env["BOTS_GFX_STATS_FRAMES"] = "600" if s.get("detailed_logs") else "3600"
    aniso = ANISOTROPY.get(s.get("texture_filtering"), 0)
    if aniso:
        env["BOTS_GFX_FORCE_ANISO"] = str(aniso)
    threads = render_thread_count(s.get("render_threads"))
    env["BOTS_GFX_RECORD_THREAD"] = "1" if threads >= 2 else "0"
    env["BOTS_GFX_WORKER"] = "1" if threads >= 3 else "0"
    env["BOTS_GFX_UPLOAD_WORKER"] = "1" if threads >= 4 else "0"
    return env


def shader_cache_dir(info) -> Path:
    """The native renderer's pipeline cache (built at the first start from the game's files, native patch 0027)."""
    return user_data_dir(info) / "cache" / "native"


def mp_shader_cache_dir() -> Path:
    """Multiplayer's (qosmp.exe keeps its own user data: Documents\\qosmp)."""
    return (documents_dir() or Path.home() / "Documents") / "qosmp" / "cache" / "native"  # Linux: ~/.local/share/qosmp


# --------------------------------------------------------------------------
# UI
# --------------------------------------------------------------------------

def link_button(parent, text, cmd):
    """A small brass button: the launcher's secondary actions (Open logs, ...)."""
    return tk.Button(parent, text=text, command=cmd, font=("Segoe UI", 9), fg=ON_ACCENT, bg=ACCENT,
                     activebackground=ACCENT_HOVER, activeforeground=ON_ACCENT, bd=0, padx=10, pady=3, cursor="hand2")


def text_link(parent, text, cmd, bg=None, font=("Segoe UI", 9, "underline")):
    """A link in the text (user, 6 Dec): deep copper, underlined, the hand cursor."""
    label = tk.Label(parent, text=text, font=font, fg=ACCENT_HOVER, bg=bg or PANEL, cursor="hand2")
    label.bind("<Button-1>", lambda _e: cmd())
    return label


class RoundedTab(tk.Canvas):
    """A tab in the row above the page (user, 6 Dec; on the left until then): its name on a shape with the top
    corners rounded and the bottom square, so the open tab joins the page under it (user, 28 Nov). Drawn on a canvas
    (a tk.Button can't round its corners); redrawn when it's opened or closed. As wide as its name."""

    RADIUS = 8

    def __init__(self, parent, text, command, font=("Segoe UI", 10, "bold"), padx=11, pady=7):
        self.font = tkfont.Font(parent, font=font)
        self.font_closed = tkfont.Font(parent, font=(font[0], font[1]))  # the open tab's name bold, the others not
        height = self.font.metrics("linespace") + 2 * pady
        width = self.font.measure(text) + 2 * padx  # bold, so it doesn't grow when opened
        super().__init__(parent, height=height, width=width, bg=BG, highlightthickness=0, bd=0, cursor="hand2")
        self.text, self.padx, self.command = text, padx, command
        self.on, self.hover = False, False
        self.bind("<Configure>", lambda _e: self.draw())
        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<Button-1>", lambda _e: self.command())

    def _set_hover(self, hover):
        self.hover = hover
        self.draw()

    def set_open(self, on):
        self.on = on
        self.draw()

    def draw(self):
        self.delete("all")
        w, h, r = self.winfo_width(), int(self["height"]), self.RADIUS
        if w <= 1:
            return
        # Every tab a shape since the poster look (user, 6 Dec): the open one in the card's colour, joined to it; the
        # others a shade darker, stopping short of the card.
        fill = PANEL if self.on else (TAB_OFF_HOVER if self.hover else TAB_OFF)
        bottom = h if self.on else h - 4
        d = 2 * r
        self.create_oval(0, 0, d, d, fill=fill, outline=fill)
        self.create_oval(w - d - 1, 0, w - 1, d, fill=fill, outline=fill)
        self.create_rectangle(r, 0, w - r - 1, r, fill=fill, outline=fill)
        self.create_rectangle(0, r, w, bottom, fill=fill, outline=fill)
        self.create_text(w // 2, bottom // 2 + (0 if self.on else 2), text=self.text, anchor="center",
                         font=self.font if self.on else self.font_closed, fill=FG)


def two_columns(box):
    """A settings page's grid: names and notes in the left two thirds, the controls in the right third, left-aligned
    so they line up (user, 27 Nov)."""
    box.columnconfigure(0, weight=2, uniform="settings")
    box.columnconfigure(1, weight=1, uniform="settings")


def wrapping(label):
    """Wrap the label's text at whatever width its grid cell gives it (the left column), so long lines go on to the
    next line instead of widening the column."""
    label.configure(anchor="w", justify="left", wraplength=470)
    label.bind("<Configure>", lambda e: label.configure(wraplength=max(120, e.width - 2)))
    return label


# The settings tabs in two columns of groups (user, 6 Dec, from a mockup after Rocket League's settings): each column
# a grid of name (right-aligned, capitals) and control; the descriptions in one line at the bottom of the page, for
# the setting the mouse is over or that has the keyboard (compact boxes, made by SettingsView._page).
LABEL_WIDTH = 150


def compact(box):
    return getattr(box, "compact", False)


def make_compact(box, hint):
    """box laid out as one column of a compact page: hint(name, text) shows a description at the bottom."""
    box.compact = True
    box.hint = hint
    box.columnconfigure(0, minsize=LABEL_WIDTH + 14, weight=0)
    box.columnconfigure(1, weight=1)
    return box


def bind_hint(widget, show):
    """show() when the mouse goes over widget or anything in it, or one of them gets the keyboard."""
    widget.bind("<Enter>", lambda _e: show(), add="+")
    widget.bind("<FocusIn>", lambda _e: show(), add="+")
    for child in widget.winfo_children():
        bind_hint(child, show)


def note(box, row, text):
    """A small grey explanation of a setting. Right after a setting (row - 1 is its row) it goes in the setting's own
    cell under its name, so the name and the note share one grid row and the control sits centred beside both (user,
    27 Nov); anywhere else it gets a row of its own in the left column.
    In a compact box (6 Dec) the explanation of the row above becomes that row's description in the page's bottom
    line; one with no row above (a page's opening remark) stays on the page, in deep copper across the column."""
    if compact(box):
        targets = box.grid_slaves(row=row - 1) if row > 0 else []
        if targets:
            names = getattr(box, "setting_names", {})
            above = [r for r in names if r <= row - 1]
            name = names[max(above)] if above else ""  # a row of buttons takes the setting above's name
            for widget in targets:
                bind_hint(widget, lambda n=name, t=tr(text): box.hint(n, t))
            return
        label = wrapping(tk.Label(box, text=tr(text), font=("Segoe UI", 9, "bold"), fg=ACCENT_HOVER, bg=PANEL))
        label.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        return
    cell = getattr(box, "setting_cells", {}).get(row - 1)
    label = wrapping(tk.Label(cell or box, text=tr(text), font=("Segoe UI", 8), fg=DIM, bg=PANEL))
    if cell:
        label.pack(fill="x", pady=(1, 0))
    else:
        label.grid(row=row, column=0, sticky="ew", pady=(0, 4), padx=(0, 16))


def setting_name(box, row, text, pady=2):
    """A setting's name in the left column, wrapped like the notes: in a cell of its own that its note joins.
    Compact: right-aligned against its control, in capitals."""
    if not hasattr(box, "setting_cells"):
        box.setting_cells = {}
        box.setting_names = {}
    cell = tk.Frame(box, bg=PANEL)
    box.setting_cells[row] = cell
    box.setting_names[row] = tr(text)
    if compact(box):
        cell.grid(row=row, column=0, sticky="e", pady=4, padx=(0, 14))
        label = tk.Label(cell, text=tr(text).upper(), font=("Segoe UI", 8, "bold"), fg=FG, bg=PANEL,
                         wraplength=LABEL_WIDTH, justify="right", anchor="e")
        label.pack(anchor="e")
        return label
    cell.grid(row=row, column=0, sticky="ew", pady=(5, 5), padx=(0, 16))
    label = wrapping(tk.Label(cell, text=tr(text), font=("Segoe UI", 10), fg=FG, bg=PANEL))
    label.pack(fill="x")
    return label


class SettingsView(tk.Frame):
    def __init__(self, master, info, on_reinstall, on_locate, on_language=None, settings=None, saved=None):
        super().__init__(master, bg=BG)
        self.info = info
        self.s = dict(settings) if settings else load_settings()
        self.on_language = on_language
        self.vars, self.combos, self.combo_values, self.combo_labels = {}, {}, {}, {}
        self.name_cells = {}  # each setting's name cell, for the "set in qos.toml" notes under it
        self.override_labels = {}
        # The window has a fixed size, so each tab scrolls when its settings don't fit (user, 25 Nov). The wheel
        # scrolls the tab that's showing, wherever the pointer is in it.
        self.scrollers = {}
        self.bind_all("<MouseWheel>", self._wheel)

        # The poster's layout (user, 6 Dec): its paper and title at the top; the version, the launcher language and
        # the update banner in the space at the right, where the poster has its figure.
        head = self.head = PosterHeader(self, "L")
        head.pack(fill="x")
        # The game's language decides the launcher's (user, 6 Dec: no English backup, so launcher_choices() gives one
        # language and no buttons are shown; the code stays for a game with more than one).
        choices = launcher_choices(self.s, info)
        self.s["language"] = game_language(self.s, info)
        self.vars["launcher_language"] = tk.StringVar(value=launcher_language(self.s, info))
        self.head_top = 26
        if len(choices) > 1:
            names = [launcher_text.NATIVE_NAMES.get(c, c).upper() if c == "ja" else c.upper() for c in choices]
            group = self._buttons(head, BG, names, lambda: choices.index(self.vars["launcher_language"].get()),
                                  lambda i: self._launcher_language(choices[i]), self.vars["launcher_language"],
                                  width=5)
            head.put(group, 36, 24)
            head.update_idletasks()
            head.text_right(36 + group.winfo_reqwidth() + 10, 24 + group.winfo_reqheight() // 2,
                            text=tr("Launcher language"), font=("Segoe UI", 9), fill=DIM, anchor="e")
            self.head_top = 24 + group.winfo_reqheight() + 14
        # Play SP and Play MP in the poster's empty space at the right (user, 6 Dec; on the ground until then), the
        # update notice just above them (its details on the Game Setup tab), the launcher's version under them.
        self.update_item = head.text_right(36, self.head_top, text="", font=("Segoe UI", 8, "bold"),
                                           fill=ACCENT_HOVER)
        head.tag_bind(self.update_item, "<Button-1>", lambda _e: self.show_tab("Game Setup"))
        head.tag_bind(self.update_item, "<Enter>", lambda _e: head.configure(cursor="hand2"))
        head.tag_bind(self.update_item, "<Leave>", lambda _e: head.configure(cursor=""))
        play = tk.Frame(head, bg=BG)
        # One Play: multiplayer starts from the game's own MULTIPLAYER item and comes back to single player when
        # it's left (src/title_switch.h). Play SP and Play MP side by side (user, 29 Nov): Play MP starts
        # multiplayer on its own (--mp_only), closing the game when it's left.
        for i, (text, cmd) in enumerate(((tr("Play SP"), self.play),
                                         (tr("Play MP"), lambda: self.play(multiplayer=True)))):
            # Sized to the text (padx), not a fixed width: the translations are longer ("Giocatore singolo").
            tk.Button(play, text=text.upper(), command=cmd, font=("Segoe UI", 14, "bold"), bg=ACCENT, padx=24,
                      fg=ON_ACCENT, activebackground=ACCENT_HOVER, activeforeground=ON_ACCENT, bd=0, pady=8,
                      cursor="hand2").pack(side="left", padx=(8 if i else 0, 0))
        head.put(play, 36, self.head_top + 18)
        head.update_idletasks()
        version_y = self.head_top + 26 + play.winfo_reqheight()
        self.version_item = head.text_right(36, version_y, text=tr("Launcher {version}", version=VERSION).upper(),
                                            font=("Segoe UI", 8), fill=DIM)
        # Where single player carries on (user, 7 Dec: under the version, the date on its own line; it was on the
        # line above the ground).
        self.last_save_item = head.text_right(36, version_y + 20, text="", font=("Segoe UI", 9, "bold"), fill=FG)
        self.last_save_date_item = head.text_right(36, version_y + 37, text="", font=("Segoe UI", 8), fill=DIM)
        self.needs_rebuild = version_key(built_version(info)) < version_key(GAME_VERSION)
        if self.needs_rebuild:
            self._banner(tr("Your game was built with {built}; this launcher is {version}. Reinstall to rebuild the "
                            "game with this version's changes.", built=built_version(info), version=VERSION),
                         tr("Reinstall now"), on_reinstall)
        # qos.exe isn't the build this install made, e.g. copied in from an older install (Bourne's GitHub issue 24).
        self.exe_mismatch = None if self.needs_rebuild else exe_mismatch(info)
        if self.exe_mismatch:
            found, expected = self.exe_mismatch
            self._banner(tr("qos.exe isn't the game this install built: it's {found}, the install is {expected}. It "
                            "may have been copied from another install. Reinstall to rebuild it.",
                            found=found or tr("an older build"), expected=expected),
                         tr("Reinstall now"), on_reinstall)
        self._update_shown = False
        self.check_updates(manual=False)
        self.check_achievements()

        body = tk.Frame(self, bg=BG)
        # The tabs in a row above the page (user, 6 Dec; a list on the left until then).
        nav = tk.Frame(body, bg=BG)
        nav.pack(side="top", fill="x")
        self.pages_frame = tk.Frame(body, bg=PANEL)
        self.pages_frame.pack(side="top", fill="both", expand=True)
        self.pages, self.tab_buttons = {}, {}
        # All ten in one row at the window's width (904 px inside the margins): the longer translations (French,
        # Spanish) get less space around the names, then a smaller size.
        room = 900
        for size, padx in ((10, 11), (10, 7), (9, 6)):
            font = tkfont.Font(self, font=("Segoe UI", size, "bold"))
            if sum(font.measure(tr(n)) + 2 * padx + 2 for n in TABS) <= room:
                break
        # The row as wide as the page under it (user, 13 Dec): each tab grows by the same amount past its name.
        for name in TABS:
            b = RoundedTab(nav, tr(name), lambda n=name: self.show_tab(n), font=("Segoe UI", size, "bold"), padx=padx)
            b.pack(side="left", anchor="s", fill="x", expand=True, padx=(0, 0 if name == TABS[-1] else 2))
            self.tab_buttons[name] = b

        # The tabs in two columns of groups (user, 6 Dec, mockup "Launcher tabs: two columns, grouped"): each page's
        # box is its left column, box.right its right one; a note describes the row above it in the page's bottom
        # line (compact boxes, note()).
        box = self._page("Game Setup")
        right = box.right
        self._subheading(box, 0, "Install")
        setting_name(box, 1, "Install location")
        tk.Label(box, text=str(info['game']) + install_summary(self.s, info), font=("Segoe UI", 9), fg=DIM, bg=PANEL,
                 wraplength=230, justify="left", anchor="w").grid(row=1, column=1, sticky="ew", pady=4)
        self._button_stack(box, 2, [(tr("Install again..."), on_reinstall), (tr("Locate install..."), on_locate)])
        note(box, 3, "Install again builds the game again from your disc image or extracted folder: for another "
                     "language's disc, or after a problem. Locate install uses a game already installed somewhere "
                     "else, such as after moving it. Your saves and settings stay either way.")
        self._subheading(box, 4, "Help")
        self._button_stack(box, 5, [(tr("Open logs"), self.open_logs), (tr("Save crash report"), self.crash_report)])
        note(box, 6, "If the game crashes or misbehaves: the logs show what happened, and a crash report gathers them "
                     "into one file to send with a bug report.")
        self._toggle(box, 7, "detailed_logs", "Detailed logs")
        note(box, 8, "The renderer's status lines every 10 seconds instead of every minute. Turn on when a developer "
                     "asks for logs. Each start begins a new log; the one before is kept as game.previous.log.")
        self._subheading(right, 0, "Game")
        setting_name(right, 1, "SP shader cache")
        self._button_stack(right, 1, [(tr("Clear and rebuild"), lambda: self.clear_shader_cache(multiplayer=False))])
        note(right, 2, "The shaders are built from the game's files at the first start, so levels don't pop in on "
                       "their first visit. Clearing makes the next start build them again (a few seconds longer).")
        setting_name(right, 3, "MP shader cache")
        self._button_stack(right, 3, [(tr("Clear and rebuild"), lambda: self.clear_shader_cache(multiplayer=True))])
        note(right, 4, "Multiplayer keeps its own, built the same way at its first start.")
        self._toggle(right, 5, "skip_intro", "Skip intro")
        note(right, 6, "Skips the Activision, Treyarch and MGM logo videos at start-up. The legal screen stays.")
        # Moved here from Display's Overlays (user, 13 Dec).
        self._toggle(right, 7, "hide_achievements", "Achievement pop-ups", invert=True)
        setting_name(right, 9, "Game settings file (qos.toml)")
        self._button_stack(right, 9, [(tr("Use the launcher's settings"), self.use_launcher_settings)])
        note(right, 10, "A setting changed in qos.toml or in the game's debug menu is kept until you change it here; "
                       "the setting shows a note while it is. This puts all of the launcher's settings back into it "
                       "(and qosmp.toml) at the next Play.")
        # Check for updates in a section of its own, under Game (user, 6 Dec), with the version it would replace.
        self._subheading(right, 11, "Updates")
        tk.Label(right, text=tr("Launcher {version}", version=VERSION).upper(), font=("Segoe UI", 8, "bold"), fg=FG,
                 bg=PANEL).grid(row=12, column=0, sticky="e", padx=(0, 14), pady=4)
        self._button_stack(right, 12, [(tr("Check for updates"), lambda: self.check_updates(manual=True))])
        # An update's details (user, 6 Dec): the new version, Download and update, What's new; the header's notice
        # opens this tab.
        self.update_row = tk.Frame(right, bg=PANEL)
        self.update_row.grid(row=13, column=1, sticky="ew", pady=(2, 0))

        box = self._page("Display")
        right = box.right
        self._subheading(box, 0, "Window")
        # One selector for the display mode (user, 7 Dec; a Fullscreen switch until then).
        self._choice(box, 1, "display_mode", "Display mode", DISPLAY_MODES)
        note(box, 2, "Fullscreen switches your screen to the output resolution: the screen may go black for a moment "
                     "at the start and on Alt+Tab. Borderless covers the screen and keeps your desktop's resolution: "
                     "quick to Alt+Tab out of. Windowed plays in a window the size of the output resolution.")
        row = 3
        # The screen (the SDK's monitor; user, 13 Dec, from Wanted: Weapons of Fate): shown when Windows has more
        # than one, or one was picked before. 1 isn't offered: the SDK's 1 is the primary screen, as 0 is.
        screens = monitor_count()
        saved_screen = int(self.s.get("monitor", "0"))
        if screens > 1 or saved_screen > 1:
            values = ["0"] + [str(n) for n in range(2, max(screens, saved_screen) + 1)]
            labels = [tr("Main")] + [tr("Screen {n}", n=n) for n in values[1:]]
            self._choice(box, row, "monitor", "Screen", values, labels)
            note(box, row + 1, "The screen the game opens on, in Windows' order (Settings > System > Display "
                               "numbers them).")
            row += 2
        self._choice(box, row, "resolution", "Output resolution", RESOLUTIONS, ["720p", "1080p", "1440p", "4K"])
        self._toggle(box, row + 1, "vsync", "V-sync")
        note(box, row + 2, "Off can smooth heavy scenes at 60 FPS, with some tearing.")
        self._subheading(box, row + 3, "Picture")
        self._choice(box, row + 4, "render_scale", "Render resolution (sharper, slower)", SCALES,
                     ["720p", "1080p", "1440p", "2160p"])
        note(box, row + 5, "The game draws at 720p; the render resolution is what the native renderer draws it at. "
                           "Output resolution is the size of the picture on your screen.")
        self._choice(box, row + 6, "aa", "Anti-aliasing", AA, ["Off", "SMAA", "FXAA"])
        if IS_WINDOWS:  # the Linux SDK is built without FidelityFX (tools/build_sdk.sh)
            self._choice(box, row + 7, "upscaling", "Upscaling", UPSCALING, ["Bilinear", "FSR 1", "CAS"])
            note(box, row + 8, "How the picture is scaled to your screen. FSR 1 upscales with sharper edges than "
                               "bilinear: best with a render resolution below the output (e.g. 1440p on a 4K screen).")
        self._subheading(right, 0, "Frame rate and view")
        self._choice(right, 1, "fps", "Frame rate", FPS, ["30", "40", "50", "60", "90", "120"])
        note(right, 2, "30 is the original. The game runs at normal speed at any rate, but some scripted moments may "
                       "misbehave above 30. 90 and 120 are experimental: busy scenes can drop below them. Multiplayer "
                       "has its own frame rate, on the Multiplayer tab.")
        self._slider(right, 3, "fov", "Field of view (degrees)", 65, 110, 1)
        note(right, 4, "How wide single player's view is: 65 is the original, wider shows more around Bond. "
                       "Multiplayer has its own, on the Multiplayer tab, as it does its frame rate.")
        self._subheading(right, 5, "Overlays")
        self._choice(right, 6, "fps_counter", "FPS counter", FPS_COUNTER, ["Off", "FPS", "Detailed"])
        self._toggle(right, 7, "cutscene_letterbox", "Black bars in in-game cutscenes")
        note(right, 8, "Off: in-game cutscenes stay full screen. Video cutscenes keep their own bars.")

        box = self._page("Graphics")
        right = box.right
        self._subheading(box, 0, "Picture")
        self._slider(box, 1, "brightness", "Brightness (%)", 50, 200, 5)
        note(box, 2, "Black and white stay as they are.")
        self._choice(box, 3, "texture_filtering", "Texture filtering", TEXTURE_FILTERING, ["Original", "4x", "8x", "16x"])
        note(box, 4, "Keeps floors and walls sharp at an angle. The HUD and text keep the game's own filtering.")
        self._choice(box, 5, "detail_distance", "Detail distance", DETAIL_DISTANCE, ["Original", "2x", "4x", "Max"])
        note(box, 6, "How far away people, plants and objects keep their full detail, so less pops in. Further costs "
                     "frame rate in big, busy areas; Max the most.")
        self._choice(box, 7, "shadow_range", "Sun shadow range", SHADOW_RANGE, ["Original", "2x", "4x"])
        note(box, 8, "How far from you outdoor shadows are drawn. Further makes them softer unless the render "
                     "resolution is raised: 2x looks as sharp as the original with 1440p; 4x stays a little "
                     "softer even with 2160p.")
        self._subheading(box, 9, "Performance")
        self._choice(box, 10, "render_threads", "Render threads", RENDER_THREADS, ["Auto", "1", "2", "3", "4"])
        note(box, 11, tr("2 records the drawing on a second thread: faster in busy scenes. 3 also copies textures on "
                         "a third thread, for fewer hitches when areas load. 4 also copies the game's changing data on "
                         "a fourth. Auto picks {n} on this PC. Go back to 1 if the picture flickers or objects go "
                         "missing.", n=auto_render_threads()))
        # The graphics card (user, 7 Dec, as in Wanted: Weapons of Fate; the SDK's vulkan_device), saved by name.
        # Shown whenever Vulkan lists a card (hidden with one, it looked missing there), or a card was picked before.
        gpus = vulkan_gpus()
        if gpus or self.s.get("gpu", "Auto") != "Auto":
            values = ["Auto"] + [g for g in gpus if g]
            if self.s.get("gpu") not in values:
                values.append(self.s["gpu"])  # a card that isn't there now: kept, and Auto is used
            short = [tr("Auto")] + [g if len(g) <= 30 else g[:29] + "\u2026" for g in values[1:]]
            self._choice(box, 12, "gpu", "Graphics card", values, short)
            note(box, 13, "Auto uses a dedicated graphics card before a built-in one. Pick one if the game starts on "
                          "the wrong card (laptops with two).")
        self._subheading(right, 0, "Effects")
        self._toggle(right, 1, "depth_of_field", "Depth of field")
        note(right, 2, "The blur on distant or close things in cutscenes and when aiming. Off: everything stays sharp.")
        self._choice(right, 3, "motion_blur", "Motion blur", MOTION_BLUR)
        note(right, 4, "Original: the game blurs the view during takedowns. Off: never. On: always.")
        self._toggle(right, 5, "damage_blur", "Damage blur")
        note(right, 6, "The blur over the screen when Bond is hurt. Single player only.")
        self._toggle(right, 7, "bloom", "Bloom")
        note(right, 8, "The glow around lights and bright surfaces. Off: no glow; light rays stay.")
        self._toggle(right, 9, "hit_markers", "Hit markers")
        note(right, 10, "The mark at the crosshair when a shot hits an enemy. In multiplayer its sound still plays.")

        box = self._page("Audio")
        right = box.right
        # No game language setting: the disc decides it, or on the English/French disc the choice made in the
        # installer (a reinstall changes it). User, 4 Dec.
        self._subheading(box, 0, "Output")
        self._choice(box, 1, "speakers", "Speaker setup", SPEAKERS)
        note(box, 2, "Auto follows Windows: 5.1 when your sound device is set up for surround, otherwise stereo. "
                     "Stereo always mixes down to two speakers. Headphones does the same with the sounds from "
                     "behind you quieter.")
        self._choice(box, 3, "audio_buffer", "Audio buffer", AUDIO_BUFFER)
        note(box, 4, "Raise if the sound crackles or cuts out: the game gets more time to prepare its sound. Each "
                     "step adds a little delay (Normal about 40 ms, Large 85 ms, Largest 170 ms).")
        self._subheading(right, 0, "Mix")
        self._toggle(right, 1, "dialogue_boost", "Dialogue boost")
        note(right, 2, "Speech clearer over gunfire and music: voices stay as loud, everything else goes a little "
                       "quieter.")
        self._toggle(right, 3, "background_mute", "Mute in the background")
        note(right, 4, "No sound while you're in another window (Alt+Tab); it comes back when you return to the game.")

        box = self._page("Controls")
        self._subheading(box, 0, "Input")
        self._choice(box, 1, "input_device", "Input device", INPUT_DEVICES, ["Auto", "KBM", "XBOX", "PS"])
        note(box, 2, "Auto plays with a controller, with Xbox or PlayStation buttons to match the one connected.")
        # Only the settings of the chosen device are shown: controller ones for Auto, Xbox and PlayStation, keyboard
        # ones for keyboard and mouse. Its settings and aim assist in the left column under Input, its whole map in
        # the right one (user, 7 Dec; the map was under both columns).
        def device_page():
            # Inside the left column's box, under Input (a row of the page's grid under both columns started below
            # the map: user, 7 Dec 21:00).
            settings = make_compact(tk.Frame(box, bg=PANEL), box.hint)
            settings.grid(row=3, column=0, columnspan=2, sticky="new", pady=(12, 0))
            board = make_compact(tk.Frame(box.right, bg=PANEL), box.hint)
            board.grid(row=0, column=0, columnspan=2, sticky="new")
            return settings, board
        left, board = device_page()
        self.pad_settings = (left, board)
        self._subheading(left, 0, "Controller")
        self._slider(left, 1, "deadzone", "Extra stick dead zone (%)", 0, 40, 1)
        note(left, 2, "On top of the game's own; raise it if the camera or Bond drifts on his own. 0: the game's "
                      "alone.")
        self._toggle(left, 3, "vibration", "Controller vibration")
        self._subheading(left, 5, "Aim assist")
        aim_note = ("Follow: the view follows a target while you move. Stick: aiming slows down over an enemy. "
                    "Snap: aiming down the sights turns to a nearby enemy. These set the game's own Options switches.")
        self._toggle(left, 6, "aim_follow", "Target Follow")
        note(left, 7, aim_note)
        self._toggle(left, 8, "aim_stick", "Target Stick")
        note(left, 9, aim_note)
        self._toggle(left, 10, "aim_snap", "Target Snap")
        note(left, 11, aim_note)
        # Gyro aiming (user, 13 Dec): src/gyro_aim.cpp, SDK patch 0048. Its own block, so it can go with an Xbox
        # controller picked (Xbox pads have no gyro) and say "PS only" under Auto (_input_device_changed).
        gyro = make_compact(tk.Frame(left, bg=PANEL), box.hint)
        gyro.grid(row=12, column=0, columnspan=2, sticky="new")
        self.gyro_block = gyro
        self.gyro_heading = tk.Label(gyro, text=tr("Gyro aiming"), font=("Segoe UI Semibold", 12), fg=ACCENT,
                                     bg=PANEL)
        self.gyro_heading.grid(row=0, column=0, columnspan=2, sticky="w", pady=(16, 4))
        gyro.setting_cells, gyro.setting_names = {}, {0: tr("Gyro aiming")}
        self._toggle(gyro, 1, "gyro_enabled", "Gyro aiming")
        note(gyro, 2, "Aim by turning the controller: a DualShock 4 or DualSense (Xbox controllers have no gyro). "
                      "If Steam is running, turn Steam Input off for the game, or Steam keeps the gyro.")
        # The other gyro settings show only while Gyro aiming is on (user, 13 Dec).
        more = make_compact(tk.Frame(gyro, bg=PANEL), box.hint)
        more.grid(row=3, column=0, columnspan=2, sticky="new")
        more.setting_cells, more.setting_names = {}, {}
        self._toggle(more, 0, "gyro_ads", "Only while aiming down sights")
        note(more, 1, "The gyro turns the view only while L2 is held.")
        self._slider(more, 2, "gyro_sensitivity", "Gyro sensitivity (%)", 50, 300, 10)
        note(more, 3, "100 turns the view as far as the controller turns (less while zoomed in).")
        self._toggle(more, 4, "gyro_invert", "Invert gyro up/down")

        def gyro_shown(*_):
            if self.vars["gyro_enabled"].get():
                more.grid()
            else:
                more.grid_remove()
        self.vars["gyro_enabled"].trace_add("write", gyro_shown)
        gyro_shown()
        self._subheading(board, 0, "Controller map")
        self.pad_map = tk.Frame(board, bg=PANEL)
        self.pad_map.grid(row=1, column=0, columnspan=2, sticky="ew")
        left, board = device_page()
        self.kbm_settings = (left, board)
        self._subheading(left, 0, "Keyboard and mouse")
        self._slider(left, 1, "mouse_sensitivity", "Mouse sensitivity (%)", 10, 300, 5)
        note(left, 2, "100 is the PC game's default speed.")
        self._toggle(left, 3, "mouse_invert", "Invert mouse up/down")
        self._subheading(left, 5, "Aim assist")
        self._toggle(left, 6, "kbm_aim_snap", "Target Snap")
        note(left, 7, "Aiming down the sights turns to a nearby enemy. Target Follow and Target Stick work on the "
                      "controller's stick, so they're off with a mouse.")
        self._subheading(board, 0, "Keyboard and mouse map")
        kbm_map = tk.Frame(board, bg=PANEL)
        kbm_map.grid(row=1, column=0, columnspan=2, sticky="ew")
        self._control_map(kbm_map, KBM_MAP)
        self.vars["input_device"].trace_add("write", lambda *_: self._input_device_changed())
        self._input_device_changed()

        # Cheats (user, 30 Nov): single player; src/cheats.cpp.
        box = self._page("Cheats")
        right = box.right
        note(box, 0, "Single player only. While any cheat is on, achievements can't be earned.")
        self._subheading(box, 1, "Cheats")
        self._toggle(box, 2, "cheat_no_death", "No death")
        note(box, 3, "Bond still takes damage and the screen still shows it, but his health never runs out.")
        self._toggle(box, 4, "cheat_god_mode", "God mode")
        note(box, 5, "Bond takes no damage at all, from anything.")
        self._toggle(box, 6, "cheat_infinite_ammo", "Infinite ammo")
        note(box, 7, "Firing never uses up ammo, so there's no need to pick any up.")
        self._toggle(box, 8, "cheat_notarget", "Enemies ignore you")
        note(box, 9, "Enemies don't see or attack Bond. Scripted moments can still make them react.")
        tk.Frame(right, bg=PANEL, height=1).grid(row=0, column=0)  # level with the left column's remark
        self._subheading(right, 1, "Hotkeys")
        self._toggle(right, 2, "cheat_noclip", "No-clip")
        note(right, 3, "Fly anywhere, through walls and floors. Press F5, or click both sticks together, to turn it "
                       "on and off. These switches make a hotkey work in game; the hotkey turns the cheat on and off "
                       "while you play.")
        self._choice(right, 4, "slow_motion", "Slow motion", SLOW_MOTION, ["Off", "25%", "50%"])
        note(right, 5, "Pick a speed to turn it on. Press F6, or right on the D-pad, to slow the game down to it and "
                       "back. While it's on, right on the D-pad no longer changes the grenade type (left still does).")

        box = self._page("Multiplayer")
        right = box.right
        self._subheading(box, 0, "Profile")
        setting_name(box, 1, "Gamertag")
        v = self.vars["gamertag"] = tk.StringVar(value=self.s["gamertag"])
        ttk.Entry(box, textvariable=v, width=1).grid(row=1, column=1, sticky="ew", pady=2)
        note(box, 2, "Your name in System Link games: letters, digits and spaces, up to 15 characters. Every player "
                     "in a game needs a different one.")
        # The profile's XUID (made once, load_settings): shown so players can tell profiles apart, not editable.
        setting_name(box, 3, "XUID")
        tk.Label(box, text=self.s.get("xuid", ""), font=("Consolas", 10), fg=FG, bg=PANEL).grid(
            row=3, column=1, sticky="w", pady=2)
        note(box, 4, "Your profile's ID, made for this install. The game tells players apart by it.")
        self._subheading(box, 5, "Network")
        setting_name(box, 6, "Host addresses (optional)")
        v = self.vars["host_addresses"] = tk.StringVar(value=self.s.get("host_addresses", ""))
        ttk.Entry(box, textvariable=v, width=1).grid(row=6, column=1, sticky="ew", pady=2)
        note(box, 7, "Only for System Link over a VPN that drops LAN broadcasts (such as Tailscale) or a network that "
                     "blocks them (guest Wi-Fi, client isolation): the host's IP address, or several separated by "
                     "commas, so the game appears in your list. Not needed on one PC, a normal home network or ZeroTier.")
        # Xbox LIVE through Xenia Web Services (user, 6 Dec, 0.3.0, step 1): the server's address, multiplayer only
        # (--live_server in qosmp.toml; SDK patch 0039). Empty: System Link only, as before.
        setting_name(box, 8, "Xbox LIVE server (optional)")
        v = self.vars["live_server"] = tk.StringVar(value=self.s.get("live_server", ""))
        ttk.Entry(box, textvariable=v, width=1).grid(row=8, column=1, sticky="ew", pady=2)
        note(box, 9, "Experimental. The address of a Xenia Web Services server, such as http://192.168.1.20:36000. "
                     "Multiplayer then signs in to Xbox LIVE through it. Leave empty to play System Link only.")
        # Multiplayer on its own (user, 29 Nov): Play MP in the footer passes --mp_only, so leaving it closes the game
        # (mp/src/relaunch_log.cpp).
        note(box, 11, "Play MP starts multiplayer on its own; leaving it closes the game. MULTIPLAYER on the game's "
                      "main menu works too: leaving it then returns to single player. System Link over your local "
                      "network. Display and controller settings are shared with single player, apart from the frame "
                      "rate and the field of view.")
        # Multiplayer's own frame rate and field of view (user, 6 Dec, 0.3.0): mp/src/frame_rate_fov.cpp's
        # --mp_frame_rate and --mp_fov, separate from single player's.
        self._subheading(right, 0, "Match")
        self._choice(right, 1, "mp_fps", "Frame rate", FPS, ["30", "40", "50", "60", "90", "120"])
        note(right, 2, "Multiplayer's own frame rate. 90 and 120 are experimental: matches with more players can drop "
                       "below them, and it isn't known yet whether movement is the same at every rate, so everyone in "
                       "a match should use the same one.")
        self._slider(right, 3, "mp_fov", "Field of view (degrees)", 65, 110, 1)
        note(right, 4, "Multiplayer's own: 65 is the original. Wider shows more at the edges of the screen, so it can "
                       "be an advantage over players with a narrower view.")
        self._subheading(right, 5, "Downloadable content")
        v = self.vars["dlc_folder"] = tk.StringVar(value=self.s.get("dlc_folder", ""))
        # Laid out like Game Setup (user, 27 Nov): the folder, what's in it and the note on the left, the buttons on
        # the right.
        setting_name(right, 13, "DLC folder")
        # The folder and its packs under the row, across the column (the name column is narrow).
        cell = tk.Frame(right, bg=PANEL)
        cell.grid(row=15, column=0, columnspan=2, sticky="ew", pady=(2, 0))
        shown = wrapping(tk.Label(cell, font=("Segoe UI", 9), fg=FG, bg=PANEL))
        shown.pack(fill="x", pady=(1, 0))
        packs = tk.Frame(cell, bg=PANEL)
        packs.pack(fill="x")

        def toggle_pack(file_name):
            removed = set(self.s.get("dlc_removed") or [])
            removed ^= {file_name}
            self.s["dlc_removed"] = sorted(removed)
            show_dlc()

        def show_dlc(*_):
            folder = v.get()
            shown.config(text=folder or tr("No folder chosen"))
            for w in packs.winfo_children():
                w.destroy()
            if not folder:
                packs.pack_forget()
                return
            if not packs.winfo_ismapped():
                packs.pack(fill="x", after=shown)
            found = sorted(set(dlc_package_files(folder)), key=lambda p: p[1].lower())
            if not found:
                tk.Label(packs, text=tr("No DLC found in this folder"), font=("Segoe UI", 9), fg=DIM, bg=PANEL,
                         anchor="w").pack(fill="x")
                return
            removed = set(self.s.get("dlc_removed") or [])
            # One row per pack: its name (and "removed"), a small Remove / Add back button on the right.
            for file_name, name in found:
                row = tk.Frame(packs, bg=PANEL)
                row.pack(fill="x", pady=(3, 0))
                gone = file_name in removed
                button = self._button(row, PANEL, tr("Add back") if gone else tr("Remove"),
                                      lambda f=file_name: toggle_pack(f))
                button.winfo_children()[0].config(width=10)
                button.pack(side="right")
                text = tr("{name} (removed)", name=name) if gone else name
                tk.Label(row, text=text, font=("Segoe UI", 9), fg=DIM if gone else FG, bg=PANEL,
                         anchor="w").pack(side="left", fill="x", expand=True)

        v.trace_add("write", show_dlc)
        show_dlc()
        note(right, 14, "The folder with your DLC packages (the map pack's file, as copied from an Xbox 360 drive, or a "
                     "whole Content folder). Multiplayer installs new ones when it starts (the first time takes a few "
                     "seconds) and lists the maps with the others. Everyone in a game needs the same DLC to play its maps. Remove "
                     "takes a pack out the next time multiplayer starts (your file in the folder is kept); Add back "
                     "installs it again.")
        self._button_stack(right, 13, [(tr("Choose folder..."), self.choose_dlc_folder), (tr("Clear"), lambda: v.set(""))])

        # The same two columns as Game Setup: what's there on the left, the buttons on the right (user, 27 Nov).
        # Laid out as the mockup (user, 6 Dec): a copper heading, the summary on the left with the four buttons
        # beside it on the right, then the saves as a plain striped table with copper column headings.
        box = self._page("Saves", scroll=False)
        box.columnconfigure(0, weight=1)
        tk.Label(box, text=tr("Saves"), font=("Segoe UI Semibold", 14), fg=ACCENT, bg=PANEL).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.saves_label = wrapping(tk.Label(box, text="", font=("Segoe UI", 9), fg=DIM, bg=PANEL))
        self.saves_label.grid(row=1, column=0, sticky="ew", padx=(0, 16))
        row = tk.Frame(box, bg=PANEL)
        row.grid(row=1, column=1, sticky="e")
        for i, (text, cmd) in enumerate(((tr("Open saves folder"), self.open_saves),
                                         (tr("Back up saves"), self.backup_saves),
                                         (tr("Restore saves..."), self.restore_saves),
                                         (tr("Refresh"), self.refresh_saves))):
            button = self._button(row, PANEL, text, cmd)
            button.winfo_children()[0].config(width=0, padx=12, pady=3)
            button.pack(side="left", padx=(0 if i == 0 else 8, 0))
        style = ttk.Style(self)
        style.configure("Saves.Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG, rowheight=30,
                        borderwidth=0, relief="flat", font=("Segoe UI", 9))
        style.layout("Saves.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # no border
        style.configure("Saves.Treeview.Heading", font=("Segoe UI", 8, "bold"), background=PANEL,
                        foreground=ACCENT_HOVER, relief="flat", borderwidth=0, padding=(6, 6))
        style.map("Saves.Treeview.Heading", background=[("active", PANEL)], relief=[("active", "flat")])
        style.map("Saves.Treeview", background=[("selected", UNLIT_HOVER)], foreground=[("selected", FG)])
        tree_box = tk.Frame(self.pages["Saves"], bg=PANEL)
        tree_box.pack(fill="both", expand=True, pady=(12, 0))
        self.saves_tree = ttk.Treeview(tree_box, style="Saves.Treeview", show="headings",
                                       columns=("name", "difficulty", "modified", "size"))
        self.saves_tree.tag_configure("odd", background=ODD_ROW)  # every other row a shade darker
        # The mission and difficulty from the save's header (user, 29 Nov): every save has the same name and folder
        # ("James Bond Save Game", savegame.svg), so those columns told saves apart by nothing.
        for col, text, width in (("name", "Mission", 220), ("difficulty", "Difficulty", 130),
                                 ("modified", "Last saved", 150), ("size", "Size", 70)):
            anchor = "e" if col == "size" else "w"
            self.saves_tree.heading(col, text=tr(text, "column").upper(), anchor=anchor)
            self.saves_tree.column(col, width=width, anchor=anchor, stretch=col != "size")
        bar = SlimScrollbar(tree_box, self.saves_tree.yview, PANEL)
        self.saves_tree.configure(yscrollcommand=bar.set)
        self.saves_tree.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.saves_tree.bind("<Double-1>", lambda e: self.open_save_folder())

        self._page("Achievements", scroll=False)
        self.achievements_box = tk.Frame(self.pages["Achievements"], bg=PANEL)
        self.achievements_box.pack(fill="both", expand=True)

        # Credits (user, 27 Nov): what the port is built on, as in the README's "Credits and licences", laid out like
        # the settings: what it is on the left, its website on the right.
        # Credits in two columns (user, 6 Dec): each name in copper, what it gave the port, its website.
        box = self._page("Credits", hints=False)
        for i, (title, text, url) in enumerate(CREDITS):
            col, r = (box, box.right)[i % 2], (i // 2) * 3
            tk.Label(col, text=title, font=("Segoe UI Semibold", 12), fg=ACCENT, bg=PANEL).grid(
                row=r, column=0, columnspan=2, sticky="w", pady=(12 if r else 0, 0))
            wrapping(tk.Label(col, text=tr(text), font=("Segoe UI", 9), fg=FG, bg=PANEL)).grid(
                row=r + 1, column=0, columnspan=2, sticky="ew")
            if url:
                link_button(col, url.split("://", 1)[-1], lambda u=url: webbrowser.open(u)).grid(
                    row=r + 2, column=0, columnspan=2, sticky="w")
        wrapping(tk.Label(box.master, text=tr("007: Quantum of Solace is a trademark of its owners. This project is not "
                                              "affiliated with or endorsed by Activision, Treyarch, MGM, Danjaq or "
                                              "Microsoft."), font=("Segoe UI", 8), fg=DIM, bg=PANEL)).grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=(16, 0))
        self.show_tab("Game Setup")  # always opens here, whichever tab was open last time

        # The ground (user, 6 Dec): one row since Play moved to the header. Save settings and Quit on the left, the
        # status line, then "Close launcher when the game starts" and Defaults on the right.
        foot = self.foot = GroundBar(self, height=62, rows=(31,))
        foot.pack(side="bottom", fill="x")
        on = foot.bg_at(0)
        # Footer buttons sized to their text (user, 29 Nov: "Save settings" and "Defaults" were cut off in the
        # translations), not to a fixed width.
        save_button = tk.Button(foot, text=tr("Save settings"), padx=14, command=self.save, font=("Segoe UI", 10), bd=0,
                           pady=5, fg=ON_GROUND, bg=on, activebackground=GROUND_TOP, activeforeground=ON_GROUND,
                           highlightthickness=1, highlightbackground=ON_GROUND_DIM, cursor="hand2")
        foot.add(save_button, gap=4)
        quit_button = tk.Button(foot, text=tr("Quit"), padx=10, command=self.quit_launcher, font=("Segoe UI", 10), bd=0,
                           pady=5, fg=ON_GROUND, bg=on, activebackground=GROUND_TOP, activeforeground=ON_GROUND,
                           cursor="hand2")
        foot.add(quit_button, gap=14)
        foot.add(tk.Button(foot, text=tr("Defaults"), padx=4, command=self.reset, font=("Segoe UI", 9, "underline"),
                           bd=0, pady=4, fg=ON_GROUND_DIM, bg=on, activebackground=on,
                           activeforeground=ON_GROUND, cursor="hand2"), side="right", gap=14)
        # "Close launcher when the game starts" (user, 29 Nov): a switch without the Enabled/Disabled word.
        v = self.vars["close_on_play"] = tk.BooleanVar(value=self.s["close_on_play"])
        foot.add(self._slide_switch(foot, v, on), side="right", gap=6)
        foot.add_text(side="right", row=0, text=tr("Close launcher when the game starts"), font=("Segoe UI", 9),
                      fill=ON_GROUND_DIM)
        self.status = tk.StringVar(value=tr("Settings are saved with Save settings, or when you press Play SP or Play MP."))
        status_item = foot.add_text(side="left", row=0, text=self.status.get(), font=("Segoe UI", 9),
                                    fill=ON_GROUND_DIM, width=300)
        self.status.trace_add("write", lambda *_: foot.itemconfigure(status_item, text=self.status.get()))

        def fit_status(e):
            # The status line wraps in the room between Quit and "Close launcher...".
            used = save_button.winfo_reqwidth() + 4 + quit_button.winfo_reqwidth() + 14 + foot.row_width("right", 0)
            foot.itemconfigure(status_item, width=max(160, e.width - 2 * foot.PAD - used - 16))
        foot.bind("<Configure>", fit_status, add="+")
        # Where single player carries on (user, 29 Nov): above the status line, from the newest save's header.
        # The AI translation note shares its line, at the right (user, 29 Nov; was under the header).
        # Where single player carries on, above the ground; the AI translation note at the right of the same line.
        line = tk.Frame(self, bg=BG)
        line.pack(side="bottom", fill="x", padx=(40, 36), pady=(0, 6))
        # Dark mode at the right end of the line, a sun before the switch and a moon after it (user, 6 Dec).
        self._theme_switch(line).pack(side="right")
        if launcher_text.language() != "en":
            tk.Label(line, text=tr("Translated by AI, not yet checked by native speakers."), font=("Segoe UI", 8),
                     fg=DIM, bg=BG).pack(side="right")
        self.refresh_last_save()
        # Again when the launcher comes back to the front, e.g. after a play session with it left open.
        top = self.winfo_toplevel()
        top.bind("<FocusIn>", lambda e: (self.refresh_last_save(), self.refresh_overrides()) if e.widget is top
                 else None, add="+")
        body.pack(fill="both", expand=True, padx=(40, 36), pady=(10, 4))
        # A launcher setting clicked is written at the next Play, even if set back to the same value (TOUCHED). Added
        # after the window is built, so only the player's own changes (and what they cause) count.
        for key, var in self.vars.items():
            if key in LAUNCHER_CVARS:
                var.trace_add("write", lambda *_, k=key: self._touched(k))
        self._override_pending = False
        self.refresh_overrides()
        self.saved = saved if saved is not None else self._snapshot()

    def _banner(self, text, button=None, cmd=None):
        """A red box under the header for something the player should fix (rebuild, the wrong qos.exe)."""
        box = tk.Frame(self, bg=ACCENT)
        box.pack(fill="x", padx=28, pady=(6, 2))
        tk.Label(box, text=text, font=("Segoe UI", 10, "bold"), fg=ON_ACCENT, bg=ACCENT, wraplength=700,
                 justify="left").pack(side="left", padx=10, pady=8)
        if button:
            tk.Button(box, text=button, command=cmd, font=("Segoe UI", 10, "bold"), bd=0, padx=10, pady=4
                      ).pack(side="right", padx=10)

    def _touched(self, key):
        TOUCHED.add(key)
        if not self._override_pending:  # once per burst of changes (one click can set several settings)
            self._override_pending = True
            self.after_idle(self.refresh_overrides)

    def _toml_preview(self):
        """What Play would do to qos.toml now: (kept names, the file's values)."""
        s = dict(self.collect())
        screen = (self.winfo_screenwidth(), self.winfo_screenheight())
        wanted = game_cvars(s, screen)
        force = set(wanted) if FORCE_ALL["on"] else touched_cvars(TOUCHED)
        toml = game_tomls(self.info)[0]
        state, kept, _ = sync_game_toml(toml, toml_cvars(wanted, toml), (s.get("toml_written") or {}).get(toml.name) or {}, force,
                                        write=False)
        return kept, state["file"]

    def refresh_overrides(self):
        """Under each launcher setting that qos.toml overrides (a value kept from there), a note with the value the
        game will use (Bourne's GitHub issue 24: Frame rate showed 30 but the toml's frame_rate = 60 was used)."""
        self._override_pending = False
        if not self.winfo_exists():  # redrawn in another language since this was scheduled
            return
        try:
            kept, values = self._toml_preview()
        except (OSError, KeyError, ValueError, IndexError):
            kept, values = [], {}
        for key, cell in self.name_cells.items():
            names = [n for n in LAUNCHER_CVARS.get(key, ()) if n in kept]
            label = self.override_labels.get(key)
            if not names:
                if label:
                    label.pack_forget()
                continue
            text = tr("Set in qos.toml, which the game uses: {values}. Click this setting to use the launcher's value "
                      "again.", values=", ".join(f"{n} = {values.get(n, '?')}" for n in names))
            if label is None:
                label = tk.Label(cell, font=("Segoe UI", 8, "bold"), fg=ACCENT, bg=PANEL)
                if compact(cell.master):  # the narrow name column: a fixed wrap, right-aligned like the name
                    label.configure(wraplength=LABEL_WIDTH, justify="right", anchor="e")
                else:
                    wrapping(label)
                self.override_labels[key] = label
            label.configure(text=text)
            label.pack(fill="x", pady=(1, 0))

    def use_launcher_settings(self):
        FORCE_ALL["on"] = True
        self.refresh_overrides()
        self.status.set(tr("At the next Play, all of the launcher's settings go into qos.toml and qosmp.toml, replacing "
                           "settings changed there or in the game's debug menu."))

    # widgets ------------------------------------------------------------
    def _page(self, title, scroll=True, hints=True):
        """A tab's page. With scroll, its settings sit in a canvas with a scroll bar that shows when they don't fit;
        without (Saves, Achievements), the page lays out its own scrolling list."""
        if not scroll:
            page = tk.Frame(self.pages_frame, bg=PANEL, padx=22, pady=18)
            page.place(relx=0, rely=0, relwidth=1, relheight=1)
            box = tk.Frame(page, bg=PANEL)
            box.pack(fill="x")
            box.columnconfigure(1, weight=1)
            self.pages[title] = page
            return box
        page = tk.Frame(self.pages_frame, bg=PANEL)
        page.place(relx=0, rely=0, relwidth=1, relheight=1)
        # The description line at the bottom (user, 6 Dec): the setting under the mouse or with the keyboard.
        hint_bar = tk.Frame(page, bg=PANEL, padx=22)
        if hints:
            hint_bar.pack(side="bottom", fill="x", pady=(0, 12))
        tk.Frame(hint_bar, bg=EDGE, height=1).pack(fill="x", pady=(0, 8))
        hint_name = tk.Label(hint_bar, text="", font=("Segoe UI", 8, "bold"), fg=ACCENT_HOVER, bg=PANEL, anchor="nw")
        hint_name.pack(side="left", anchor="n", padx=(0, 10))
        hint_text = tk.Label(hint_bar, text=tr("Point to a setting to see what it does."), font=("Segoe UI", 9),
                             fg=DIM, bg=PANEL, anchor="nw", justify="left", height=3)
        hint_text.pack(side="left", fill="x", expand=True, anchor="n")
        hint_text.bind("<Configure>", lambda e: hint_text.configure(wraplength=max(200, e.width - 4)))

        def hint(name, text):
            hint_name.configure(text=name.upper())
            hint_text.configure(text=text)
        canvas = tk.Canvas(page, bg=PANEL, highlightthickness=0, bd=0)
        bar = SlimScrollbar(page, canvas.yview, PANEL)
        inner = tk.Frame(canvas, bg=PANEL, padx=22, pady=18)
        window = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)

        def fit(_=None):
            canvas.configure(scrollregion=(0, 0, inner.winfo_reqwidth(), inner.winfo_reqheight()))
            if inner.winfo_reqheight() > canvas.winfo_height() > 1:
                if not bar.winfo_ismapped():
                    bar.pack(side="right", fill="y", before=canvas)
            else:
                if bar.winfo_ismapped():
                    bar.pack_forget()
                canvas.yview_moveto(0)

        inner.bind("<Configure>", fit)
        canvas.bind("<Configure>", lambda e: (canvas.itemconfigure(window, width=e.width), fit()))
        # Two columns of groups (user, 6 Dec): the page's box is the left one, box.right the right one.
        inner.columnconfigure(0, weight=1, uniform="half")
        inner.columnconfigure(1, weight=1, uniform="half")
        box = make_compact(tk.Frame(inner, bg=PANEL), hint)
        box.grid(row=0, column=0, sticky="new", padx=(0, 14))
        box.right = make_compact(tk.Frame(inner, bg=PANEL), hint)
        box.right.grid(row=0, column=1, sticky="new", padx=(14, 0))
        box.right.right = box.right
        box.hint = hint
        self.pages[title] = page
        self.scrollers[title] = canvas
        return box

    def _wheel(self, event):
        canvas = self.scrollers.get(self.s.get("tab"))
        try:
            if canvas is None or not canvas.winfo_exists():
                return
            first, last = canvas.yview()
            if first > 0 or last < 1:
                canvas.yview_scroll(-1 * (event.delta // 120 or (1 if event.delta > 0 else -1)), "units")
        except tk.TclError:  # a view the launcher has already swapped out
            pass

    def _subheading(self, box, row, text):
        if compact(box):  # a group's heading, in copper (user, 6 Dec)
            if not hasattr(box, "setting_cells"):
                box.setting_cells, box.setting_names = {}, {}
            box.setting_names[row] = tr(text)  # the name a row of buttons under it describes itself with
            tk.Label(box, text=tr(text), font=("Segoe UI Semibold", 12), fg=ACCENT, bg=PANEL
                     ).grid(row=row, column=0, columnspan=2, sticky="w", pady=(16 if row else 0, 4))
            return
        tk.Label(box, text=tr(text), font=("Segoe UI", 9, "bold"), fg=DIM, bg=PANEL
                 ).grid(row=row, column=0, columnspan=2, sticky="w", pady=(14, 4))

    def show_tab(self, name):
        self.pages[name].tkraise()
        if name == "Saves":
            self.refresh_saves()
        elif name == "Achievements":
            self.refresh_achievements()
        for n, b in self.tab_buttons.items():
            b.set_open(n == name)
        self.s["tab"] = name

    def _link(self, parent, text, cmd):
        return link_button(parent, text, cmd)

    def _button(self, parent, bg, text, cmd):
        """A button in the toggle-button-group style (an unlit button of a group): dark, thin grey border, gold focus
        outline. Click, or Space/Return when it has focus."""
        holder = tk.Frame(parent, bg=EDGE, padx=1, pady=1, highlightthickness=1, highlightbackground=bg,
                          highlightcolor=ACCENT_HOVER, takefocus=1)
        face = tk.Label(holder, text=text, font=("Segoe UI", 9), bg=UNLIT, fg=FG, width=1, pady=2,
                        cursor="hand2")
        face.pack(fill="x")
        face.bind("<Enter>", lambda _: face.config(bg=UNLIT_HOVER))
        face.bind("<Leave>", lambda _: face.config(bg=UNLIT))
        face.bind("<ButtonRelease-1>", lambda _: (cmd(), "break")[1])
        for key in ("<space>", "<Return>"):
            holder.bind(key, lambda _: (cmd(), "break")[1])
        return holder

    def _button_stack(self, box, row, buttons, pady=2):
        """The right-hand column of a row: one or more buttons, one under another, as wide as the column.
        Compact (user, 6 Dec): two or more side by side, sharing the control column's full width equally.
        """
        if compact(box) and len(buttons) > 1:
            stack = tk.Frame(box, bg=PANEL)
            stack.grid(row=row, column=1, sticky="ew", pady=pady)
            for i, (text, cmd) in enumerate(buttons):
                stack.columnconfigure(i, weight=1, uniform="pair")
                self._button(stack, PANEL, text, cmd).grid(row=0, column=i, sticky="ew",
                                                           padx=(0 if i == 0 else 3, 0 if i == len(buttons) - 1 else 3))
            return stack
        stack = tk.Frame(box, bg=PANEL)
        stack.grid(row=row, column=1, sticky="ew", pady=pady)
        for i, (text, cmd) in enumerate(buttons):
            self._button(stack, PANEL, text, cmd).pack(fill="x", pady=(0 if i == 0 else 4, 0))
        return stack

    def _slide_switch(self, parent, v, bg, on="Enabled", off="Disabled", invert=False, show_state=False):
        """The 26 Nov slide switch, kept for "Close launcher when the game starts" in the bottom bar (user, 27 Nov:
        not a button group there). An on/off switch for the BooleanVar v, in a frame on background bg, with its state written beside it
        (user, 26 Nov: tick boxes weren't clear). Click the switch or its word, or Space when it has focus. invert: the
        setting is stored the other way round (hide_achievements under "Achievement pop-ups")."""
        holder = tk.Frame(parent, bg=bg)
        state = tk.Label(holder, font=("Segoe UI", 9), bg=bg, anchor="e", cursor="hand2")
        if show_state:
            state.pack(side="left", padx=(0, 8))
        switch = tk.Canvas(holder, width=44, height=22, bg=bg, highlightthickness=1, highlightbackground=bg,
                           highlightcolor=ACCENT_HOVER, cursor="hand2", takefocus=1)
        switch.pack(side="left")

        def draw(*_):
            on_now = bool(v.get()) != invert
            track = ACCENT if on_now else TRACK_OFF
            switch.delete("all")
            switch.create_oval(1, 1, 21, 21, fill=track, outline=track)
            switch.create_oval(23, 1, 43, 21, fill=track, outline=track)
            switch.create_rectangle(11, 1, 33, 21, fill=track, outline=track)
            x = 25 if on_now else 4
            switch.create_oval(x, 4, x + 15, 19, fill=KNOB, outline="")
            state.config(text=tr(on if on_now else off), fg=FG if on_now else DIM)

        def flip(_=None):
            v.set(not v.get())
            return "break"

        for w in (switch, state):
            w.bind("<Button-1>", flip)
        switch.bind("<space>", flip)
        v.trace_add("write", draw)
        draw()
        return holder


    def _buttons(self, parent, bg, labels, current, choose, var, width=1):
        """A horizontal option selector (user, 6 Dec; a toggle button group from 27 Nov until then): the current
        label between a left and a right arrow, a mark per option under it with the current one long. current()
        gives the shown option's index, choose(i) picks one; redrawn whenever var changes. The arrows stop at the
        ends; a click on the label, Space or the wheel steps on, and Left/Right step when it has the keyboard.
        width: the label's width in characters where the selector sits at its own size (the settings' grid stretches
        it across the column)."""
        holder = tk.Frame(parent, bg=EDGE, padx=1, pady=1, highlightthickness=1, highlightbackground=bg,
                          highlightcolor=ACCENT_HOVER, takefocus=1)
        inner = tk.Frame(holder, bg=UNLIT)
        inner.pack(fill="both", expand=True)
        inner.columnconfigure(1, weight=1)
        arrows = []
        for col, points in ((0, (9, 5, 4, 11, 9, 17)), (2, (5, 5, 10, 11, 5, 17))):
            c = tk.Canvas(inner, width=24, height=22, bg=UNLIT, highlightthickness=0, cursor="hand2")
            c.grid(row=0, column=col, rowspan=2, sticky="ns")
            c.points = points
            arrows.append(c)
        chars = max(width, max(len(x) for x in labels)) if width > 1 else 1
        value = tk.Label(inner, font=("Segoe UI", 9, "bold"), fg=FG, bg=UNLIT, width=chars, pady=0, cursor="hand2")
        value.grid(row=0, column=1, sticky="ew", pady=(3, 0))
        n = len(labels)
        marks = tk.Canvas(inner, width=n * 7 + 8, height=5, bg=UNLIT, highlightthickness=0)
        marks.grid(row=1, column=1, pady=(1, 3))
        hovered = [None]

        def draw(*_):
            lit = max(0, min(n - 1, current()))
            value.config(text=labels[lit])
            marks.delete("all")
            x = 0
            for i in range(n):
                w = 10 if i == lit else 4
                marks.create_rectangle(x, 1, x + w, 4, fill=ACCENT if i == lit else EDGE, outline="")
                x += w + 3
            marks.config(width=x - 3)
            for side, c in enumerate(arrows):
                end = lit == 0 if side == 0 else lit == n - 1
                colour = EDGE if end else ACCENT_HOVER if hovered[0] is c else ACCENT
                c.delete("all")
                c.create_line(*c.points, fill=colour, width=2, capstyle="round", joinstyle="round")

        def pick(i, wrap=False):
            i = i % n if wrap else max(0, min(n - 1, i))
            if i != current():
                choose(i)
            holder.focus_set()
            return "break"

        def hover(c, entering):
            hovered[0] = c if entering else None
            draw()

        arrows[0].bind("<Button-1>", lambda _: pick(current() - 1))
        arrows[1].bind("<Button-1>", lambda _: pick(current() + 1))
        for c in arrows:
            c.bind("<Enter>", lambda _, c=c: hover(c, True))
            c.bind("<Leave>", lambda _, c=c: hover(c, False))
        for w in (value, marks, inner):
            w.bind("<Button-1>", lambda _: pick(current() + 1, wrap=True))
        for w in (holder, inner, value, marks, *arrows):
            w.bind("<MouseWheel>", lambda e: pick(current() + (1 if e.delta < 0 else -1)))
            w.bind("<Button-4>", lambda _: pick(current() - 1))
            w.bind("<Button-5>", lambda _: pick(current() + 1))
        holder.bind("<Left>", lambda _: pick(current() - 1))
        holder.bind("<Right>", lambda _: pick(current() + 1))
        holder.bind("<space>", lambda _: pick(current() + 1, wrap=True))
        var.trace_add("write", draw)
        draw()
        return holder

    def _switch(self, parent, v, bg, on="Enabled", off="Disabled", invert=False, show_state=True):
        """An on/off setting for the BooleanVar v: a two-button group, Enabled | Disabled. invert: the setting is
        stored the other way round (hide_achievements under "Achievement pop-ups"). show_state is kept for callers
        of the 26 Nov switch; both words are always shown now."""
        return self._buttons(parent, bg, [tr(on), tr(off)],
                             lambda: 0 if bool(v.get()) != invert else 1,
                             lambda i: v.set((i == 0) != invert), v)

    def _choice(self, box, row, key, text, values, labels=None):
        """A settings row choosing one of a few values with a toggle button group. labels: shorter words for the
        buttons than the saved values (which stay as they were, so existing settings keep working)."""
        values = list(values)
        labels = list(labels) if labels else values
        v = self.vars[key] = tk.StringVar(value=self.s[key] if self.s[key] in values else DEFAULTS[key])
        setting_name(box, row, text)
        self.name_cells[key] = box.setting_cells[row]
        self._buttons(box, PANEL, [tr_label(x) for x in labels],
                      lambda: values.index(v.get()) if v.get() in values else 0,
                      lambda i: v.set(values[i]), v).grid(row=row, column=1, sticky="ew", pady=2)

    def _toggle(self, box, row, key, text, invert=False, switch=False):
        """A settings row for an on/off setting: its name on the left; on the right a horizontal option selector,
        Enabled / Disabled, across the column like the other choices (user, 13 Dec: every settings switch), or with
        switch the slide switch."""
        v = self.vars[key] = tk.BooleanVar(value=self.s[key])
        setting_name(box, row, text)
        self.name_cells[key] = box.setting_cells[row]
        if switch:
            self._slide_switch(box, v, PANEL, invert=invert).grid(row=row, column=1, sticky="w", pady=2)
        else:
            self._switch(box, v, PANEL, invert=invert).grid(row=row, column=1, sticky="ew", pady=2)

    def _combo(self, box, row, key, text, values):
        """A settings row with a drop-down, styled and sized like the toggle button groups (user, 27 Nov)."""
        values = list(values)
        v = self.vars[key] = tk.StringVar(value=self.s[key] if self.s[key] in values else DEFAULTS[key])
        label = setting_name(box, row, text)
        self.name_cells[key] = box.setting_cells[row]
        combo = dropdown(box, PANEL, [tr_label(x) for x in values],
                         lambda: values.index(v.get()) if v.get() in values else 0,
                         lambda i: v.set(values[i]))
        combo.grid(row=row, column=1, sticky="ew", pady=2)
        self.combos[key] = combo
        self.combo_labels[key] = label
        self.combo_values[key] = values
        v.trace_add("write", lambda *_: combo.refresh())

    def _slider(self, box, row, key, text, lo, hi, step):
        v = self.vars[key] = tk.IntVar(value=int(self.s[key]))
        setting_name(box, row, text, pady=0)
        self.name_cells[key] = box.setting_cells[row]
        unit = "\u00b0" if "degrees" in text else "%" if "(%)" in text else ""
        self._slide_bar(box, v, lo, hi, step, unit).grid(row=row, column=1, sticky="ew", pady=2)

    def _slide_bar(self, parent, v, lo, hi, step, unit=""):
        """A slider drawn like the mockup's (user, 6 Dec; tk.Scale's raised box and number above it until then): a
        thin trough, copper up to a round copper knob, the value on the right. Click or drag anywhere on it; Left/Right
        (and the wheel) move one step when it has the keyboard. As wide as its column, like the button groups."""
        holder = tk.Frame(parent, bg=PANEL)
        bar = tk.Canvas(holder, height=22, bg=PANEL, highlightthickness=1, highlightbackground=PANEL,
                        highlightcolor=ACCENT_HOVER, cursor="hand2", takefocus=1, width=120)
        bar.pack(side="left", fill="x", expand=True)
        value = tk.Label(holder, font=("Segoe UI", 9), fg=FG, bg=PANEL, width=5, anchor="e")
        value.pack(side="left", padx=(8, 0))
        pad = 8  # the knob's radius plus a pixel: the knob stays inside at both ends

        def clamp(x):
            x = lo + round((x - lo) / step) * step
            return max(lo, min(hi, x))

        def draw(*_):
            try:
                cur = clamp(int(v.get()))
            except (tk.TclError, ValueError):
                cur = lo
            w = max(bar.winfo_width() - 2, 40)
            x0, x1, y = pad, w - pad, 11
            x = x0 + (x1 - x0) * (cur - lo) / (hi - lo) if hi > lo else x0
            bar.delete("all")
            bar.create_rectangle(x0, y - 2, x1, y + 2, fill=TROUGH, outline="")
            bar.create_rectangle(x0, y - 2, x, y + 2, fill=ACCENT, outline="")
            bar.create_oval(x - 7, y - 7, x + 7, y + 7, fill=ACCENT, outline=KNOB, width=2)
            value.config(text=f"{cur}{unit}")

        def pick(e):
            w = max(bar.winfo_width() - 2, 40)
            frac = (e.x - pad) / max(w - 2 * pad, 1)
            v.set(clamp(lo + frac * (hi - lo)))
            bar.focus_set()
            return "break"

        def nudge(d):
            v.set(clamp(int(v.get()) + d * step))
            return "break"

        bar.bind("<Button-1>", pick)
        bar.bind("<B1-Motion>", pick)
        bar.bind("<Left>", lambda _e: nudge(-1))
        bar.bind("<Right>", lambda _e: nudge(1))
        bar.bind("<MouseWheel>", lambda e: nudge(1 if e.delta > 0 else -1))
        bar.bind("<Button-4>", lambda _e: nudge(1))
        bar.bind("<Button-5>", lambda _e: nudge(-1))
        bar.bind("<Configure>", draw)
        v.trace_add("write", draw)
        draw()
        return holder

    def _launcher_language(self, choice):
        """A launcher language picked: saved at once on its own, then the launcher is drawn again in it."""
        self.vars["launcher_language"].set(choice)
        try:
            stored = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            stored = dict(DEFAULTS)
        stored["launcher_language"] = choice
        try:
            save_settings(stored)
        except OSError:
            pass
        saved = json.loads(self.saved)
        saved["launcher_language"] = choice
        self.saved = json.dumps(saved, sort_keys=True, default=str)
        if self.on_language:
            self.after_idle(self.on_language, self.collect(), self.saved)

    def _theme_switch(self, parent):
        """The dark mode switch: a sun, the switch, a crescent moon; the mode's own picture in copper. Turning it
        saves dark_mode at once (as the launcher language) and draws the launcher again in the other colours."""
        holder = tk.Frame(parent, bg=BG)
        dark = bool(self.s.get("dark_mode"))
        faded = EDGE_HOVER if dark else TRACK_OFF

        def icon(draw):
            c = tk.Canvas(holder, width=16, height=16, bg=BG, highlightthickness=0, cursor="hand2")
            draw(c)
            c.bind("<Button-1>", lambda _e: self._set_dark_mode(not dark))
            return c

        def sun(c):
            colour = faded if dark else ACCENT
            c.create_oval(5, 5, 11, 11, outline=colour, width=2)
            for x0, y0, x1, y1 in ((8, 0, 8, 2), (8, 14, 8, 16), (0, 8, 2, 8), (14, 8, 16, 8),
                                   (2.5, 2.5, 3.8, 3.8), (12.2, 12.2, 13.5, 13.5), (2.5, 13.5, 3.8, 12.2),
                                   (12.2, 3.8, 13.5, 2.5)):
                c.create_line(x0, y0, x1, y1, fill=colour, width=2, capstyle="round")

        def moon(c):
            colour = ACCENT if dark else faded
            c.create_oval(2, 2, 14, 14, fill=colour, outline="")
            c.create_oval(6, 0, 17, 11, fill=BG, outline="")  # the bite that makes the crescent

        icon(sun).pack(side="left")
        switch = tk.Canvas(holder, width=40, height=22, bg=BG, highlightthickness=1, highlightbackground=BG,
                           highlightcolor=ACCENT_HOVER, cursor="hand2", takefocus=1)
        switch.pack(side="left", padx=6)
        track = ACCENT if dark else TRACK_OFF
        switch.create_oval(1, 2, 19, 20, fill=track, outline=track)
        switch.create_oval(21, 2, 39, 20, fill=track, outline=track)
        switch.create_rectangle(10, 2, 30, 20, fill=track, outline=track)
        x = 23 if dark else 4
        switch.create_oval(x, 5, x + 13, 18, fill=ON_ACCENT if dark else KNOB, outline="")
        for key in ("<Button-1>", "<space>"):
            switch.bind(key, lambda _e: self._set_dark_mode(not dark))
        icon(moon).pack(side="left")
        return holder

    def _set_dark_mode(self, dark):
        self.s["dark_mode"] = dark
        try:
            stored = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            stored = dict(DEFAULTS)
        stored["dark_mode"] = dark
        try:
            save_settings(stored)
        except OSError:
            pass
        saved = json.loads(self.saved)
        saved["dark_mode"] = dark
        self.saved = json.dumps(saved, sort_keys=True, default=str)
        use_launcher_theme(dark)
        top = self.winfo_toplevel()
        top.configure(bg=BG)
        setup_style(top)
        style_title_bar(top)
        if self.on_language:
            self.after_idle(self.on_language, self.collect(), self.saved)
        return "break"

    def _control_map(self, frame, rows, columns=2):
        """A control map: (control, action) pairs in two columns in the page's right column (user, 7 Dec)."""
        for child in frame.winfo_children():
            child.destroy()
        half = (len(rows) + columns - 1) // columns
        # The action columns take the spare room.
        for column in (1, 4)[:columns]:
            frame.columnconfigure(column, weight=1)
        for i, (control, action) in enumerate(rows):
            r, c = i % half, (i // half) * 3
            tk.Label(frame, text=tr(control), font=("Segoe UI", 9, "bold"), fg=FG, bg=PANEL, anchor="w"
                     ).grid(row=r, column=c, sticky="w", padx=(0, 10))
            tk.Label(frame, text=tr(action), font=("Segoe UI", 9), fg=DIM, bg=PANEL, anchor="w"
                     ).grid(row=r, column=c + 1, sticky="w", padx=(0, 28))

    def _input_device_changed(self):
        device = self.vars["input_device"].get()
        ps = device == "PlayStation controller"
        self._control_map(self.pad_map, [(p if ps else x, what) for x, p, what in PAD_MAP])
        keyboard = device == "Keyboard and mouse"
        shown, hidden = (self.kbm_settings, self.pad_settings) if keyboard else (self.pad_settings, self.kbm_settings)
        for frame in hidden:
            frame.grid_remove()
        for frame in shown:
            frame.grid()
        # Gyro aiming: PlayStation pads only (user, 13 Dec): hidden for Xbox, labelled "PS only" under Auto.
        if device == "Xbox controller":
            self.gyro_block.grid_remove()
        else:
            self.gyro_block.grid()
            self.gyro_heading.configure(text=tr("Gyro aiming (PS only)") if device == "Auto" else tr("Gyro aiming"))

    # actions --------------------------------------------------------------
    def collect(self):
        for k, v in self.vars.items():
            self.s[k] = v.get()
        if "host_addresses" in self.s:
            self.s["host_addresses"] = clean_host_addresses(self.s["host_addresses"])
        return self.s

    def reset(self):
        for k, v in self.vars.items():
            if k not in ("launcher_language", "dlc_folder"):
                v.set(DEFAULTS[k])

    def check_achievements(self):
        """No achievement list yet: read it from default.xex (xex_achievements.py) in the background, so the
        Achievements tab doesn't wait for the game's first start."""
        folder = user_data_dir(self.info) / "achievements"
        try:
            lists = sorted(folder.glob("*-list.json")) if folder.is_dir() else []
            current = bool(lists) and all("names" in a for a in
                                          json.loads(lists[0].read_text(encoding="utf-8")).get("achievements", []))
        except (OSError, ValueError, AttributeError):
            current = False
        xex = Path(self.info["game"]) / "default.xex"
        if current or not xex.is_file():
            return
        result = {}

        def work():
            try:
                result["path"] = xex_achievements.export(xex, user_data_dir(self.info))
            except Exception as e:
                result["error"] = e
            result["done"] = True

        threading.Thread(target=work, daemon=True).start()
        self.after(300, self._poll_achievements, result, 100)

    def _poll_achievements(self, result, tries):
        try:
            if not self.winfo_exists():
                return
            if not result.get("done"):
                if tries > 0:
                    self.after(300, self._poll_achievements, result, tries - 1)
                return
            if result.get("path"):
                self.refresh_achievements()
        except tk.TclError:
            pass

    def check_updates(self, manual):
        result = {}
        threading.Thread(target=lambda: result.update(found=latest_release(), done=True), daemon=True).start()
        if manual:
            self.status.set(tr("Checking for updates..."))
        self.after(300, self._poll_update, result, manual, 40)

    def _poll_update(self, result, manual, tries):
        try:
            if not self.winfo_exists():
                return
            if not result.get("done"):
                if tries > 0:
                    self.after(300, self._poll_update, result, manual, tries - 1)
                elif manual:
                    self.status.set(tr("Couldn't reach GitHub to check for updates."))
                return
            found = result.get("found")
            if found and version_key(found[0]) > version_key(VERSION):
                self._show_update(*found)
                if manual:
                    self.status.set(tr("Version {version} is out: \"Download and update\" on the Game Setup tab.",
                                       version=found[0].lstrip('vV')))
            else:
                if manual:
                    self.status.set(tr("You have the latest version ({version}).", version=VERSION) if found
                                    else tr("Couldn't reach GitHub to check for updates."))
        except tk.TclError:
            pass

    def _show_update(self, tag, url, exe_url=None):
        """An update (user, 6 Dec): a small notice in the header above Play, which opens the Game Setup tab; there,
        under Check for updates, the new version, Download and update and What's new."""
        if self._update_shown:
            return
        self._update_shown = True
        version = tag.lstrip("vV")
        self.head.itemconfigure(self.update_item, text=tr("Update available").upper() + f": {version}")
        row = self.update_row
        for child in row.winfo_children():
            child.destroy()
        tk.Label(row, text=tr("{version} available (you have {current})", version=version, current=VERSION),
                 font=("Segoe UI", 9, "bold"), fg=ACCENT_HOVER, bg=PANEL).pack(anchor="w")
        actions = tk.Frame(row, bg=PANEL)
        actions.pack(anchor="w", pady=(4, 0))
        if exe_url:
            tk.Button(actions, text=tr("Download and update"), font=("Segoe UI", 9, "bold"), bd=0, padx=10, pady=3,
                      bg=ACCENT, fg=ON_ACCENT, activebackground=ACCENT_HOVER, activeforeground=ON_ACCENT,
                      cursor="hand2", command=lambda: self.download_update(version, exe_url)).pack(side="left")
        text_link(actions, tr("What's new"), lambda: webbrowser.open(url)).pack(side="left", padx=(10, 0))

    def download_update(self, version, exe_url):
        dest = LAUNCHER_HOME / "updates" / (f"QuantumOfSolace-{version}.exe" if IS_WINDOWS else
                                            f"QuantumOfSolace-{version}")
        state = {"frac": None, "done": False, "error": None}

        def work():
            try:
                download_file(exe_url, dest, lambda f: state.update(frac=f))
            except Exception as e:
                state["error"] = e
            state["done"] = True

        def poll():
            try:
                if not self.winfo_exists():
                    return
            except tk.TclError:
                return
            if not state["done"]:
                f = state["frac"]
                self.status.set(tr("Downloading {version}...", version=version) +
                                (f" {int(f * 100)}%" if f is not None else ""))
                self.after(250, poll)
                return
            if state["error"]:
                self.status.set(tr("Download failed ({error}). Use \"What's new\" to download it yourself.",
                                   error=state['error']))
                return
            self.status.set(tr("Downloaded {version} to {folder}.", version=version, folder=dest.parent))
            if messagebox.askyesno(tr("Update"), tr("{version} is downloaded.\n\nStart it now? This launcher closes, "
                                                    "and the new one asks you to reinstall the game (pick your disc "
                                                    "image) so the game is rebuilt with the update.",
                                                    version=version)):
                try:
                    if not IS_WINDOWS:
                        dest.chmod(0o755)
                    subprocess.Popen([str(dest)], cwd=str(dest.parent), env=clean_env(),
                                     start_new_session=not IS_WINDOWS)
                except OSError as e:
                    messagebox.showerror(tr("Update"), tr("Couldn't start {file}: {error}", file=dest, error=e))
                    return
                self.winfo_toplevel().destroy()

        threading.Thread(target=work, daemon=True).start()
        self.status.set(tr("Downloading {version}...", version=version))
        self.after(250, poll)

    def open_logs(self):
        folder = logs_dir(self.info)
        try:
            open_path(folder)
        except OSError as e:
            messagebox.showerror(tr("Open logs"), tr("Couldn't open {folder}: {error}", folder=folder, error=e))

    def clear_shader_cache(self, multiplayer=False):
        """Deletes the native renderer's pipeline cache (single player's or multiplayer's): the next start of that
        program builds it again from the game's files."""
        import shutil
        folder = mp_shader_cache_dir() if multiplayer else shader_cache_dir(self.info)
        title = tr("MP shader cache" if multiplayer else "SP shader cache")
        if not folder.is_dir():
            self.status.set(tr("The shader cache is already empty: it's built at the next start."))
            return
        if not messagebox.askyesno(title, tr("Delete the shader cache? The next start builds it again "
                                             "(a few seconds longer).")):
            return
        try:
            shutil.rmtree(folder)
        except OSError as e:
            messagebox.showerror(title, tr("Couldn't delete {folder}: {error}\nIs the game still "
                                           "running?", folder=folder, error=e))
            return
        self.status.set(tr("Shader cache cleared: it's built again at the next start."))

    def open_saves(self):
        folder = user_data_dir(self.info)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            open_path(folder)
        except OSError as e:
            messagebox.showerror(tr("Saves"), tr("Couldn't open {folder}: {error}", folder=folder, error=e))

    def backup_saves(self):
        try:
            out = backup_saves(self.info)
        except (OSError, zipfile.BadZipFile) as e:
            messagebox.showerror(tr("Back up saves"), tr("Couldn't back up the saves: {error}", error=e))
            return
        messagebox.showinfo(tr("Back up saves"), tr("Saved {file} to {folder}.\n\nTo put it back, use Restore saves... "
                                                    "on this tab.", file=out.name, folder=out.parent))
        try:
            open_path(out.parent)
        except OSError:
            pass

    def _backup_before_new_build(self, s):
        """The first Play after a new build: the saves are backed up first (auto_backup_saves). Returns the backup's
        path, None when there was nothing to do, or False when the player chose not to play after a failed backup."""
        try:
            stamp = build_stamp(Path(self.info["exe"]))
        except OSError:
            return None
        if s.get("backup_build") == stamp:
            return None
        out = None
        try:
            if has_saves(self.info):
                out = auto_backup_saves(self.info)
        except OSError as e:
            if not messagebox.askyesno(tr("Play"), tr("This is a new build of the game, and your saves couldn't be "
                                                      "backed up first: {error}\n\nPlay anyway?", error=e)):
                return False
        s["backup_build"] = stamp
        try:
            save_settings(s)
        except OSError:
            pass
        if out:
            self.refresh_saves()
        return out

    def restore_saves(self):
        """Restore saves... (user, 4 Dec): pick a backup, confirm, and it replaces the saves; the current ones are
        backed up first, so a restore can itself be undone."""
        title = tr("Restore saves")
        if game_running(self.info):
            messagebox.showerror(title, tr("Close the game first: it's still running."))
            return
        folder = user_data_dir(self.info) / "backups"
        path = filedialog.askopenfilename(title=tr("Choose a saves backup"),
                                          initialdir=str(folder) if folder.is_dir() else None,
                                          filetypes=[(tr("Saves backups"), "*.zip"), (tr("All files"), "*.*")])
        if not path:
            return
        backup = Path(path)
        try:
            saves_backup_entries(backup)
        except (OSError, ValueError, zipfile.BadZipFile):
            messagebox.showerror(title, tr("{file} isn't a saves backup made by the launcher.", file=backup.name))
            return
        if not messagebox.askyesno(title, tr("Replace your saves with the backup {file}?\n\nYour current saves are "
                                             "backed up first, so you can go back to them.", file=backup.name)):
            return
        try:
            before = restore_saves(self.info, backup)
        except (OSError, ValueError, zipfile.BadZipFile) as e:
            messagebox.showerror(title, tr("Couldn't restore the saves: {error}", error=e))
            self.refresh_saves()
            return
        self.refresh_saves()
        messagebox.showinfo(title, tr("Restored {file}.", file=backup.name) + (
            "\n\n" + tr("Your saves from before are in {backup}.", backup=before) if before else ""))

    def refresh_saves(self):
        root = user_data_dir(self.info)
        self.saves_tree.delete(*self.saves_tree.get_children())
        self.save_paths = {}
        saves = list_saves(root)
        for i, save in enumerate(saves):
            iid = str(i)
            self.save_paths[iid] = save["path"]
            header = save["header"] or {}
            self.saves_tree.insert("", "end", iid=iid, tags=("odd",) if i % 2 else (), values=(
                self._mission(save), tr(header["difficulty"]) if header.get("difficulty") else "",
                self._saved_at(save), tr("{n} KB", n=f"{save['size'] / 1024:.0f}")))
        where = tr("Saves folder: {folder}", folder=root)
        count = (tr("{n} saved game. ", n=1) if len(saves) == 1 else tr("{n} saved games. ", n=len(saves))) if saves \
            else tr("No saved games yet. ")
        self.saves_label.configure(text=count + where + "\n" + tr("Double-click a save to open its folder."))
        self.refresh_last_save(saves)

    @staticmethod
    def _mission(save):
        header = save["header"] or {}
        if header.get("mission"):
            return tr(header["mission"])
        return header.get("map") or save["name"]

    def _saved_at(self, save):
        t = time.localtime(save["modified"])
        return self._date(t) + time.strftime("  %H:%M", t)

    def refresh_last_save(self, saves=None):
        """The footer's line on where single player carries on: the newest save's mission and difficulty."""
        if saves is None:
            saves = list_saves(user_data_dir(self.info))
        save = next((x for x in saves if x["header"]), None)
        if not save:
            self.head.itemconfigure(self.last_save_item, text="")
            self.head.itemconfigure(self.last_save_date_item, text="")
            return
        parts = [self._mission(save)]
        if save["header"].get("difficulty"):
            parts.append(tr(save["header"]["difficulty"]))
        self.head.itemconfigure(self.last_save_item, text=tr("Last save: {mission}", mission=" · ".join(parts)))
        self.head.itemconfigure(self.last_save_date_item, text=self._saved_at(save))

    @staticmethod
    def _date(t):
        months = tr("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec").split()
        return f"{t.tm_mday} {months[t.tm_mon - 1]} {t.tm_year}"

    def open_save_folder(self):
        sel = self.saves_tree.selection()
        if sel and sel[0] in self.save_paths:
            try:
                open_path(self.save_paths[sel[0]])
            except OSError as e:
                messagebox.showerror(tr("Saves"), tr("Couldn't open the folder: {error}", error=e))

    def refresh_achievements(self):
        box = self.achievements_box
        for child in box.winfo_children():
            child.destroy()
        try:
            items = load_achievements(self.info, LANGUAGES.get(game_language(self.s, self.info), 1))
        except (OSError, ValueError, KeyError) as e:
            tk.Label(box, text=tr("Couldn't read the achievements: {error}", error=e), font=("Segoe UI", 10), fg=FG,
                     bg=PANEL).pack(anchor="w")
            return
        if not items:
            tk.Label(box, text=tr("Start the game once (to the title screen) and its achievements appear here."),
                     font=("Segoe UI", 10), fg=FG, bg=PANEL).pack(anchor="w")
            return
        got = [a for a in items if a["unlocked"]]
        score = sum(int(a["gamerscore"]) for a in got)
        total = sum(int(a["gamerscore"]) for a in items)
        tk.Label(box, text=tr("{got} of {total} unlocked    {score} of {max} G", got=len(got), total=len(items),
                              score=score, max=total), font=("Segoe UI", 11, "bold"),
                 fg=FG, bg=PANEL, anchor="w").pack(fill="x", pady=(0, 8))
        outer = tk.Frame(box, bg=PANEL)
        outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, bg=PANEL, highlightthickness=0)
        bar = SlimScrollbar(outer, canvas.yview, PANEL)
        rows = tk.Frame(canvas, bg=PANEL)
        rows.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        window = canvas.create_window((0, 0), window=rows, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.scrollers["Achievements"] = canvas
        self.achievement_images = []
        items = sorted(got, key=lambda a: time.mktime(a["unlocked"]), reverse=True) + \
            [a for a in items if not a["unlocked"]]
        for a in items:
            bg = BG if a["unlocked"] else PANEL
            row = tk.Frame(rows, bg=bg, padx=8, pady=6)
            row.pack(fill="x", pady=2)
            icon = None
            if a.get("icon_path") and a["icon_path"].is_file():
                try:
                    icon = tk.PhotoImage(file=str(a["icon_path"]))
                    if icon.width() >= 64:
                        icon = icon.subsample(max(1, icon.width() // 48))
                    self.achievement_images.append(icon)
                except tk.TclError:
                    icon = None
            holder = tk.Frame(row, bg=bg, width=48, height=48)
            holder.grid(row=0, column=0, rowspan=2, padx=(0, 10))
            holder.grid_propagate(False)
            if icon:
                tk.Label(holder, image=icon, bg=bg).place(relx=0.5, rely=0.5, anchor="center")
            dim = not a["unlocked"]
            tk.Label(row, text=a["name"], font=("Segoe UI", 10, "bold"), fg=DIM if dim else FG, bg=bg,
                     anchor="w").grid(row=0, column=1, sticky="w")
            desc = a["description"] if a["unlocked"] or not a.get("locked_description") else a["locked_description"]
            tk.Label(row, text=desc, font=("Segoe UI", 9), fg=DIM, bg=bg, anchor="w", justify="left",
                     wraplength=420).grid(row=1, column=1, sticky="w")
            when = tr("Unlocked {date}", date=self._date(a["unlocked"])) if a["unlocked"] else tr("Locked")
            tk.Label(row, text=f"{a['gamerscore']} G", font=("Segoe UI", 10, "bold"),
                     fg=ACCENT_HOVER if a["unlocked"] else DIM, bg=bg).grid(row=0, column=2, sticky="e", padx=(10, 0))
            tk.Label(row, text=when, font=("Segoe UI", 8), fg=DIM, bg=bg).grid(row=1, column=2, sticky="e", padx=(10, 0))
            row.columnconfigure(1, weight=1)

    def crash_report(self):
        try:
            out = save_crash_report(self.info)
        except OSError as e:
            messagebox.showerror(tr("Crash report"), tr("Couldn't save the report: {error}", error=e))
            return
        messagebox.showinfo(tr("Crash report"), tr("Saved {file} to {folder}.\n\nAttach it when you report a problem. "
                                                   "It contains the game log, your launcher settings and any crash "
                                                   "dump (no game files).", file=out.name, folder=out.parent))

    def save(self):
        """Saves the settings without starting the game (Play saves them too)."""
        save_settings(self.collect())
        self.saved = self._snapshot()
        self.status.set(tr("Settings saved."))

    def _snapshot(self) -> str:
        return json.dumps({k: v for k, v in self.collect().items() if k != "tab"}, sort_keys=True, default=str)

    def unsaved(self) -> bool:
        return self._snapshot() != getattr(self, "saved", None)

    def confirm_close(self) -> bool:
        if not self.unsaved():
            return True
        answer = messagebox.askyesnocancel(tr("Quit"), tr("Save your changed settings before quitting?"))
        if answer is None:
            return False
        if answer:
            self.save()
        return True

    def choose_dlc_folder(self):
        folder = filedialog.askdirectory(title=tr("Choose the folder with your DLC"),
                                         initialdir=self.vars["dlc_folder"].get() or None)
        if folder:
            self.vars["dlc_folder"].set(str(Path(folder)))

    def quit_launcher(self):
        if self.confirm_close():
            self.winfo_toplevel().destroy()

    def play(self, multiplayer=False):
        if self.needs_rebuild and not messagebox.askyesno(
                tr("Play"), tr("The game hasn't been rebuilt for {version} yet, so this version's changes aren't "
                               "in it, and its new settings may not work.\n\nPlay anyway? (Reinstall now to rebuild "
                               "it.)", version=VERSION)):
            return
        if self.exe_mismatch and not messagebox.askyesno(
                tr("Play"), tr("qos.exe isn't the game this install built, so settings and fixes may not match.\n\n"
                               "Play anyway? (Reinstall now to rebuild it.)")):
            return
        s = self.collect()
        s["gamertag"] = clean_gamertag(s.get("gamertag"))
        if "gamertag" in self.vars:
            self.vars["gamertag"].set(s["gamertag"])
        save_settings(s)
        self.saved = self._snapshot()
        exe, game = Path(self.info["exe"]), Path(self.info["game"])
        if multiplayer:
            # Where the installer builds it (project\mp\out\build\<preset>, launcher.json "mp_exe"), else found from
            # qos.exe's place: the launcher's install info may be from before a reinstall that added multiplayer.
            sp = exe
            candidates = [Path(self.info["mp_exe"])] if self.info.get("mp_exe") else []
            candidates += [sp.parents[3] / "mp" / "out" / "build" / sp.parent.name / exe_name("qosmp"),
                           sp.with_name(exe_name("qosmp"))]
            exe = next((c for c in candidates if c.is_file()), candidates[0])
            if not exe.is_file():
                messagebox.showerror(tr("Play MP"), tr("Multiplayer (qosmp.exe) isn't in this install yet. Reinstall "
                                                       "the game (Game Setup) to build it."))
                return
        if not any(exe.parent.glob(plugin_glob("native"))):
            messagebox.showerror(tr("Play"), tr("The native renderer (rexgpu-native) isn't next to qos.exe. "
                                                "Reinstall to rebuild the game."))
            return
        backed_up = self._backup_before_new_build(s)
        if backed_up is False:
            return
        log = logs_dir(self.info) / "game.log"
        screen = (self.winfo_screenwidth(), self.winfo_screenheight())
        if multiplayer:
            log = logs_dir(self.info) / "game_mp.log"
        rotate_game_log(log)
        # The settings go into both programs' tomls (each starts the other: src/title_switch.h).
        summary = tr("Game started.")
        if backed_up:
            summary += " " + tr("This is a new build, so your saves were backed up first ({file}).", file=backed_up.name)
        written = s.get("toml_written") or {}
        cvars = game_cvars(s, screen)
        force = set(cvars) if FORCE_ALL["on"] else touched_cvars(TOUCHED)
        kept_all, defaulted_all = [], []
        for toml in game_tomls(self.info, exe if multiplayer else None):
            try:
                written[toml.name], kept, defaulted = sync_game_toml(toml, toml_cvars(cvars, toml),
                                                                    written.get(toml.name) or {}, force)
            except OSError as e:
                messagebox.showerror(tr("Play"), tr("Couldn't write the game's settings file, {name} ({error}). Is "
                                                    "the game already running?", name=toml.name, error=e))
                return
            kept_all += [k for k in kept if k not in kept_all]
            defaulted_all += [k for k in defaulted if k not in defaulted_all]
        TOUCHED.clear()
        FORCE_ALL["on"] = False
        s["toml_written"] = written
        save_settings(s)
        self.saved = self._snapshot()
        self.refresh_overrides()
        if kept_all:
            summary += " " + tr("Kept from the game's settings file: {names}", names=", ".join(kept_all))
        if defaulted_all:
            summary += " " + tr("{count} at the game's defaults (left out of the game's settings file).",
                                count=len(defaulted_all))
        args = [str(exe), "--game_data_root", str(game)] + \
            (mp_args(s, screen) + ["--mp_only=true"] if multiplayer else game_args(s, screen) + [mp_extra_arg(s)]) + \
            ["--log_file", str(log)]
        try:
            # The working folder is the exe's: the renderer finds its files there (hints\, prompts\, pipelines\).
            start_game(args, exe.parent, game_env(s))
        except OSError as e:
            messagebox.showerror(tr("Play"), tr("Couldn't start the game: {error}", error=e))
            return
        self.status.set(summary)
        if s["close_on_play"]:
            self.after(800, self.winfo_toplevel().destroy)


class Launcher:
    def __init__(self):
        use_launcher_theme(load_settings().get("dark_mode"))  # before any window: the root takes its colours
        self.root = make_root(APP_NAME)
        # A fixed size: the settings tabs scroll instead (user, 25 Nov).
        height = min(720, self.root.winfo_screenheight() - 80)
        self.root.geometry(f"980x{height}")
        self.root.resizable(False, False)
        self.view = None
        s = load_settings()
        info = load_install()
        launcher_text.set_language(launcher_language(s, info) if info else installer_start_language(s, None))
        if info:
            self.show_settings(info)
        else:
            self.show_install(first_time=True)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _swap(self, view):
        if self.view:
            self.view.destroy()
        self.view = view
        view.pack(fill="both", expand=True)

    def show_settings(self, info, settings=None, saved=None):
        self._swap(SettingsView(self.root, info, on_reinstall=lambda: self.show_install(), on_locate=self.locate,
                                on_language=lambda s, done: self._relabel(info, s, done), settings=settings,
                                saved=saved))

    def _relabel(self, info, s, saved):
        launcher_text.set_language(launcher_language(s, info))
        self.show_settings(info, settings=s, saved=saved)

    def show_install(self, first_time=False):
        info = load_install()
        default = Path(info["root"]) if info and info.get("root") else None
        back = None if first_time else self._back_from_install
        language = installer_start_language(load_settings(), info)
        iso = load_settings().get("last_source", "") if info else ""  # a reinstall: the disc used last
        launcher_text.set_language(language)
        view = InstallView(self.root, on_installed=self.installed, on_back=back, default_dir=default,
                           language_choice=language, iso=iso)
        if first_time:
            link_button(view, tr("Already installed? Locate qos.exe..."), self.locate
                        ).pack(anchor="w", padx=28, pady=(8, 0))
        self._swap(view)

    def _back_from_install(self):
        """Back from the installer (which is in Windows' language): the launcher in its own language again."""
        info = load_install()
        launcher_text.set_language(launcher_language(load_settings(), info))
        self.show_settings(info)

    def installed(self, exe, game, root, edition_id=None, game_language_=None):
        """After an install: the game's language is the disc's (the English/French disc: the installer's), and the
        launcher starts in it (user, 5 Dec: the game decides the launcher's language after an install)."""
        source = self.view.iso_var.get() if isinstance(self.view, InstallView) else ""
        info = save_install(exe, game, root, edition_id)
        s = load_settings()
        if game_language_:
            s["language"] = game_language_
        s["launcher_language"] = editions.language_code(game_language(s, info))
        if source:
            s["last_source"] = source
        try:
            save_settings(s)
        except OSError:
            pass
        launcher_text.set_language(launcher_language(s, info))
        self.show_settings(info)

    def locate(self):
        exe = filedialog.askopenfilename(title=tr("Locate qos.exe"),
                                         filetypes=[("qos.exe", "qos.exe"), (tr("Programs"), "*.exe")] if IS_WINDOWS
                                         else [("qos", "qos"), (tr("All files"), "*")])
        if not exe:
            return
        game = filedialog.askdirectory(title=tr("Choose the extracted game folder (the one with default.xex)"))
        if not game:
            return
        if not (Path(game) / "default.xex").is_file():
            messagebox.showerror(tr("Locate"), tr("That folder doesn't contain default.xex."))
            return
        info = save_install(exe, game)
        # As after an install (user, 6 Dec): the located game's disc decides the game's language and so the
        # launcher's. A language kept from another install that this disc doesn't have is replaced by the
        # installer's rule: Windows' language if the disc has it (French on the English/French disc), else its first.
        s = load_settings()
        edition = install_edition(info)
        if edition and s.get("language") not in edition.languages:
            code = installer_start_language(s, info)
            s["language"] = edition.languages[edition.codes.index(code)] if code in edition.codes \
                else edition.languages[0]
        s["launcher_language"] = editions.language_code(game_language(s, info))
        try:
            save_settings(s)
        except OSError:
            pass
        launcher_text.set_language(launcher_language(s, info))
        self.show_settings(info)

    def on_close(self):
        if isinstance(self.view, SettingsView) and not self.view.confirm_close():
            return
        if isinstance(self.view, InstallView) and self.view.busy():
            if not messagebox.askyesno(tr("Install running"), tr("An install is still running. Quit anyway?\nRunning "
                                                                 "the launcher again will pick up where it left off.")):
                return
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    Launcher().run()
