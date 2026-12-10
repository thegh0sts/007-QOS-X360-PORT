# Xbox LIVE server setup files

Files to run [Xenia Web Services](https://github.com/AdrianCassar/Xenia-WebServices), the server that
007: Quantum of Solace's multiplayer signs in to for Xbox LIVE. The server itself isn't here: these
files download it at a tested version (and the archive of the games' original Xbox LIVE files) when
they first run. The full guide, including letting other players use the server, is
[docs/xbox-live-server.md](../docs/xbox-live-server.md).

- [`windows/`](windows): Windows without Docker (`setup.bat`, then `start.bat`). Tested.
- [`truenas/`](truenas): a TrueNAS app (`xenia-ws.yaml`, Install via YAML). Tested.
- [`linux/`](linux): Docker on Linux, a NAS or WSL 2 with mirrored networking (`compose.yaml`). Not tested yet.

Each is also a download of its own on the project's releases page (the `-server` releases).
Then put `<server address>:36000` in the launcher's Multiplayer tab, **Xbox LIVE server**.
