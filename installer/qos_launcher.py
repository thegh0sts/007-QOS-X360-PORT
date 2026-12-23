"""
007: Quantum of Solace - PC launcher.

Shows the installer if the game isn't installed yet; otherwise a settings screen and a Play button.
On Play it starts qos.exe with the matching ReXGlue command-line settings and the native
renderer's environment settings. None of the game's files are changed.

Settings are saved in %LOCALAPPDATA%\\QuantumOfSolacePC\\settings.json.
Adapted from the Eat Lead port's launcher (thegh0sts/EAT-LEAD-X360-PORT), itself from the Bourne
Conspiracy port's (thegh0sts/bourne-conspiracy-x360-recomp). Look since 13 Dec: the design canvas "QoS launcher:
settings in rows" (after VODKA's launcher).
"""

import json
import mmap
import os
import re
import shutil
import subprocess
import threading
import time
import types
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

import editions
import launcher_text
import ps3_save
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

VERSION = "0.4.6"
# The last launcher version that changed the game itself: installs built before it are asked to rebuild.
GAME_VERSION = "0.4.6"
RELEASES_API = "https://api.github.com/repos/thegh0sts/007-QOS-X360-PORT/releases/latest"
RELEASES_URL = "https://github.com/thegh0sts/007-QOS-X360-PORT/releases/latest"
# The release file "Download and update" fetches: the Windows launcher, or the Linux one (the GitHub workflow's
# QuantumOfSolace-linux-x86_64, one program like the .exe).
UPDATE_ASSET = "QuantumOfSolace.exe" if IS_WINDOWS else "QuantumOfSolace-linux-x86_64"
SETTINGS_PATH = LAUNCHER_HOME / "settings.json"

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
# Screen ratio (user, 28 Nov / 23 Dec): 21:9 has its own output resolutions, single player only (src/widescreen.cpp,
# --screen_ratio: the game draws 1280x540 or so and sees more at the sides; multiplayer stays 16:9 in the middle).
RATIOS = ["16:9", "21:9"]
UW_RESOLUTIONS = ["2560×1080", "3440×1440", "3840×1600"]
UW_SIZE = {"2560×1080": (2560, 1080), "3440×1440": (3440, 1440), "3840×1600": (3840, 1600)}
# Render resolution: the size the native renderer draws at (BOTS_GFX_RENDER_SCALE); the game itself draws 1280x720.
# 1.5x (1920x1080) checked in this game on 2026-11-29: no problems (in Eat Lead, where this launcher came from, effects
# that work from exact pixel positions broke at 1.5x; 007's don't).
SCALES = ["1280×720 (original)", "1920×1080", "2560×1440", "3840×2160 (demanding)"]
SCALE_FACTOR = {SCALES[0]: 1, SCALES[1]: 1.5, SCALES[2]: 2, SCALES[3]: 3}
UW_SCALE_LABELS = ["540p", "810p", "1080p", "1620p"]  # the same factors of the 540 lines the game draws at 21:9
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
# Where the achievement pop-up shows, in the order of the game's --popup_position (1 to 6; user, 24 Dec).
POPUP_POSITIONS = ["Top left", "Top", "Top right", "Bottom left", "Bottom", "Bottom right"]
# Input device (Controls tab). Auto: the controllers and the keyboard and mouse, whichever was used last, the prompts
# following it (Xbox or PlayStation buttons to match the pad; user 14 Dec, once the tutorial hints could change
# their pictures with the device: src/tutorial_keys.cpp, prompts/xbox.txt). The others pick one device and fix the
# prompts to it (src/pad_prompts.cpp --pad_prompts); "Keyboard and mouse" turns the controllers off.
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
    "screen_ratio": RATIOS[0],
    "resolution": "1080p",
    "uw_resolution": UW_RESOLUTIONS[0],  # 21:9's own, so switching back to 16:9 keeps the other choice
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
    "popup_position": "Bottom right",
    "overlay_opacity": 75,
    "language": "English",
    "deadzone": 0,
    "vibration": True,
    "input_device": "Auto",
    # Keyboard and mouse (the SDK's keyboard/mouse pad; 007's binds in src/kbm_binds.cpp, mouse look in
    # src/mouse_look.cpp). Sensitivity in % of CoD4 PC's default (0.11 degrees a mouse count).
    "mouse_sensitivity": 100,
    "mouse_invert": False,
    "close_on_play": True,
    # The launcher in dark colours (user, 6 Dec: light by default; 13 Dec: dark by default with the new layout, the
    # choice on Game Setup's Launcher theme).
    "dark_mode": True,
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
    # Discord Rich Presence (src/discord_presence.cpp; user, 13 Dec: on by default).
    "discord_presence": True,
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
    if not isinstance(stored, dict) or stored.get("layout") != 2:  # 13 Dec: the new layout starts dark, once
        s["dark_mode"] = True
        s["layout"] = 2
    if s.get("aa") == "FXAA (strong)":
        s["aa"] = "FXAA"
    gyro_aim = s.pop("gyro_aim", None)  # 13 Dec, briefly: one Off / Always / While aiming choice
    if gyro_aim in ("Always", "While aiming") and not (isinstance(stored, dict) and "gyro_enabled" in stored):
        s["gyro_enabled"], s["gyro_ads"] = True, gyro_aim == "While aiming"
    if not isinstance(stored, dict) or "display_mode" not in stored:  # before 7 Dec: a Fullscreen switch
        s["display_mode"] = "Windowed" if isinstance(stored, dict) and stored.get("fullscreen") is False \
            else "Borderless"
    s.pop("fullscreen", None)
    for key, values in (("screen_ratio", RATIOS), ("uw_resolution", UW_RESOLUTIONS),
                        ("resolution", RESOLUTIONS), ("render_scale", SCALES), ("aa", AA), ("upscaling", UPSCALING),
                        ("texture_filtering", TEXTURE_FILTERING), ("fps", FPS), ("fps_counter", FPS_COUNTER),
                        ("popup_position", POPUP_POSITIONS),
                        ("input_device", INPUT_DEVICES), ("render_threads", RENDER_THREADS), ("mp_fps", FPS),
                        ("slow_motion", SLOW_MOTION),
                        ("audio_buffer", AUDIO_BUFFER), ("speakers", SPEAKERS), ("display_mode", DISPLAY_MODES)):
        if s.get(key) not in values:
            s[key] = DEFAULTS[key]
    if not isinstance(stored, dict) or "mp_fov" not in stored:  # 0.3.0: multiplayer's own, from the shared one
        s["mp_fov"] = s.get("fov", 65)
    for key, lo, hi in (("brightness", 50, 200), ("overlay_opacity", 50, 100), ("deadzone", 0, 40), ("fov", 65, 110), ("mp_fov", 65, 110),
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


# Chapter select's missions in its order (scaleform/spchapterselect.gfx, 20 Dec): the profile's mis_difficulty holds a
# digit for each, 0 not completed and 1-4 completed on DIFFICULTIES[digit - 1] at best (the menu's gauge frames
# level_0-level_4). Siena includes Siena Rooftops; Haines Estate isn't a chapter.
CHAPTERS = ("whites_estate", "siena", "operahouse", "sink_hole", "shantytown", "constructionsite", "sciencecenter_a",
            "sciencecenter_b", "airport", "montenegrotrain", "casino", "casino_poison", "barge", "gettler",
            "eco_hotel")


def read_profile(root: Path):
    """The single-player profile (<user data>\\<title id>\\profile\\<name>\\63E83FFE): its path, time, size and
    each chapter's best difficulty (an index into DIFFICULTIES, or None when not completed). None if there's none."""
    found = sorted(root.glob("*/profile/*/63E83FFE"), key=lambda p: p.stat().st_mtime, reverse=True) \
        if root.is_dir() else []
    for path in found:
        try:
            text = path.read_bytes().split(b"\0", 1)[0].decode("latin-1")
            st = path.stat()
        except OSError:
            continue
        m = re.search(r'^set mis_difficulty "([0-9]*)"', text, re.M)
        digits = m.group(1) if m else ""
        best = []
        for i in range(len(CHAPTERS)):
            d = int(digits[i]) if i < len(digits) else 0
            best.append(d - 1 if 1 <= d <= len(DIFFICULTIES) else None)
        return {"path": path, "modified": st.st_mtime, "size": st.st_size, "best": best}
    return None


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

def ultrawide(s):
    return s.get("screen_ratio") == RATIOS[1]


def output_size(s):
    """The picture's size on the screen: the chosen screen ratio's output resolution."""
    if ultrawide(s):
        return UW_SIZE.get(s.get("uw_resolution"), UW_SIZE[UW_RESOLUTIONS[0]])
    return RES_SIZE.get(s["resolution"], (1280, 720))


def window_size(s, screen):
    """Window size for windowed mode: the output size, shrunk (keeping its shape) to fit 85% of the screen."""
    w, h = output_size(s)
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
_GPU_DETAILS = []  # per card, in Vulkan's order: (name, VkPhysicalDeviceType, video memory in bytes)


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
        vk.vkGetPhysicalDeviceMemoryProperties.restype = None
        vk.vkGetPhysicalDeviceMemoryProperties.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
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
                name = props.raw[20:276].split(b"\0", 1)[0].decode("utf-8", "replace").strip()
                _GPUS.append(name)
                # Its video memory: the biggest device-local heap (VkPhysicalDeviceMemoryProperties: 32 memory
                # types of 8 bytes after their count, then the heap count and 16 heaps of 16 bytes from offset 264).
                memory = ctypes.create_string_buffer(1024)
                vk.vkGetPhysicalDeviceMemoryProperties(devices[i], memory)
                heaps = int.from_bytes(memory.raw[260:264], "little")
                vram = max([int.from_bytes(memory.raw[264 + 16 * h:272 + 16 * h], "little") for h in range(min(heaps, 16))
                            if int.from_bytes(memory.raw[272 + 16 * h:276 + 16 * h], "little") & 1] or [0])
                _GPU_DETAILS.append((name, int.from_bytes(props.raw[16:20], "little"), vram))
        finally:
            vk.vkDestroyInstance(instance, None)
    except (OSError, AttributeError, ValueError, TypeError):
        pass
    return _GPUS


def game_gpu(choice):
    """(name, video memory in bytes) of the card the game will use: the one picked, else the SDK's Auto pick (the
    first dedicated card, else the first); None without Vulkan."""
    vulkan_gpus()
    if not _GPU_DETAILS:
        return None
    picked = next((d for d in _GPU_DETAILS if d[0] == choice), None) if choice != "Auto" else None
    picked = picked or next((d for d in _GPU_DETAILS if d[1] == 2), _GPU_DETAILS[0])  # 2: a discrete GPU
    return picked[0], picked[2]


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
    c["screen_ratio"] = "16:9"
    c["resolution"] = RES_FLAG[s["resolution"]] if full and s["resolution"] in RES_FLAG else ""
    if ultrawide(s):
        # --screen_ratio and --resolution both take a size. The video mode the games see stays 16:9: the presenter
        # shows single player's wider frame at its own shape, but would stretch multiplayer's 16:9 one to a 21:9 mode.
        size = "{}x{}".format(*output_size(s))
        c["screen_ratio"] = size
        c["resolution"] = size if full else ""
        c["video_mode_width"], c["video_mode_height"] = 1920, 1080
    elif not full and s["resolution"] in RES_FLAG:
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
    c["overlay_opacity"] = int(s.get("overlay_opacity", 75))
    c["achievement_popups"] = not s.get("hide_achievements")
    c["popup_position"] = POPUP_POSITIONS.index(s["popup_position"]) + 1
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
    kbm_only = device == "Keyboard and mouse"
    kbm = kbm_only or device == "Auto"  # the keyboard and mouse work (Auto: beside the controllers)
    c["pad_prompts"] = INPUT_PROMPTS.get(device, "auto")
    # Aim assist: controller all three, keyboard and mouse Target Snap only (the game holds Follow and Stick off while
    # the keyboard and mouse are in use: src/aim_assist.cpp; aim_kbm_target_snap is Snap's value then, for Auto).
    if kbm_only:
        c["aim_target_follow"], c["aim_target_stick"] = -1, -1
        c["aim_target_snap"] = 1 if s.get("kbm_aim_snap", True) else 0
        c["aim_kbm_target_snap"] = -1
    else:
        c["aim_target_follow"] = 1 if s.get("aim_follow") else 0
        c["aim_target_stick"] = 1 if s.get("aim_stick", True) else 0
        c["aim_target_snap"] = 1 if s.get("aim_snap", True) else 0
        c["aim_kbm_target_snap"] = (1 if s.get("kbm_aim_snap", True) else 0) if kbm else -1
    # Gyro aiming: the SDK turns the controllers' gyro on (pad_gyro) and the game adds its turning as mouse movement.
    # Off with keyboard and mouse or an Xbox controller picked (no gyro there; the section is hidden).
    gyro = 0
    if s.get("gyro_enabled") and device in ("Auto", "PlayStation controller"):
        gyro = 2 if s.get("gyro_ads") else 1
    c["pad_gyro"] = gyro != 0
    c["gyro_aim"] = gyro
    c["gyro_sensitivity"] = int(s.get("gyro_sensitivity", 100)) / 100
    c["gyro_invert"] = bool(s.get("gyro_invert", False))
    c["discord_presence"] = bool(s.get("discord_presence", True))
    # input_backend none (SDK patch 0026): no controller driver, so a connected pad does nothing.
    c["mnk_mode"] = kbm
    c["mnk_mouse"] = kbm
    c["input_backend"] = "none" if kbm_only else "sdl"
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
                  "fullscreen_exclusive", "screen_ratio")
