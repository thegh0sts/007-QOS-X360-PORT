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
import sys
import threading
import time
import types
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import font as tkfont

import editions
import launcher_text
import launcher_ui as ui
import problem_report
import ps3_save
import xex_achievements
from launcher_text import tr, tr_label
from qos_installer import (APP_NAME, IS_WINDOWS, LAUNCHER_HOME, InstallView, clean_env, data_home, desktop_dir, exe_name,
                           hardware_summary, install_info_path, launcher_beside, make_root, make_shortcut, open_path,
                           plugin_glob, shortcut_state, start_game, style_title_bar, supported_editions)

VERSION = "0.6.2-test1"
# The last launcher version that changed the game itself: installs built before it are asked to rebuild.
GAME_VERSION = "0.6.2-test1"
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
    ("Inter", "The typeface of the FPS overlay and the achievement pop-ups. SIL Open Font License.",
     "https://rsms.me/inter"),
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
RESOLUTION_LABELS = ["720p", "1080p", "1440p", "4K"]
RES_FLAG = {"1080p": "1080p", "1440p": "1440p", "4K": "4k"}
RES_SIZE = {"Original (720p)": (1280, 720), "1080p": (1920, 1080), "1440p": (2560, 1440), "4K": (3840, 2160)}
# Screen ratio (user, 28 Nov / 23 Dec): 21:9 has its own output resolutions (src/widescreen.cpp and mp/src/widescreen.cpp,
# --screen_ratio: the game draws 1280x540 or so and sees more at the sides).
RATIOS = ["16:9", "21:9"]
UW_RESOLUTIONS = ["2560×1080", "3440×1440", "3840×1600"]
UW_SIZE = {"2560×1080": (2560, 1080), "3440×1440": (3440, 1440), "3840×1600": (3840, 1600)}
# Render resolution: the size the native renderer draws at (BOTS_GFX_RENDER_SCALE); the game itself draws 1280x720.
# 1.5x (1920x1080) checked in this game on 2026-11-29: no problems (in Eat Lead, where this launcher came from, effects
# that work from exact pixel positions broke at 1.5x; 007's don't).
# 480p (27 Dec): for slow graphics (an Intel laptop's, limited by its GPU at 720p); the present pass scales it to 720p,
# the upscaler (or the window) from there.
SCALES = ["853×480", "1280×720 (original)", "1920×1080", "2560×1440", "3840×2160 (demanding)"]
SCALE_LABELS = ["480p", "720p", "1080p", "1440p", "4K"]
SCALE_FACTOR = {SCALES[0]: 2 / 3, SCALES[1]: 1, SCALES[2]: 1.5, SCALES[3]: 2, SCALES[4]: 3}
UW_SCALE_LABELS = ["360p", "540p", "810p", "1080p", "1620p"]  # the same factors of the 540 lines the game draws at 21:9
# SMAA 1x (native 0121, BOTS_GFX_SMAA): smoother edges than no AA without FXAA's blur (A/B 29 Nov).
AA = ["Off", "SMAA", "FXAA"]  # "FXAA (strong)" dropped in 0.2.5 (saved choice becomes FXAA)
# How the picture is scaled to the window (the runtime presenter's --present_effect, Vulkan and D3D12 alike): AMD
# FidelityFX FSR 1 (EASU upscaling + RCAS sharpening) or CAS (sharpening). Spatial only: FSR 2/3 need motion vectors,
# which the native renderer doesn't make.
UPSCALING = ["Bilinear (original)", "AMD FSR 1", "AMD CAS (sharpen only)"]
UPSCALING_LABELS = ["Bilinear", "FSR 1", "CAS"]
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

# How multiplayer finds other players (user, 24 Dec: one of these, both could be filled in before).
CONNECTIONS = ["Local network", "Host addresses", "Xbox LIVE server"]
# Bots in the multiplayer matches you host (mp/src/bots.cpp; user, 25 Dec): a number of them, or as many as fill the match
# (12 less the people there), or so many on your team and so many against you (--mp_bots_with, --mp_bots_against). And how
# good they are: --mp_bots_skill's numbers; those on your team can have their own (--mp_bots_skill_with, -1: the same).
BOTS = ["Off", "Fixed number", "Fill the match", "Choose teams"]
MOST_BOTS = 11  # a match holds 12
BOT_SKILLS = ["Easy", "Normal", "Hard", "Mixed", "Adapts to you"]
BOT_SKILL = {"Mixed": 0, "Easy": 1, "Normal": 2, "Hard": 3, "Adapts to you": 4}
BOT_SKILLS_WITH = ["Same", "Easy", "Normal", "Hard", "Mixed"]
# Quality presets (user, 28 Dec), the tiles over the Display tab: name -> the settings it sets. Any other mix of these is
# CUSTOM. Original is the defaults below. Quality's render resolution is the screen's own (quality_scale). Only the one
# for built-in graphics sets the frame rate (_pick_preset gives the player's own back afterwards); its values come from the
# logs of an Intel laptop (GitHub issue 13). V-sync, field of view and multiplayer aren't part of them.
BUILT_IN = "Built-in graphics"
CUSTOM = "Custom"
PRESETS = {
    BUILT_IN: {"render_scale": SCALES[1], "upscaling": UPSCALING[1], "game_msaa": False, "aa": "Off",
               "texture_filtering": TEXTURE_FILTERING[0], "detail_distance": DETAIL_DISTANCE[0], "fps": "40"},
    "Original": {"render_scale": SCALES[1], "upscaling": UPSCALING[0], "game_msaa": True, "aa": "Off",
                 "texture_filtering": TEXTURE_FILTERING[0], "detail_distance": DETAIL_DISTANCE[0]},
    "Balanced": {"render_scale": SCALES[2], "upscaling": UPSCALING[1], "game_msaa": True, "aa": "SMAA",
                 "texture_filtering": TEXTURE_FILTERING[2], "detail_distance": DETAIL_DISTANCE[0]},
    "Quality": {"render_scale": None, "upscaling": UPSCALING[1], "game_msaa": True, "aa": "SMAA",
                "texture_filtering": TEXTURE_FILTERING[3], "detail_distance": DETAIL_DISTANCE[1]},
}
PRESET_WORDS = {
    BUILT_IN: "For laptops and handhelds without a separate graphics card.",
    "Original": "The picture as the game drew it in 2008.",
    "Balanced": "A sharper picture for most graphics cards.",
    "Quality": "The sharpest picture, at your screen's own resolution. For a strong graphics card.",
    CUSTOM: "Your own mix. Change any of a preset's settings below and it's kept here.",
}
PRESET_KEYS = ("render_scale", "upscaling", "game_msaa", "aa", "texture_filtering", "detail_distance", "fps")
DEFAULTS = {
    "display_mode": "Borderless",
    "screen_ratio": RATIOS[0],
    "resolution": "1080p",
    "uw_resolution": UW_RESOLUTIONS[0],  # 21:9's own, so switching back to 16:9 keeps the other choice
    # The original picture by default: render scales, FXAA and forced anisotropy aren't tested in this game yet.
    "render_scale": SCALES[1],
    "game_msaa": True,  # the game's own 2x MSAA on its 3D view (native 0128)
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
    "vsync": False,  # off: the least delay
    # Quality presets: the player's own mix, for Custom; the frame rate before the preset for built-in graphics; and
    # what the last preset changed, [before, after] ("Was 1080p" under those settings).
    "custom_mix": {},
    "fps_before_preset": "",
    "before_preset": {},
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
    # Multiplayer (qosmp.exe, mp/): the profile's name in System Link games (the SDK's --user_gamertag, 15
    # characters at most) and its XUID, made once per install (load_settings): every player in a game needs their own.
    "gamertag": "Player",
    "xuid": "",
    "bots": BOTS[0],
    "bot_count": 7,
    "bots_with": 3,
    "bots_against": 6,
    "mp_bots_skill": BOT_SKILLS[1],
    "mp_bots_skill_with": BOT_SKILLS_WITH[0],
    # A folder with the game's DLC (STFS packages, e.g. the map pack): multiplayer installs what's new in it at its
    # start (mp/src/dlc_folder.cpp, --dlc_folder). Empty: none.
    "dlc_folder": "",
    # DLC packages (their file names) the player removed with the Multiplayer tab's Remove: multiplayer skips them and
    # deletes their installed copy at its next start (--dlc_removed). Add back takes a name off the list.
    "dlc_removed": [],
    # Multiplayer: hosts System Link also sends its game broadcasts to, for networks that drop them (a VPN such as
    # Tailscale, guest Wi-Fi): --netplay_peers, comma-separated. Empty: broadcasts only.
    "connection": CONNECTIONS[0],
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
    "cheat_auto_takedowns": False,
    "cheat_auto_lockpick": False,
    "cheat_auto_balance": False,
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
                        ("slow_motion", SLOW_MOTION), ("mp_bots_skill", BOT_SKILLS), ("bots", BOTS),
                        ("mp_bots_skill_with", BOT_SKILLS_WITH),
                        ("audio_buffer", AUDIO_BUFFER), ("speakers", SPEAKERS), ("display_mode", DISPLAY_MODES)):
        if s.get(key) not in values:
            s[key] = DEFAULTS[key]
    if not isinstance(stored, dict) or stored.get("connection") not in CONNECTIONS:  # 0.5.0: from what was filled in
        s["connection"] = CONNECTIONS[2] if str(s.get("live_server") or "").strip() else \
            CONNECTIONS[1] if str(s.get("host_addresses") or "").strip() else CONNECTIONS[0]
    if not isinstance(stored, dict) or "mp_fov" not in stored:  # 0.3.0: multiplayer's own, from the shared one
        s["mp_fov"] = s.get("fov", 65)
    for key, lo, hi in (("brightness", 50, 200), ("overlay_opacity", 50, 100), ("deadzone", 0, 40), ("fov", 65, 110), ("mp_fov", 65, 110),
                        ("bot_count", 1, MOST_BOTS), ("bots_with", 0, MOST_BOTS - 1), ("bots_against", 1, MOST_BOTS),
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
MP_ONLY_CVARS = ("live_server", "mp_bots", "mp_bots_fill", "mp_bots_with", "mp_bots_against", "mp_bots_skill",
                 "mp_bots_skill_with")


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


def check_shortcut(info):
    """Repairs the desktop shortcut: True when it was made, False when that failed, None when there's nothing to do.
    A broken one is made again. A missing one is made once per install: after the launcher has seen it there (or made
    it), a missing one was deleted by the player and stays away. What happened is kept in launcher.json, which an
    install or Locate install writes anew. If it can't be made right, that isn't tried at every start."""
    root = logs_dir(info)
    state = shortcut_state()
    known = info.get("shortcut")
    made = None
    if (state == "broken" and known != "failed") or (state == "missing" and known is None):
        target = launcher_beside(root)
        made = make_shortcut(root, target) and shortcut_state() == "ok"
    now = known if made is None and state != "ok" else "ok" if made or state == "ok" else "failed"
    if now != known:
        info["shortcut"] = now
        try:
            saved = json.loads(install_info_path().read_text(encoding="utf-8"))
            if saved.get("exe") == info["exe"]:
                saved["shortcut"] = now
                install_info_path().write_text(json.dumps(saved, indent=2), encoding="utf-8")
        except (OSError, ValueError, AttributeError):
            pass
    return made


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


def launcher_language(s, info):
    """The launcher's language: the game's (user, 6 and 24 Dec); English for one the launcher has no text for."""
    code = editions.language_code(game_language(s, info))
    return code if code in launcher_text.LANGUAGE_CODES else "en"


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


# A player's own PS3 save data key, once it has opened a save (user, 24 Dec: asked for once). In a file of its own: the
# settings go into crash reports, this never does, nor into a saves backup.
PS3_KEY_PATH = LAUNCHER_HOME / "ps3-save-key.txt"


def load_ps3_key():
    """The stored key's 16 bytes, or None."""
    try:
        return ps3_save.parse_key(PS3_KEY_PATH.read_text(encoding="ascii"))
    except (OSError, ValueError):
        return None


def has_ps3_key() -> bool:
    return load_ps3_key() is not None


def store_ps3_key(key):
    LAUNCHER_HOME.mkdir(parents=True, exist_ok=True)
    PS3_KEY_PATH.touch(mode=0o600)
    PS3_KEY_PATH.write_text(key.hex().upper(), encoding="ascii")


def forget_ps3_key():
    PS3_KEY_PATH.unlink(missing_ok=True)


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


# Settings whose value is the player's own: a report only says that they're filled in.
PRIVATE_SETTINGS = ("gamertag", "host_addresses", "live_server", "dlc_folder", "dlc_removed")
# Kept in the settings file but not a choice of the player's.
NOT_REPORTED = ("xuid", "dark_mode", "language")


def changed_settings(s) -> list:
    """"name: value" for every launcher setting that isn't at its default, by its name in settings.json."""
    out = []
    for key, default in DEFAULTS.items():
        value = s.get(key, default)
        if value == default or key in NOT_REPORTED:
            continue
        out.append(f"{key}: " + ("(set)" if key in PRIVATE_SETTINGS else str(value)))
    return out


def report_text(info, s, screen, kept=()) -> str:
    """What a bug report needs, short enough to paste into one (user, 24 Dec): the versions, the PC, the settings that
    were changed and the end of the last log. In English whatever the launcher's language, and without anything
    personal (problem_report.py's clean). kept: "name = value" for settings the game takes from qos.toml instead."""
    edition = install_edition(info)
    gpus = vulkan_gpus()
    used = game_gpu(s.get("gpu", "Auto"))
    card = f"{used[0]}, {used[1] / 2 ** 30:.0f} GB" if used else "no Vulkan graphics card found"
    others = [g for g in gpus if not used or g != used[0]]
    lines = [
        "007: Quantum of Solace - problem report",
        f"Launcher {VERSION}, game built with {built_version(info)}",
        f"Disc: {edition.name} (media ID {edition.media_id})" if edition else "Disc: unknown",
        f"Game language: {game_language(s, info)}",
        f"System: {problem_report.system_name()}",
        f"PC: {hardware_summary()}",
        f"Graphics: {card}" + (f" (also: {', '.join(others)})" if others else ""),
        "Screen: {} x {}".format(*screen) + (f", {monitor_count()} screens" if monitor_count() > 1 else ""),
    ]
    mismatch = exe_mismatch(info)
    if mismatch:
        lines.append(f"The game program isn't this install's: found {mismatch[0] or 'an unmarked build'}, "
                     f"expected {mismatch[1]}")
    lines += ["", "Changed settings:"] + ([f"- {x}" for x in changed_settings(s)] or ["- none"])
    if kept:
        lines += ["", "Taken from qos.toml instead of the launcher:"] + [f"- {x}" for x in kept]

    logs = [p for p in (logs_dir(info) / "game.log", logs_dir(info) / "game_mp.log") if p.is_file()]
    log = max(logs, key=lambda p: p.stat().st_mtime) if logs else None
    crashes = sorted((Path(info["exe"]).parent / "logs").glob("crash-*.txt"), key=lambda p: p.stat().st_mtime)
    # Only a crash of the session the log is from, not one from weeks ago.
    if crashes and (log is None or crashes[-1].stat().st_mtime > log.stat().st_mtime - 600):
        crash = [x[:problem_report.LINE_LENGTH] for x in problem_report.read_end(crashes[-1])[:40]]
        lines += ["", "Crash:", "```"] + crash + ["```"]
    if log is None:
        lines += ["", "No log: the game hasn't been started from the launcher yet."]
    else:
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(log.stat().st_mtime))
        lines += ["", f"End of {log.name}, {when}:", "```"] + problem_report.log_head(log) + ["..."] + \
            problem_report.log_end(log) + ["```"]
    folders = [info.get("root"), info.get("exe"), Path(info["exe"]).parent, info.get("game"), info.get("mp_exe"),
               user_data_dir(info), documents_dir(), desktop_dir(), LAUNCHER_HOME, Path.home(), s.get("dlc_folder"),
               s.get("last_source")]
    names = [s.get("gamertag") if s.get("gamertag") != DEFAULTS["gamertag"] else ""]
    names += re.split(r"[,\s]+", str(s.get("host_addresses") or ""))
    names.append(re.sub(r"^\w+://|[:/?].*$", "", str(s.get("live_server") or "")))  # its host
    return problem_report.clean("\n".join(lines), folders, names) + "\n"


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


