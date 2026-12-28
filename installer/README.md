# Launcher and installer

`QuantumOfSolace.exe` is a single program for players:

- **Not installed yet:** shows the installer. The player picks their own Xbox 360 disc image (or a folder they already
  extracted it into) and it builds the game on their PC: reads the ISO (or copies the folder), checks it's 007: Quantum of Solace (title ID 415607FF), finds or installs the C++ build
  tools, unpacks the ReXGlue SDK packed into it (with the native renderer), recompiles and builds `qos.exe`, and
  creates a desktop shortcut to the launcher.
- **Installed:** the settings screen, **Save settings** and **Play**.

Nothing from the game ships with it. Running the installer again resumes where it stopped.

## Settings

| Tab | Setting | How it's applied |
|---|---|---|
| Display | Fullscreen, output resolution | `--fullscreen`, `--resolution` (or `--video_mode_*` and `--window_*` windowed) |
| Display | Render resolution | `BOTS_GFX_RENDER_SCALE` 0.67 (480p) / 1 / 1.5 / 2 / 3 (the game draws 1280×720) |
| Display | Anti-aliasing | `BOTS_GFX_FXAA` 1 / 2 (native renderer patch 0010) |
| Display | Original edge smoothing | off: `BOTS_GFX_MSAA_OFF=1` (native renderer patch 0128) |
| Display | Upscaling: bilinear, AMD FSR 1, AMD CAS | `--present_effect=fsr` / `cas` (the runtime presenter's FidelityFX EASU + RCAS, or CAS) |
| Display | Frame rate 30 / 40 / 50 / 60 | `--frame_rate` (`src/fps_unlock.cpp`) |
| Display | Quality preset | none of its own: sets several of the settings here (`PRESETS` in `qos_launcher.py`) |
| Display | V-sync | `--vulkan_allow_present_mode_immediate`, `--vulkan_allow_present_mode_fifo_relaxed` (off = both allowed; `--vsync` is always false) |
| Display | Field of view 65-110 | `--fov` (`src/fov.cpp`) |
| Display | FPS counter | `--show_fps`, `--show_fps_detail` (drawn by the native renderer) |
| Display | Hide achievement pop-ups | `--achievement_popups=false` |
| Graphics | Brightness | `--brightness` (native renderer's last pass) |
| Graphics | Texture filtering | `BOTS_GFX_FORCE_ANISO` |
| Controls | Input device (Auto, Keyboard and mouse, Xbox controller, PlayStation controller) | `--pad_prompts=auto|keyboard|xbox|playstation` (`src/pad_prompts.cpp`, native patches 0014, 0021, 0022, 0098); keyboard and mouse (`--mnk_mode`, `--mnk_mouse`) on only for Keyboard and mouse. Only the chosen device's settings are shown |
| Controls | Mouse sensitivity, Invert mouse (keyboard and mouse only) | `--mouse_sensitivity`, `--mouse_invert` (`src/mouse_look.cpp`) |
| Controls | Extra stick dead zone | `--left_stick_deadzone_percentage`, `--right_stick_deadzone_percentage` (the SDK's) |
| Controls | Vibration | `--vibration=false` when off |
| Multiplayer | Gamertag; XUID (shown as text); multiplayer starts from the game's MULTIPLAYER item (no launcher button: leaving it returns to single player) | starts `qosmp.exe` (built by the installer in project\\mp after single player, launcher.json "mp_exe"; a failed multiplayer build doesn't stop the install) with `--user_gamertag` (letters, digits, spaces, 15 at most) and `--user_xuid` (an offline XUID `E000...` made once and kept in settings.json, so two PCs differ: SDK patch 0020), plus game_args without the settings qosmp.exe doesn't have yet (button prompts, mouse look, achievement pop-ups): display, graphics, frame rate and FOV (`mp/src/frame_rate_fov.cpp`), render threads and controller settings are the same as single player's. Game files has an SP and an MP shader cache, each with its own Clear and rebuild (`Documents\qos`, `Documents\qosmp`); log `game_mp.log` |
| Game files | Game language | `--user_language` (English, French: the disc's two) |
| Game files | Shader cache, Clear and rebuild | deletes `Documents\qos\cache\native` (native patch 0027 builds it again at the next start) |

The native renderer is the only one offered; `BOTS_GFX_NESTED_DRAWS=1` is always set (qos.exe sets it too). Settings
live in `%LOCALAPPDATA%\QuantumOfSolacePC\settings.json`, the install location in `launcher.json` beside it.

## Building

Needs Python 3 on PATH, and the SDK built with `..\tools\build_native.bat` (into 007's own `C:\rexglue-src-007`,
so the Bourne and Eat Lead builds in `C:\rexglue-src` don't change it). From this folder:

```
build_installer.bat
```

It gathers the project files into `payload\` (with `hints\`, `prompts\` and `pipelines\`), zips the SDK into it,
installs PyInstaller and writes `dist\QuantumOfSolace.exe`. Change `SDK_BUNDLE` in the script when the SDK or the
renderer patches change, and `VERSION` / `GAME_VERSION` in `qos_launcher.py` (with `QOS_RELEASE` in
`CMakeLists.txt`) for a release.

### On GitHub

`.github/workflows/launcher.yml` builds the same exe on GitHub's Windows machines. Pushing a version tag
(`git tag v0.2.8`, `git push origin v0.2.8`) builds it from the tagged commit and makes a **draft** release for the
tag, with the exe attached and `docs/releases/<version>.md` as the notes; `.github/workflows/linux.yml` adds the Linux
files to the same draft when its build finishes. Publish the draft when it looks right
(`gh release edit v0.2.8 --draft=false --latest`). The tag must match `VERSION` in `qos_launcher.py`, or the build
stops. **Actions > Launcher > Run workflow** builds it from any branch without a release (the exe is a download on the
run's page).

GitHub doesn't build the Windows SDK: the bundle named by `SDK_BUNDLE` is downloaded from the **`sdk`** release (a
pre-release, so the launcher's update check never offers it). Upload each new bundle there once, from the PC that
built it with `..\tools\build_native.bat`:

```
cd installer
build_installer.bat
gh release upload sdk payload\sdk\<SDK_BUNDLE name>.zip
```

The first time, make the release: `gh release create sdk payload\sdk\<name>.zip --prerelease --title "SDK bundles"
--notes "ReXGlue SDK builds the launcher packs (for GitHub's build). Not a game release."`

To run without packaging: `python qos_launcher.py` (after `build_installer.bat` once, so `payload\` exists).

**Linux:** `build_installer.sh [SDK folder]` does the same with an SDK from `../tools/build_sdk.sh` (packed as a
.tar.gz, which keeps the programs' execute bits) and writes `dist/QuantumOfSolace`; the GitHub workflow
`.github/workflows/linux.yml` runs both. On Linux the installer doesn't install build tools (that needs root): it
checks for Clang 18+, CMake 3.25+, Ninja, pkg-config, libstdc++ 13+ and the x11-xcb / wayland-client development
files, and shows the apt / dnf / pacman / zypper command for what's missing. It builds `qos` and `qosmp` with the
`linux-amd64-relwithdebinfo` preset, writes `Play.sh`, and adds a freedesktop menu entry and desktop icon
(`quantum-of-solace-pc.desktop`, icon `icon.png`). Settings and install info live in
`~/.local/share/QuantumOfSolacePC` (XDG_DATA_HOME), the game's user data in `~/.local/share/qos` and `qosmp`.
"Download and update" fetches the release's `QuantumOfSolace-linux-x86_64`. Player notes: `../docs/linux.md`.

## Files

- `qos_launcher.py`: entry point, settings screen, starts the game.
- `qos_installer.py`: install logic and install screen.
- `launcher_ui.py`: the look both share: colours (dark, light), fonts, controls and the window's layout.
- `launcher_text.py`: the launcher's text in German, French, Spanish and Italian (from the Bourne port; strings new
  here show in English until translated).
- `xex_achievements.py`: reads the achievement list from default.xex for the Achievements tab before the first start.
- `icon.ico`: our own icon (no game art).

Adapted from the Eat Lead port's launcher (thegh0sts/EAT-LEAD-X360-PORT), itself from the Bourne Conspiracy port's.
