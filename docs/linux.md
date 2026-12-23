# 007: Quantum of Solace on Linux

The Linux launcher works like the Windows one. You choose the Xbox 360 disc image you made from your own copy of the
game (or a folder you already extracted it into). The installer then reads it and recompiles the game on your PC, so no game code or data ships with it. After
that, the launcher opens its settings screen with **Single player** and **Multiplayer** at the bottom.

## What you need

- A 64-bit (x86-64) Linux with glibc 2.35 or newer: Ubuntu 22.04+, Debian 12+, Fedora, Arch or similar.
- A GPU with Vulkan drivers: Mesa (AMD, Intel) or NVIDIA's own driver.
- About 25 GB of free disk space for the extracted game and the build.
- The build tools and development libraries. The installer checks for them and shows the command for your
  distribution if any are missing:

| Distribution | Command |
|---|---|
| Ubuntu, Debian, Mint, Pop!_OS | `sudo apt install clang cmake ninja-build pkg-config libx11-xcb-dev libwayland-dev` |
| Fedora | `sudo dnf install clang cmake ninja-build pkgconf-pkg-config libX11-devel libxcb-devel wayland-devel` |
| Arch, Manjaro, EndeavourOS | `sudo pacman -S --needed clang cmake ninja pkgconf libx11 libxcb wayland` |
| openSUSE | `sudo zypper install clang cmake ninja pkg-config libX11-devel libxcb-devel wayland-devel` |

The tools need to be at least Clang 18, CMake 3.25 and libstdc++ 13. On Ubuntu 22.04, which has older versions,
install `clang-18` and `g++-13` (from the toolchain PPA) and a newer CMake (from Kitware's repository).

Steam Deck (SteamOS) has no build tools and its system is read-only, so it isn't supported yet.

## Installing

1. Download `QuantumOfSolace-linux-x86_64.tar.gz` from the release and unpack it.
2. Start `QuantumOfSolace` (double-click it, or run `./QuantumOfSolace` in a terminal).
3. Choose your ISO and an install folder (the default is `~/.local/share/QuantumOfSolacePC`), then click
   **Install**. The first build takes a while.

When the install finishes, it adds "007: Quantum of Solace" to your application menu and puts an icon on your
desktop. Both start the launcher. On GNOME, if the desktop icon doesn't start, right-click it and choose **Allow
Launching**.

## Where things are

| What | Where |
|---|---|
| Launcher settings, install info | `~/.local/share/QuantumOfSolacePC/` |
| The game, its build and the logs (`game.log`, `install.log`) | the install folder (by default the same) |
| Saves, achievements, shader cache | `~/.local/share/qos/` (multiplayer: `~/.local/share/qosmp/`) |

If `XDG_DATA_HOME` is set, the `~/.local/share` folders above are inside it instead.