def quality_scale(s):
    """The Quality preset's render resolution: the biggest that isn't bigger than the picture on the screen, and at
    least the game's own."""
    lines, own = output_size(s)[1], 540 if ultrawide(s) else 720
    return max((x for x in SCALES[1:] if own * SCALE_FACTOR[x] <= lines), key=SCALE_FACTOR.get, default=SCALES[1])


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
    for cheat in ("cheat_no_death", "cheat_god_mode", "cheat_infinite_ammo", "cheat_notarget",
                  "cheat_auto_takedowns", "cheat_auto_lockpick", "cheat_auto_balance", "cheat_noclip"):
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


def built_in_graphics(choice):
    """Whether the card the game will use (game_gpu) is the processor's own."""
    found = game_gpu(choice)
    return bool(found) and next((d[1] for d in _GPU_DETAILS if d[0] == found[0]), 0) == 1  # 1: an integrated GPU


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
        # shows the wider frame at its own shape.
        size = "{}x{}".format(*output_size(s))
        c["screen_ratio"] = size
        c["resolution"] = size if full else ""
        c["video_mode_width"], c["video_mode_height"] = 1920, 1080
    elif not full and s["resolution"] in RES_FLAG:
        c["video_mode_width"], c["video_mode_height"] = RES_SIZE[s["resolution"]]
    else:
        c["video_mode_width"], c["video_mode_height"] = 1280, 720  # the runtime's defaults
    c["window_width"], c["window_height"] = (0, 0) if full else window_size(s, screen)
    # Frame rate (src/fps_unlock.cpp: com_maxfps) and the field of view (src/fov.cpp: cg_fov).
    c["frame_rate"] = FPS_RATE[s["fps"]]
    c["mp_frame_rate"] = FPS_RATE.get(s.get("mp_fps"), 60)  # multiplayer's own (mp/src/frame_rate_fov.cpp)
    # V-sync is how the picture reaches the screen: on leaves out the present modes that tear (mailbox, or FIFO where
    # the driver has no mailbox). The runtime's own --vsync isn't it: that is a 60 Hz timer the game waits for, not
    # the screen's refresh. It never stopped tearing, and made a frame that took 17 ms wait until 33, so it stays off.
    vsync = bool(s.get("vsync", False))
    c["vsync"] = False
    c["vulkan_allow_present_mode_immediate"] = not vsync
    c["vulkan_allow_present_mode_fifo_relaxed"] = not vsync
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
    bots = s.get("bots", BOTS[0])
    with_you = int(s.get("bots_with", 3))
    against = min(int(s.get("bots_against", 6)), MOST_BOTS - with_you)  # a match holds 12, and one's you
    c["mp_bots"] = {BOTS[1]: int(s.get("bot_count", 7)), BOTS[2]: MOST_BOTS, BOTS[3]: with_you + against}.get(bots, 0)
    c["mp_bots_fill"] = bots == BOTS[2]
    c["mp_bots_with"] = with_you if bots == BOTS[3] else -1
    c["mp_bots_against"] = against if bots == BOTS[3] else 0
    c["mp_bots_skill"] = BOT_SKILL.get(s.get("mp_bots_skill"), 2)
    c["mp_bots_skill_with"] = BOT_SKILL.get(s.get("mp_bots_skill_with"), -1)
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
    # Multiplayer's connection: only the chosen one's address goes to the game.
    c["netplay_peers"] = clean_host_addresses(s.get("host_addresses")) if s.get("connection") == CONNECTIONS[1] else ""
    c["live_server"] = clean_live_server(s.get("live_server")) if s.get("connection") == CONNECTIONS[2] else ""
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
_VSYNC_CVARS = ("vsync", "vulkan_allow_present_mode_immediate", "vulkan_allow_present_mode_fifo_relaxed")
_BOT_CVARS = ("mp_bots", "mp_bots_fill", "mp_bots_with", "mp_bots_against")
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
    "bots": _BOT_CVARS,
    "bot_count": ("mp_bots",),
    "bots_with": _BOT_CVARS,
    "bots_against": _BOT_CVARS,
    "mp_bots_skill_with": ("mp_bots_skill_with",),
    "mp_bots_skill": ("mp_bots_skill",),
    "vsync": _VSYNC_CVARS,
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
    "connection": ("netplay_peers", "live_server"),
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
    _VSYNC_CVARS,
    _BOT_CVARS,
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
    env["BOTS_GFX_MSAA_OFF"] = "0" if s.get("game_msaa", True) else "1"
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

SETTINGS_TABS = ("Game Setup", "Display", "Graphics", "Audio", "Controls", "Control maps", "Cheats")
NAV = ("Settings", "Saves", "Achievements", "Multiplayer", "Credits")
# The card beside a page's rows while no row with more to say is pointed at.
ABOUT = {
    "Game Setup": ("Your install", "Saves and settings stay when you install again."),
    "Graphics": ("Original look", "The defaults keep the picture as the game drew it in 2008."),
    "Audio": ("Sound", "Changes are heard the next time the game starts."),
    "Controls": ("In the game", "The buttons on screen change with the device you use."),
    "Control maps": ("Good to know", "W A S D also does takedowns and lockpicking. A and D keep your balance on beams."),
    "Cheats": ("Single player only", "While any cheat is on, achievements can't be earned."),
    "Saves": ("Backups", "Back up before you import or restore. A copy is also made on its own before every import. "
                         "Double-click a save to open its folder."),
    "Achievements": ("Unlocked as you play", "Kept on this PC. They can't be earned while a cheat is on."),
    "Multiplayer": ("Two ways in", "Multiplayer below starts it on its own; leaving it closes the game. MULTIPLAYER on "
                                   "the game's main menu works too: leaving it then returns to single player."),
    "Credits": ("Trademarks", "007: Quantum of Solace is a trademark of its owners. This project is not affiliated "
                              "with or endorsed by Activision, Treyarch, MGM, Danjaq or Microsoft."),
}


def screen_size(widget):
    """The main screen's own size in pixels, asked of Windows itself."""
    if IS_WINDOWS:
        import ctypes
        mode = ctypes.create_string_buffer(220)  # DEVMODEW: dmSize at 68, dmPelsWidth at 172, dmPelsHeight at 176
        ctypes.c_uint16.from_buffer(mode, 68).value = 220
        try:
            if ctypes.windll.user32.EnumDisplaySettingsW(None, -1, mode):  # -1: ENUM_CURRENT_SETTINGS
                w, h = (ctypes.c_uint32.from_buffer(mode, at).value for at in (172, 176))
                if w and h:
                    return w, h
        except (AttributeError, OSError):
            pass
    return widget.winfo_screenwidth(), widget.winfo_screenheight()


class Group:
    """Rows of a page that show and hide together. items: its rows, headings and remarks, and the groups in it."""

    def __init__(self, parent, page):
        self.frame = tk.Frame(parent.frame if parent else page.column.inner, bg=ui.BG)
        self.frame.columnconfigure(0, weight=1)
        self.page, self.parent, self.shown, self.items, self.next = page or self, parent, True, [], 0
        self.gridded = True
        if parent:
            parent.place(self.frame)
            parent.items.append(self)

    def place(self, widget, **kw):
        widget.grid(row=self.next, column=0, sticky="ew", **kw)
        self.next += 1
        return widget

    def walk(self, shown=True):
        """(item, whether its groups are shown) for everything in it."""
        shown = shown and self.shown
        for item in self.items:
            if isinstance(item, Group):
                yield from item.walk(shown)
            else:
                yield item, shown

    def lay_out(self):
        """Shows what's on (item.on) and hides the rest; a group with nothing on is hidden itself, as an emptied
        frame would keep its height. True when anything is on."""
        any_on = False
        for item in self.items:
            on = item.lay_out() if isinstance(item, Group) else item.on
            any_on = any_on or on
            show(item, on)
        return any_on


def show(item, on):
    if on != item.gridded:
        item.gridded = on
        item.frame.grid() if on else item.frame.grid_remove()


class Page(Group):
    """A page's rows, in a column of its own (Settings' tabs share one). keys: the settings on it."""

    def __init__(self, name, column):
        self.column, self.name, self.keys, self.section = column, name, [], None
        super().__init__(None, self)
        self.page = self


