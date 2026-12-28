<img width="1586" height="992" alt="Quantum of Solace_ 7™ Recomp Poster" src="https://github.com/user-attachments/assets/301d4bef-b63b-4501-9816-3f6e90b31630" />

# 007: Quantum of Solace — Xbox 360 recompilation

A native Windows port of *007: Quantum of Solace* (Treyarch, 2008; Xbox 360 version, title ID `415607FF`), made by
statically recompiling the game's PowerPC code to C++ with the [ReXGlue SDK](https://github.com/rexglue/rexglue-sdk)
and drawing it with [Skullburglar](https://github.com/nlwstein/skullburglar)'s native Vulkan renderer.

**No game files are included.** You need your own copy of the Xbox 360 disc. Everything here is our own code, patches,
tools and art.

**Status: playable, tailored for 60 FPS on PCs with a dedicated graphics card.** The whole single-player campaign has
been played through from start to finish at 60 FPS, with the parts of the game that broke above 30 FPS fixed (see
[Playing at 60 FPS](#playing-at-60-fps)). Built-in graphics can play it too, but not at a steady 60: see
[What to expect](#for-players). Bugs can still turn up: please report them. [HANDOFF.md](HANDOFF.md) has the
detailed state of the work.

## Features

- **Native renderer** with render scales up to 3× (2560×1440 or 3840×2160 from the game's 1280×720) and 480p for slow graphics, FXAA,
  forced anisotropic filtering, and AMD FidelityFX **FSR 1** or **CAS** for the final scale to the screen.
- **Made for 60 FPS** on a dedicated graphics card (the original game is 30 FPS): see [Playing at 60 FPS](#playing-at-60-fps) below.
- **Field of view** from 65 (the original) to 110.
- **Keyboard and mouse**, laid out as the PC version's manual: mouse look through the game's own PC mouse code,
  WASD takedowns, key pictures in the menus, HUD, tutorials and takedowns, in single player and multiplayer.
- **PlayStation button prompts** when a DualShock or DualSense is connected: menus, HUD, tutorials and takedowns.
- **Shaders built at first start** from the game's own files, behind a "Preparing shaders" screen when it takes more
  than a moment, so levels don't pop in on their first visit.
- **"B QUIT (HOLD)"** on the title screen, an FPS counter, brightness, extra stick dead zone, vibration on/off,
  achievements with pop-ups, save backups.
- **Launcher and installer** (`installer/`): pick your disc image (or a folder you already extracted it into) and it
  builds the game on your PC; then settings and Play. Settings are written into `qos.toml` / `qosmp.toml` beside the
  game, so you can also edit them there: a change made in the file stays until you change that setting in the
  launcher.

Not done yet: FSR 2/3.

## For players

Build the launcher (see [installer/README.md](installer/README.md)), or use a release when there is one. Run
`QuantumOfSolace.exe`, choose your Xbox 360 ISO of the game, and it does the rest: reads the disc, installs the C++
build tools if needed, recompiles and builds the game, and makes a desktop shortcut. After that it opens the settings
screen with **Play**.

Requirements: 64-bit Windows, a GPU with up-to-date Vulkan drivers, and a few GB of disk for the build tools and the
game.

**What to expect:** a dedicated graphics card is recommended for 60 FPS at 1080p and above. On built-in graphics (Intel
laptops, handhelds) expect roughly 30 to 60 FPS at 720p, with dips where the game draws a lot at once; that's a rough
guide from a few players' reports. The launcher's **Built-in graphics** preset (Display tab) is the place to start. Windows
battery saver off helps too, and so does a 30 FPS cap if the frame rate still jumps around. The first start prepares the game's shaders: a minute or two on a fast PC, ten minutes or more
on a slow laptop.

**Linux:** a Linux launcher is built by GitHub Actions (`QuantumOfSolace-linux-x86_64.tar.gz` on the release). It
installs and plays the same way; see [docs/linux.md](docs/linux.md) for what it needs.

**Multiplayer (System Link) and the map pack:** see [docs/multiplayer.md](docs/multiplayer.md).

### Supported discs

Each region's disc holds a slightly different build of the game, so the port has to know the disc. The media ID is
shown in Xbox 360 disc and ISO tools (it's in the disc's `default.xex`).

| Disc | Media ID | Languages | Status |
| --- | --- | --- | --- |
| Region-free (English) | `06DD88A0` | English, French | Supported |
| Italian (PAL) | `44C47D22` | Italian | Supported (from 0.2.8) |
| German (PAL) | `21551C6C` | German | Supported (from 0.2.9) |
| Spanish (PAL) | `76ECEE40` | Spanish | Supported (from 0.2.9) |

The installer accepts only these discs: another one is refused with its media ID. That ID and the languages on the
disc (its language folders) help us add it.

### Playing at 60 FPS

The aim of this port is a 60 FPS game on PCs with a dedicated graphics card, not just the 30 FPS original running on a
PC. The game was built and tuned for 30 FPS, and some of its code assumes it: running it faster can break things that have nothing to do with graphics.
We fix those as they're found, so they play at 60 the way they played at 30. Examples so far:

- **Balance beams:** the wobble grew far faster at 60 FPS (uncontrollable with a controller); it now builds up as at 30.
- **Train car jumps (mission 10):** at 60 FPS the mantle onto the next car never triggered, so Bond fell every time
  and the mission couldn't be finished (a softlock); wall runs and mantles now move as at 30.
- **Weapon detail at wide fields of view** and cutscene camera fixes found on the way.

The whole single-player campaign has been played through at 60 FPS. 90 and 120 FPS are in the launcher too, but
they're experimental: less tested, and busy scenes can drop below them. If something behaves differently from the
original at 60 FPS (a jump you can't make, a timing that feels off, a stuck script), please report it with where it
happened; meanwhile, setting the frame rate back to 30 in the launcher plays it as the original did.

## For developers

### What you need

- Windows with a recent Visual Studio (C++ desktop workload with clang, CMake and Ninja), git and Python 3.
- The game's disc contents extracted into `game/` (with `default.xex` and the `.ff` fastfiles). `game/` is ignored by
  git.

### Building

From an *x64 Native Tools Command Prompt for VS*:

```bat
rem 1. The ReXGlue SDK with our patches and the native renderer (once, and when a patch changes).
rem    Built in 007's own folder, C:\rexglue-src-007 (takes a while the first time).
tools\build_native.bat

rem 2. The game. Codegen runs as part of the build (generated\default\ from the XEX).
cmake --preset win-amd64-relwithdebinfo -DCMAKE_PREFIX_PATH=C:/rexglue-src-007/rexglue-sdk/out/install/win-amd64
cmake --build out\build\win-amd64-relwithdebinfo

rem 3. Run.
cd out\build\win-amd64-relwithdebinfo
qos.exe --game_data_root=<repo>\game --gpu_plugin native
```

The build copies the renderer (`rexgpu-nativerd.dll`) and the assets (`hints/`, `prompts/`, `pipelines/`) next to
`qos.exe`. Logs go to `logs\qos_NNN.log` in the build folder, crashes to `logs\crash-*.txt/.dmp`.

On Linux (clang 18+, CMake 3.25+, Ninja, libstdc++ 13+, and the SDK's libraries: see the apt line in
[.github/workflows/linux.yml](.github/workflows/linux.yml)):

```sh
tools/build_sdk.sh                       # SDK + native renderer into ~/rexglue-src-007 (TBC_NATIVE=0: without it)
cmake --preset linux-amd64-relwithdebinfo -DCMAKE_PREFIX_PATH=$HOME/rexglue-src-007/rexglue-sdk/out/install/linux-amd64
cmake --build out/build/linux-amd64-relwithdebinfo
cd out/build/linux-amd64-relwithdebinfo && ./qos --game_data_root=<repo>/game --gpu_plugin native
installer/build_installer.sh             # the Linux launcher, installer/dist/QuantumOfSolace
```

The **Linux build** workflow (`.github/workflows/linux.yml`) does the SDK and launcher steps on GitHub: run it by hand
from the Actions tab, or push a `v*` tag; for a tag it adds `QuantumOfSolace-linux-x86_64` (the launcher's update
file) and `QuantumOfSolace-linux-x86_64.tar.gz` to that tag's release.

Useful options: `--frame_rate=60`, `--fov=90`, `--vsync=false`, `--present_effect=fsr`, `--pad_prompts=playstation`,
`--show_fps=true`. Renderer switches are environment variables, e.g. `BOTS_GFX_RENDER_SCALE=2`, `BOTS_GFX_FXAA=1`,
`BOTS_GFX_FORCE_ANISO=16`, `BOTS_GFX_RECORD_THREAD=1`, `BOTS_DRAW_PROFILE=1` (per-frame timings),
`BOTS_HITCH_MS=20` (slow-frame log). The launcher sets these from its settings (`installer/qos_launcher.py`).

### Layout

| Path | What it is |
|---|---|
| `src/` | The game app on the SDK: frame rate and FOV hooks, title-screen quit, PlayStation prompts, crash handler |
| `tools/sdk-patches/` | Our patches to the ReXGlue SDK (codegen fixes, XMA audio, input, shader translator) |
| `native-plugin/patches/` | Our patches to Skullburglar's renderer: 007's draws, shadows, resolves, render scale, prompt textures, shader refs, and the per-draw CPU work |
| `native-patches/` | Debugging patches from the early menu investigation (not applied) |
| `tools/` | SDK build scripts, `ff_shader_refs.py` (shader list from the fastfiles), the art generators |
| `pipelines/` | The shader list built at first start (names where each shader is in the game files; no game data) |
| `prompts/`, `hints/` | Our own button and hint pictures, and the list of game textures they replace |
| `installer/` | The launcher and installer (Python, packed with PyInstaller) |
| `default_functions*.toml`, `qos_manifest.toml` | Codegen configuration |
| `HANDOFF.md` | Working notes: findings, decisions, test results, what's next |

## Credits and licences

- [ReXGlue SDK](https://github.com/rexglue/rexglue-sdk) — the recompiler and runtime (from the Xenia emulator).
- [Skullburglar](https://github.com/nlwstein/skullburglar) — the native Vulkan renderer and SDK performance patches
  (BSD 3-Clause, [licenses/skullburglar-LICENSE.txt](licenses/skullburglar-LICENSE.txt)).
- AMD FidelityFX — FSR 1 and CAS in the presenter.
- The launcher is adapted from this author's *Eat Lead* and *The Bourne Conspiracy* ports.
- Xenia Canary's game patch notes (by Sowa_95) pointed to the frame limiter.
- The app icon is by [Gector(lint)Nathan](https://www.steamgriddb.com/profile/76561198319864298) on
  [SteamGridDB](https://cdn2.steamgriddb.com/icon/a7a6f365a5a569a14a4c76ddc6ec6f60.png), with its frame trimmed.

*007: Quantum of Solace* is a trademark of its owners. This project is not affiliated with or endorsed by
Activision, Treyarch, MGM, Danjaq or Microsoft.
