# Xbox LIVE server setup files

Files to run [Xenia Web Services](https://github.com/AdrianCassar/Xenia-WebServices), the server that
007: Quantum of Solace's multiplayer signs in to for Xbox LIVE. The server itself isn't here: these
files download it at a tested version (and the archive of the games' original Xbox LIVE files) when
they first run. The full guide, including letting other players use the server, is
[docs/xbox-live-server.md](../docs/xbox-live-server.md).

- `compose.yaml`: Docker on Linux, WSL 2 (mirrored networking) or a NAS (TrueNAS: Install via YAML,
  with the two `./data` paths changed to datasets). `docker compose up -d` in this folder.
- `windows\setup.bat`, then `windows\start.bat`: Windows without Docker (Docker Desktop hides
  players' addresses from the server).

Tested so far: TrueNAS and the Windows scripts. Docker on Linux hasn't been tested yet.

Then put `<server address>:36000` in the launcher's Multiplayer tab, **Xbox LIVE server**.