class SettingsView(ui.Shell):
    def __init__(self, master, info, on_reinstall, on_locate, on_redraw=None, settings=None, saved=None):
        super().__init__(master, tabs=True)
        self.info, self.on_reinstall, self.on_locate, self.on_redraw = info, on_reinstall, on_locate, on_redraw
        self.s = dict(settings) if settings else load_settings()
        self.vars = {}
        self.rows = {}  # each setting's row, for the changed dot and the "set in qos.toml" note under it
        self.override_labels = {}
        self.pages, self.columns = {}, {}
        self.tip = None
        self.update = None  # (version, its page, its file) once there's a newer one
        self.saves = []
        self._ready = self._layout_pending = self._leaving = False
        self.s["language"] = game_language(self.s, info)
        self.needs_rebuild = version_key(built_version(info)) < version_key(GAME_VERSION)
        self.exe_mismatch = None if self.needs_rebuild else exe_mismatch(info)
        # The footer's resting status (user, 14 Dec): "Reinstall needed" while the game is older than this launcher
        # (a new version installed) or isn't this install's qos.exe, else "Ready to play".
        self.idle_status = tr("Reinstall needed") if self.needs_rebuild or self.exe_mismatch else tr("Ready to play")
        self.status = tk.StringVar(value=self.idle_status)

        self._build_header()
        self._build_footer()
        if self.needs_rebuild:
            self._banner(tr("Your game was built with {built}; this launcher is {version}. Reinstall to rebuild "
                            "the game with this version's changes.", built=built_version(info), version=VERSION))
        # qos.exe isn't the build this install made, e.g. copied in from an older install (Bourne's GitHub issue 24).
        if self.exe_mismatch:
            found, expected = self.exe_mismatch
            self._banner(tr("qos.exe isn't the game this install built: it's {found}, the install is {expected}. "
                            "It may have been copied from another install. Reinstall to rebuild it.",
                            found=found or tr("an older build"), expected=expected))
        self._build_aside()
        self._build_presets()
        for name in NAV:
            self.columns[name] = ui.Column(self)
        self._build_settings()
        self._build_multiplayer()
        self.pages["Saves"] = Page("Saves", self.columns["Saves"])
        self.pages["Saves"].frame.grid(row=0, column=0, sticky="ew")
        self.pages["Achievements"] = Page("Achievements", self.columns["Achievements"])
        self.pages["Achievements"].frame.grid(row=0, column=0, sticky="ew")
        self._build_credits()

        self.check_updates(manual=False)
        self.check_achievements()
        self.refresh_last_save()
        # Again when the launcher comes back to the front, e.g. after a play session with it left open.
        top_level = self.winfo_toplevel()
        top_level.bind("<FocusIn>", lambda e: self._back_in_front() if e.widget is top_level else None, add="+")
        # A launcher setting clicked is written at the next Play, even if set back to the same value (TOUCHED). Added
        # after the window is built, so only the player's own changes (and what they cause) count. Every change is
        # saved half a second later (user, 13 Dec: no Save settings button).
        self._save_pending = None
        for key, var in self.vars.items():
            if key in LAUNCHER_CVARS:
                var.trace_add("write", lambda *_, k=key: self._touched(k))
            var.trace_add("write", lambda *_: (self._autosave(), self.lay_out_soon()))
        self._override_pending = False
        self.refresh_overrides()
        self.saved = saved if saved is not None else self._snapshot()
        opening = self.s.pop("open_page", None) or "Settings"  # a redraw (theme) comes back to the page it was on
        tab = self.s.get("tab")
        self.tab = tab if tab in SETTINGS_TABS else "Display"
        self._ready = True
        self.show_page(opening if opening in NAV else "Settings")

    # the window -----------------------------------------------------------
    def _build_header(self):
        ui.ThemeButton(self.header, lambda: self._set_dark_mode(not ui.DARK_MODE)).pack(side="right")
        nav = tk.Frame(self.header, bg=ui.BG)
        nav.pack(side="left", padx=ui.px((34, 0)))
        # Longer names (Spanish, French) in a smaller size, so they stay on one line.
        px = next((n for n in (23, 21, 19) if sum(ui.Font(self, font=ui.condensed(n)).measure(tr(x)) + 38
                                                  for x in NAV) <= 800), 17)
        self.nav = {}
        for name in NAV:
            self.nav[name] = ui.NavButton(nav, tr(name), lambda n=name: self.show_page(n), px)
            self.nav[name].pack(side="left", padx=ui.px((0, 4)))
        self.search = tk.StringVar()
        find = ui.Field(self.tabs, self.search, tr("Find a setting"), width=230, height=44, icon=True, face=ui.PANEL)
        find.pack(side="right")
        find.entry.bind("<Escape>", lambda _e: self.search.set(""))
        self.only_changed = False
        self.search.trace_add("write", lambda *_: self._searched())
        tabs = tk.Frame(self.tabs, bg=ui.BG)
        tabs.pack(side="left", fill="y")
        px, gap = next(((n, g) for n, g in ((15, 24), (15, 16), (14, 13), (13, 10))
                        if sum(ui.Font(self, font=ui.text(n, True)).measure(tr(x)) + 4 + g
                               for x in SETTINGS_TABS) <= 940), (12, 8))
        self.tab_buttons = {}
        for name in SETTINGS_TABS:
            self.tab_buttons[name] = ui.TabButton(tabs, tr(name), lambda n=name: self.show_tab(n), px)
            self.tab_buttons[name].pack(side="left", padx=ui.px((0, gap)))

    def _build_footer(self):
        """The version (it checks for updates), the status with the last save under it, and the two Play buttons."""
        foot = self.footer
        big, small = ui.condensed(26), ui.condensed(23)
        ui.Button(foot, tr("Single player"), self.play, style="accent", font=big, height=56, padx=30, play=True).pack(
            side="right", pady=ui.px(13))
        ui.Button(foot, tr("Multiplayer"), lambda: self.play(multiplayer=True), style="outline", font=small, height=56,
                  padx=24).pack(side="right", padx=ui.px((16, 12)))
        self.version_box = ui.VersionBox(foot, f"v{VERSION}", tr("Check for updates"), self._version_pressed)
        self.version_box.pack(side="left")
        middle = tk.Frame(foot, bg=ui.BG)
        middle.pack(side="left", fill="both", expand=True, padx=ui.px((22, 0)))
        inner = tk.Frame(middle, bg=ui.BG)
        inner.place(relx=0, rely=0.5, anchor="w", relwidth=1)
        line = tk.Frame(inner, bg=ui.BG)
        line.pack(fill="x")
        self.status_dot = tk.Canvas(line, width=ui.px(10), height=ui.px(10), bg=ui.BG, highlightthickness=0)
        self.status_dot.pack(side="left", padx=ui.px((0, 9)))
        self.status_label = tk.Label(line, textvariable=self.status, font=ui.text(15, True), fg=ui.FG, bg=ui.BG,
                                     anchor="w", justify="left")
        self.status_label.pack(side="left")
        if self.needs_rebuild or self.exe_mismatch:
            ui.link(line, tr("Reinstall now"), self.on_reinstall, font=ui.text(14)).pack(side="left", padx=ui.px((14, 0)))
        self.summary = tk.Label(inner, font=ui.text(13), fg=ui.DIM, bg=ui.BG, anchor="w")
        self.summary.pack(fill="x", pady=ui.px((1, 0)))
        self.foot_middle, self.last_save_text = middle, ""
        self.status.trace_add("write", lambda *_: self.show_status())

    def show_status(self):
        try:
            words = self.status.get()
            self.status_dot.delete("all")
            self.status_dot.create_oval(0, 0, ui.px(9), ui.px(9), width=0, fill=ui.WARN if words == tr("Reinstall needed") else
                                        ui.GREEN if words == self.idle_status else ui.ACCENT)
            room = max(ui.px(260), self.foot_middle.winfo_width() - ui.px(24))
            resting = words == self.idle_status
            # A long message wraps, in place of the line under it.
            long = not resting and tkfont.Font(self, font=ui.text(15, True)).measure(words) > room
            self.status_label.configure(font=ui.text(13 if long else 15, True), wraplength=room if long else 0)
            if long:
                self.summary.pack_forget()
            else:
                self.summary.pack(fill="x", pady=ui.px((1, 0)))
                font = tkfont.Font(self, font=ui.text(13))
                self.summary.configure(text=ui.shorten(" ".join(x for x in (self._sizes(), self.last_save_text) if x),
                                                       font, room))
        except tk.TclError:
            pass

    def _picture(self):
        """(the render resolution, the output resolution, their lines) as the Display tab names them."""
        wide = self.vars["screen_ratio"].get() == RATIOS[1]
        i = SCALES.index(self.vars["render_scale"].get())
        render = (UW_SCALE_LABELS if wide else SCALE_LABELS)[i]
        if wide:
            output = self.vars["uw_resolution"].get()
            return render, output, render == output.split("×")[-1] + "p"
        output = RESOLUTION_LABELS[RESOLUTIONS.index(self.vars["resolution"].get())]
        return render, output, render == output

    def _sizes(self):
        render, output, same = self._picture()
        fps = self.vars["fps"].get().split()[0]
        return tr("{output}, {fps} FPS.", output=output, fps=fps) if same else \
            tr("{render} to {output}, {fps} FPS.", render=render, output=output, fps=fps)

    def _banner(self, words):
        """A copper box over the page for something the player should fix (rebuild, the wrong qos.exe)."""
        box = tk.Frame(self.banners, bg=ui.ACCENT)
        box.pack(fill="x", pady=ui.px((14, 0)))
        ui.Button(box, tr("Reinstall now"), self.on_reinstall, bg=ui.ACCENT).pack(side="right", padx=ui.px(10), pady=ui.px(8))
        ui.wrapped(box, words, ui.text(13, True), ui.ON_ACCENT, ui.ACCENT, ui.px(960)).pack(side="left", padx=ui.px(16), pady=ui.px(8))

    def _build_aside(self):
        """The cards beside the rows: an update, this PC, the last save, what the pointed row is about; under them
        Show changed and Reset."""
        self.update_card = ui.Card(self.aside, edge=ui.ACCENT)
        self.pc_card = ui.Card(self.aside, tr("This PC"))
        self.save_card = ui.Card(self.aside, tr("Last save"))
        self.tip_card = ui.Card(self.aside)
        self.tip_text = self.tip_card.paragraph("")
        self.tools = tk.Frame(self.aside, bg=ui.BG)
        self.changed_button = ui.Button(self.tools, "", self._flip_changed, style="card", font=ui.text(14, True))
        self.changed_button.pack(side="left")
        self.reset_button = ui.Button(self.tools, "", self.reset_tab, style="bare", font=ui.text(14, True), padx=12)
        self.reset_button.pack(side="left", padx=ui.px((6, 0)))
        self.saved_note = ui.wrapped(self.aside, tr("Saved as you change them. Used the next time the game starts."),
                                     ui.text(13), ui.DIM, ui.BG, ui.px(ui.ASIDE_WIDTH))
        self._tip_heights = {}

    def _pc_lines(self):
        found = game_gpu(self.vars["gpu"].get() if "gpu" in self.vars else self.s.get("gpu", "Auto"))
        card = re.sub(r"^(NVIDIA GeForce|NVIDIA|AMD Radeon(?=\(TM\))|AMD) ", "", found[0]) if found else \
            tr("No Vulkan graphics card found")
        self.pc_card.lines((
            (tr("Graphics card"), card),
            (tr("Display", "monitor"), "{} × {}".format(*screen_size(self))),
            (tr("Game build"), f"{built_version(self.info)}, {tr(game_language(self.s, self.info))}")))

    def _tip_height(self, name):
        """The tallest the page's explanation gets, so the card keeps one height while the mouse moves over rows."""
        if name not in self._tip_heights:
            page = self.pages.get(name)
            probe = ui.wrapped(self, "", ui.text(13), ui.DIM, ui.BG, self.tip_card.inside)
            tallest = 0
            texts = [self._about(name)[1]] + ([i.more for i, _ in page.walk() if getattr(i, "more", "")] if page else [])
            for words in texts:
                probe.configure(text=words)
                tallest = max(tallest, probe.winfo_reqheight())
            probe.destroy()
            self._tip_heights[name] = max(ui.px(116), tallest + ui.px(62))
        return self._tip_heights[name]

    def _about(self, name):
        if name == "Display":
            render, output, same = self._picture()
            scaling = tr_label(dict(zip(UPSCALING, UPSCALING_LABELS)).get(
                self.vars["upscaling"].get() if "upscaling" in self.vars else UPSCALING[0]))
            return tr("Playing at {render}", render=render), \
                tr("The game draws at {render} and the picture is shown at {output}, one to one.", render=render,
                   output=output) if same else \
                tr("The game draws at {render} and the picture is shown at {output}, scaled with {scaling}.",
                   render=render, output=output, scaling=scaling)
        title, words = ABOUT[name]
        return tr(title), tr(words)

    def show_aside(self):
        if not self.aside.winfo_exists():  # the mouse was on a row while the launcher was drawn again
            return
        settings = self.page_name == "Settings"
        name = self.tab if settings else self.page_name
        preset = getattr(self.tip, "preset", None)
        if preset and settings and name == "Display" and self.preset_strip.winfo_manager():
            self._fill_preset_card(preset)
            self._pack_aside([self.preset_card, self.tools])
            return
        tip = self.tip if self.tip is not None and self.tip.on and self.tip.more else None
        title, words = (tip.title, tip.more) if tip else self._about(name)
        self.tip_card.title.configure(text=title)
        self.tip_text.configure(text=words)
        self.tip_card.at_least = self._tip_height(tip.page.name if tip else name)
        self.tip_card.fit()
        # In this order, as many as the window has the height for: the update and the explanation always, This PC
        # next, then the last save.
        self.update_idletasks()
        room = self.aside.winfo_height() - int(self.tip_card["height"])
        room -= ui.px(100 if settings and self.tab != "Control maps" else 40 if name == "Multiplayer" else 0)
        cards = []
        if self.update:
            cards.append(self.update_card)
            room -= self.update_card.needed() + ui.px(12)
        for card, wanted in ((self.pc_card, settings and self.tab in ("Game Setup", "Display", "Graphics")),
                             (self.save_card, bool(self.saves) and (name in ("Saves", "Game Setup")))):
            if wanted:
                room -= card.needed() + ui.px(12)
                if room >= 0:
                    cards.append(card)
        wanted = cards + [self.tip_card] + ([self.tools] if settings else []) + \
            ([self.saved_note] if (settings and self.tab != "Control maps") or name == "Multiplayer" else [])
        self._pack_aside(wanted)

    def _pack_aside(self, wanted):
        if wanted != getattr(self, "_aside_now", None):
            for child in self.aside.winfo_children():
                child.pack_forget()
            for child in wanted:
                child.pack(anchor="w", pady=ui.px((0, 12)))
            self._aside_now = wanted

    def sized(self):
        """The window changed size: every row wraps in its new room."""
        self._fit_presets()
        for page in self.pages.values():
            for item, _ in page.walk():
                if item.row:
                    item.row.fit(self.list_width)
                elif item.remark:
                    item.frame.configure(wraplength=self.list_width)
        self.show_status()
        self.show_aside()

    # pages ----------------------------------------------------------------
    def show_page(self, name):
        """Opens a page of the header."""
        self.page_name = name
        for n, button in self.nav.items():
            button.set(on=n == name)
        if name == "Settings":
            self.tabs.master.pack(side="top", fill="x", after=self.header.master)
        else:
            self.tabs.master.pack_forget()
        if name == "Saves":
            self.refresh_saves()
        elif name == "Achievements":
            self.refresh_achievements()
        self.tip = None
        self.show_column(self.columns[name])
        self.lay_out()

    def show_tab(self, name):
        self.tab = self.s["tab"] = name
        self.only_changed = False
        self.tip = None
        if self.search.get():
            self.search.set("")
        self.columns["Settings"].top()
        if self.page_name != "Settings":
            self.show_page("Settings")
        else:
            self.lay_out()

    def _searched(self):
        self.only_changed = False
        self.columns["Settings"].top()
        self.lay_out()

    def _flip_changed(self):
        on = not self.only_changed
        if self.search.get():
            self.search.set("")
        self.only_changed = on
        self.columns["Settings"].top()
        self.lay_out()

    def lay_out_soon(self):
        """After a setting changed: once, however many changed together."""
        if not self._layout_pending:
            self._layout_pending = True
            self.after_idle(self.lay_out)

    def _is_changed(self, key):
        if key not in self.vars or key not in DEFAULTS:
            return False
        try:
            return self.vars[key].get() != DEFAULTS[key]
        except (tk.TclError, ValueError):
            return False

    def lay_out(self):
        """Which rows show: the open tab's, or on a search (or Show changed) every tab's that match; each tab's name
        goes before its headings then. Also the title, the dots, the counts and the cards."""
        self._layout_pending = False
        if not self._ready or not self.winfo_exists():
            return
        words = self.search.get().lower().split()
        finding = bool(words) or self.only_changed
        self._show_presets(self.page_name == "Settings" and self.tab == "Display" and not finding)
        found = changed_count = 0
        for name, page in self.pages.items():
            tab = name in SETTINGS_TABS
            filtered = tab and finding
            sections = {}
            for item, shown in page.walk():
                if item.row:
                    changed = item.key is not None and self._is_changed(item.key)
                    item.row.set_changed(changed)
                    if tab and shown and changed:
                        changed_count += 1
                    item.on = shown and (not filtered or (changed if self.only_changed else
                                                          all(w in item.text for w in words)))
                    if item.on:
                        found += filtered
                        sections[id(item.section)] = True
                elif item.remark or item.other:
                    item.on = shown and not filtered
            for item, shown in page.walk():
                if item.heading:
                    item.on = shown and id(item) in sections
                    item.frame.configure(text=f"{tr(name)} · {item.title}" if filtered else item.title)
            on = page.lay_out()
            if tab:
                show(page, on and (finding or name == self.tab))
        for name, button in self.tab_buttons.items():
            button.set(on=name == self.tab and not finding)
        show(self.nothing, finding and not found)
        self.note.configure(text="")
        if self.page_name != "Settings":
            title = tr(self.page_name)
            if self.page_name == "Achievements":
                self.note.configure(text=self.achievements_note)
        elif words:
            title = tr("Results for “{query}”", query=self.search.get().strip())
        elif self.only_changed:
            title = tr("Changed settings")
        elif self.tab == "Display":
            render, output, same = self._picture()
            title = tr("{render} picture, shown at full size", render=render) if same else \
                tr("{render} picture, scaled to {output}", render=render, output=output)
        else:
            title = tr(self.tab)
        self.title.configure(text=title)
        self.changed_button.on = self.only_changed
        self.changed_button.set_text(tr("Show all") if self.only_changed else
                                     tr("Show changed ({n})", n=changed_count))
        self.reset_button.set_text(tr("Reset {tab}", tab=tr(self.tab)))
        if self.changed_button.w + 6 + self.reset_button.w > ui.ASIDE_WIDTH:  # longer in some languages
            self.reset_button.set_text(tr("Reset tab"))
        if self.tab == "Control maps" or finding:
            self.reset_button.pack_forget()
        else:
            self.reset_button.pack(side="left", padx=ui.px((6, 0)))
        self.show_status()
        self.show_aside()

    def point(self, item):
        """The mouse or the keyboard on a row: the card at the right explains it."""
        if item is not self.tip:
            self.tip = item
            self.show_aside()

    # rows -----------------------------------------------------------------
    def _item(self, group, frame, **kw):
        item = types.SimpleNamespace(frame=frame, row=None, key=None, title="", more="", text="", on=True, gridded=True,
                                     heading=False, remark=False, other=False, section=group.page.section,
                                     page=group.page)
        item.__dict__.update(kw)
        group.items.append(item)
        return item

    def _group(self, parent):
        return Group(parent, parent.page)

    def _group_when(self, parent, key, test):
        """A block of rows shown only while a setting (one that has its row already) passes the test."""
        group = self._group(parent)

        def check(*_):
            group.shown = bool(test(self.vars[key].get()))
        self.vars[key].trace_add("write", check)
        check()
        return group

    def _section(self, group, words):
        label = ui.heading(group.frame, tr(words))
        group.place(label, pady=ui.px((4 if group.next == 0 and group is group.page else 14, 2)))
        item = self._item(group, label, heading=True, title=tr(words), text=f"{tr(words)} {words}".lower())
        group.page.section = item
        return item

    def _remark(self, group, words):
        label = ui.wrapped(group.frame, words, ui.text(13), ui.DIM, ui.BG, self.list_width)
        group.place(label, pady=ui.px((10, 4)))
        self._item(group, label, remark=True)

    def _row(self, group, name, hint=None, more=None, key=None, height=ui.ROW_HEIGHT, context=None):
        """A setting's row: its name, a short line under it, its control at the right (row.ctl). more: what the card
        at the right says while the row is pointed at."""
        title = tr(name, context)
        row = ui.Row(group.frame, title, tr(hint) if hint else "", height)
        group.place(row.frame)
        words = [name, title, hint, tr(hint) if hint else "", getattr(more, "english", more), tr(more) if more else ""]
        if group.page.section is not None:  # "multiplayer frame rate" finds Frame rate under Multiplayer
            words.append(group.page.section.text)
        item = self._item(group, row.frame, row=row, key=key, title=title, more=tr(more) if more else "",
                          text=" ".join(str(getattr(w, "english", w)) + " " + str(w) for w in words if w).lower())
        row.item = item
        row.frame.bind("<Enter>", lambda _e: self.point(item))
        if key:
            self.rows[key] = row
            group.page.keys.append(key)
        return row

    def _choice(self, group, key, name, values, labels=None, hint=None, more=None, context=None):
        """A row choosing one of a few values. labels: shorter words than the saved values (which stay as they were,
        so existing settings keep working)."""
        values = list(values)
        labels = [tr_label(x) for x in (labels or values)]
        fresh = key not in self.vars  # a second row for a setting (the render resolution at 21:9) shares its variable
        if fresh:
            self.vars[key] = tk.StringVar(value=self.s[key] if self.s[key] in values else DEFAULTS[key])
        v = self.vars[key]
        row = self._row(group, name, hint, more, key, context=context)
        control = ui.Selector(row.ctl, labels, lambda: values.index(v.get()) if v.get() in values else 0,
                              lambda i: v.set(values[i]), v)
        self._put(row, control)
        if key in PRESET_KEYS:
            self.preset_rows.append((key, row, dict(zip(values, labels))))

    def _toggle(self, group, key, name, hint=None, more=None, invert=False):
        """On or off, as a choice of the two (user, 24 Dec). invert: stored the other way round (hide_achievements
        under "Achievement pop-ups")."""
        v = self.vars[key] = tk.BooleanVar(value=self.s[key])
        row = self._row(group, name, hint, more, key)
        self._put(row, ui.Selector(row.ctl, [tr("Off"), tr("On")], lambda: int(bool(v.get()) != invert),
                                   lambda i: v.set(bool(i) != invert), v))
        if key in PRESET_KEYS:
            self.preset_rows.append((key, row, {False: tr("Off"), True: tr("On")}))

    # quality presets ------------------------------------------------------
    def _build_presets(self):
        """The tiles between the page's title and its rows (Display only)."""
        self.preset_strip = tk.Frame(self.main, bg=ui.BG)
        tk.Label(self.preset_strip, text=tr("Quality preset"), font=ui.text(13, True), fg=ui.DIM, bg=ui.BG, bd=0,
                 pady=0).pack(anchor="w", pady=ui.px((0, 6)))
        line = tk.Frame(self.preset_strip, bg=ui.BG)
        line.pack(fill="x")
        self.preset_tiles, self.preset = {}, None
        self.preset_card = ui.Card(self.aside)
        for name in (*PRESETS, CUSTOM):
            tile = self.preset_tiles[name] = ui.PresetTile(line, tr(name), lambda n=name: self._pick_preset(n))
            tile.pack(side="left", padx=ui.px((0 if name == BUILT_IN else 10, 0)))
            # As a row pointed at (point): the card at the right says what it sets.
            tile.item = types.SimpleNamespace(on=True, preset=name, more="", title=tr(name),
                                              page=types.SimpleNamespace(name="Display"))
            for event in ("<Enter>", "<FocusIn>"):
                tile.bind(event, lambda _e, i=tile.item: self.point(i), add="+")

    def _preset_values(self, name):
        """What a preset sets here: Quality's render resolution filled in, no settings this launcher doesn't show (Linux
        has no upscaling)."""
        s = {k: self.vars[k].get() for k in ("screen_ratio", "resolution", "uw_resolution")}
        values = PRESETS[name] if name in PRESETS else self.s.get("custom_mix") or {}
        return {k: quality_scale(s) if v is None else v for k, v in values.items() if k in self.vars}

    def _in_use(self, values):
        return bool(values) and all(self.vars[k].get() == v for k, v in values.items())

    def _pick_preset(self, name):
        now = {k: self.vars[k].get() for k in PRESET_KEYS if k in self.vars}
        if name == self.preset:
            return
        if self.preset == CUSTOM:
            self.s["custom_mix"] = dict(now)
        wanted = self._preset_values(name)
        if not wanted:  # Custom, and there's no mix of their own yet
            return
        if name == BUILT_IN:
            self.s["fps_before_preset"] = now["fps"] if now["fps"] != wanted["fps"] else ""
        elif name != CUSTOM and self.preset == BUILT_IN and self.s.get("fps_before_preset"):
            wanted["fps"] = self.s["fps_before_preset"]
        if name != BUILT_IN:
            self.s["fps_before_preset"] = ""
        self.s["before_preset"] = {k: [now[k], v] for k, v in wanted.items() if now[k] != v}
        self.preset = name
        for key, value in wanted.items():
            if now[key] != value:
                self.vars[key].set(value)
        self.lay_out()

    def _show_presets(self, shown):
        """Which preset the settings are now, the tiles, and "Was ..." under what the last one changed."""
        quality = self._preset_values("Quality")["render_scale"]
        if self.preset == "Quality" and quality != self.quality_was and self.vars["render_scale"].get() == self.quality_was:
            self.vars["render_scale"].set(quality)  # another output resolution: Quality stays the screen's own
        self.quality_was = quality
        self.preset = next((n for n in PRESETS if self._in_use(self._preset_values(n))), CUSTOM)
        if self.preset == CUSTOM:
            self.s["custom_mix"] = {k: self.vars[k].get() for k in PRESET_KEYS if k in self.vars}
        labels = UW_SCALE_LABELS if self.vars["screen_ratio"].get() == RATIOS[1] else SCALE_LABELS
        for name, tile in self.preset_tiles.items():
            values = self._preset_values(name)
            line = tr("Your own mix")
            if name != CUSTOM:
                line = labels[SCALES.index(values["render_scale"])]
                if "fps" in values:
                    line = tr("{render} · {fps} FPS", render=line, fps=values["fps"])
                if name == BUILT_IN and built_in_graphics(self.vars["gpu"].get() if "gpu" in self.vars else
                                                          self.s.get("gpu", "Auto")):
                    line = tr("For this PC") + " · " + line
            tile.set(on=name == self.preset, line=line)
        # Until a setting is changed by hand, it says what it was before the preset.
        before = {k: v for k, v in (self.s.get("before_preset") or {}).items()
                  if k in self.vars and self.vars[k].get() == v[1]}
        self.s["before_preset"] = before
        for key, row, words in self.preset_rows:
            note = getattr(row, "was_note", None)
            if key not in before:
                if note:
                    note.pack_forget()
                continue
            if note is None:
                note = row.was_note = row.note("", ui.text(12, True), ui.ACCENT_HOVER)
            note.configure(text=tr("Was {value}", value=words.get(before[key][0], str(before[key][0]))))
            note.pack(fill="x", pady=ui.px((1, 0)))
        if shown:
            self.preset_strip.pack(fill="x", pady=ui.px((0, 14)), before=self.list_area.master)
        else:
            self.preset_strip.pack_forget()

    def _fit_presets(self):
        width = (self.list_width + ui.px(ui.ASIDE_WIDTH + 44)) / ui.SCALE  # the tiles are sized at 100%
        for tile in self.preset_tiles.values():
            tile.widen(int((width - 10 * len(PRESETS)) / len(self.preset_tiles)))
            tile.redraw()

    def _fill_preset_card(self, name):
        """The card at the right for a preset: each setting and what it becomes."""
        values, pairs, wide = self._preset_values(name), [], self.vars["screen_ratio"].get() == RATIOS[1]
        for key, row, words in self.preset_rows:
            if key == "render_scale":
                words = dict(zip(SCALES, UW_SCALE_LABELS if wide else SCALE_LABELS))
            pair = (row.item.title, words.get(values.get(key), ""))
            if key in values and pair not in pairs:  # the render resolution has a row for each screen ratio
                pairs.append(pair)
        self.preset_card.title.configure(text=tr(name))
        self.preset_card.lines(pairs)
        self.preset_card.paragraph(tr(PRESET_WORDS[name]))
        self.preset_card.fit()

    def _slider(self, group, key, name, lo, hi, step, unit, hint=None, more=None):
        v = self.vars[key] = tk.IntVar(value=int(self.s[key]))
        row = self._row(group, name, hint, more, key)
        self._put(row, ui.Slider(row.ctl, v, lo, hi, step, unit))

    def _entry(self, group, key, name, placeholder, hint=None, more=None):
        v = self.vars[key] = tk.StringVar(value=self.s.get(key, ""))
        row = self._row(group, name, hint, more)
        self._put(row, ui.Field(row.ctl, v, placeholder))

    def _put(self, row, control):
        control.pack()
        for widget in (control, *control.winfo_children()):
            widget.bind("<FocusIn>", lambda _e: self.point(row.item), add="+")

    # settings -------------------------------------------------------------
    def _settings_page(self, name):
        page = self.pages[name] = Page(name, self.columns["Settings"])
        page.frame.grid(row=len(self.pages), column=0, sticky="ew")
        return page

    def _ratio_group(self, parent, wide):
        """A block of rows shown only with the 21:9 screen ratio (wide), or only with 16:9."""
        return self._group_when(parent, "screen_ratio", lambda ratio: (ratio == RATIOS[1]) == wide)

    def _build_settings(self):
        info = self.info
        self.preset_rows = []  # (key, row, its values' labels) of the settings in PRESET_KEYS
        self.quality_was = None
        nothing = ui.wrapped(self.columns["Settings"].inner, tr("Nothing found. Try another word."), ui.text(15), ui.DIM,
                             ui.BG, ui.px(700))
        nothing.grid(row=0, column=0, sticky="ew", pady=ui.px(16))
        self.nothing = types.SimpleNamespace(frame=nothing, gridded=True)

        # Game Setup ----------------------------------------------------------
        page = self._settings_page("Game Setup")
        self._section(page, "Install")
        row = self._row(page, "Install location", more="Install again builds the game again from your disc image or "
                        "extracted folder: for another language's disc, or after a problem. Locate install uses a game "
                        "already installed somewhere else.")
        row.buttons((tr("Install again"), self.on_reinstall), (tr("Locate install"), self.on_locate))
        row.set_hint(str(info["game"]) + install_summary(self.s, info), ui.DIM)
        row.hint.configure(cursor="hand2")
        row.hint.bind("<Button-1>", lambda _e: self._open_folder(Path(self.info["game"])))
        self._section(page, "Game")
        self._toggle(page, "skip_intro", "Skip intro", "The logo videos at start-up.",
                     "Skips the Activision, Treyarch and MGM logo videos at start-up. The legal screen stays.")
        self._toggle(page, "hide_achievements", "Achievement pop-ups", "Shown when you unlock one.", invert=True)
        self._choice(self._group_when(page, "hide_achievements", lambda hidden: not hidden), "popup_position",
                     "Pop-up position", POPUP_POSITIONS, hint="Where on the screen it shows.",
                     more="At the bottom it can cover subtitles for a moment.")
        self._toggle(page, "discord_presence", "Discord activity", "Your profile shows what you're playing.",
                     "While Discord is running, your profile shows what you're doing: the mission and difficulty, or "
                     "the multiplayer mode and map.")
        row = self._row(page, "Shader cache", "Built at the first start, so levels don't pop in.",
                        "Clearing makes the next start build it again, a few seconds longer.")
        row.buttons((tr("Clear single player"), lambda: self.clear_shader_cache(multiplayer=False)),
                    (tr("Clear multiplayer"), lambda: self.clear_shader_cache(multiplayer=True)))
        row = self._row(page, "Game settings file", "Settings changed in the game are kept.",
                        "A setting changed in qos.toml or in the game's debug menu is kept until you change it here. "
                        "This puts all of the launcher's settings back at the next start.")
        row.buttons((tr("Use the launcher's"), self.use_launcher_settings))
        self._section(page, "Launcher")
        self._toggle(page, "close_on_play", "Close launcher when the game starts")
        row = self._row(page, "Desktop shortcut", "Starts this launcher.",
                        "Makes the shortcut again if it's gone or doesn't work. A broken one is also repaired when the "
                        "launcher starts; one you deleted stays deleted.")
        row.buttons((tr("Make shortcut"), self.make_shortcut))
        if launcher_text.language() != "en":
            self._remark(page, tr("Translated by AI, not yet checked by native speakers."))
        self._section(page, "Help")
        row = self._row(page, "Logs", "What happened, if the game misbehaves.")
        row.buttons((tr("Open logs"), self.open_logs))
        row = self._row(page, "Report a problem", "Copy the report into your message, or attach the crash report.",
                        "Copy report has your version, PC, changed settings and the end of the last log. Folders, "
                        "names and network addresses are taken out. Save crash report puts the full logs and any crash "
                        "dump in one file on your desktop; that one isn't cleaned.")
        row.buttons((tr("Copy report"), self.copy_report), (tr("Save crash report"), self.crash_report))
        self._toggle(page, "detailed_logs", "Detailed logs", "Only when a developer asks for them.",
                     "The renderer's status lines every 10 seconds instead of every minute. Turn on when a developer "
                     "asks for logs. Each start begins a new log; the one before is kept as game.previous.log.")

        # Display -------------------------------------------------------------
        page = self._settings_page("Display")
        self._section(page, "Window")
        self._choice(page, "display_mode", "Display mode", DISPLAY_MODES, hint="Borderless is quick to Alt+Tab out of.",
                     more="Fullscreen switches your screen to the output resolution: the screen may go black for a "
                          "moment at the start and on Alt+Tab. Borderless covers the screen and keeps your desktop's "
                          "resolution: quick to Alt+Tab out of. Windowed plays in a window the size of the output "
                          "resolution.")
        # The screen (the SDK's monitor; user, 13 Dec, from Wanted: Weapons of Fate): shown when Windows has more
        # than one, or one was picked before. 1 isn't offered: the SDK's 1 is the primary screen, as 0 is.
        screens = monitor_count()
        saved_screen = int(self.s.get("monitor", "0"))
        if screens > 1 or saved_screen > 1:
            values = ["0"] + [str(n) for n in range(2, max(screens, saved_screen) + 1)]
            labels = [tr("Main")] + [tr("Display {n}", n=n) for n in values[1:]]
            self._choice(page, "monitor", "Display", values, labels, hint="The display the game opens on.",
                         context="monitor",
                         more="The display the game opens on, in Windows' order (Settings > System > Display numbers "
                              "them).")
        self._choice(page, "screen_ratio", "Screen ratio", RATIOS, hint="21:9 shows more at the sides.",
                     more="21:9 is for ultrawide screens and shows more at the sides. The HUD, menu text and "
                          "videos stay in the middle. Experimental: tell us if something looks wrong.")
        self._choice(self._ratio_group(page, False), "resolution", "Output resolution", RESOLUTIONS, RESOLUTION_LABELS,
                     hint="The size of the picture on your screen.")
        self._choice(self._ratio_group(page, True), "uw_resolution", "Output resolution", UW_RESOLUTIONS,
                     hint="The size of the picture on your screen.")
        self._toggle(page, "vsync", "V-sync", "Stops tearing.", "On can add a little delay to the controls.")
        self._section(page, "Picture")
        # One setting (the renderer's scale), shown as what it comes to at each screen ratio.
        self._choice(self._ratio_group(page, False), "render_scale", "Render resolution", SCALES, SCALE_LABELS,
                     hint="What the renderer draws the game at.",
                     more="The game's own is 720p. 480p is for slower graphics, such as built-in ones: faster, but the "
                          "whole picture is softer, text included.")
        self._choice(self._ratio_group(page, True), "render_scale", "Render resolution", SCALES, UW_SCALE_LABELS,
                     hint="What the renderer draws the game at.",
                     more="The game's own at 21:9 is 540p. 360p is for slower graphics, such as built-in ones: faster, "
                          "but the whole picture is softer, text included.")
        self._choice(page, "aa", "Anti-aliasing", AA, hint="Smooths jagged edges.",
                     more="SMAA is the sharper of the two. FXAA is lighter and a little softer.")
        self._toggle(page, "game_msaa", "Original edge smoothing", "The game's own, as on the Xbox 360.",
                     "Smooths the edges in the 3D view. Off is faster, most of all at high render resolutions, with "
                     "slightly rougher edges. Anti-aliasing above can smooth them again for less.")
        if IS_WINDOWS:  # the Linux SDK is built without FidelityFX (tools/build_sdk.sh)
            self._choice(page, "upscaling", "Upscaling", UPSCALING, UPSCALING_LABELS,
                         hint="How the picture is scaled to your screen.",
                         more="How the picture is scaled to your screen. FSR 1 upscales with sharper edges than "
                              "bilinear: best with a render resolution below the output (e.g. 1440p on a 4K screen).")
        # Single player's and multiplayer's own frame rate and view, each under its own heading (user, 13 Dec: on
        # the Multiplayer page until then).
        rates = [x.split()[0] for x in FPS]
        self._section(page, "Single player")
        self._choice(page, "fps", "Frame rate", FPS, rates, hint="30 is the original.",
                     more="30 is the original. The game runs at normal speed at any rate, but some scripted moments "
                          "may misbehave above 30. 90 and 120 are experimental: busy scenes can drop below them.")
        self._slider(page, "fov", "Field of view", 65, 110, 1, "°", "65° is the original.",
                     "How wide single player's view is: 65 is the original, wider shows more around Bond.")
        self._section(page, "Multiplayer")
        self._choice(page, "mp_fps", "Frame rate", FPS, rates, hint="Everyone in a match should use the same.",
                     more="Multiplayer's own frame rate. 90 and 120 are experimental: matches with more players can "
                          "drop below them, and it isn't known yet whether movement is the same at every rate, so "
                          "everyone in a match should use the same one.")
        self._slider(page, "mp_fov", "Field of view", 65, 110, 1, "°", "65° is the original.",
                     "Multiplayer's own: 65 is the original. Wider shows more at the edges of the screen, so it can be "
                     "an advantage over players with a narrower view.")
        self._section(page, "Overlays")
        self._choice(page, "fps_counter", "FPS counter", FPS_COUNTER, ["Off", "FPS", "Detailed"],
                     hint="Shown in the top left corner.",
                     more="Detailed adds frame times, GPU, CPU, memory, resolutions and scaling in a box.")
        self._slider(self._group_when(page, "fps_counter", lambda shown: shown == FPS_COUNTER[2]), "overlay_opacity",
                     "Box opacity", 50, 100, 5, "%", "How solid the box behind the numbers is.")
        # Not at 21:9: the picture is already wider than the bars' (src/letterbox.cpp leaves them off).
        self._toggle(self._ratio_group(page, False), "cutscene_letterbox", "Black bars in in-game cutscenes",
                     "Off: they stay full screen.",
                     "Off: in-game cutscenes stay full screen. Video cutscenes keep their own bars.")

        # Graphics ------------------------------------------------------------
        page = self._settings_page("Graphics")
        self._section(page, "Picture")
        self._slider(page, "brightness", "Brightness", 50, 200, 5, "%", "Black and white stay as they are.")
        self._choice(page, "texture_filtering", "Texture filtering", TEXTURE_FILTERING,
                     ["Original", "4x", "8x", "16x"], hint="Sharper floors and walls at an angle.",
                     more="Keeps floors and walls sharp at an angle. The HUD and text keep the game's own filtering.")
        self._choice(page, "detail_distance", "Detail distance", DETAIL_DISTANCE, ["Original", "2x", "4x", "Max"],
                     hint="How far away things keep their detail.",
                     more="How far away people, plants and objects keep their full detail, so less pops in. Further "
                          "costs frame rate in big, busy areas; Max the most.")
        self._choice(page, "shadow_range", "Sun shadow range", SHADOW_RANGE, ["Original", "2x", "4x"],
                     hint="How far from you shadows are drawn.",
                     more="How far from you outdoor shadows are drawn. Further makes them softer unless the render "
                          "resolution is raised: 2x looks as sharp as the original with 1440p; 4x stays a little "
                          "softer even with 2160p.")
        self._section(page, "Effects")
        self._toggle(page, "depth_of_field", "Depth of field", "Blur in cutscenes and when aiming.",
                     "The blur on distant or close things in cutscenes and when aiming. Off: everything stays sharp.")
        self._choice(page, "motion_blur", "Motion blur", MOTION_BLUR, hint="Original: only during takedowns.",
                     more="Original: the game blurs the view during takedowns. Off: never. On: always.")
        self._toggle(page, "damage_blur", "Damage blur", "When Bond is hurt.",
                     "The blur over the screen when Bond is hurt. Single player only.")
        self._toggle(page, "bloom", "Bloom", "The glow around lights.",
                     "The glow around lights and bright surfaces. Off: no glow; light rays stay.")
        self._toggle(page, "hit_markers", "Hit markers", "The mark when a shot hits an enemy.",
                     "The mark at the crosshair when a shot hits an enemy. In multiplayer its sound still plays.")
        self._section(page, "Performance")
        self._choice(page, "render_threads", "Render threads", RENDER_THREADS, ["Auto", "1", "2", "3", "4"],
                     hint="Auto picks for your PC.",
                     more=tr("2 records the drawing on a second thread: faster in busy scenes. 3 also copies textures "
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
            self._choice(page, "gpu", "Graphics card", values, [tr("Auto")] + values[1:],
                         hint="The one the game runs on.",
                         more="Auto uses a dedicated graphics card before a built-in one. Pick one if the game starts "
                              "on the wrong card (laptops with two).")
            self.vars["gpu"].trace_add("write", lambda *_: self._pc_lines())
        self._pc_lines()

        # Audio ---------------------------------------------------------------
        page = self._settings_page("Audio")
        self._section(page, "Output")
        self._choice(page, "speakers", "Speaker setup", SPEAKERS, hint="Auto follows Windows.",
                     more="Auto follows Windows: 5.1 when your sound device is set up for surround, otherwise stereo. "
                          "Stereo always mixes down to two speakers. Headphones does the same with the sounds from "
                          "behind you quieter.")
        self._choice(page, "audio_buffer", "Audio buffer", AUDIO_BUFFER, hint="Raise if the sound crackles.",
                     more="Raise if the sound crackles or cuts out: the game gets more time to prepare its sound. "
                          "Each step adds a little delay (Normal about 40 ms, Large 85 ms, Largest 170 ms).")
        self._section(page, "Mix")
        self._toggle(page, "dialogue_boost", "Dialogue boost", "Speech clearer over gunfire and music.",
                     "Speech clearer over gunfire and music: voices stay as loud, everything else goes a little "
                     "quieter.")
        self._toggle(page, "background_mute", "Mute in the background", "No sound while you're in another window.",
                     "No sound while you're in another window (Alt+Tab); it comes back when you return to the game.")

        # Controls ------------------------------------------------------------
        page = self._settings_page("Controls")
        self._section(page, "Input")
        self._choice(page, "input_device", "Input device", INPUT_DEVICES, hint="The buttons on screen follow it.",
                     more="Auto plays with a controller or the keyboard and mouse, whichever you use: the buttons on "
                          "screen follow it, Xbox or PlayStation to match the controller.")
        # Only the settings of the chosen device are shown: controller ones for Auto, Xbox and PlayStation, keyboard
        # ones for Auto too (14 Dec) and for keyboard and mouse.
        pad = self._group_when(page, "input_device", lambda device: device != "Keyboard and mouse")
        self._section(pad, "Controller")
        self._slider(pad, "deadzone", "Extra stick dead zone", 0, 40, 1, "%", "On top of the game's own.",
                     "On top of the game's own; raise it if the camera or Bond drifts on his own. 0: the game's alone.")
        self._toggle(pad, "vibration", "Controller vibration")
        self._section(pad, "Aim assist")
        assist = ("Follow: the view follows a target while you move. Stick: aiming slows down over an enemy. Snap: "
                  "aiming down the sights turns to a nearby enemy. These set the game's own Options switches.")
        self._toggle(pad, "aim_follow", "Target Follow", "The view follows a target while you move.", assist)
        self._toggle(pad, "aim_stick", "Target Stick", "Aiming slows down over an enemy.", assist)
        self._toggle(pad, "aim_snap", "Target Snap", "Aiming turns to a nearby enemy.", assist)
        # Gyro aiming (user, 13 Dec): src/gyro_aim.cpp, SDK patch 0048. Not with an Xbox controller picked: those have
        # no gyro. Its other settings show only while it's on.
        gyro = self._group_when(pad, "input_device", lambda device: device != "Xbox controller")
        self._section(gyro, "Gyro aiming")
        self._toggle(gyro, "gyro_enabled", "Gyro aiming", "DualShock 4 and DualSense only.",
                     "Aim by turning the controller: a DualShock 4 or DualSense (Xbox controllers have no gyro). If "
                     "Steam is running, turn Steam Input off for the game, or Steam keeps the gyro.")
        more = self._group_when(gyro, "gyro_enabled", bool)
        self._toggle(more, "gyro_ads", "Only while aiming down sights", "The gyro turns the view only while L2 is held.")
        self._slider(more, "gyro_sensitivity", "Gyro sensitivity", 50, 300, 10, "%",
                     "100 turns the view as far as the controller turns (less while zoomed in).")
        self._toggle(more, "gyro_invert", "Invert gyro up/down")
        kbm = self._group_when(page, "input_device", lambda device: device in ("Auto", "Keyboard and mouse"))
        self._section(kbm, "Keyboard and mouse")
        self._slider(kbm, "mouse_sensitivity", "Mouse sensitivity", 10, 300, 5, "%",
                     "100 is the PC game's default speed.")
        self._toggle(kbm, "mouse_invert", "Invert mouse up/down")
        self._toggle(kbm, "kbm_aim_snap", "Target Snap", "Aiming turns to a nearby enemy.",
                     "Aiming down the sights turns to a nearby enemy. Target Follow and Target Stick work on the "
                     "controller's stick, so they're off with a mouse.")

        # The control maps on a tab of their own (user, 13 Dec): the controller's with both makers' names, and the
        # keyboard's.
        page = self._settings_page("Control maps")
        maps = page.place(tk.Frame(page.frame, bg=ui.BG))
        for column in (0, 1):
            maps.columnconfigure(column, weight=1, uniform="maps")
        self._control_map(maps, 0, "Controller", [((xbox, ps), does) for xbox, ps, does in PAD_MAP],
                          ("XBOX", "PLAYSTATION"))
        self._control_map(maps, 1, "Keyboard and mouse", [((key,), does) for key, does in KBM_MAP])
        self._item(page, maps, other=True)

        # Cheats (user, 30 Nov): single player; src/cheats.cpp.
        page = self._settings_page("Cheats")
        self._section(page, "Cheats")
        self._toggle(page, "cheat_no_death", "No death", "Bond's health never runs out.",
                     "Bond still takes damage and the screen still shows it, but his health never runs out.")
        self._toggle(page, "cheat_god_mode", "God mode", "Bond takes no damage at all, from anything.")
        self._toggle(page, "cheat_infinite_ammo", "Infinite ammo", "Firing never uses up ammo.",
                     "Firing never uses up ammo, so there's no need to pick any up.")
        self._toggle(page, "cheat_notarget", "Enemies ignore you", "They don't see or attack Bond.",
                     "Enemies don't see or attack Bond. Scripted moments can still make them react.")
        self._toggle(page, "cheat_auto_takedowns", "Auto takedowns", "Takedown buttons are pressed for you.",
                     "You start a takedown as usual, and the buttons it then asks for are pressed for you. Boss fights "
                     "work the same way.")
        self._toggle(page, "cheat_auto_lockpick", "Auto lockpick", "Locks open without the lockpick screen.",
                     "Use a keypad or a lock as usual, and it opens by itself after a moment.")
        self._toggle(page, "cheat_auto_balance", "Auto balance", "Bond doesn't sway on balance beams.",
                     "You only walk forward. You can still be shot at.")
        self._section(page, "Hotkeys")
        self._toggle(page, "cheat_noclip", "No-clip", "F5, or both sticks together.",
                     "Fly anywhere, through walls and floors. On makes the hotkey work in the game; the hotkey turns it "
                     "on and off while you play.")
        self._choice(page, "slow_motion", "Slow motion", SLOW_MOTION, ["Off", "25%", "50%"],
                     hint="F6, or right on the D-pad.",
                     more="Pick a speed to turn it on. Press F6, or right on the D-pad, to slow the game down to it "
                          "and back. While it's on, right on the D-pad no longer changes the grenade type (left still "
                          "does).")

    def _control_map(self, parent, column, title, rows, heads=()):
        """One table of the control maps: the control's names, and what it does at the right."""
        table = tk.Frame(parent, bg=ui.BG)
        table.grid(row=0, column=column, sticky="new", padx=ui.px((0, 20) if column == 0 else (20, 0)))
        names = max(1, len(heads))
        table.columnconfigure(names, weight=1)
        ui.heading(table, tr(title)).grid(row=0, column=0, columnspan=names + 1, sticky="w", pady=ui.px((4, 4)))
        # The keyboard's table keeps the line too, so the two tables' rows are level.
        for i, head in enumerate(heads or ("",)):
            tk.Label(table, text=head, font=ui.text(12, True), fg=ui.DIM, bg=ui.BG, anchor="w").grid(
                row=1, column=i, sticky="w", padx=ui.px((0, 14)))
        for r, (keys, does) in enumerate(rows, start=1):
            for i, key in enumerate(keys):
                tk.Label(table, text=tr(key), font=ui.text(13, True), fg=ui.FG, bg=ui.BG, anchor="w").grid(
                    row=2 * r, column=i, sticky="w", padx=ui.px((0, 14)), pady=ui.px(4))
            tk.Label(table, text=tr(does), font=ui.text(13), fg=ui.DIM, bg=ui.BG, anchor="e").grid(
                row=2 * r, column=names, sticky="e")
            tk.Frame(table, bg=ui.EDGE, height=1).grid(row=2 * r + 1, column=0, columnspan=names + 1, sticky="ew")

    def _build_multiplayer(self):
        page = self.pages["Multiplayer"] = Page("Multiplayer", self.columns["Multiplayer"])
        page.frame.grid(row=0, column=0, sticky="ew")
        self._section(page, "Profile")
        self._entry(page, "gamertag", "Gamertag", tr("Your name"), "Up to 15 letters, digits and spaces.",
                    "Your name in System Link games: letters, digits and spaces, up to 15 "
                    "characters. Every player in a game needs a different one.")
        # The profile's XUID (made once, load_settings): shown so players can tell profiles apart, not editable.
        row = self._row(page, "XUID", "Your profile's ID, made for this install. The game tells players apart by it.")
        tk.Label(row.ctl, text=self.s.get("xuid", ""), font=("Consolas", -ui.px(14)), fg=ui.FG, bg=ui.BG).pack()
        self._section(page, "Bots")
        self._choice(page, "bots", "Bots", BOTS, hint="Computer players in the matches you host.",
                     more="Fixed number: always as many bots as you choose. Fill the match: always 12 players, and a bot "
                          "leaves when another player joins. Choose teams: so many bots on your team and so many against "
                          "you. They play on every map and in every mode. Not in Xbox LIVE matches.")
        self._slider(self._group_when(page, "bots", lambda bots: bots == BOTS[1]), "bot_count", "Number of bots", 1,
                     MOST_BOTS, 1, "", "One more joins if the teams would be uneven.",
                     "A match holds 12 players. If it's full, a bot makes room for a player who joins.")
        teams = self._group_when(page, "bots", lambda bots: bots == BOTS[3])
        self._slider(teams, "bots_with", "Bots on your team", 0, MOST_BOTS - 1, 1, "", "They play on your side.",
                     "For Team Deathmatch, capturing points and Bond Evasion. In the other modes, the game makes the teams.")
        self._slider(teams, "bots_against", "Bots against you", 1, MOST_BOTS, 1, "", "A match holds 12 players with you.",
                     "Fewer join if there isn't room for all of them: a match holds 12 players, and one is you.")
        self._choice(self._group_when(page, "bots", lambda bots: bots != BOTS[0]), "mp_bots_skill", "Bot difficulty", BOT_SKILLS,
                     hint="How well they aim and how fast they react.",
                     more="Mixed gives each bot a skill of its own. Adapts to you: the bots against you get better as you "
                          "win fights and ease off as you lose them. The bots have the same health, weapons and "
                          "ammunition as you at every difficulty.")
        self._choice(self._group_when(page, "bots", lambda bots: bots != BOTS[0]), "mp_bots_skill_with",
                     "Your team's difficulty", BOT_SKILLS_WITH, hint="How good the bots on your team are.",
                     more="Same: like the bots against you, or Normal when those adapt to you. Only in modes with teams.")
        self._section(page, "Network")
        # How other players are found, one of three (user, 24 Dec); only the chosen one's address is used
        # (game_cvars), the other is kept.
        self._choice(page, "connection", "Connection", CONNECTIONS, hint="How you find other players.",
                     more="Local network finds System Link games at home by itself, and over ZeroTier. Host addresses "
                          "is for a VPN such as Tailscale. Xbox LIVE server is optional and experimental.")
        self._entry(self._group_when(page, "connection", lambda c: c == CONNECTIONS[1]), "host_addresses",
                    "Host addresses", "192.168.1.20", "The host's IP address, or several separated by commas.",
                    "Only for System Link over a VPN that drops LAN broadcasts (such as Tailscale) or a network "
                    "that blocks them (guest Wi-Fi, client isolation): the host's IP address, or several separated "
                    "by commas, so the game appears in your list. Not needed on one PC, a normal home network or "
                    "ZeroTier.")
        # Xbox LIVE through Xenia Web Services (user, 6 Dec, 0.3.0): the server's address, multiplayer only
        # (--live_server in qosmp.toml; SDK patch 0039).
        self._entry(self._group_when(page, "connection", lambda c: c == CONNECTIONS[2]), "live_server",
                    "Server address", "http://192.168.1.20:36000", "A Xenia Web Services server.",
                    "Multiplayer signs in to Xbox LIVE through this server.")
        self._section(page, "Downloadable content")
        v = self.vars["dlc_folder"] = tk.StringVar(value=self.s.get("dlc_folder", ""))
        row = self._row(page, "DLC folder", more="The folder with your DLC packages (the map pack's file, as copied "
                        "from an Xbox 360 drive, or a whole Content folder). Everyone in a game needs the same DLC to "
                        "play its maps. Remove takes a pack out the next time multiplayer starts; your file is kept.")
        row.buttons((tr("Choose folder"), self.choose_dlc_folder), (tr("Clear"), lambda: v.set("")))
        packs = row.under()

        def toggle_pack(file_name):
            removed = set(self.s.get("dlc_removed") or [])
            removed ^= {file_name}
            self.s["dlc_removed"] = sorted(removed)
            show_dlc()
            self._autosave()

        def show_dlc(*_):
            folder = v.get()
            row.set_hint(folder or tr("No folder chosen"))
            for w in packs.winfo_children():
                w.destroy()
            found = sorted(set(dlc_package_files(folder)), key=lambda p: p[1].lower()) if folder else []
            if folder and not found:
                tk.Label(packs, text=tr("No DLC found in this folder"), font=ui.text(13), fg=ui.DIM, bg=ui.BG,
                         anchor="w").pack(fill="x")
            elif not folder:
                tk.Frame(packs, bg=ui.BG, height=1).pack()  # an emptied frame would keep its height
            removed = set(self.s.get("dlc_removed") or [])
            # One row per pack: its name (and "removed"), a small Remove / Add back button on the right.
            for file_name, name in found:
                line = tk.Frame(packs, bg=ui.BG)
                line.pack(fill="x", pady=ui.px((4, 0)))
                gone = file_name in removed
                ui.Button(line, tr("Add back") if gone else tr("Remove"), lambda f=file_name: toggle_pack(f),
                          height=34).pack(side="right")
                tk.Label(line, text=tr("{name} (removed)", name=name) if gone else name, font=ui.text(14),
                         fg=ui.DIM if gone else ui.FG, bg=ui.BG, anchor="w").pack(side="left", fill="x", expand=True)

        v.trace_add("write", show_dlc)
        show_dlc()

    def _build_credits(self):
        """Credits (user, 27 Nov): what the port is built on, as in the README's "Credits and licences"."""
        page = self.pages["Credits"] = Page("Credits", self.columns["Credits"])
        page.frame.grid(row=0, column=0, sticky="ew")
        self._section(page, "Built on")
        for title, words, url in CREDITS:
            row = self._row(page, title, words)
            if url:
                ui.link(row.ctl, url.split("://", 1)[-1], lambda u=url: webbrowser.open(u)).pack()

    def _empty(self, name):
        """A page about to be filled again."""
        page = self.pages[name]
        for child in page.frame.winfo_children():
            child.destroy()
        page.items, page.section, page.next = [], None, 0
        self.tip = None
        return page

    # saving ---------------------------------------------------------------
    def _autosave(self):
        if self._save_pending:
            self.after_cancel(self._save_pending)
        self._save_pending = self.after(500, self._save_now)

    def _save_now(self):
        self._save_pending = None
        try:
            save_settings(self.collect())
        except OSError as e:
            self.status.set(tr("Couldn't save the settings: {error}", error=e))
            return
        self.saved = self._snapshot()

    def reset_tab(self):
        """Reset <tab>: the open settings tab's settings back to their defaults (asked first)."""
        title = tr("Reset {tab}", tab=tr(self.tab))
        if not messagebox.askyesno(title, tr("Put the {tab} settings back to their defaults?", tab=tr(self.tab))):
            return
        for key in self.pages[self.tab].keys:
            if key in self.vars and key in DEFAULTS:
                self.vars[key].set(DEFAULTS[key])

    def _touched(self, key):
        TOUCHED.add(key)
        if not self._override_pending:  # once per burst of changes (one click can set several settings)
            self._override_pending = True
            self.after_idle(self.refresh_overrides)

    def _screen(self):
        """The main screen's size after Windows' scaling, which the window size for Windowed is worked out from."""
        return round(self.winfo_screenwidth() / ui.SCALE), round(self.winfo_screenheight() / ui.SCALE)

    def _toml_preview(self):
        """What Play would do to qos.toml now: (kept names, the file's values)."""
        s = dict(self.collect())
        screen = self._screen()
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
        if not self.winfo_exists():  # redrawn since this was scheduled
            return
        try:
            kept, values = self._toml_preview()
        except (OSError, KeyError, ValueError, IndexError):
            kept, values = [], {}
        for key, row in self.rows.items():
            names = [n for n in LAUNCHER_CVARS.get(key, ()) if n in kept]
            label = self.override_labels.get(key)
            if not names:
                if label:
                    label.pack_forget()
                continue
            words = tr("Set in qos.toml, which the game uses: {values}. Click this setting to use the launcher's value "
                       "again.", values=", ".join(f"{n} = {values.get(n, '?')}" for n in names))
            if label is None:
                label = self.override_labels[key] = row.note(words, ui.text(12, True), ui.ACCENT_HOVER)
            label.configure(text=words)
            label.pack(fill="x", pady=ui.px((1, 0)))

    def use_launcher_settings(self):
        FORCE_ALL["on"] = True
        self.refresh_overrides()
        self.status.set(tr("At the next Play, all of the launcher's settings go into qos.toml and qosmp.toml, replacing "
                           "settings changed there or in the game's debug menu."))

    def _set_dark_mode(self, dark):
        """Saved at once on its own, then the launcher is drawn again in its colours (Launcher.redraw)."""
        if self._leaving:  # already on its way
            return
        self._leaving = True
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
        ui.use_theme(dark)
        if self.on_redraw:
            settings = dict(self.collect(), open_page=self.page_name, tab=self.tab)
            self.after(1, self.on_redraw, settings, self.saved)  # not when idle: a redraw's update_idletasks
            # would run it halfway through

    # actions --------------------------------------------------------------
    def collect(self):
        for k, v in self.vars.items():
            self.s[k] = v.get()
        if "host_addresses" in self.s:
            self.s["host_addresses"] = clean_host_addresses(self.s["host_addresses"])
        return self.s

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

    def _version_pressed(self):
        if self.update:
            webbrowser.open(self.update[1])
        else:
            self.check_updates(manual=True)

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
                    self.status.set(tr("Version {version} is out.",
                                       version=found[0].lstrip('vV')))
            else:
                if manual:
                    self.status.set(tr("You have the latest version ({version}).", version=VERSION) if found
                                    else tr("Couldn't reach GitHub to check for updates."))
        except tk.TclError:
            pass

    def _show_update(self, tag, url, exe_url=None):
        """An update: a card at the top of the column at the right (Download and update, What's new), and the version
        box says so."""
        if self.update:
            return
        version = tag.lstrip("vV")
        self.update = (tag, url, exe_url)
        self.version_box.set(line=tr("{version} is available", version=version), marked=True)
        card = self.update_card
        card.title.configure(text=tr("{version} is available", version=version))
        card.paragraph(tr("You have {current}. Your saves and settings stay.", current=VERSION))
        buttons = tk.Frame(card.body, bg=ui.PANEL)
        buttons.pack(fill="x", pady=ui.px((12, 2)))
        if exe_url:
            get = ui.Button(buttons, tr("Download and update"), lambda: self.download_update(version, exe_url),
                            bg=ui.PANEL, style="accent")
            news = ui.Button(buttons, tr("What's new"), lambda: webbrowser.open(url), bg=ui.PANEL)
            get.pack(side="left")
            if get.w + news.w + 8 <= ui.ASIDE_WIDTH - 36:
                news.pack(side="left", padx=ui.px((8, 0)))
            else:  # longer words (German): one under the other
                get.pack_configure(side="top", anchor="w")
                news.pack(side="top", anchor="w", pady=ui.px((8, 0)))
        else:
            ui.Button(buttons, tr("What's new"), lambda: webbrowser.open(url), bg=ui.PANEL).pack(side="left")
        if self._ready:
            self.show_aside()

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
        title = tr("Shader cache")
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

    # saves ----------------------------------------------------------------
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
        messagebox.showinfo(tr("Back up saves"), tr("Saved {file} to {folder}.\n\nTo put it back, use Restore on "
                                                    "this page.", file=out.name, folder=out.parent))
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

    # Import PS3 save (user, 20 Dec): a player's progress from the PS3 game (RPCS3 or a console) replaces the profile's;
    # the checkpoint can't come along (installer/ps3_save.py says why). The PS3's save data system key isn't shipped:
    # the player types it in once (store_ps3_key), and only for a save that's encrypted.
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
        # The stored key first; one that doesn't open the save is asked for again. A key is kept once it has worked.
        key, asked, problem = load_ps3_key() if encrypted else None, False, ""
        while True:
            if encrypted and key is None:
                key, asked = self._ask_ps3_key(title, problem), True
                if key is None:
                    return
            try:
                folder, files = ps3_save.read_ps3_profile(path, key)
                break
            except ps3_save.ImportError_ as e:
                problem = tr(self.PS3_ERRORS[e.reason], **e.fields)
                if e.reason != "wrong_key":
                    messagebox.showerror(title, problem)
                    return
                key = None
        if asked:
            try:
                store_ps3_key(key)
            except OSError:
                pass  # it's asked for again next time
            self.refresh_saves()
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

    def forget_ps3_key(self):
        forget_ps3_key()
        self.refresh_saves()

    def _ask_ps3_key(self, title, problem=""):
        """The PS3 save data key, typed, pasted or read from Apollo's source, in a small window. Returns 16 bytes, or
        None if cancelled. problem: why it's asked for again."""
        win = tk.Toplevel(self)
        win.title(title)
        win.configure(bg=ui.PANEL)
        win.resizable(False, False)
        win.transient(self.winfo_toplevel())
        style_title_bar(win)
        box = tk.Frame(win, bg=ui.PANEL, padx=ui.px(28), pady=ui.px(24))
        box.pack(fill="both", expand=True)
        width = ui.px(504)
        tk.Label(box, text=title, font=ui.condensed(28), fg=ui.FG, bg=ui.PANEL, anchor="w").pack(fill="x")
        ui.wrapped(box, tr("This save is encrypted. Opening it takes the PS3's save data key, which the launcher doesn't "
                           "include. You only need to enter it once."), ui.text(15), ui.FG, ui.PANEL, width).pack(
            fill="x", pady=ui.px((8, 0)))
        ui.wrapped(box, tr("Paste the key, or choose pfd_util.c from Apollo Save Tool's source (a .zip of it works too) "
                           "and the key is read from it. It's saved on this PC only, and used for every import after "
                           "this."), ui.text(13), ui.DIM, ui.PANEL, width).pack(fill="x", pady=ui.px((8, 0)))
        ui.link(box, ps3_save.APOLLO_SOURCE_URL, lambda: webbrowser.open(ps3_save.APOLLO_SOURCE_URL), bg=ui.PANEL).pack(
            anchor="w", pady=ui.px((4, 0)))
        value = tk.StringVar()
        field = ui.Field(box, value, tr("32 hexadecimal digits"), bg=ui.PANEL, width=504, font=("Consolas", -ui.px(15)))
        field.pack(pady=ui.px((14, 0)))
        entry = field.entry
        error = ui.wrapped(box, problem, ui.text(13), ui.WARN, ui.PANEL, width)
        error.pack(fill="x", pady=ui.px((8, 0)))
        result = [None]

        def ok(_=None):
            key = ps3_save.parse_key(value.get())
            if key is None:
                error.configure(text=tr("That isn't 32 hexadecimal digits."), fg=ui.WARN)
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
                error.configure(text=tr("Couldn't read {file}: {error}", file=Path(path).name, error=e), fg=ui.WARN)
                return
            if key is None:
                error.configure(text=tr("{file} doesn't have the key: choose Apollo's source/pfd_util.c.",
                                        file=Path(path).name), fg=ui.WARN)
                return
            value.set(key.hex().upper())
            error.configure(text=tr("Key read from {file}.", file=Path(path).name), fg=ui.DIM)

        buttons = tk.Frame(box, bg=ui.PANEL)
        buttons.pack(fill="x", pady=ui.px((12, 0)))
        ui.Button(buttons, tr("Browse"), browse, bg=ui.PANEL).pack(side="left")
        ui.Button(buttons, tr("Save and import"), ok, bg=ui.PANEL, style="accent", padx=22).pack(side="right")
        ui.Button(buttons, tr("Cancel"), win.destroy, bg=ui.PANEL).pack(side="right", padx=ui.px((0, 8)))
        win.bind("<Return>", ok)
        win.bind("<Escape>", lambda _e: win.destroy())
        win.update_idletasks()
        top = self.winfo_toplevel()
        win.geometry(f"+{top.winfo_rootx() + (top.winfo_width() - win.winfo_reqwidth()) // 2}"
                     f"+{top.winfo_rooty() + (top.winfo_height() - win.winfo_reqheight()) // 3}")
        entry.focus_set()
        win.grab_set()
        self.wait_window(win)
        return result[0]

    def _back_in_front(self):
        if not self.winfo_exists():  # drawn again (theme) since
            return
        self.refresh_last_save()
        self.refresh_overrides()
        if self.page_name == "Saves":
            self.refresh_saves()

    def refresh_saves(self):
        """The Saves page: the folder and a PS3 save's import, the profile, then the saved games, newest first."""
        root = user_data_dir(self.info)
        saves = list_saves(root)
        profile = read_profile(root)
        imported = ps3_save.imported_from(root, profile["path"].parent) if profile else None
        page = self._empty("Saves")
        self._section(page, "Saves folder")
        size = sum(s["size"] for s in saves) / 1024
        count = (tr("{n} saved game. ", n=1) if len(saves) == 1 else tr("{n} saved games. ", n=len(saves))).strip() \
            if saves else tr("No saved games yet. ").strip()
        if saves:
            count += " " + (f"{size / 1024:.1f} MB" if size >= 1024 else tr("{n} KB", n=f"{size:.0f}"))
        row = self._row(page, "On this PC", more="Back up puts your saves in one zip. Restore puts a backup back, and "
                                                 "keeps a copy of what was there.")
        row.buttons((tr("Open folder"), self.open_saves), (tr("Back up"), self.backup_saves),
                    (tr("Restore"), self.restore_saves))
        row.set_hint(count)
        if has_ps3_key():
            row = self._row(page, "PS3 save", "Your PS3 key is saved on this PC.",
                            "Import won't ask for the key again. Forget key removes it from this PC.")
            row.buttons((tr("Import"), self.import_ps3_save), (tr("Forget key"), self.forget_ps3_key))
        else:
            row = self._row(page, "PS3 save", "Bring your progress over from the PS3 version.",
                            "The save's own files or a zip. The launcher checks the save and asks for a key only if "
                            "it's encrypted, as saves from a real PS3 are.")
            row.buttons((tr("Import"), self.import_ps3_save))
        self._section(page, "Profile")
        if profile:
            done = sum(b is not None for b in profile["best"])
            # Whose it is: a PS3 import replaces it (user, 20 Dec: labelled as such).
            row = self._row(page, tr("From the PS3 save {save}", save=imported["save"]) if imported else
                            tr("This game's"))
            self._stamp(row, profile)
            row.set_hint(tr("Missions completed") + ": " + tr("{n} of {total}", n=done, total=len(CHAPTERS)))
            self._opens(row, profile["path"].parent)
        else:
            self._row(page, "None yet: it's made when you first play")
        if saves:
            self._section(page, "Saved games")
        for save in saves:
            row = self._row(page, self._mission(save))
            self._stamp(row, save)
            header = save["header"] or {}
            if header.get("difficulty"):
                row.set_hint(tr(header["difficulty"]))
            self._opens(row, save["path"])
        for item, _ in page.walk():
            if item.row:
                item.row.fit(self.list_width)
        self.refresh_last_save(saves)
        self.lay_out()

    def _stamp(self, row, save):
        tk.Label(row.ctl, text=self._saved_at(save), font=ui.text(14, True), fg=ui.DIM, bg=ui.BG).pack()

    def _opens(self, row, folder):
        """A double click on the row opens its folder."""
        def go(_e):
            try:
                open_path(folder)
            except OSError as e:
                messagebox.showerror(tr("Saves"), tr("Couldn't open the folder: {error}", error=e))
        widgets = [row.frame]
        while widgets:
            w = widgets.pop()
            w.bind("<Double-Button-1>", go)
            widgets += w.winfo_children()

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
        """Where single player carries on: the newest save's mission and difficulty, in the footer and on its card."""
        if saves is None:
            saves = list_saves(user_data_dir(self.info))
        self.saves = [x for x in saves if x["header"]][:1]
        self.last_save_text = ""
        if self.saves:
            save = self.saves[0]
            t = time.localtime(save["modified"])
            difficulty = tr(save["header"]["difficulty"]) if save["header"].get("difficulty") else "-"
            self.last_save_text = tr("Last save: {mission}", mission=f"{self._mission(save)}, {self._date(t)}")
            self.save_card.lines(((tr("Mission"), self._mission(save)), (tr("Difficulty"), difficulty),
                                  (tr("Last saved"), self._saved_at(save))))
        if self._ready:
            self.show_status()
            self.show_aside()

    @staticmethod
    def _date(t):
        months = tr("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec").split()
        return f"{t.tm_mday} {months[t.tm_mon - 1]} {t.tm_year}"

    def refresh_achievements(self):
        """The Achievements page: the unlocked ones, newest first, with their date, then the locked ones in grey. The
        pictures are the game's own, read from the player's copy (xex_achievements.py)."""
        page = self._empty("Achievements")
        self.achievements_note, self.achievement_images = "", []
        try:
            items = load_achievements(self.info, LANGUAGES.get(game_language(self.s, self.info), 1))
        except (OSError, ValueError, KeyError) as e:
            self._remark(page, tr("Couldn't read the achievements: {error}", error=e))
            return self.lay_out()
        if not items:
            self._remark(page, tr("Start the game once (to the title screen) and its achievements appear here."))
            return self.lay_out()
        got = sorted((a for a in items if a["unlocked"]), key=lambda a: time.mktime(a["unlocked"]), reverse=True)
        self.achievements_note = " · ".join(
            x.strip() for x in tr("{got} of {total} unlocked    {score} of {max} G", got=len(got), total=len(items),
                                  score=sum(int(a["gamerscore"]) for a in got),
                                  max=sum(int(a["gamerscore"]) for a in items)).split("    "))
        for title, some in (("Unlocked", got), ("Locked", [a for a in items if not a["unlocked"]])):
            if some:
                self._section(page, title)
            for a in some:
                done = bool(a["unlocked"])
                row = self._row(page, a["name"], height=76)
                row.set_hint(a["description"] if done or not a.get("locked_description") else a["locked_description"])
                row.name.configure(fg=ui.FG if done else ui.DIM)
                tk.Label(row.ctl, text=f"{a['gamerscore']} G", font=ui.text(15, True), bg=ui.BG,
                         fg=ui.ACCENT_HOVER if done else ui.DIM, bd=0, pady=0).pack(anchor="e")
                tk.Label(row.ctl, text=tr("Unlocked {date}", date=self._date(a["unlocked"])) if done else tr("Locked"),
                         font=ui.text(13), fg=ui.DIM, bg=ui.BG, bd=0, pady=0).pack(anchor="e", pady=ui.px((2, 0)))
                icon = self._icon(a.get("icon_path"), done)
                box = tk.Frame(row.frame, bg=ui.PANEL, width=ui.px(66), height=ui.px(66), highlightthickness=1,
                               highlightbackground=ui.EDGE)
                box.grid(row=0, column=0, padx=ui.px((0, 16)))
                box.grid_propagate(False)
                if icon:
                    tk.Label(box, image=icon, bg=ui.PANEL, bd=0).place(relx=0.5, rely=0.5, anchor="center")
                row.fit(self.list_width)
        self.lay_out()

    def _icon(self, path, colour):
        """An achievement's picture (64 pixels), in grey while it's locked."""
        if not path or not path.is_file():
            return None
        try:
            icon = tk.PhotoImage(file=str(path))
            if icon.width() > 64:
                icon = icon.subsample(-(-icon.width() // 64))
            options = ["-format", "ppm", "-background", ui.PANEL] + ([] if colour else ["-grayscale"])
            icon = tk.PhotoImage(data=ui.enlarge(self.tk.call(str(icon), "data", *options), ui.SCALE))
        except tk.TclError:
            return None
        self.achievement_images.append(icon)
        return icon

    def copy_report(self):
        try:
            kept, values = self._toml_preview()
        except (OSError, KeyError, ValueError, IndexError):
            kept, values = [], {}
        try:
            words = report_text(self.info, dict(self.collect()), screen_size(self),
                                   [f"{n} = {values.get(n, '?')}" for n in kept])
            self.clipboard_clear()
            self.clipboard_append(words)
            self.update_idletasks()
        except (OSError, tk.TclError) as e:
            messagebox.showerror(tr("Copy report"), tr("Couldn't copy the report: {error}", error=e))
            return
        self.status.set(tr("Report copied. Paste it into your bug report."))

    def make_shortcut(self):
        """The Desktop shortcut row: made again whatever is there."""
        root = logs_dir(self.info)
        self.status.set(tr("Making the desktop shortcut..."))
        self._shortcut_work(lambda: make_shortcut(root, launcher_beside(root)),
                            tr("The desktop shortcut is ready."), tr("Couldn't make the desktop shortcut."))

    def repair_shortcut(self):
        """At the launcher's start (Launcher.show_settings): repairs a broken shortcut, or makes one that's missing."""
        self._shortcut_work(lambda: check_shortcut(self.info), tr("Your desktop shortcut was missing or broken, so "
                                                                  "it was made again."), "")

    def _shortcut_work(self, work, done, failed):
        """Away from the window: asking Windows about a shortcut takes a second or so. work gives True (made), False
        (couldn't) or None (nothing to do)."""
        result = {}

        def run():
            try:
                result["made"] = work()
            except Exception:  # a shortcut is never worth an error at start
                result["made"] = False
            result["done"] = True

        def poll(tries):
            if not self.winfo_exists():
                return
            if not result.get("done") and tries > 0:
                self.after(200, poll, tries - 1)
            elif result.get("made"):
                self.status.set(done)
            elif failed:
                self.status.set(failed)
        threading.Thread(target=run, daemon=True).start()
        self.after(200, poll, 200)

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
                messagebox.showerror(tr("Multiplayer"), tr("Multiplayer (qosmp.exe) isn't in this install yet. Reinstall "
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
        screen = self._screen()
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
        ui.use_theme(load_settings().get("dark_mode"))  # before any window: the root takes its colours
        self.root = make_root(APP_NAME, hide_title_text=True)  # the header has the name
        # The opening size is the smallest too, or what a small screen has room for: the list scrolls and the bar at
        # the bottom stays (user, 24 Dec).
        screen = self.root.winfo_screenwidth(), self.root.winfo_screenheight() - ui.px(80)
        width, height = min(ui.px(ui.WINDOW[0]), screen[0]), min(ui.px(ui.WINDOW[1]), screen[1])
        self.root.geometry(f"{width}x{height}+{(screen[0] - width) // 2}+{max(0, (screen[1] - height) // 2)}")
        self.root.minsize(width, height)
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

    def _settings_view(self, info, settings=None, saved=None):
        return SettingsView(self.root, info, on_reinstall=lambda: self.show_install(), on_locate=self.locate,
                            on_redraw=lambda s, done: self.redraw(info, s, done), settings=settings, saved=saved)

    def show_settings(self, info):
        self._swap(self._settings_view(info))
        if getattr(sys, "frozen", False):  # not when run from source: a shortcut to that is no use to a player
            self.view.repair_shortcut()

    def redraw(self, info, settings, saved):
        """The settings screen again in the other theme. It's made and laid out behind the old one, so the page and the
        title bar change together (user, 24 Dec: the title bar changed first)."""
        old, new = self.view, self._settings_view(info, settings, saved)
        new.place(relx=0, rely=0, relwidth=1, relheight=1)
        new.lower()
        self.root.update()
        self.view = new
        self.root.configure(bg=ui.BG)
        new.lift()
        style_title_bar(self.root)
        self.root.update()
        old.destroy()

    def show_install(self, first_time=False):
        info = load_install()
        default = Path(info["root"]) if info and info.get("root") else None
        back = None if first_time else self._back_from_install
        language = installer_start_language(load_settings(), info)
        iso = load_settings().get("last_source", "") if info else ""  # a reinstall: the disc used last
        launcher_text.set_language(language)
        view = InstallView(self.root, on_installed=self.installed, on_back=back, default_dir=default,
                           language_choice=language, iso=iso, on_locate=self.locate if first_time else None)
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