_AIM_CVARS = ("aim_target_follow", "aim_target_stick", "aim_target_snap", "aim_kbm_target_snap")
_INPUT_CVARS = ("pad_prompts", "mnk_mode", "mnk_mouse", "input_backend", "mouse_sensitivity", "mouse_invert") + _AIM_CVARS
LAUNCHER_CVARS = {
    "monitor": ("monitor",),
    "gpu": ("vulkan_device",),
    "display_mode": _DISPLAY_CVARS,
    "resolution": _DISPLAY_CVARS,
    "uw_resolution": _DISPLAY_CVARS,
    "screen_ratio": _DISPLAY_CVARS,
    "fps": ("frame_rate",),
    "mp_fps": ("mp_frame_rate",),
    "mp_fov": ("mp_fov",),
    "vsync": ("vsync",),
    "fov": ("fov",),
    "fps_counter": ("show_fps", "show_fps_detail"),
    "overlay_opacity": ("overlay_opacity",),
    "hide_achievements": ("achievement_popups",),
    "popup_position": ("popup_position",),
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
    "discord_presence": ("discord_presence",),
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
    """A small copper button: the installer's secondary actions (Locate qos.exe...)."""
    return tk.Button(parent, text=text, command=cmd, font=("Segoe UI", 9), fg=ON_ACCENT, bg=ACCENT,
                     activebackground=ACCENT_HOVER, activeforeground=ON_ACCENT, bd=0, padx=10, pady=3, cursor="hand2")


def text_link(parent, text, cmd, bg=None, font=("Segoe UI", 9, "underline")):
    """A link in the text (user, 6 Dec): deep copper, underlined, the hand cursor."""
    label = tk.Label(parent, text=text, font=font, fg=ACCENT_HOVER, bg=bg or PANEL, cursor="hand2")
    label.bind("<Button-1>", lambda _e: cmd())
    return label


def wrapping(label, width=660):
    """A label whose text wraps at a fixed width. Fixed since 13 Dec: wrapping at whatever width the layout gave the
    label (a <Configure> binding) could keep the layout changing for ever on a real screen, and the launcher's window
    has a fixed size anyway."""
    label.configure(anchor="w", justify="left", wraplength=width)
    return label


# The launcher's layout since 13 Dec (user, from VODKA's launcher; mockup: the design canvas "QoS launcher: settings
# in rows"): a sidebar (Play, Settings, Saves, Achievements, Multiplayer, Credits, the version), the page on a card
# beside it, and a footer with the status and Play MP / Play SP. Settings has underlined sub-tabs, a search box and
# one column of rows: a setting's name with its description always shown, its control on the right (segmented
# buttons, drop-downs, switches). Settings are saved as they change.
SETTINGS_TABS = ("Game Setup", "Display", "Graphics", "Audio", "Controls", "Control maps", "Cheats")
NAV = ("Play", "Settings", "Saves", "Achievements", "Multiplayer", "Credits")
HEADING_FONT = ("Bahnschrift SemiBold", 24)
SECTION_FONT = ("Bahnschrift SemiBold", 10)
NAME_FONT = ("Segoe UI Semibold", 11)
DESC_FONT = ("Segoe UI", 9)
CONTROL_FONT = ("Segoe UI", 9)
SIDEBAR_WIDTH = 214
# The width of a settings row: the window (1000) less the sidebar, the card's margins and the scroll bar.
ROW_WIDTH = 680
# A segmented control (all the choices side by side) up to this many characters of choices, else a drop-down.
SEGMENT_CHARS = 32


def field_colour():
    """The face of the controls: the window's colour, darker than the card in dark mode (as the mockup)."""
    return BG


def line_colour():
    return TROUGH


def ready_colour():
    return "#7fbf6a" if qos_installer.DARK_MODE else "#3f7a32"


def round_rect(canvas, x0, y0, x1, y1, r, **kw):
    """A rectangle with round corners on a canvas (a smoothed polygon)."""
    r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    points = (x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1,
              x0, y1 - r, x0, y0 + r, x0, y0)
    return canvas.create_polygon(points, smooth=True, **kw)


def nav_icon(canvas, name, x, y, colour):
    """The sidebar's icons (16 px, as the mockup's): play, sliders, a page, a cup, two people, an i in a circle."""
    def line(*points, **kw):
        canvas.create_line(*[p + (x if i % 2 == 0 else y) for i, p in enumerate(points)], fill=colour, width=1.5,
                           capstyle="round", joinstyle="round", **kw)
    if name == "Play":
        canvas.create_polygon(x + 4, y + 3, x + 13, y + 8, x + 4, y + 13, fill=colour, outline="")
    elif name == "Settings":
        for row, knob in ((4, 5), (8, 11), (12, 7)):
            line(2, row, 14, row)
            canvas.create_oval(x + knob - 2, y + row - 2, x + knob + 2, y + row + 2, fill=PANEL, outline=colour,
                               width=1.5)
    elif name == "Saves":
        line(3, 2, 10, 2, 13, 5, 13, 14, 3, 14, 3, 2)
    elif name == "Achievements":
        line(4, 2, 12, 2, 12, 6, 10, 9, 8, 10, 6, 9, 4, 6, 4, 2)
        line(8, 10, 8, 13)
        line(5, 14, 11, 14)
    elif name == "Multiplayer":
        canvas.create_oval(x + 3, y + 3.5, x + 8, y + 8.5, outline=colour, width=1.5)
        canvas.create_oval(x + 8.5, y + 3.5, x + 13.5, y + 8.5, outline=colour, width=1.5)
        line(1.5, 14, 5.5, 11, 9.5, 14)
        line(8, 14, 11, 11.5, 14.5, 14)
    else:
        canvas.create_oval(x + 2, y + 2, x + 14, y + 14, outline=colour, width=1.5)
        line(8, 7, 8, 11)
        line(8, 5, 8, 5.5)


class NavItem(tk.Canvas):
    """A sidebar item: its icon and name; a lighter rounded box behind the open one (and under the mouse)."""

    def __init__(self, parent, name, text, command):
        self.font = tkfont.Font(parent, font=("Segoe UI", 11))
        self.font_open = tkfont.Font(parent, font=("Segoe UI Semibold", 11))
        height = self.font.metrics("linespace") + 18
        super().__init__(parent, height=height, width=SIDEBAR_WIDTH - 28, bg=BG, highlightthickness=0, bd=0,
                         cursor="hand2", takefocus=1)
        self.name, self.text, self.command = name, text, command
        self.on = self.hover = self.focused = False
        self.bind("<Configure>", lambda _e: self.draw())
        self.bind("<Enter>", lambda _e: self._set(hover=True))
        self.bind("<Leave>", lambda _e: self._set(hover=False))
        self.bind("<FocusIn>", lambda _e: self._set(focused=True))
        self.bind("<FocusOut>", lambda _e: self._set(focused=False))
        for key in ("<Button-1>", "<space>", "<Return>"):
            self.bind(key, lambda _e: (self.command(), "break")[1])

    def _set(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self.draw()

    def set_open(self, on):
        self._set(on=on)

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), int(self["height"])
        if w <= 1:
            return
        if self.on or self.hover:
            round_rect(self, 0, 0, w - 1, h - 1, 8, fill=TAB_OFF if self.on else UNLIT, outline="")
        if self.focused:
            round_rect(self, 1, 1, w - 2, h - 2, 8, fill="", outline=ACCENT_HOVER)
        colour = FG if self.on else DIM
        nav_icon(self, self.name, 14, h // 2 - 8, ACCENT if self.on else DIM)
        self.create_text(42, h // 2, text=self.text, anchor="w", fill=colour,
                         font=self.font_open if self.on else self.font)


class PillButton(tk.Canvas):
    """A button with round corners. style: "field" (the controls' face), "accent" (copper, Play SP) or "outline"
    (a thin border, Play MP). Click, or Space/Return when it has the keyboard."""

    def __init__(self, parent, text, command, bg, style="field", font=CONTROL_FONT, padx=14, pady=7, icon=None):
        self.font = tkfont.Font(parent, font=font)
        self.text, self.command, self.style, self.icon = text, command, style, icon
        self.padx, self.pady = padx, pady
        self.hover = self.focused = False
        width, height = self._size()
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, bd=0, cursor="hand2",
                         takefocus=1)
        self.bind("<Configure>", lambda _e: self.draw())
        self.bind("<Enter>", lambda _e: self._set(hover=True))
        self.bind("<Leave>", lambda _e: self._set(hover=False))
        self.bind("<FocusIn>", lambda _e: self._set(focused=True))
        self.bind("<FocusOut>", lambda _e: self._set(focused=False))
        self.bind("<ButtonRelease-1>", lambda _e: (self.command(), "break")[1])
        for key in ("<space>", "<Return>"):
            self.bind(key, lambda _e: (self.command(), "break")[1])

    def _size(self):
        icon = 22 if self.icon else 0
        return self.font.measure(self.text) + 2 * self.padx + icon, self.font.metrics("linespace") + 2 * self.pady

    def set_text(self, text):
        self.text = text
        width, height = self._size()
        self.configure(width=width, height=height)
        self.draw()

    def _set(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self.draw()

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 1:
            w, h = self._size()
        if self.style == "accent":
            fill, outline, colour = ACCENT_HOVER if self.hover else ACCENT, "", ON_ACCENT
        elif self.style == "outline":
            fill, outline, colour = UNLIT if self.hover else self["bg"], EDGE, FG
        else:
            fill, outline, colour = UNLIT if self.hover else field_colour(), "", FG
        round_rect(self, 0, 0, w - 1, h - 1, 8, fill=fill, outline=outline)
        if self.focused:
            round_rect(self, 1, 1, w - 2, h - 2, 8, fill="", outline=ACCENT_HOVER if self.style != "accent" else FG)
        x = w // 2
        if self.icon == "play":
            text_w = self.font.measure(self.text)
            left = (w - text_w - 22) // 2
            self.create_polygon(left, h / 2 - 6, left + 11, h / 2, left, h / 2 + 6, fill=colour, outline="")
            x = left + 22 + text_w // 2
        self.create_text(x, h // 2, text=self.text, fill=colour, font=self.font)


class Segmented(tk.Canvas):
    """A setting's few choices side by side on one rounded field, the chosen one lit in copper (VODKA's control).
    current() gives the chosen index, choose(i) picks one; redrawn when var changes. Left/Right when it has the
    keyboard."""

    def __init__(self, parent, bg, labels, current, choose, var):
        self.font = tkfont.Font(parent, font=CONTROL_FONT)
        self.bold = tkfont.Font(parent, font=CONTROL_FONT + ("bold",))
        self.labels, self.current, self.choose = labels, current, choose
        self.widths = [self.bold.measure(x) + 24 for x in labels]
        width = sum(self.widths) + 8 + 2 * (len(labels) - 1)
        height = self.font.metrics("linespace") + 22
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, bd=0, cursor="hand2",
                         takefocus=1)
        self.hover, self.focused = None, False
        self.bind("<Motion>", lambda e: self._hover(self._at(e.x)))
        self.bind("<Leave>", lambda _e: self._hover(None))
        self.bind("<FocusIn>", lambda _e: self._focus(True))
        self.bind("<FocusOut>", lambda _e: self._focus(False))
        self.bind("<Button-1>", self._click)
        self.bind("<Left>", lambda _e: self._step(-1))
        self.bind("<Right>", lambda _e: self._step(1))
        var.trace_add("write", lambda *_: self.draw())
        self.draw()

    def _at(self, x):
        left = 4
        for i, w in enumerate(self.widths):
            if left <= x < left + w + 2:
                return i
            left += w + 2
        return None

    def _hover(self, i):
        if i != self.hover:
            self.hover = i
            self.draw()

    def _focus(self, on):
        self.focused = on
        self.draw()

    def _click(self, e):
        i = self._at(e.x)
        if i is not None and i != self.current():
            self.choose(i)
        self.focus_set()
        return "break"

    def _step(self, d):
        i = max(0, min(len(self.labels) - 1, self.current() + d))
        if i != self.current():
            self.choose(i)
        return "break"

    def draw(self):
        try:
            self.delete("all")
        except tk.TclError:
            return
        w, h = int(self["width"]), int(self["height"])
        round_rect(self, 0, 0, w - 1, h - 1, 8, fill=field_colour(),
                   outline=ACCENT_HOVER if self.focused else "")
        lit = self.current()
        x = 4
        for i, (label, bw) in enumerate(zip(self.labels, self.widths)):
            if i == lit:
                round_rect(self, x, 4, x + bw, h - 5, 6, fill=ACCENT, outline="")
            elif i == self.hover:
                round_rect(self, x, 4, x + bw, h - 5, 6, fill=UNLIT, outline="")
            self.create_text(x + bw / 2, h / 2, text=label, fill=ON_ACCENT if i == lit else FG,
                             font=self.bold if i == lit else self.font)
            x += bw + 2


class Dropdown(tk.Canvas):
    """A drop-down on a rounded field: the chosen label and a chevron; a click opens the list just under it. Up/Down
    change it and Space/Return open the list when it has the keyboard. refresh() shows a change made elsewhere."""

    WIDTH = 220

    def __init__(self, parent, bg, labels, current, choose, var):
        self.font = tkfont.Font(parent, font=CONTROL_FONT)
        self.labels, self.current, self.choose = labels, current, choose
        width = max(self.WIDTH, min(320, max(self.font.measure(x) for x in labels) + 52))
        height = self.font.metrics("linespace") + 20
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, bd=0, cursor="hand2",
                         takefocus=1)
        self.hover = self.focused = False
        self.bind("<Enter>", lambda _e: self._set(hover=True))
        self.bind("<Leave>", lambda _e: self._set(hover=False))
        self.bind("<FocusIn>", lambda _e: self._set(focused=True))
        self.bind("<FocusOut>", lambda _e: self._set(focused=False))
        self.bind("<Button-1>", self.open_list)
        for key in ("<space>", "<Return>"):
            self.bind(key, self.open_list)
        self.bind("<Up>", lambda _e: (self._pick(self.current() - 1), "break")[1])
        self.bind("<Down>", lambda _e: (self._pick(self.current() + 1), "break")[1])
        var.trace_add("write", lambda *_: self.draw())
        self.refresh = self.draw
        self.draw()

    def _set(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self.draw()

    def _pick(self, i):
        if 0 <= i < len(self.labels) and i != self.current():
            self.choose(i)

    def draw(self):
        try:
            self.delete("all")
        except tk.TclError:
            return
        w, h = int(self["width"]), int(self["height"])
        round_rect(self, 0, 0, w - 1, h - 1, 8, fill=UNLIT if self.hover else field_colour(),
                   outline=ACCENT_HOVER if self.focused else "")
        i = self.current()
        self.create_text(14, h / 2, text=self.labels[i] if 0 <= i < len(self.labels) else "", anchor="w", fill=FG,
                         font=self.font)
        x, y = w - 20, h / 2
        self.create_line(x - 4, y - 2, x, y + 2, x + 4, y - 2, fill=DIM, width=1.6, capstyle="round",
                         joinstyle="round")

    def open_list(self, _=None):
        """The choices in a borderless window as wide as the field, just under it (above it when it wouldn't fit on
        the screen), the current one lit. A click picks; a click outside or Escape closes it."""
        self.focus_set()
        popup = tk.Toplevel(self)
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)
        frame = tk.Frame(popup, bg=EDGE, padx=1, pady=1)
        frame.pack(fill="both", expand=True)
        inner = tk.Frame(frame, bg=field_colour(), pady=4)
        inner.pack(fill="both", expand=True)
        rows, lit = [], [self.current()]

        def paint():
            for j, row in enumerate(rows):
                on = j == lit[0]
                row.config(bg=ACCENT if on else field_colour(), fg=ON_ACCENT if on else FG)

        def close(_=None):
            if popup.winfo_exists():
                popup.grab_release()
                popup.destroy()
            if self.winfo_exists():
                self.focus_set()
            return "break"

        def choose_row(j):
            close()
            self._pick(j)
            return "break"

        for j, label in enumerate(self.labels):
            row = tk.Label(inner, text=label, font=CONTROL_FONT, anchor="w", padx=14, pady=5, cursor="hand2")
            row.pack(fill="x", padx=4)
            row.bind("<Enter>", lambda _, j=j: (lit.__setitem__(0, j), paint()))
            row.bind("<ButtonRelease-1>", lambda _, j=j: choose_row(j))
            rows.append(row)
        paint()

        def outside(event):
            inside = popup.winfo_containing(event.x_root, event.y_root)
            if inside is None or inside.winfo_toplevel() is not popup:
                close()

        def move(step):
            lit[0] = max(0, min(len(rows) - 1, lit[0] + step))
            paint()
            return "break"

        popup.bind("<Button-1>", outside)
        popup.bind("<Escape>", close)
        popup.bind("<Up>", lambda _: move(-1))
        popup.bind("<Down>", lambda _: move(1))
        popup.bind("<Return>", lambda _: choose_row(lit[0]))
        popup.update_idletasks()
        width, height = self.winfo_width(), popup.winfo_reqheight()
        x, y = self.winfo_rootx(), self.winfo_rooty() + self.winfo_height() + 4
        if y + height > self.winfo_screenheight():
            y = self.winfo_rooty() - height - 4
        popup.geometry(f"{width}x{height}+{x}+{y}")
        popup.focus_set()
        popup.grab_set()
        return "break"


class Switch(tk.Canvas):
    """An on/off switch (VODKA's): copper with the knob on the right when on, grey with it on the left when off.
    invert: the setting is stored the other way round (hide_achievements under "Achievement pop-ups")."""

    def __init__(self, parent, var, bg, invert=False):
        super().__init__(parent, width=46, height=26, bg=bg, highlightthickness=0, bd=0, cursor="hand2", takefocus=1)
        self.var, self.invert, self.focused = var, invert, False
        for key in ("<Button-1>", "<space>", "<Return>"):
            self.bind(key, self.flip)
        self.bind("<FocusIn>", lambda _e: self._focus(True))
        self.bind("<FocusOut>", lambda _e: self._focus(False))
        var.trace_add("write", lambda *_: self.draw())
        self.draw()

    def _focus(self, on):
        self.focused = on
        self.draw()

    def flip(self, _=None):
        self.var.set(not self.var.get())
        self.focus_set()
        return "break"

    def draw(self):
        try:
            self.delete("all")
        except tk.TclError:
            return
        on = bool(self.var.get()) != self.invert
        round_rect(self, 0, 0, 45, 25, 13, fill=ACCENT if on else TRACK_OFF,
                   outline=ACCENT_HOVER if self.focused else "")
        x = 24 if on else 4
        self.create_oval(x, 4, x + 18, 22, fill=ON_ACCENT if on else KNOB, outline="")


class Group:
    """Rows of a settings page, one under another: the page itself, or a block in it that can be hidden (the
    controller's settings, the keyboard's, gyro aiming's). page is the SettingsPage its rows are searched with."""

    def __init__(self, frame, page):
        self.frame, self.page, self.next = frame, page, 0
        frame.columnconfigure(0, weight=1)

    def place(self, widget, **kw):
        widget.grid(row=self.next, column=0, sticky="ew", **kw)
        self.next += 1
        return widget


class SettingsPage(Group):
    """A page of setting rows in a scrolling area. items: its rows and headings, for the search."""

    def __init__(self, frame, name, canvas):
        super().__init__(frame, self)
        self.name, self.canvas = name, canvas
        self.items, self.keys, self.section = [], [], None


class SubTab(tk.Frame):
    """A Settings tab: its name over a copper underline when open. set_count(n) adds the search's matches."""

    def __init__(self, parent, text, command, size=11):
        super().__init__(parent, bg=PANEL, cursor="hand2")
        self.text, self.on, self.count, self.size = text, False, None, size
        self.label = tk.Label(self, text=text, font=("Segoe UI", size), fg=DIM, bg=PANEL, cursor="hand2")
        self.label.pack(pady=(0, 7))
        self.line = tk.Frame(self, bg=PANEL, height=3)
        self.line.pack(fill="x")
        for w in (self, self.label):
            w.bind("<Button-1>", lambda _e: command())
            w.bind("<Enter>", lambda _e: self.label.configure(fg=FG))
            w.bind("<Leave>", lambda _e: self.draw())

    def set_open(self, on):
        self.on = on
        self.draw()

    def set_count(self, n):
        self.count = n
        self.draw()

    def draw(self):
        text = self.text if self.count is None else f"{self.text} ({self.count})"
        faded = self.count == 0
        self.label.configure(text=text, fg=FG if self.on else (EDGE_HOVER if faded else DIM),
                             font=("Segoe UI Semibold", self.size) if self.on else ("Segoe UI", self.size))
        self.line.configure(bg=ACCENT if self.on else PANEL)


class SettingsView(tk.Frame):
    def __init__(self, master, info, on_reinstall, on_locate, on_language=None, settings=None, saved=None):
        super().__init__(master, bg=BG)
        self.info = info
        self.s = dict(settings) if settings else load_settings()
        self.on_language = on_language
        self.vars, self.combos, self.combo_values, self.combo_labels = {}, {}, {}, {}
        self.name_cells = {}  # each setting's text cell, for the "set in qos.toml" notes under it
        self.override_labels = {}
        self.scrollers = {}
        self.bind_all("<MouseWheel>", self._wheel)
        self.bind_all("<Button-4>", lambda e: self._wheel(e, 120))
        self.bind_all("<Button-5>", lambda e: self._wheel(e, -120))
        choices = launcher_choices(self.s, info)
        self.s["language"] = game_language(self.s, info)
        self.vars["launcher_language"] = tk.StringVar(value=launcher_language(self.s, info))
        self.needs_rebuild = version_key(built_version(info)) < version_key(GAME_VERSION)
        self.exe_mismatch = None if self.needs_rebuild else exe_mismatch(info)
        # The footer's resting status (user, 14 Dec): "Reinstall needed" while the game is older than this launcher
        # (a new version installed) or isn't this install's qos.exe, else "Ready to play".
        self.idle_status = tr("Reinstall needed") if self.needs_rebuild or self.exe_mismatch else tr("Ready to play")
        self.status = tk.StringVar(value=self.idle_status)
        self._update_shown = False

        # The footer: the status and the last save on the left, Play MP and Play SP on the right.
        foot = tk.Frame(self, bg=BG, height=76)
        foot.pack(side="bottom", fill="x")
        foot.pack_propagate(False)
        tk.Frame(foot, bg=line_colour(), height=1).pack(side="top", fill="x")
        play_sp = PillButton(foot, tr("Play SP"), self.play, BG, style="accent", font=("Segoe UI Semibold", 12),
                             padx=36, pady=11, icon="play")
        play_sp.pack(side="right", padx=(0, 24))
        PillButton(foot, tr("Play MP"), lambda: self.play(multiplayer=True), BG, style="outline",
                   font=("Segoe UI", 11), padx=18, pady=10).pack(side="right", padx=(0, 12))
        left = tk.Frame(foot, bg=BG)
        left.pack(side="left", fill="both", expand=True, padx=(24, 16))
        line = tk.Frame(left, bg=BG)
        line.pack(side="top", anchor="w", pady=(15, 0))
        dot = tk.Canvas(line, width=10, height=10, bg=BG, highlightthickness=0)
        dot.pack(side="left", padx=(0, 9))
        status = tk.Label(line, textvariable=self.status, font=("Segoe UI", 10), fg=FG, bg=BG, anchor="w",
                          justify="left", wraplength=470)
        status.pack(side="left")
        if self.needs_rebuild or self.exe_mismatch:
            text_link(line, tr("Reinstall now"), on_reinstall, bg=BG, font=("Segoe UI", 10, "underline")).pack(
                side="left", padx=(12, 0))
        self.last_save_label = tk.Label(left, text="", font=("Segoe UI", 9), fg=DIM, bg=BG, anchor="w")
        self.last_save_label.pack(side="top", anchor="w", padx=(19, 0), pady=(2, 0))

        def show_status(*_):
            text = self.status.get()
            colour = ready_colour() if text == tr("Ready to play") else WARN if text == tr("Reinstall needed") \
                else ACCENT
            dot.delete("all")
            dot.create_oval(1, 1, 9, 9, fill=colour, outline="")
            # A long message takes the last save's line.
            status.configure(font=("Segoe UI", 10) if len(self.status.get()) < 70 else ("Segoe UI", 9))
        self.status.trace_add("write", show_status)
        show_status()

        top = tk.Frame(self, bg=BG)
        top.pack(side="top", fill="both", expand=True)
        self._sidebar(top)
        main = tk.Frame(top, bg=PANEL)
        main.pack(side="left", fill="both", expand=True, padx=(0, 14), pady=(14, 0))
        if self.needs_rebuild:
            self._banner(main, tr("Your game was built with {built}; this launcher is {version}. Reinstall to rebuild "
                                  "the game with this version's changes.", built=built_version(info), version=VERSION),
                         tr("Reinstall now"), on_reinstall)
        # qos.exe isn't the build this install made, e.g. copied in from an older install (Bourne's GitHub issue 24).
        if self.exe_mismatch:
            found, expected = self.exe_mismatch
            self._banner(main, tr("qos.exe isn't the game this install built: it's {found}, the install is {expected}. "
                                  "It may have been copied from another install. Reinstall to rebuild it.",
                                  found=found or tr("an older build"), expected=expected),
                         tr("Reinstall now"), on_reinstall)
        self.pages_frame = tk.Frame(main, bg=PANEL)
        self.pages_frame.pack(fill="both", expand=True)
        self.pages, self.settings_pages, self.tab_labels = {}, {}, {}

        self._build_settings(info, on_reinstall, on_locate, choices)
        self._build_multiplayer()
        self._build_play_page()  # after the settings: its quick settings share their variables
        self._build_saves()
        page = self._plain_page("Achievements")
        self.achievements_box = tk.Frame(page, bg=PANEL)
        self.achievements_box.pack(fill="both", expand=True)
        self._build_credits()

        self.check_updates(manual=False)
        self.check_achievements()
        self.refresh_last_save()
        # Again when the launcher comes back to the front, e.g. after a play session with it left open.
        top_level = self.winfo_toplevel()
        top_level.bind("<FocusIn>", lambda e: (self.refresh_last_save(), self.refresh_overrides())
                       if e.widget is top_level else None, add="+")
        # A launcher setting clicked is written at the next Play, even if set back to the same value (TOUCHED). Added
        # after the window is built, so only the player's own changes (and what they cause) count. Every change is
        # saved half a second later (user, 13 Dec: no Save settings button).
        self._save_pending = None
        for key, var in self.vars.items():
            if key in LAUNCHER_CVARS:
                var.trace_add("write", lambda *_, k=key: self._touched(k))
            var.trace_add("write", lambda *_: self._autosave())
        self._override_pending = False
        self.refresh_overrides()
        self.saved = saved if saved is not None else self._snapshot()
        opening = self.s.get("open_page")  # a redraw (language, theme) comes back to the page it was on
        self.s.pop("open_page", None)
        self.show_tab(opening if opening in NAV or opening in SETTINGS_TABS else "Play")

    # layout ---------------------------------------------------------------
    def _sidebar(self, parent):
        side = tk.Frame(parent, bg=BG, width=SIDEBAR_WIDTH)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        inner = tk.Frame(side, bg=BG)
        inner.pack(fill="both", expand=True, padx=14, pady=(26, 16))
        lang = launcher_text.language()
        title = GAME_TITLE.get(lang, TITLE_TEXT).replace("007: ", "").replace("007 ", "")
        words = title.split()
        if len(words) >= 3:  # QUANTUM / OF SOLACE, EIN QUANTUM / TROST
            cut = 2 if words[0] == "EIN" else 1
            title = " ".join(words[:cut]) + "\n" + " ".join(words[cut:])
        tk.Label(inner, text="007", font=("Segoe UI", 9, "bold"), fg=DIM, bg=BG, anchor="w").pack(
            anchor="w", padx=10)
        tk.Label(inner, text=title, font=("Bahnschrift SemiBold", 19), fg=FG, bg=BG, anchor="w",
                 justify="left").pack(anchor="w", padx=10)
        badge = tk.Label(inner, text=tr("PC PORT"), font=("Bahnschrift SemiBold", 9), fg=ON_ACCENT, bg=ACCENT,
                         padx=7, pady=2)
        badge.pack(anchor="w", padx=10, pady=(8, 20))
        self.nav_items = {}
        for name in NAV:
            item = NavItem(inner, name, tr(name), lambda n=name: self.show_tab(n))
            item.pack(fill="x", pady=2)
            self.nav_items[name] = item
        box = tk.Frame(inner, bg=PANEL, padx=14, pady=10)
        box.pack(side="bottom", fill="x")
        tk.Label(box, text=f"v{VERSION}", font=("Segoe UI Semibold", 10), fg=FG, bg=PANEL).pack(side="left")
        self.update_link = text_link(box, tr("Check for updates"), lambda: self.check_updates(manual=True),
                                     font=("Segoe UI", 9))
        self.update_link.pack(side="right")
        self.version_box = box

    def _banner(self, parent, text, button=None, cmd=None):
        """A copper box at the top of the page for something the player should fix (rebuild, the wrong qos.exe)."""
        box = tk.Frame(parent, bg=ACCENT)
        box.pack(side="top", fill="x", padx=24, pady=(16, 0))
        if button:
            PillButton(box, button, cmd, ACCENT, style="field", font=("Segoe UI Semibold", 9)).pack(
                side="right", padx=10, pady=8)
        wrapping(tk.Label(box, text=text, font=("Segoe UI", 9, "bold"), fg=ON_ACCENT, bg=ACCENT)).pack(
            side="left", fill="x", expand=True, padx=12, pady=8)

    def _heading(self, parent, title, subtitle=None):
        tk.Label(parent, text=tr(title), font=HEADING_FONT, fg=FG, bg=PANEL, anchor="w").pack(fill="x")
        if subtitle:
            wrapping(tk.Label(parent, text=tr(subtitle), font=("Segoe UI", 10), fg=DIM, bg=PANEL)).pack(
                fill="x", pady=(2, 0))

    def _plain_page(self, name, heading=True):
        """A page of the sidebar: its heading, then whatever the caller puts in the frame returned."""
        page = tk.Frame(self.pages_frame, bg=PANEL, padx=36, pady=24)
        page.place(relx=0, rely=0, relwidth=1, relheight=1)
        if heading:
            self._heading(page, name)
        body = tk.Frame(page, bg=PANEL)
        body.pack(fill="both", expand=True, pady=(14 if heading else 0, 0))
        self.pages[name] = page
        return body

    def _scroll_area(self, parent, name):
        """A scrolling column (its scroll bar shown only when the contents don't fit); returns the frame inside."""
        holder = tk.Frame(parent, bg=PANEL)
        canvas = tk.Canvas(holder, bg=PANEL, highlightthickness=0, bd=0)
        bar = SlimScrollbar(holder, canvas.yview, PANEL)
        inner = tk.Frame(canvas, bg=PANEL)
        window = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=bar.set)
        # The scroll bar always keeps its room, its thumb hidden when everything fits: showing and hiding it changed
        # the column's width, which rewrapped the descriptions, which could show or hide it again, for ever.
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        drawn = bar.draw

        def draw_bar():
            drawn()
            if bar.first <= 0 and bar.last >= 1:
                bar.itemconfigure(bar.thumb, fill=PANEL)
        bar.draw = draw_bar

        def fit(_=None):
            canvas.configure(scrollregion=(0, 0, inner.winfo_reqwidth(), inner.winfo_reqheight()))
            if inner.winfo_reqheight() <= canvas.winfo_height():
                canvas.yview_moveto(0)

        inner.bind("<Configure>", fit)
        canvas.bind("<Configure>", lambda e: (canvas.itemconfigure(window, width=e.width - 4), fit()))
        self.scrollers[name] = canvas
        return holder, inner, canvas

    def _wheel(self, event, delta=None):
        canvas = self.scrollers.get(self.s.get("tab"))
        delta = delta if delta is not None else event.delta
        try:
            if canvas is None or not canvas.winfo_exists():
                return
            first, last = canvas.yview()
            if first > 0 or last < 1:
                canvas.yview_scroll(-1 * (delta // 120 or (1 if delta > 0 else -1)), "units")
        except tk.TclError:  # a view the launcher has already swapped out
            pass

    def show_tab(self, name):
        """Opens a sidebar page, or Settings at one of its tabs."""
        if name in SETTINGS_TABS:
            self.pages["Settings"].tkraise()
            self.settings_pages[name].holder.tkraise()
            for n, label in self.tab_labels.items():
                label.set_open(n == name)
            self.settings_tab = name
            page = "Settings"
            self.s["tab"] = name
        else:
            page = name
            self.pages[name].tkraise()
            self.s["tab"] = self.settings_tab if name == "Settings" else name
        if name == "Saves":
            self.refresh_saves()
        elif name == "Achievements":
            self.refresh_achievements()
        for n, item in self.nav_items.items():
            item.set_open(n == page)
        self.open_page = name

    # pages ----------------------------------------------------------------
    def _build_play_page(self):
        """Play (user, 13 Dec, after VODKA's): the last save, then the most used settings, the same settings as on
        the Settings tabs."""
        page = tk.Frame(self.pages_frame, bg=PANEL, padx=36, pady=24)
        page.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.pages["Play"] = page
        if launcher_text.language() != "en":
            tk.Label(page, text=tr("Translated by AI, not yet checked by native speakers."), font=("Segoe UI", 8),
                     fg=DIM, bg=PANEL, anchor="w").pack(side="bottom", fill="x", pady=(8, 0))
        holder, body, canvas = self._scroll_area(page, "Play")
        holder.pack(fill="both", expand=True)
        card = tk.Frame(body, bg=BG, padx=20, pady=16)
        card.pack(fill="x")
        tk.Label(card, text=tr("Last save").upper(), font=SECTION_FONT, fg=DIM, bg=BG, anchor="w").pack(fill="x")
        self.play_save = tk.Label(card, text="", font=("Segoe UI Semibold", 15), fg=FG, bg=BG, anchor="w")
        self.play_save.pack(fill="x", pady=(4, 0))
        self.play_save_date = tk.Label(card, text="", font=("Segoe UI", 9), fg=DIM, bg=BG, anchor="w")
        self.play_save_date.pack(fill="x")
        # An update, when there is one (_show_update).
        self.play_update = tk.Frame(body, bg=PANEL)
        self.play_update.pack(fill="x", pady=(12, 0))
        # Quick settings: a heading with "All settings" at its right, then the rows.
        head = tk.Frame(body, bg=PANEL)
        head.pack(fill="x", pady=(10, 0))
        top = tk.Frame(head, bg=PANEL)
        top.pack(fill="x", pady=(0, 6))
        text_link(top, tr("All settings") + " \u2192", lambda: self.show_tab("Settings"),
                  font=("Segoe UI Semibold", 9)).pack(side="right")
        tk.Label(top, text=tr("Quick settings").upper(), font=SECTION_FONT, fg=DIM, bg=PANEL, anchor="w").pack(
            side="left")
        tk.Frame(head, bg=line_colour(), height=1).pack(fill="x")
        rows = tk.Frame(body, bg=PANEL)
        rows.pack(fill="x")
        # Under the quick settings (user, 13 Dec, as VODKA's): the graphics card the game will use and its memory,
        # the game's folder, and whether the game was built for this launcher.
        system = tk.Frame(page, bg=PANEL)
        system.pack(side="bottom", fill="x", pady=(10, 0), before=holder)
        gpu_dot = tk.Canvas(system, width=9, height=9, bg=PANEL, highlightthickness=0)
        gpu_dot.pack(side="left", padx=(0, 7))
        gpu_label = tk.Label(system, font=("Segoe UI", 9), fg=DIM, bg=PANEL)
        gpu_label.pack(side="left", padx=(0, 22))

        def show_gpu(*_):
            found = game_gpu(self.vars["gpu"].get() if "gpu" in self.vars else self.s.get("gpu", "Auto"))
            gpu_dot.delete("all")
            gpu_dot.create_oval(1, 1, 8, 8, fill=ready_colour() if found else WARN, outline="")
            if found:
                name, vram = found
                gpu_label.configure(text=name + (f" \u00b7 {vram / 2 ** 30:.1f} GiB" if vram else ""))
            else:
                gpu_label.configure(text=tr("No Vulkan graphics card found"))
        show_gpu()
        if "gpu" in self.vars:
            self.vars["gpu"].trace_add("write", show_gpu)
        folder = tk.Canvas(system, width=14, height=12, bg=PANEL, highlightthickness=0, cursor="hand2")
        folder.create_line(1, 2, 5, 2, 6, 4, 13, 4, 13, 11, 1, 11, 1, 2, fill=DIM, width=1.3, joinstyle="round")
        folder.pack(side="left", padx=(0, 6))
        link = tk.Label(system, text=tr("Game folder"), font=("Segoe UI", 9), fg=DIM, bg=PANEL, cursor="hand2")
        link.pack(side="left", padx=(0, 22))
        for w in (folder, link):
            w.bind("<Button-1>", lambda _e: self._open_folder(Path(self.info["game"])))
        build_dot = tk.Canvas(system, width=9, height=9, bg=PANEL, highlightthickness=0)
        build_dot.create_oval(1, 1, 8, 8, fill=WARN if self.needs_rebuild or self.exe_mismatch else ready_colour(),
                              outline="")
        build_dot.pack(side="left", padx=(0, 7))
        tk.Label(system, text=tr("Reinstall needed") if self.needs_rebuild or self.exe_mismatch else
                 tr("Game build {version}", version=built_version(self.info)), font=("Segoe UI", 9), fg=DIM,
                 bg=PANEL).pack(side="left")
        quick = SettingsPage(rows, "Play", canvas)
        self._choice(quick, "display_mode", "Display mode", DISPLAY_MODES,
                     desc="Borderless is quick to Alt+Tab out of. Fullscreen switches your screen to the output "
                          "resolution.")
        for wide in (False, True):
            group = self._ratio_group(quick, wide)
            self._output_choice(group, wide, desc="The size of the picture on your screen.")
            self._render_choice(group, wide, desc="What the renderer draws the game's 540 lines at." if wide else
                                "What the renderer draws the game's 720p at.")
        self._choice(quick, "fps", "Single player frame rate", FPS, ["30", "40", "50", "60", "90", "120"],
                     listed=True, desc="30 is the original. 90 and 120 are experimental.")
        self._choice(quick, "input_device", "Input device", INPUT_DEVICES, ["Auto", "KBM", "XBOX", "PS"],
                     desc="Auto: a controller or the keyboard and mouse, the buttons on screen following the one you use.")

    def _settings_page(self, name):
        holder, inner, canvas = self._scroll_area(self.settings_area, name)
        holder.place(relx=0, rely=0, relwidth=1, relheight=1)
        page = SettingsPage(inner, name, canvas)
        page.holder = holder
        self.settings_pages[name] = page
        return page

    def _build_settings(self, info, on_reinstall, on_locate, choices):
        outer = tk.Frame(self.pages_frame, bg=PANEL, padx=36, pady=24)
        outer.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.pages["Settings"] = outer
        self._heading(outer, "Settings", "Saved as you change them. The game uses them the next time it starts.")
        # The tabs: underlined, the open one in copper.
        tabs = tk.Frame(outer, bg=PANEL)
        tabs.pack(fill="x", pady=(16, 0))
        tk.Frame(outer, bg=line_colour(), height=1).pack(fill="x")
        # All in one row: the longer translations (French) get less room between them, then a smaller size.
        for size, gap in ((11, 22), (11, 14), (10, 12), (9, 10)):
            font = tkfont.Font(self, font=("Segoe UI Semibold", size))
            if sum(font.measure(tr(n) + " (00)") + gap for n in SETTINGS_TABS) <= ROW_WIDTH:
                break
        for name in SETTINGS_TABS:
            label = SubTab(tabs, tr(name), lambda n=name: self.show_tab(n), size)
            label.pack(side="left", padx=(0, gap))
            self.tab_labels[name] = label
        # Search, the saved mark, Reset tab.
        tools = tk.Frame(outer, bg=PANEL)
        tools.pack(fill="x", pady=(12, 4))
        reset = text_link(tools, "↺ " + tr("Reset tab"), self.reset_tab, font=("Segoe UI", 9))
        reset.pack(side="right")
        mark = tk.Frame(tools, bg=PANEL)
        mark.pack(side="right", padx=(0, 18))
        self.saved_dot = tk.Canvas(mark, width=9, height=9, bg=PANEL, highlightthickness=0)
        self.saved_dot.pack(side="left", padx=(0, 6))
        self.saved_text = tk.Label(mark, text=tr("Saved"), font=("Segoe UI", 9), fg=DIM, bg=PANEL)
        self.saved_text.pack(side="left")
        self._show_saved(True)
        self._search_box(tools).pack(side="left", fill="x", expand=True, padx=(0, 18))
        self.settings_area = tk.Frame(outer, bg=PANEL)
        self.settings_area.pack(fill="both", expand=True)
        self.no_results = tk.Label(outer, text="", font=DESC_FONT, fg=DIM, bg=PANEL, anchor="w")
        self.settings_tab = "Game Setup"

        # Game Setup ----------------------------------------------------------
        page = self._settings_page("Game Setup")
        self._section(page, "Install")
        row = self._row(page, "Install location", str(info['game']) + install_summary(self.s, info))
        self._buttons_in(row, [(tr("Install again..."), on_reinstall), (tr("Locate install..."), on_locate)])
        self._remark(page, "Install again builds the game again from your disc image or extracted folder: for "
                           "another language's disc, or after a problem. Locate install uses a game already installed "
                           "somewhere else, such as after moving it. Your saves and settings stay either way.")
        self._section(page, "Game")
        self._toggle(page, "skip_intro", "Skip intro",
                     "Skips the Activision, Treyarch and MGM logo videos at start-up. The legal screen stays.")
        self._toggle(page, "hide_achievements", "Achievement pop-ups", None, invert=True)
        self._choice(self._group_when(page, "hide_achievements", lambda hidden: not hidden), "popup_position",
                     "Pop-up position", POPUP_POSITIONS, listed=True,
                     desc="At the bottom it can cover subtitles for a moment.")
        self._toggle(page, "discord_presence", "Discord activity",
                     "While Discord is running, your profile shows what you're doing: the mission and difficulty, or "
                     "the multiplayer mode and map.")
        row = self._row(page, "SP shader cache", "The shaders are built from the game's files at the first start, so "
                        "levels don't pop in on their first visit. Clearing makes the next start build them again (a "
                        "few seconds longer).")
        self._buttons_in(row, [(tr("Clear and rebuild"), lambda: self.clear_shader_cache(multiplayer=False))])
        row = self._row(page, "MP shader cache", "Multiplayer keeps its own, built the same way at its first start.")
        self._buttons_in(row, [(tr("Clear and rebuild"), lambda: self.clear_shader_cache(multiplayer=True))])
        row = self._row(page, "Game settings file (qos.toml)",
                        "A setting changed in qos.toml or in the game's debug menu is kept until you change it here; "
                        "the setting shows a note while it is. This puts all of the launcher's settings back into it "
                        "(and qosmp.toml) at the next Play.")
        self._buttons_in(row, [(tr("Use the launcher's settings"), self.use_launcher_settings)])
        self._section(page, "Launcher")
        if len(choices) > 1:
            names = [launcher_text.NATIVE_NAMES.get(c, c) for c in choices]
            row = self._row(page, "Launcher language")
            Segmented(row.ctl, PANEL, names, lambda: choices.index(self.vars["launcher_language"].get())
                      if self.vars["launcher_language"].get() in choices else 0,
                      lambda i: self._launcher_language(choices[i]), self.vars["launcher_language"]).pack()
        theme = tk.BooleanVar(value=bool(self.s.get("dark_mode")))
        row = self._row(page, "Launcher theme")
        Segmented(row.ctl, PANEL, [tr("Dark"), tr("Light")], lambda: 0 if theme.get() else 1,
                  lambda i: self._set_dark_mode(i == 0), theme).pack()
        self._toggle(page, "close_on_play", "Close launcher when the game starts")
        self._section(page, "Updates")
        row = self._row(page, tr("Launcher {version}", version=VERSION))
        self._buttons_in(row, [(tr("Check for updates"), lambda: self.check_updates(manual=True))])
        # An update's details (user, 6 Dec): the new version, Download and update, What's new.
        self.update_row = row.extra()
        self._section(page, "Help")
        row = self._row(page, "Open logs", "If the game crashes or misbehaves: the logs show what happened, and a "
                        "crash report gathers them into one file to send with a bug report.")
        self._buttons_in(row, [(tr("Open logs"), self.open_logs), (tr("Save crash report"), self.crash_report)])
        self._toggle(page, "detailed_logs", "Detailed logs",
                     "The renderer's status lines every 10 seconds instead of every minute. Turn on when a developer "
                     "asks for logs. Each start begins a new log; the one before is kept as game.previous.log.")

        # Display -------------------------------------------------------------
        page = self._settings_page("Display")
        self._section(page, "Window")
        self._choice(page, "display_mode", "Display mode", DISPLAY_MODES,
                     desc="Fullscreen switches your screen to the output resolution: the screen may go black for a "
                          "moment at the start and on Alt+Tab. Borderless covers the screen and keeps your desktop's "
                          "resolution: quick to Alt+Tab out of. Windowed plays in a window the size of the output "
                          "resolution.")
        # The screen (the SDK's monitor; user, 13 Dec, from Wanted: Weapons of Fate): shown when Windows has more
        # than one, or one was picked before. 1 isn't offered: the SDK's 1 is the primary screen, as 0 is.
        screens = monitor_count()
        saved_screen = int(self.s.get("monitor", "0"))
        if screens > 1 or saved_screen > 1:
            values = ["0"] + [str(n) for n in range(2, max(screens, saved_screen) + 1)]
            labels = [tr("Main")] + [tr("Screen {n}", n=n) for n in values[1:]]
            self._choice(page, "monitor", "Screen", values, labels, listed=True,
                         desc="The screen the game opens on, in Windows' order (Settings > System > Display numbers "
                              "them).")
        self._choice(page, "screen_ratio", "Screen ratio", RATIOS,
                     desc="21:9 is for ultrawide screens and shows more at the sides. Menus, the HUD and videos stay "
                          "16:9 in the middle. Single player only, and experimental.")
        for wide in (False, True):
            self._output_choice(self._ratio_group(page, wide), wide)
        self._toggle(page, "vsync", "V-sync", "Off can smooth heavy scenes at 60 FPS, with some tearing.")
        self._section(page, "Picture")
        self._render_choice(self._ratio_group(page, False), False,
                            desc="The game draws at 720p; the render resolution is what the native renderer draws it "
                                 "at. Output resolution is the size of the picture on your screen.")
        self._render_choice(self._ratio_group(page, True), True,
                            desc="The game draws 540 lines at 21:9; the render resolution is what the native renderer "
                                 "draws them at. Multiplayer stays 16:9, a third sharper than the number here.")
        self._choice(page, "aa", "Anti-aliasing", AA, ["Off", "SMAA", "FXAA"])
        if IS_WINDOWS:  # the Linux SDK is built without FidelityFX (tools/build_sdk.sh)
            self._choice(page, "upscaling", "Upscaling", UPSCALING, ["Bilinear", "FSR 1", "CAS"],
                         desc="How the picture is scaled to your screen. FSR 1 upscales with sharper edges than "
                              "bilinear: best with a render resolution below the output (e.g. 1440p on a 4K screen).")
        # Single player's and multiplayer's own frame rate and view, each under its own heading (user, 13 Dec: on
        # the Multiplayer page until then).
        self._section(page, "Single player")
        self._choice(page, "fps", "Frame rate", FPS, ["30", "40", "50", "60", "90", "120"], listed=True,
                     desc="30 is the original. The game runs at normal speed at any rate, but some scripted moments "
                          "may misbehave above 30. 90 and 120 are experimental: busy scenes can drop below them.")
        self._slider(page, "fov", "Field of view (degrees)", 65, 110, 1,
                     "How wide single player's view is: 65 is the original, wider shows more around Bond.")
        self._section(page, "Multiplayer")
        self._choice(page, "mp_fps", "Frame rate", FPS, ["30", "40", "50", "60", "90", "120"], listed=True,
                     desc="Multiplayer's own frame rate. 90 and 120 are experimental: matches with more players can "
                          "drop below them, and it isn't known yet whether movement is the same at every rate, so "
                          "everyone in a match should use the same one.")
        self._slider(page, "mp_fov", "Field of view (degrees)", 65, 110, 1,
                     "Multiplayer's own: 65 is the original. Wider shows more at the edges of the screen, so it can be "
                     "an advantage over players with a narrower view.")
        self._section(page, "Overlays")
        self._choice(page, "fps_counter", "FPS counter", FPS_COUNTER, ["Off", "FPS", "Detailed"],
                     desc="Detailed adds frame times, GPU, CPU, memory, resolutions and scaling in a box.")
        self._slider(self._group_when(page, "fps_counter", lambda shown: shown == FPS_COUNTER[2]), "overlay_opacity",
                     "Box opacity (%)", 50, 100, 5, "How solid the box behind the numbers is.")
        # Not at 21:9: the picture is already wider than the bars' (src/letterbox.cpp leaves them off).
        self._toggle(self._ratio_group(page, False), "cutscene_letterbox", "Black bars in in-game cutscenes",
                     "Off: in-game cutscenes stay full screen. Video cutscenes keep their own bars.")

        # Graphics ------------------------------------------------------------
        page = self._settings_page("Graphics")
        self._section(page, "Picture")
        self._slider(page, "brightness", "Brightness (%)", 50, 200, 5, "Black and white stay as they are.")
        self._choice(page, "texture_filtering", "Texture filtering", TEXTURE_FILTERING,
                     ["Original", "4x", "8x", "16x"],
                     desc="Keeps floors and walls sharp at an angle. The HUD and text keep the game's own filtering.")
        self._choice(page, "detail_distance", "Detail distance", DETAIL_DISTANCE, ["Original", "2x", "4x", "Max"],
                     desc="How far away people, plants and objects keep their full detail, so less pops in. Further "
                          "costs frame rate in big, busy areas; Max the most.")
        self._choice(page, "shadow_range", "Sun shadow range", SHADOW_RANGE, ["Original", "2x", "4x"],
                     desc="How far from you outdoor shadows are drawn. Further makes them softer unless the render "
                          "resolution is raised: 2x looks as sharp as the original with 1440p; 4x stays a little "
                          "softer even with 2160p.")
        self._section(page, "Effects")
        self._toggle(page, "depth_of_field", "Depth of field",
                     "The blur on distant or close things in cutscenes and when aiming. Off: everything stays sharp.")
        self._choice(page, "motion_blur", "Motion blur", MOTION_BLUR,
                     desc="Original: the game blurs the view during takedowns. Off: never. On: always.")
        self._toggle(page, "damage_blur", "Damage blur", "The blur over the screen when Bond is hurt. Single player "
                                                         "only.")
        self._toggle(page, "bloom", "Bloom", "The glow around lights and bright surfaces. Off: no glow; light rays "
                                             "stay.")
        self._toggle(page, "hit_markers", "Hit markers",
                     "The mark at the crosshair when a shot hits an enemy. In multiplayer its sound still plays.")
        self._section(page, "Performance")
        self._choice(page, "render_threads", "Render threads", RENDER_THREADS, ["Auto", "1", "2", "3", "4"],
                     desc=tr("2 records the drawing on a second thread: faster in busy scenes. 3 also copies textures "
                             "on a third thread, for fewer hitches when areas load. 4 also copies the game's changing "
                             "data on a fourth. Auto picks {n} on this PC. Go back to 1 if the picture flickers or "
                             "objects go missing.", n=auto_render_threads()))
        # The graphics card (user, 7 Dec, as in Wanted: Weapons of Fate; the SDK's vulkan_device), saved by name.
        # Shown whenever Vulkan lists a card, or a card was picked before.
        gpus = vulkan_gpus()
        if gpus or self.s.get("gpu", "Auto") != "Auto":
            values = ["Auto"] + [g for g in gpus if g]
            if self.s.get("gpu") not in values:
                values.append(self.s["gpu"])  # a card that isn't there now: kept, and Auto is used
            short = [tr("Auto")] + [g if len(g) <= 36 else g[:35] + "…" for g in values[1:]]
            self._choice(page, "gpu", "Graphics card", values, short, listed=True,
                         desc="Auto uses a dedicated graphics card before a built-in one. Pick one if the game starts "
                              "on the wrong card (laptops with two).")

        # Audio ---------------------------------------------------------------
        page = self._settings_page("Audio")
        self._section(page, "Output")
        self._choice(page, "speakers", "Speaker setup", SPEAKERS,
                     desc="Auto follows Windows: 5.1 when your sound device is set up for surround, otherwise stereo. "
                          "Stereo always mixes down to two speakers. Headphones does the same with the sounds from "
                          "behind you quieter.")
        self._choice(page, "audio_buffer", "Audio buffer", AUDIO_BUFFER,
                     desc="Raise if the sound crackles or cuts out: the game gets more time to prepare its sound. "
                          "Each step adds a little delay (Normal about 40 ms, Large 85 ms, Largest 170 ms).")
        self._section(page, "Mix")
        self._toggle(page, "dialogue_boost", "Dialogue boost",
                     "Speech clearer over gunfire and music: voices stay as loud, everything else goes a little "
                     "quieter.")
        self._toggle(page, "background_mute", "Mute in the background",
                     "No sound while you're in another window (Alt+Tab); it comes back when you return to the game.")

        # Controls ------------------------------------------------------------
        page = self._settings_page("Controls")
        self._section(page, "Input")
        self._choice(page, "input_device", "Input device", INPUT_DEVICES, ["Auto", "KBM", "XBOX", "PS"],
                     desc="Auto plays with a controller or the keyboard and mouse, whichever you use: the buttons on "
                          "screen follow it, Xbox or PlayStation to match the controller.")
        # Only the settings of the chosen device are shown: controller ones for Auto, Xbox and PlayStation, keyboard
        # ones for keyboard and mouse; each with its map under it.
        pad = self._group(page)
        self.pad_settings = (pad.frame,)
        self._section(pad, "Controller")
        self._slider(pad, "deadzone", "Extra stick dead zone (%)", 0, 40, 1,
                     "On top of the game's own; raise it if the camera or Bond drifts on his own. 0: the game's alone.")
        self._toggle(pad, "vibration", "Controller vibration")
        self._section(pad, "Aim assist", remark="Follow: the view follows a target while you move. Stick: aiming "
                      "slows down over an enemy. Snap: aiming down the sights turns to a nearby enemy. These set the "
                      "game's own Options switches.")
        self._toggle(pad, "aim_follow", "Target Follow")
        self._toggle(pad, "aim_stick", "Target Stick")
        self._toggle(pad, "aim_snap", "Target Snap")
        # Gyro aiming (user, 13 Dec): src/gyro_aim.cpp, SDK patch 0048. Its own block, so it can go with an Xbox
        # controller picked (Xbox pads have no gyro) and say "PS only" under Auto (_input_device_changed).
        gyro = self._group(pad)
        self.gyro_block = gyro.frame
        self.gyro_heading = self._section(gyro, "Gyro aiming")
        self._toggle(gyro, "gyro_enabled", "Gyro aiming",
                     "Aim by turning the controller: a DualShock 4 or DualSense (Xbox controllers have no gyro). If "
                     "Steam is running, turn Steam Input off for the game, or Steam keeps the gyro.")
        # The other gyro settings show only while Gyro aiming is on (user, 13 Dec).
        more = self._group(gyro)
        self._toggle(more, "gyro_ads", "Only while aiming down sights", "The gyro turns the view only while L2 is held.")
        self._slider(more, "gyro_sensitivity", "Gyro sensitivity (%)", 50, 300, 10,
                     "100 turns the view as far as the controller turns (less while zoomed in).")
        self._toggle(more, "gyro_invert", "Invert gyro up/down")

        def gyro_shown(*_):
            if self.vars["gyro_enabled"].get():
                more.frame.grid()
            else:
                more.frame.grid_remove()
        self.vars["gyro_enabled"].trace_add("write", gyro_shown)
        gyro_shown()
        kbm = self._group(page)
        self.kbm_settings = (kbm.frame,)
        self._section(kbm, "Keyboard and mouse")
        self._slider(kbm, "mouse_sensitivity", "Mouse sensitivity (%)", 10, 300, 5,
                     "100 is the PC game's default speed.")
        self._toggle(kbm, "mouse_invert", "Invert mouse up/down")
        self._section(kbm, "Aim assist")
        self._toggle(kbm, "kbm_aim_snap", "Target Snap",
                     "Aiming down the sights turns to a nearby enemy. Target Follow and Target Stick work on the "
                     "controller's stick, so they're off with a mouse.")
        # The control maps on a tab of their own (user, 13 Dec): the controller's (Xbox or PlayStation names, as the
        # input device) and the keyboard's.
        maps = self._settings_page("Control maps")
        self._section(maps, "Controller map")
        self.pad_map = maps.place(tk.Frame(maps.frame, bg=PANEL), pady=(10, 4))
        self._pad_table(self.pad_map)
        self._section(maps, "Keyboard and mouse map")
        kbm_map = maps.place(tk.Frame(maps.frame, bg=PANEL), pady=(10, 4))
        self._control_map(kbm_map, KBM_MAP)
        self.vars["input_device"].trace_add("write", lambda *_: self._input_device_changed())
        self._input_device_changed()

        # Cheats (user, 30 Nov): single player; src/cheats.cpp.
        page = self._settings_page("Cheats")
        self._remark(page, "Single player only. While any cheat is on, achievements can't be earned.")
        self._section(page, "Cheats")
        self._toggle(page, "cheat_no_death", "No death",
                     "Bond still takes damage and the screen still shows it, but his health never runs out.")
        self._toggle(page, "cheat_god_mode", "God mode", "Bond takes no damage at all, from anything.")
        self._toggle(page, "cheat_infinite_ammo", "Infinite ammo",
                     "Firing never uses up ammo, so there's no need to pick any up.")
        self._toggle(page, "cheat_notarget", "Enemies ignore you",
                     "Enemies don't see or attack Bond. Scripted moments can still make them react.")
        self._section(page, "Hotkeys")
        self._toggle(page, "cheat_noclip", "No-clip",
                     "Fly anywhere, through walls and floors. Press F5, or click both sticks together, to turn it on "
                     "and off. These switches make a hotkey work in game; the hotkey turns the cheat on and off while "
                     "you play.")
        self._choice(page, "slow_motion", "Slow motion", SLOW_MOTION, ["Off", "25%", "50%"],
                     desc="Pick a speed to turn it on. Press F6, or right on the D-pad, to slow the game down to it "
                          "and back. While it's on, right on the D-pad no longer changes the grenade type (left still "
                          "does).")

    def _build_multiplayer(self):
        outer = tk.Frame(self.pages_frame, bg=PANEL, padx=36, pady=24)
        outer.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.pages["Multiplayer"] = outer
        self._heading(outer, "Multiplayer", "Play MP starts multiplayer on its own; leaving it closes the game. "
                      "MULTIPLAYER on the game's main menu works too: leaving it then returns to single player. "
                      "System Link over your local network. Display and controller settings are shared with single "
                      "player, apart from the frame rate and the field of view.")
        holder, inner, canvas = self._scroll_area(outer, "Multiplayer")
        holder.pack(fill="both", expand=True, pady=(10, 0))
        page = SettingsPage(inner, "Multiplayer", canvas)
        self._section(page, "Profile")
        row = self._row(page, "Gamertag", "Your name in System Link games: letters, digits and spaces, up to 15 "
                        "characters. Every player in a game needs a different one.")
        self._entry(row, "gamertag", self.s["gamertag"])
        # The profile's XUID (made once, load_settings): shown so players can tell profiles apart, not editable.
        row = self._row(page, "XUID", "Your profile's ID, made for this install. The game tells players apart by it.")
        tk.Label(row.ctl, text=self.s.get("xuid", ""), font=("Consolas", 10), fg=FG, bg=PANEL).pack()
        self._section(page, "Network")
        row = self._row(page, "Host addresses (optional)",
                        "Only for System Link over a VPN that drops LAN broadcasts (such as Tailscale) or a network "
                        "that blocks them (guest Wi-Fi, client isolation): the host's IP address, or several separated "
                        "by commas, so the game appears in your list. Not needed on one PC, a normal home network or "
                        "ZeroTier.")
        self._entry(row, "host_addresses", self.s.get("host_addresses", ""))
        # Xbox LIVE through Xenia Web Services (user, 6 Dec, 0.3.0): the server's address, multiplayer only
        # (--live_server in qosmp.toml; SDK patch 0039). Empty: System Link only, as before.
        row = self._row(page, "Xbox LIVE server (optional)",
                        "Experimental. The address of a Xenia Web Services server, such as http://192.168.1.20:36000. "
                        "Multiplayer then signs in to Xbox LIVE through it. Leave empty to play System Link only.")
        self._entry(row, "live_server", self.s.get("live_server", ""))
        self._section(page, "Downloadable content")
        v = self.vars["dlc_folder"] = tk.StringVar(value=self.s.get("dlc_folder", ""))
        row = self._row(page, "DLC folder",
                        "The folder with your DLC packages (the map pack's file, as copied from an Xbox 360 drive, or "
                        "a whole Content folder). Multiplayer installs new ones when it starts (the first time takes a "
                        "few seconds) and lists the maps with the others. Everyone in a game needs the same DLC to "
                        "play its maps. Remove takes a pack out the next time multiplayer starts (your file in the "
                        "folder is kept); Add back installs it again.")
        self._buttons_in(row, [(tr("Choose folder..."), self.choose_dlc_folder), (tr("Clear"), lambda: v.set(""))])
        cell = row.extra()
        shown = wrapping(tk.Label(cell, font=("Segoe UI", 9, "bold"), fg=FG, bg=PANEL))
        shown.pack(fill="x", pady=(1, 0))
        packs = tk.Frame(cell, bg=PANEL)
        packs.pack(fill="x")

        def toggle_pack(file_name):
            removed = set(self.s.get("dlc_removed") or [])
            removed ^= {file_name}
            self.s["dlc_removed"] = sorted(removed)
            show_dlc()
            self._autosave()

        def show_dlc(*_):
            folder = v.get()
            shown.config(text=folder or tr("No folder chosen"))
            for w in packs.winfo_children():
                w.destroy()
            if not folder:
                return
            found = sorted(set(dlc_package_files(folder)), key=lambda p: p[1].lower())
            if not found:
                tk.Label(packs, text=tr("No DLC found in this folder"), font=("Segoe UI", 9), fg=DIM, bg=PANEL,
                         anchor="w").pack(fill="x")
                return
            removed = set(self.s.get("dlc_removed") or [])
            # One row per pack: its name (and "removed"), a small Remove / Add back button on the right.
            for file_name, name in found:
                line = tk.Frame(packs, bg=PANEL)
                line.pack(fill="x", pady=(4, 0))
                gone = file_name in removed
                PillButton(line, tr("Add back") if gone else tr("Remove"), lambda f=file_name: toggle_pack(f),
                           PANEL, padx=12, pady=4).pack(side="right")
                text = tr("{name} (removed)", name=name) if gone else name
                tk.Label(line, text=text, font=("Segoe UI", 9), fg=DIM if gone else FG, bg=PANEL,
                         anchor="w").pack(side="left", fill="x", expand=True)

        v.trace_add("write", show_dlc)
        show_dlc()

    def _build_saves(self):
        """Saves (user, 6 Dec): the summary with the four buttons, then the saves as a striped table."""
        box = self._plain_page("Saves")
        self.saves_label = wrapping(tk.Label(box, text="", font=("Segoe UI", 9), fg=DIM, bg=PANEL))
        self.saves_label.pack(fill="x")
        row = tk.Frame(box, bg=PANEL)
        row.pack(fill="x", pady=(10, 0))
        for i, (text, cmd) in enumerate(((tr("Open saves folder"), self.open_saves),
                                         (tr("Back up saves"), self.backup_saves),
                                         (tr("Restore saves..."), self.restore_saves),
                                         (tr("Import PS3 save..."), self.import_ps3_save),
                                         (tr("Refresh"), self.refresh_saves))):
            PillButton(row, text, cmd, PANEL).pack(side="left", padx=(0 if i == 0 else 8, 0))
        style = ttk.Style(self)
        style.configure("Saves.Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG, rowheight=32,
                        borderwidth=0, relief="flat", font=("Segoe UI", 9))
        style.layout("Saves.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # no border
        style.configure("Saves.Treeview.Heading", font=SECTION_FONT, background=PANEL,
                        foreground=DIM, relief="flat", borderwidth=0, padding=(6, 8))
        style.map("Saves.Treeview.Heading", background=[("active", PANEL)], relief=[("active", "flat")])
        style.map("Saves.Treeview", background=[("selected", UNLIT_HOVER)], foreground=[("selected", FG)])
        # The profile, then the saved games (user, 20 Dec), in a grid: the profile is one row, the saved games take
        # the rest of the page's height.
        tables = tk.Frame(box, bg=PANEL)
        tables.pack(fill="both", expand=True, pady=(16, 0))
        tables.columnconfigure(0, weight=1)

        def heading(row, text, top):
            tk.Label(tables, text=text.upper(), font=SECTION_FONT, fg=DIM, bg=PANEL, anchor="w").grid(
                row=row, column=0, sticky="ew", pady=(top, 4))

        def table(row, columns, rows=1):
            frame = tk.Frame(tables, bg=PANEL)
            frame.grid(row=row, column=0, sticky="nsew")
            tree = ttk.Treeview(frame, style="Saves.Treeview", show="headings", height=rows,
                                columns=[c for c, _, _ in columns])
            tree.tag_configure("odd", background=ODD_ROW)  # every other row a shade darker
            for col, text, width in columns:
                anchor = "e" if col == "size" else "w"
                tree.heading(col, text=tr(text, "column").upper(), anchor=anchor)
                tree.column(col, width=width, anchor=anchor, stretch=col != "size")
            bar = SlimScrollbar(frame, tree.yview, PANEL)
            bar.configure(height=1)  # the grid sizes it, not its own default height
            tree.configure(yscrollcommand=bar.set)
            tree.pack(side="left", fill="both", expand=True)
            bar.pack(side="right", fill="y")
            return tree

        # The profile: what a PS3 import replaces (its own table, not a row among the saved games).
        heading(0, tr("Profile"), 0)
        self.profile_tree = table(1, (("name", "Profile", 220), ("missions", "Missions completed", 130),
                                      ("modified", "Last saved", 150), ("size", "Size", 70)))
        self.profile_tree.configure(selectmode="browse")
        self.profile_tree.bind("<Double-1>", lambda e: self.open_profile_folder())
        # The saved games: the mission and difficulty from the save's header (user, 29 Nov).
        heading(2, tr("Saved games"), 16)
        self.saves_tree = table(3, (("name", "Mission", 220), ("difficulty", "Difficulty", 130),
                                    ("modified", "Last saved", 150), ("size", "Size", 70)))
        self.saves_tree.bind("<Double-1>", lambda e: self.open_save_folder())
        tables.rowconfigure(3, weight=1)

    def _build_credits(self):
        """Credits (user, 27 Nov): what the port is built on, as in the README's "Credits and licences"."""
        body = self._plain_page("Credits")
        holder, inner, _ = self._scroll_area(body, "Credits")
        holder.pack(fill="both", expand=True)
        for title, text, url in CREDITS:
            row = tk.Frame(inner, bg=PANEL)
            row.pack(fill="x")
            line = tk.Frame(row, bg=PANEL)
            line.pack(fill="x", pady=10)
            if url:
                text_link(line, url.split("://", 1)[-1], lambda u=url: webbrowser.open(u)).pack(
                    side="right", anchor="n", padx=(24, 0))
            tk.Label(line, text=title, font=NAME_FONT, fg=FG, bg=PANEL, anchor="w").pack(fill="x")
            wrapping(tk.Label(line, text=tr(text), font=DESC_FONT, fg=DIM, bg=PANEL)).pack(fill="x", pady=(2, 0))
            tk.Frame(row, bg=line_colour(), height=1).pack(fill="x")
        wrapping(tk.Label(inner, text=tr("007: Quantum of Solace is a trademark of its owners. This project is not "
                                         "affiliated with or endorsed by Activision, Treyarch, MGM, Danjaq or "
                                         "Microsoft."), font=("Segoe UI", 8), fg=DIM, bg=PANEL)).pack(
            fill="x", pady=(16, 0))

    # rows -----------------------------------------------------------------
    def _group(self, parent):
        """A block of rows in a page that can be hidden as one (frame.grid_remove())."""
        frame = parent.place(tk.Frame(parent.frame, bg=PANEL))
        return Group(frame, parent.page)

    def _ratio_group(self, parent, wide):
        """A block of rows shown only with the 21:9 screen ratio (wide), or only with 16:9."""
        return self._group_when(parent, "screen_ratio", lambda ratio: (ratio == RATIOS[1]) == wide)

    def _group_when(self, parent, key, test):
        """A block of rows shown only while a setting (one that has its row already) passes the test."""
        group = self._group(parent)

        def shown(*_):
            try:
                if test(self.vars[key].get()):
                    group.frame.grid()
                else:
                    group.frame.grid_remove()
            except tk.TclError:  # the launcher was drawn again since
                pass
        self.vars[key].trace_add("write", shown)
        shown()
        return group

    def _output_choice(self, group, wide, desc=None):
        if wide:
            self._choice(group, "uw_resolution", "Output resolution", UW_RESOLUTIONS, desc=desc)
        else:
            self._choice(group, "resolution", "Output resolution", RESOLUTIONS, ["720p", "1080p", "1440p", "4K"],
                         desc=desc)

    def _render_choice(self, group, wide, desc=None):
        """One setting (the renderer's scale), shown as what it comes to at each screen ratio."""
        self._choice(group, "render_scale", "Render resolution (sharper, slower)", SCALES,
                     UW_SCALE_LABELS if wide else ["720p", "1080p", "1440p", "2160p"], desc=desc)

    def _section(self, group, text, remark=None):
        """A group's heading: small capitals over a line. remark: a sentence under it about the whole group."""
        frame = tk.Frame(group.frame, bg=PANEL)
        label = tk.Label(frame, text=tr(text).upper(), font=SECTION_FONT, fg=DIM, bg=PANEL, anchor="w")
        label.pack(fill="x", pady=(22 if group.next or group is not group.page else 6, 6))
        if remark:
            wrapping(tk.Label(frame, text=tr(remark), font=DESC_FONT, fg=DIM, bg=PANEL)).pack(fill="x", pady=(0, 6))
        tk.Frame(frame, bg=line_colour(), height=1).pack(fill="x")
        group.place(frame)
        item = {"frame": frame, "section": True, "text": f"{tr(text)} {text}".lower(), "visible": []}
        group.page.items.append(item)
        group.page.section = item
        # The gyro heading's text changes with the input device (_input_device_changed).
        label.set_text = lambda t: label.configure(text=t.upper())
        return label

    def _remark(self, group, text):
        """A sentence on its own about the page or the row above it (hidden while searching)."""
        label = wrapping(tk.Label(group.frame, text=tr(text), font=DESC_FONT, fg=ACCENT_HOVER, bg=PANEL))
        group.place(label, pady=(10, 4))
        group.page.items.append({"frame": label, "remark": True, "text": ""})

    def _row(self, group, name, desc=None, key=None):
        """A setting's row: its name and description on the left, its control (row.ctl) on the right, a line under
        it. row.extra() is a frame under both for longer contents (the DLC packs, an update)."""
        row = tk.Frame(group.frame, bg=PANEL)
        line = tk.Frame(row, bg=PANEL)
        line.pack(fill="x", pady=10)
        ctl = tk.Frame(line, bg=PANEL)
        ctl.pack(side="right", padx=(24, 0))
        text = tk.Frame(line, bg=PANEL)
        text.pack(side="left", fill="x", expand=True)
        name_text = tr(name)
        tk.Label(text, text=name_text, font=NAME_FONT, fg=FG, bg=PANEL, anchor="w", justify="left").pack(fill="x")
        desc_text = tr(desc) if desc else ""
        desc_label = None
        if desc:
            desc_label = wrapping(tk.Label(text, text=desc_text, font=DESC_FONT, fg=DIM, bg=PANEL))
            desc_label.pack(fill="x", pady=(2, 0))
        separator = tk.Frame(row, bg=line_colour(), height=1)
        separator.pack(side="bottom", fill="x")
        group.place(row)
        holder = types.SimpleNamespace(frame=row, ctl=ctl, text=text)

        def fit():
            # Once the control is made: the description wraps in the room the row leaves beside it.
            try:
                room = max(220, ROW_WIDTH - ctl.winfo_reqwidth() - 24)
                text.wrap = room
                if desc_label is not None:
                    desc_label.configure(wraplength=room)
            except tk.TclError:
                pass
        self.after_idle(fit)

        def extra():
            frame = tk.Frame(row, bg=PANEL)
            frame.pack(fill="x", pady=(0, 10), before=separator)
            return frame
        holder.extra = extra
        words = " ".join({name_text, str(getattr(name_text, "english", name)), desc_text,
                          str(getattr(desc_text, "english", desc or ""))}).lower()
        if group.page.section is not None:  # "multiplayer frame rate" finds Frame rate under Multiplayer
            words += " " + group.page.section["text"]
        group.page.items.append({"frame": row, "text": words, "section_item": group.page.section})
        if key:
            self.name_cells[key] = text
            group.page.keys.append(key)
        return holder

    def _buttons_in(self, row, buttons):
        for i, (text, cmd) in enumerate(buttons):
            PillButton(row.ctl, text, cmd, PANEL).pack(side="left", padx=(0 if i == 0 else 8, 0))

    def _entry(self, row, key, value):
        v = self.vars[key] = tk.StringVar(value=value)
        frame = tk.Frame(row.ctl, bg=field_colour(), padx=10, pady=7, highlightthickness=1,
                         highlightbackground=field_colour(), highlightcolor=ACCENT_HOVER)
        entry = tk.Entry(frame, textvariable=v, width=26, font=CONTROL_FONT, bg=field_colour(), fg=FG, bd=0,
                         relief="flat", insertbackground=FG, highlightthickness=0)
        entry.pack(fill="x")
        entry.bind("<FocusIn>", lambda _e: frame.configure(highlightbackground=ACCENT_HOVER))
        entry.bind("<FocusOut>", lambda _e: frame.configure(highlightbackground=field_colour()))
        frame.pack()
        return entry

    def _choice(self, group, key, text, values, labels=None, desc=None, listed=False):
        """A settings row choosing one of a few values: side by side when they're short, else a drop-down. labels:
        shorter words than the saved values (which stay as they were, so existing settings keep working)."""
        values = list(values)
        labels = [tr_label(x) for x in (labels or values)]
        fresh = key not in self.vars  # a second control for a setting (Play's quick settings) shares its variable
        if fresh:
            self.vars[key] = tk.StringVar(value=self.s[key] if self.s[key] in values else DEFAULTS[key])
        v = self.vars[key]
        row = self._row(group, text, desc, key if fresh else None)
        current = lambda: values.index(v.get()) if v.get() in values else 0
        choose = lambda i: v.set(values[i])
        if not listed and len(labels) <= 4 and sum(len(x) for x in labels) <= SEGMENT_CHARS:
            Segmented(row.ctl, PANEL, labels, current, choose, v).pack()
        else:
            combo = Dropdown(row.ctl, PANEL, labels, current, choose, v)
            combo.pack()
            if fresh:
                self.combos[key] = combo
                self.combo_values[key] = values

    def _toggle(self, group, key, text, desc=None, invert=False):
        fresh = key not in self.vars
        if fresh:
            self.vars[key] = tk.BooleanVar(value=self.s[key])
        v = self.vars[key]
        row = self._row(group, text, desc, key if fresh else None)
        Switch(row.ctl, v, PANEL, invert=invert).pack()

    def _slider(self, group, key, text, lo, hi, step, desc=None):
        fresh = key not in self.vars
        if fresh:
            self.vars[key] = tk.IntVar(value=int(self.s[key]))
        v = self.vars[key]
        row = self._row(group, text, desc, key if fresh else None)
        unit = "°" if "degrees" in text else "%" if "(%)" in text else ""
        self._slide_bar(row.ctl, v, lo, hi, step, unit).pack()

    def _slide_bar(self, parent, v, lo, hi, step, unit=""):
        """A slider: a thin trough, copper up to a round copper knob, the value on the right. Click or drag anywhere
        on it; Left/Right (and the wheel) move one step when it has the keyboard."""
        holder = tk.Frame(parent, bg=PANEL)
        bar = tk.Canvas(holder, height=24, width=180, bg=PANEL, highlightthickness=1, highlightbackground=PANEL,
                        highlightcolor=ACCENT_HOVER, cursor="hand2", takefocus=1)
        bar.pack(side="left")
        value = tk.Label(holder, font=("Segoe UI Semibold", 10), fg=FG, bg=PANEL, width=5, anchor="e")
        value.pack(side="left", padx=(6, 0))
        pad = 9

        def clamp(x):
            x = lo + round((x - lo) / step) * step
            return max(lo, min(hi, x))

        def draw(*_):
            try:
                cur = clamp(int(v.get()))
            except (tk.TclError, ValueError):
                cur = lo
            w = max(bar.winfo_width() - 2, 40)
            x0, x1, y = pad, w - pad, 12
            x = x0 + (x1 - x0) * (cur - lo) / (hi - lo) if hi > lo else x0
            bar.delete("all")
            round_rect(bar, x0, y - 2, x1, y + 2, 2, fill=TRACK_OFF, outline="")
            round_rect(bar, x0, y - 2, x, y + 2, 2, fill=ACCENT, outline="")
            bar.create_oval(x - 8, y - 8, x + 8, y + 8, fill=ACCENT, outline=KNOB, width=2)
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
        bar.bind("<Configure>", draw)
        v.trace_add("write", draw)
        draw()
        return holder

    # search, saving -------------------------------------------------------
    def _search_box(self, parent):
        frame = tk.Frame(parent, bg=field_colour(), padx=12, pady=8, highlightthickness=1,
                         highlightbackground=field_colour(), highlightcolor=ACCENT_HOVER)
        glass = tk.Canvas(frame, width=15, height=15, bg=field_colour(), highlightthickness=0)
        glass.create_oval(1, 1, 11, 11, outline=DIM, width=1.6)
        glass.create_line(10, 10, 14, 14, fill=DIM, width=1.6, capstyle="round")
        glass.pack(side="left", padx=(0, 10))
        self.search = tk.StringVar()
        entry = tk.Entry(frame, textvariable=self.search, font=("Segoe UI", 10), bg=field_colour(), fg=FG, bd=0,
                         relief="flat", insertbackground=FG, highlightthickness=0)
        entry.pack(side="left", fill="x", expand=True)
        hint = tk.Label(frame, text=tr("Find a setting…"), font=("Segoe UI", 10), fg=DIM, bg=field_colour())

        def placeholder(*_):
            if self.search.get() or entry is entry.focus_get():
                hint.place_forget()
            else:
                hint.place(in_=entry, x=0, rely=0.5, anchor="w")
        entry.bind("<FocusIn>", lambda _e: (frame.configure(highlightbackground=ACCENT_HOVER), placeholder()))
        entry.bind("<FocusOut>", lambda _e: (frame.configure(highlightbackground=field_colour()), placeholder()))
        entry.bind("<Escape>", lambda _e: self.search.set(""))
        hint.bind("<Button-1>", lambda _e: entry.focus_set())
        self.search.trace_add("write", lambda *_: (placeholder(), self._filter()))
        self.after_idle(placeholder)
        return frame

    def _filter(self):
        """Shows only the rows whose name or description has the search's words, on every settings tab; each tab's
        name says how many it has, and a tab without any is skipped to one with some."""
        words = self.search.get().lower().split()
        counts = {}
        for name, page in self.settings_pages.items():
            n = 0
            for item in page.items:
                if item.get("section"):
                    item["visible"] = []
                    continue
                shown = not item.get("remark") if words else True
                if not item.get("remark"):
                    shown = all(w in item["text"] for w in words)
                    if shown:
                        n += 1
                        if item.get("section_item") is not None:
                            item["section_item"]["visible"].append(item)
                if shown:
                    item["frame"].grid()
                else:
                    item["frame"].grid_remove()
            for item in page.items:
                if item.get("section"):
                    if not words or item["visible"]:
                        item["frame"].grid()
                    else:
                        item["frame"].grid_remove()
            counts[name] = n
            page.canvas.yview_moveto(0)
        for name, label in self.tab_labels.items():
            label.set_count(counts[name] if words else None)
        if words and not counts.get(self.settings_tab):
            best = next((n for n in SETTINGS_TABS if counts.get(n)), None)
            if best:
                self.show_tab(best)
        if words and not any(counts.values()):
            self.no_results.configure(text=tr("No settings match “{query}”.", query=self.search.get().strip()))
            self.no_results.place(in_=self.settings_area, x=0, y=16)
        else:
            self.no_results.place_forget()

    def _autosave(self):
        if self._save_pending:
            self.after_cancel(self._save_pending)
        self._show_saved(False)
        self._save_pending = self.after(500, self._save_now)

    def _save_now(self):
        self._save_pending = None
        try:
            save_settings(self.collect())
        except OSError as e:
            self.status.set(tr("Couldn't save the settings: {error}", error=e))
            return
        self.saved = self._snapshot()
        self._show_saved(True)

    def _show_saved(self, saved):
        try:
            self.saved_dot.delete("all")
            self.saved_dot.create_oval(1, 1, 8, 8, fill=ready_colour() if saved else EDGE, outline="")
            self.saved_text.configure(text=tr("Saved") if saved else tr("Saving…"))
        except (tk.TclError, AttributeError):
            pass

    def reset_tab(self):
        """↺ Reset tab: the open settings tab's settings back to their defaults (asked first)."""
        page = self.settings_pages[self.settings_tab]
        if not messagebox.askyesno(tr("Reset tab"), tr("Put the {tab} settings back to their defaults?",
                                                        tab=tr(self.settings_tab))):
            return
        for key in page.keys:
            if key in self.vars and key in DEFAULTS and key not in ("launcher_language", "dlc_folder"):
                self.vars[key].set(DEFAULTS[key])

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
                label = wrapping(tk.Label(cell, font=("Segoe UI", 8, "bold"), fg=ACCENT_HOVER, bg=PANEL),
                                 getattr(cell, "wrap", 400))
                self.override_labels[key] = label
            label.configure(text=text)
            label.pack(fill="x", pady=(2, 0))

    def use_launcher_settings(self):
        FORCE_ALL["on"] = True
        self.refresh_overrides()
        self.status.set(tr("At the next Play, all of the launcher's settings go into qos.toml and qosmp.toml, replacing "
                           "settings changed there or in the game's debug menu."))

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
            self.s["open_page"] = self.open_page
            self.after_idle(self.on_language, self.collect(), self.saved)

    def _set_dark_mode(self, dark):
        self.s["dark_mode"] = dark
        try:
            stored = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            stored = dict(DEFAULTS)
        stored["dark_mode"] = dark
        stored["layout"] = 2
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
            self.s["open_page"] = self.open_page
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
                     ).grid(row=r, column=c, sticky="w", padx=(0, 10), pady=3)
            tk.Label(frame, text=tr(action), font=("Segoe UI", 9), fg=DIM, bg=PANEL, anchor="w"
                     ).grid(row=r, column=c + 1, sticky="w", padx=(0, 28), pady=3)

    def _pad_table(self, frame):
        """The controller map with both controllers' names side by side (user, 13 Dec: the PlayStation names had
        gone, shown only with PlayStation picked): Xbox, PlayStation, what it does."""
        frame.columnconfigure(2, weight=1)
        for col, head in enumerate(("XBOX", "PLAYSTATION")):
            tk.Label(frame, text=head, font=SECTION_FONT, fg=DIM, bg=PANEL, anchor="w").grid(
                row=0, column=col, sticky="w", padx=(0, 28), pady=(0, 4))
        for r, (xbox, ps, action) in enumerate(PAD_MAP, start=1):
            for col, (text, font, colour) in enumerate(((tr(xbox), ("Segoe UI", 9, "bold"), FG),
                                                        (tr(ps), ("Segoe UI", 9, "bold"), FG),
                                                        (tr(action), ("Segoe UI", 9), DIM))):
                tk.Label(frame, text=text, font=font, fg=colour, bg=PANEL, anchor="w").grid(
                    row=r, column=col, sticky="w", padx=(0, 28), pady=3)

    def _input_device_changed(self):
        device = self.vars["input_device"].get()
        # Auto has both the controllers and the keyboard and mouse (14 Dec), so both their settings.
        shown = {"Auto": self.pad_settings + self.kbm_settings, "Keyboard and mouse": self.kbm_settings}.get(
            device, self.pad_settings)
        hidden = [f for f in self.pad_settings + self.kbm_settings if f not in shown]
        for frame in hidden:
            frame.grid_remove()
        for frame in shown:
            frame.grid()
        # Gyro aiming: PlayStation pads only (user, 13 Dec): hidden for Xbox, labelled "PS only" under Auto.
        if device == "Xbox controller":
            self.gyro_block.grid_remove()
        else:
            self.gyro_block.grid()
            self.gyro_heading.set_text(tr("Gyro aiming (PS only)") if device == "Auto" else tr("Gyro aiming"))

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
        """An update: the sidebar's version box says so (it opens Game Setup), and Game Setup's Updates row and the
        Play page show the new version, Download and update and What's new."""
        if self._update_shown:
            return
        self._update_shown = True
        version = tag.lstrip("vV")
        if self.idle_status == tr("Ready to play"):
            self.idle_status = tr("{version} available (you have {current})", version=version, current=VERSION)
            if self.status.get() == tr("Ready to play"):
                self.status.set(self.idle_status)
        self.update_link.configure(text=tr("Update available") + f": {version}", font=("Segoe UI", 9, "bold"))
        self.update_link.bind("<Button-1>", lambda _e: self.show_tab("Game Setup"))
        for row, bg in ((self.update_row, PANEL), (self.play_update, PANEL)):
            for child in row.winfo_children():
                child.destroy()
            card = tk.Frame(row, bg=BG, padx=16, pady=12)
            card.pack(fill="x")
            tk.Label(card, text=tr("{version} available (you have {current})", version=version, current=VERSION),
                     font=("Segoe UI Semibold", 10), fg=ACCENT_HOVER, bg=BG).pack(side="left")
            text_link(card, tr("What's new"), lambda: webbrowser.open(url), bg=BG).pack(side="right")
            if exe_url:
                PillButton(card, tr("Download and update"), lambda: self.download_update(version, exe_url), BG,
                           style="accent", font=("Segoe UI Semibold", 9), padx=12, pady=5).pack(side="right",
                                                                                               padx=(0, 14))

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

    def _open_folder(self, folder):
        try:
            open_path(folder)
        except OSError as e:
            messagebox.showerror(tr("Game folder"), tr("Couldn't open {folder}: {error}", folder=folder, error=e))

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

    # Import PS3 save... (user, 20 Dec): a player's progress from the PS3 game (RPCS3 or a console) replaces the
    # profile's; the checkpoint can't come along (installer/ps3_save.py says why). The PS3's save data system key isn't
    # shipped: the player types it in, and it isn't kept (the launcher's settings go into crash reports).
    PS3_ERRORS = {
        "no_pfd": "There's no PS3 save in {folder}: choose GPAD0_SP.PRF or PARAM.PFD in the game's save folder (in "
                  "RPCS3: dev_hdd0\\home\\00000001\\savedata\\BLUS30198-AUTO- or similar), or a .zip of that "
                  "folder.",
        "several": "That folder has several saves of the game ({folders}): choose one of them.",
        "not_pfd": "PARAM.PFD in that folder isn't a PS3 save's.",
        "missing": "The save has no {file}: it isn't a Quantum of Solace save, or it's incomplete.",
        "not_this_game": "{file} doesn't match the save's PARAM.PFD: the save is from another game, or damaged.",
        "wrong_key": "That key didn't decrypt the save: check the PS3 save data key.",
        "need_key": "The save is encrypted: it takes the PS3 save data key.",
        "read": "Couldn't read the save: {error}",
    }

    def import_ps3_save(self):
        title = tr("Import PS3 save")
        if game_running(self.info):
            messagebox.showerror(title, tr("Close the game first: it's still running."))
            return
        # A file picker, so a .zip of the save can be picked too; in a save folder, any of its files stands for it.
        path = filedialog.askopenfilename(title=tr("Choose the PS3 save: GPAD0_SP.PRF or PARAM.PFD, or a .zip of it"),
                                          filetypes=[(tr("PS3 save"), "GPAD0_SP.PRF PARAM.PFD *.zip"),
                                                     (tr("All files"), "*.*")])
        if not path:
            return
        try:
            # A wrong pick is told before the key is asked for, and the key only for an encrypted save: RPCS3's can
            # be unencrypted (user, 22 Dec).
            encrypted = ps3_save.needs_key(path)
        except ps3_save.ImportError_ as e:
            messagebox.showerror(title, tr(self.PS3_ERRORS[e.reason], **e.fields))
            return
        key = None
        if encrypted:
            key = self._ask_ps3_key(title)
            if key is None:
                return
        try:
            folder, files = ps3_save.read_ps3_profile(path, key)
        except ps3_save.ImportError_ as e:
            messagebox.showerror(title, tr(self.PS3_ERRORS[e.reason], **e.fields))
            return
        if not messagebox.askyesno(title, tr("Replace your profile with the PS3 save's? The profile holds your "
                                             "finished missions, difficulty progress and settings; your saved "
                                             "checkpoints stay as they are.\n\nYour current saves are backed up "
                                             "first, so you can go back to them.")):
            return
        root = user_data_dir(self.info)
        before = None
        try:
            if has_saves(self.info):
                before = backup_saves(self.info, "_before-ps3-import")
            ps3_save.install_profile(files, root, folder)  # its record labels the profile on this tab
        except OSError as e:
            messagebox.showerror(title, tr("Couldn't import the save: {error}", error=e))
            return
        self.refresh_saves()
        messagebox.showinfo(title, tr("Imported your progress from {folder}: finished missions, difficulty and "
                                      "settings.\n\nYour checkpoint can't come over from the PS3 (its game scripts "
                                      "are a different build), so start your current mission again from Mission "
                                      "Select.", folder=folder) + (
            "\n\n" + tr("Your saves from before are in {backup}.", backup=before) if before else ""))

    def _ask_ps3_key(self, title):
        """The PS3 save data key, typed or pasted into a small window. Returns 16 bytes, or None if cancelled."""
        win = tk.Toplevel(self)
        win.title(title)
        win.configure(bg=PANEL)
        win.resizable(False, False)
        win.transient(self.winfo_toplevel())
        box = tk.Frame(win, bg=PANEL, padx=20, pady=16)
        box.pack(fill="both", expand=True)
        tk.Label(box, text=tr("PS3 saves are encrypted. Decrypting one takes the PS3's save data key, which this "
                              "launcher doesn't include: enter it here (32 hexadecimal digits). It isn't stored."),
                 font=CONTROL_FONT, fg=FG, bg=PANEL, wraplength=420, justify="left").pack(anchor="w")
        tk.Label(box, text=tr("Or download pfd_util.c from Apollo Save Tool's source, or the whole source as a .zip, "
                              "and choose it with Browse: the key is read from it."), font=CONTROL_FONT, fg=DIM, bg=PANEL, wraplength=420,
                 justify="left").pack(anchor="w", pady=(6, 0))
        link = tk.Label(box, text=ps3_save.APOLLO_SOURCE_URL, font=CONTROL_FONT, fg=ACCENT, bg=PANEL, cursor="hand2",
                        wraplength=420, justify="left")
        link.pack(anchor="w")
        link.bind("<Button-1>", lambda _e: webbrowser.open(ps3_save.APOLLO_SOURCE_URL))
        value = tk.StringVar()
        frame = tk.Frame(box, bg=field_colour(), padx=10, pady=7, highlightthickness=1,
                         highlightbackground=ACCENT_HOVER, highlightcolor=ACCENT_HOVER)
        frame.pack(fill="x", pady=(12, 0))
        entry = tk.Entry(frame, textvariable=value, width=44, font=("Consolas", 10), bg=field_colour(), fg=FG, bd=0,
                         relief="flat", insertbackground=FG, highlightthickness=0)
        entry.pack(fill="x")
        error = tk.Label(box, text="", font=CONTROL_FONT, fg=DIM, bg=PANEL)
        error.pack(anchor="w", pady=(6, 0))
        result = [None]

        def ok(_=None):
            key = ps3_save.parse_key(value.get())
            if key is None:
                error.configure(text=tr("That isn't 32 hexadecimal digits."))
                return
            result[0] = key
            win.destroy()

        def browse():
            path = filedialog.askopenfilename(parent=win, title=tr("Choose Apollo's pfd_util.c, or a .zip with it"),
                                              filetypes=[(tr("pfd_util.c or a .zip"), "pfd_util.c *.zip"),
                                                         (tr("All files"), "*.*")])
            if not path:
                return
            try:
                key = ps3_save.key_from_file(path)
            except OSError as e:
                error.configure(text=tr("Couldn't read {file}: {error}", file=Path(path).name, error=e))
                return
            if key is None:
                error.configure(text=tr("{file} doesn't have the key: choose Apollo's source/pfd_util.c.",
                                        file=Path(path).name))
                return
            value.set(key.hex().upper())
            error.configure(text=tr("Key read from {file}.", file=Path(path).name))

        buttons = tk.Frame(box, bg=PANEL)
        buttons.pack(fill="x", pady=(10, 0))
        PillButton(buttons, tr("Browse..."), browse, PANEL).pack(side="left")
        PillButton(buttons, tr("Cancel"), win.destroy, PANEL).pack(side="right")
        PillButton(buttons, tr("Import"), ok, PANEL, style="accent").pack(side="right", padx=(0, 8))
        win.bind("<Return>", ok)
        win.bind("<Escape>", lambda _e: win.destroy())
        entry.focus_set()
        win.grab_set()
        self.wait_window(win)
        return result[0]

    def refresh_saves(self):
        root = user_data_dir(self.info)
        self.saves_tree.delete(*self.saves_tree.get_children())
        self.save_paths = {}
        saves = list_saves(root)
        profile = read_profile(root)
        imported = ps3_save.imported_from(root, profile["path"].parent) if profile else None
        self.profile_tree.delete(*self.profile_tree.get_children())
        self.profile_path = profile["path"].parent if profile else None
        if profile:
            done = sum(b is not None for b in profile["best"])
            name = tr("From the PS3 save {save}", save=imported["save"]) if imported else tr("This game's")
            self.profile_tree.insert("", "end", values=(
                name, tr("{n} of {total}", n=done, total=len(CHAPTERS)), self._saved_at(profile),
                tr("{n} KB", n=f"{max(profile['size'] / 1024, 1):.0f}")))
        else:
            self.profile_tree.insert("", "end", values=(tr("None yet: it's made when you first play"), "", "", ""))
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
        """Where single player carries on: the newest save's mission and difficulty, in the footer and on Play."""
        if saves is None:
            saves = list_saves(user_data_dir(self.info))
        save = next((x for x in saves if x["header"]), None)
        if not save:
            self.last_save_label.configure(text="")
            self.play_save.configure(text=tr("No saved games yet. ").strip())
            self.play_save_date.configure(text="")
            return
        parts = [self._mission(save)]
        if save["header"].get("difficulty"):
            parts.append(tr(save["header"]["difficulty"]))
        t = time.localtime(save["modified"])
        self.last_save_label.configure(text=tr("Last save: {mission}", mission=" · ".join(parts + [self._date(t)])))
        self.play_save.configure(text=" · ".join(parts))
        self.play_save_date.configure(text=self._saved_at(save))

    @staticmethod
    def _date(t):
        months = tr("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec").split()
        return f"{t.tm_mday} {months[t.tm_mon - 1]} {t.tm_year}"

    def open_profile_folder(self):
        if getattr(self, "profile_path", None):
            try:
                open_path(self.profile_path)
            except OSError as e:
                messagebox.showerror(tr("Saves"), tr("Couldn't open the folder: {error}", error=e))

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
        """Saves the settings now (they're saved half a second after each change anyway)."""
        if self._save_pending:
            self.after_cancel(self._save_pending)
        self._save_now()

    def _snapshot(self) -> str:
        return json.dumps({k: v for k, v in self.collect().items() if k not in ("tab", "open_page")}, sort_keys=True,
                          default=str)

    def unsaved(self) -> bool:
        return self._snapshot() != getattr(self, "saved", None)

    def confirm_close(self) -> bool:
        """Closing: a change still waiting for its save is saved first (nothing to ask since 13 Dec)."""
        if self.unsaved():
            try:
                self.save()
            except tk.TclError:
                pass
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
        self.root = make_root(APP_NAME, hide_title_text=True)  # the sidebar has the name
        # A fixed size: the settings tabs scroll instead (user, 25 Nov).
        height = min(780, self.root.winfo_screenheight() - 80)
        self.root.geometry(f"1000x{height}")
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
        # Brought to the front once it's drawn: started from a console, Windows can leave it behind other windows.
        def front():
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(300, lambda: self.root.attributes("-topmost", False))
            self.root.focus_force()
        self.root.after(200, front)
        self.root.mainloop()


if __name__ == "__main__":
    Launcher().run()
